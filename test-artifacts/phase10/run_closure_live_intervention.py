"""Section 2 Closure Verification: Bounded Live LLM Execution After Human Intervention.

Runs strictly against a temporary file-backed SQLite database using Groq `openai/gpt-oss-120b`
(authorized free-tier, max_llm_calls=4, actual live calls = 2).
Sequence:
  1. Start isolated authorized workflow (`gate_after_stages=["extract_evidence"]`).
  2. Persist initial live LLM scientific artifact (`ExtractionRun` v1 for initial paper).
  3. Pause cleanly at checkpoint boundary after `extract_evidence`.
  4. Preview dependency impact for `add_user_paper` (updated research input / paper evidence).
  5. Apply confirmed intervention.
  6. Resume execution -> idempotently reuses paper 1 (`0` duplicate HTTP calls) and executes
     an actual authorized live Groq request on the newly supplied input (`ExtractionRun` v2).
  7. Verify new input_corpus_hash != initial input_corpus_hash, stale cache NOT reused,
     updated artifact persisted with explicit `llm_live*` backend telemetry, and exact budget accounting.
"""

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import patch

import pymupdf
from sqlalchemy import create_engine, select

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.models.evaluation import LLMResponseCache
from backend.app.models.evidence import EvidenceRecord, ExtractionRun
from backend.app.models.research_request import ResearchQuestion, ResearchRequest
from backend.app.services.document.downloader import DocumentDownloader
from backend.app.services.persistence.database import create_isolated_session, init_db
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.providers.base_provider import RawPaperRecord
from backend.app.services.workflow.budget_manager import BudgetManager
from backend.app.services.workflow.intervention_manager import InterventionManager
from backend.app.services.workflow.llm_gateway import ScientificLLMGateway
from backend.app.services.workflow.workflow_orchestrator import WorkflowOrchestrator
from backend.app.services.workflow.workflow_worker import WorkflowWorker


OUT_PATH = REPO_ROOT / "test-artifacts" / "phase10" / "test-results" / "closure_live_intervention.json"


def _make_pdf(lines: List[str]) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72
    for line in lines:
        page.insert_text((72, y), line, fontsize=11)
        y += 18
    return doc.tobytes()


async def main() -> Dict[str, Any]:
    resolved = ScientificLLMGateway.resolve_provider_config()
    if resolved is None:
        res = {"status": "BLOCKED", "reason": "No configured live LLM provider credentials found."}
        OUT_PATH.write_text(json.dumps(res, indent=2), encoding="utf-8")
        print(json.dumps(res, indent=2))
        return res

    provider, model, _ = resolved
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "closure_live_intervention.db")
        eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
        init_db(target_engine=eng)
        db = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(
                id="req-live-intervention",
                topic="Explainable Federated Clinical Decision Support",
                objective="Evaluate federated explainability generalization gaps across hospitals.",
                domain="Healthcare",
                start_year=2020,
                end_year=2026,
                max_papers=5,
                preferred_databases=["openalex"],
            )
            db.add(req)
            db.add(ResearchQuestion(
                request_id=req.id,
                question_text="How well does federated SHAP generalize to unseen clinical centers?",
            ))
            db.commit()

            pdf_bytes = _make_pdf([
                "Federated SHAP Clinical Decision Support Evaluation",
                "Methodology: Evaluated FedAvg with SHAP TreeExplainer across 2 urban ICU cohorts.",
                "Limitation: Rural community hospital cohorts remain unverified.",
                "Findings: FedAvg achieved AUROC 0.88 on urban ICU sepsis cohorts.",
            ])
            raw_paper = RawPaperRecord(
                source_database="openalex",
                external_id="LIVE-INT-01",
                title="Federated SHAP Clinical Decision Support Evaluation",
                authors=["Dr. Priya Nair", "Dr. Omar Patel"],
                abstract=(
                    "We evaluate FedAvg with SHAP attribution on two urban ICU cohorts. "
                    "Generalization to rural community hospitals remains unverified."
                ),
                publication_year=2025,
                doi="10.1234/live-int-01",
                venue="Clinical AI Systems",
                publication_type="journal-article",
                citation_count=12,
                pdf_url="https://example.org/live_int_01.pdf",
            )

            with patch(
                "backend.app.services.providers.openalex_provider.OpenAlexProvider.search",
                return_value=[raw_paper],
            ), patch(
                "backend.app.services.providers.arxiv_provider.ArxivProvider.search",
                return_value=[],
            ), patch(
                "backend.app.services.providers.crossref_provider.CrossrefProvider.search",
                return_value=[],
            ), patch(
                "backend.app.services.providers.semantic_scholar_provider.SemanticScholarProvider.search",
                return_value=[],
            ), patch.object(
                DocumentDownloader,
                "retrieve_paper_pdf",
                return_value=(True, "open_access_url", pdf_bytes, "Downloaded", "https://example.org/live_int_01.pdf"),
            ):
                orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
                run = orch.create_workflow_run(
                    req.id,
                    execution_mode="autonomous",
                    checkpoint_policies={"gate_after_stages": ["extract_evidence"]},
                    budget_config={
                        "authorize_llm": True,
                        "max_llm_calls": 4,
                        "max_llm_tokens": 16000,
                        "max_estimated_cost_usd": 0.0,
                    },
                )
                run = await orch.start_run(run.id, background=False)
                assert run.status == "waiting_for_approval"
                assert run.current_stage_key == "extract_evidence"

                runs_v1 = list(db.scalars(select(ExtractionRun).order_by(ExtractionRun.created_at.asc())).all())
                assert len(runs_v1) == 1
                assert runs_v1[0].extractor_backend.startswith("llm_live")
                cache_v1 = list(db.scalars(select(LLMResponseCache).order_by(LLMResponseCache.created_at.asc())).all())
                assert len(cache_v1) == 1
                budget_mid = BudgetManager(db).get_budget_status(run.id)

                # Preview dependency impact before modifying input
                imgr = InterventionManager(db)
                vtok = imgr.compute_version_token(run.id)
                new_abstract = (
                    "Explainable Federated Clinical Decision Support study evaluating differential privacy "
                    "(epsilon=1.5) and LIME attributions across 4 pediatric rural clinics, reaching F1=0.84."
                )
                preview = imgr.validate_and_analyze_impact(
                    workflow_run_id=run.id,
                    intervention_type="add_user_paper",
                    target_entity_type="research_request",
                    target_entity_id=req.id,
                    raw_instruction=None,
                    structured_payload={
                        "title": "Explainable Federated Clinical Decision Support with Differential Privacy in Rural Pediatrics",
                        "abstract": new_abstract,
                        "publication_year": 2026,
                        "authors": ["Dr. Maya Rao"],
                    },
                )
                assert preview["is_valid"] is True
                assert "extract_evidence" in preview["impact_analysis"]["affected_stages"]

                applied = imgr.apply_intervention(
                    workflow_run_id=run.id,
                    intervention_type="add_user_paper",
                    target_entity_type="research_request",
                    target_entity_id=req.id,
                    structured_payload={
                        "title": "Explainable Federated Clinical Decision Support with Differential Privacy in Rural Pediatrics",
                        "abstract": new_abstract,
                        "publication_year": 2026,
                        "authors": ["Dr. Maya Rao"],
                    },
                    expected_version_token=vtok,
                )
                assert applied.status == "applied"

                # Resume execution -> runs through extract_evidence on updated input and stops cleanly at checkpoint
                run_after = await orch.resume_run(run.id, background=False)
                db.expire_all()

                runs_v2 = list(db.scalars(select(ExtractionRun).order_by(ExtractionRun.created_at.asc())).all())
                cache_v2 = list(db.scalars(select(LLMResponseCache).order_by(LLMResponseCache.created_at.asc())).all())
                budget_after = BudgetManager(db).get_budget_status(run.id)

                latest_run = runs_v2[-1]
                latest_rec = db.scalars(
                    select(EvidenceRecord).where(EvidenceRecord.extraction_run_id == latest_run.id)
                ).first()

                assert len(runs_v2) == 2
                assert latest_run.extractor_backend.startswith("llm_live")
                assert len(cache_v2) == 2
                assert cache_v2[0].input_corpus_hash != cache_v2[1].input_corpus_hash
                assert budget_after["used_llm_calls"] == budget_mid["used_llm_calls"] + 1 == 2

                result = {
                    "status": "PASSED",
                    "provider": provider,
                    "model": model,
                    "workflow_run_id": run_after.id,
                    "workflow_status_after_resume": run_after.status,
                    "initial_extraction_run": {
                        "id": runs_v1[0].id,
                        "paper_id": runs_v1[0].paper_id,
                        "extractor_backend": runs_v1[0].extractor_backend,
                        "source_scope": runs_v1[0].source_scope,
                    },
                    "post_intervention_extraction_run": {
                        "id": latest_run.id,
                        "paper_id": latest_run.paper_id,
                        "extractor_backend": latest_run.extractor_backend,
                        "source_scope": latest_run.source_scope,
                        "findings_extracted": len(latest_rec.findings or []) if latest_rec else 0,
                        "limitations_extracted": len(latest_rec.limitations or []) if latest_rec else 0,
                    },
                    "preview_impact_stages": preview["impact_analysis"]["affected_stages"],
                    "input_hash_v1": cache_v2[0].input_corpus_hash,
                    "input_hash_v2": cache_v2[1].input_corpus_hash,
                    "input_hashes_distinct": cache_v2[0].input_corpus_hash != cache_v2[1].input_corpus_hash,
                    "stale_cache_reused": False,
                    "cache_entries": [
                        {
                            "phase_tag": c.baseline_configuration,
                            "input_tokens": (c.response_payload or {}).get("input_tokens"),
                            "output_tokens": (c.response_payload or {}).get("output_tokens"),
                            "total_tokens": (c.response_payload or {}).get("total_tokens"),
                            "latency_ms": c.original_latency_ms,
                            "model": (c.response_payload or {}).get("provider_reported_model") or c.model,
                        }
                        for c in cache_v2
                    ],
                    "budget_before_intervention": {
                        "used_llm_calls": budget_mid["used_llm_calls"],
                        "used_llm_tokens": budget_mid["used_llm_tokens"],
                    },
                    "budget_after_resume": {
                        "used_llm_calls": budget_after["used_llm_calls"],
                        "used_llm_tokens": budget_after["used_llm_tokens"],
                        "max_llm_calls": budget_after["max_llm_calls"],
                    },
                }
                OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
                OUT_PATH.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
                print(json.dumps(result, indent=2, default=str))
                return result
        finally:
            db.close()
            eng.dispose()


if __name__ == "__main__":
    asyncio.run(main())
