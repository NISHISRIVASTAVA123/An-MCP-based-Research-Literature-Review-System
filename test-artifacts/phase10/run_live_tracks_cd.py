"""Isolated Bounded Track C (Live Academic Retrieval) & Track D (Bounded Live LLM Verification).

Strict Guardrails:
1. Executes strictly against an isolated temporary file-backed SQLite database in
   `tempfile.TemporaryDirectory()` — never touches `literature_review.db` or `llm_quota_state.json`.
2. Hard-caps REAL LLM HTTP requests to <= 12 total calls and <= 25,000 total tokens.
3. Scrubs any sensitive strings/keys before persisting sanitized artifacts into `test-artifacts/phase10/`.
"""

import asyncio
import json
import os
import re
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy import create_engine, select

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import settings
from backend.app.models.claim_verification import ClaimVerificationAssessment, ClaimEvidenceRelationship
from backend.app.models.counterevidence import CounterevidenceAssessment
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import EvidenceRecord, ExtractionRun
from backend.app.models.gap_assessment import ResearchDirectionRecommendation
from backend.app.models.paper import Paper, PaperSource
from backend.app.models.report import ResearchReport
from backend.app.models.research_request import ResearchQuestion, ResearchRequest
from backend.app.models.screening import ScreeningDecision
from backend.app.models.synthesis import CandidateResearchGap
from backend.app.models.workflow import (
    ArtifactLineageRecord,
    McpInvocationTrace,
    WorkflowEvent,
)
from backend.app.services.assessment.ranking_and_direction_service import GapAssessmentOrchestrator
from backend.app.services.evaluation.experiment_runner import ExperimentRunner
from backend.app.services.evaluation.live_llm.quota_manager import RequestQuotaManager
from backend.app.services.extraction.extraction_service import EvidenceExtractionService
from backend.app.services.persistence.database import create_isolated_session, init_db
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.reporting.citation_service import CitationService
from backend.app.services.reporting.export_service import ReportExportService
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
from backend.app.services.verification.claim_verifier import ClaimVerificationOrchestrator
from backend.app.services.workflow.budget_manager import BudgetManager
from backend.app.services.workflow.intervention_manager import InterventionManager
from backend.app.services.workflow.llm_gateway import ScientificLLMGateway
from backend.app.services.workflow.workflow_orchestrator import WorkflowOrchestrator
from backend.app.services.workflow.workflow_worker import WorkflowWorker


OUT_ROOT = REPO_ROOT / "test-artifacts" / "phase10"
MAX_LIVE_HTTP_CALLS = 12
MAX_LIVE_TOKENS = 25000


def _scrub(obj: Any) -> Any:
    raw = json.dumps(obj, default=str)
    for secret in [settings.LLM_API_KEY, os.getenv("GROQ_API_KEY", ""), os.getenv("OPENAI_API_KEY", "")]:
        if secret and len(secret.strip()) > 6:
            raw = raw.replace(secret.strip(), "[REDACTED]")
    raw = re.sub(r"\bgsk_[A-Za-z0-9_-]{8,}\b", "[REDACTED]", raw)
    raw = re.sub(r"\bsk-[A-Za-z0-9_-]{8,}\b", "[REDACTED]", raw)
    return json.loads(raw)


def _write_json(rel_path: str, data: Any) -> None:
    target = OUT_ROOT / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(_scrub(data), indent=2, default=str), encoding="utf-8")


async def run_verification() -> Dict[str, Any]:
    live_counter = {"calls": 0, "tokens": 0, "cached_hits": 0, "events": []}
    orig_post = ScientificLLMGateway._post_chat_completion.__func__

    @classmethod  # type: ignore[misc]
    def _metered_post(cls, **kwargs):
        if live_counter["calls"] >= MAX_LIVE_HTTP_CALLS:
            raise RuntimeError(f"Hard Stage-1 live cap reached ({MAX_LIVE_HTTP_CALLS} HTTP calls).")
        if live_counter["tokens"] >= MAX_LIVE_TOKENS:
            raise RuntimeError(f"Hard Stage-1 token cap reached ({MAX_LIVE_TOKENS} tokens).")
        t0 = time.perf_counter()
        res = orig_post(cls, **kwargs)
        ms = round((time.perf_counter() - t0) * 1000.0, 1)
        live_counter["calls"] += 1
        live_counter["tokens"] += int(res.get("total_tokens", 0))
        live_counter["events"].append(
            {
                "call_index": live_counter["calls"],
                "provider": res.get("provider"),
                "model": res.get("model"),
                "input_tokens": res.get("input_tokens"),
                "output_tokens": res.get("output_tokens"),
                "total_tokens": res.get("total_tokens"),
                "latency_ms": ms,
            }
        )
        return res

    ScientificLLMGateway._post_chat_completion = _metered_post  # type: ignore[method-assign]

    report: Dict[str, Any] = {
        "track_c": {},
        "track_d": {},
        "live_usage_summary": live_counter,
        "resolved_config": {},
    }

    resolved = ScientificLLMGateway.resolve_provider_config()
    report["resolved_config"] = {
        "provider": resolved[0] if resolved else None,
        "model": resolved[1] if resolved else None,
        "has_key": bool(resolved and resolved[2]),
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "phase10_live_verify.db")
        db_url = f"sqlite:///{db_path}"
        eng = create_engine(db_url, connect_args={"check_same_thread": False})
        init_db(target_engine=eng)
        db = create_isolated_session(bind_engine=eng)
        try:
            # =========================================================================
            # TRACK C — LIVE ACADEMIC RETRIEVAL (Bounded Scenario L1, Deterministic)
            # =========================================================================
            req_c = ResearchRequest(
                id="req-live-l1-track-c",
                topic="Explainable Artificial Intelligence in Clinical Decision Support Systems",
                objective=(
                    "Investigate explainability approaches, clinical validation methods, deployment "
                    "limitations and evidence-supported research opportunities in AI-assisted clinical decision support."
                ),
                domain="Healthcare",
                start_year=2020,
                end_year=2026,
                max_papers=4,  # <= 4 per provider query => ~10-16 real papers across 4 providers
                citation_style="APA",
                preferred_databases=["openalex", "semantic_scholar", "crossref", "arxiv"],
            )
            db.add(req_c)
            db.flush()
            for idx, qtxt in enumerate(
                [
                    "Which explainability methods are used in clinical decision support?",
                    "How are these methods evaluated in clinical settings?",
                    "What limitations remain regarding external validation and clinical usefulness?",
                ],
                start=1,
            ):
                db.add(ResearchQuestion(request_id=req_c.id, question_text=qtxt, order_index=idx))
            db.commit()

            t_c0 = time.perf_counter()
            orch_c = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
            run_c = orch_c.create_workflow_run(
                req_c.id,
                execution_mode="autonomous",
                approval_policy="auto_draft",
                budget_config={"authorize_llm": False, "max_llm_calls": 0, "max_provider_queries": 40},
            )
            run_c.configuration_snapshot = {**(run_c.configuration_snapshot or {}), "mcp_transport": "stdio"}
            db.commit()
            res_c = await orch_c.start_run(run_c.id, background=False)
            det_elapsed_ms = round((time.perf_counter() - t_c0) * 1000.0, 2)

            db.expire_all()
            papers_c = list(db.scalars(select(Paper).where(Paper.request_id == req_c.id)).all())
            sources_c = list(
                db.scalars(select(PaperSource).join(Paper, Paper.id == PaperSource.paper_id).where(Paper.request_id == req_c.id)).all()
            )
            provider_counts: Dict[str, int] = {}
            for s in sources_c:
                provider_counts[s.source_database] = provider_counts.get(s.source_database, 0) + 1

            docs_c = list(
                db.scalars(select(FulltextDocument).join(Paper, Paper.id == FulltextDocument.paper_id).where(Paper.request_id == req_c.id)).all()
            )
            decs_c = list(db.scalars(select(ScreeningDecision).join(Paper, Paper.id == ScreeningDecision.paper_id).where(Paper.request_id == req_c.id)).all())
            gaps_c = list(db.scalars(select(CandidateResearchGap).where(CandidateResearchGap.research_request_id == req_c.id)).all())
            ce_c = list(
                db.scalars(
                    select(CounterevidenceAssessment).join(CandidateResearchGap, CandidateResearchGap.id == CounterevidenceAssessment.candidate_gap_id)
                    .where(CandidateResearchGap.research_request_id == req_c.id)
                ).all()
            )
            claims_rels_c = list(
                db.scalars(select(ClaimEvidenceRelationship).join(Paper, Paper.id == ClaimEvidenceRelationship.paper_id).where(Paper.request_id == req_c.id)).all()
            )
            level_dist_c: Dict[str, int] = {}
            for r in claims_rels_c:
                level_dist_c[r.evidence_level] = level_dist_c.get(r.evidence_level, 0) + 1

            rep_c = db.scalars(select(ResearchReport).where(ResearchReport.research_request_id == req_c.id)).first()
            if rep_c and res_c.status == "waiting_for_approval":
                # Export Markdown & JSON Audit Bundle into test-artifacts/phase10/report-exports
                cit_svc = CitationService(db)
                exp_svc = ReportExportService(cit_svc, export_root=str(OUT_ROOT / "report-exports"))
                md_exp = exp_svc.export_report(rep_c, "markdown")
                audit_exp = exp_svc.export_report(rep_c, "audit_json")
            else:
                md_exp, audit_exp = {}, {}

            report["track_c"] = {
                "scenario": "L1 — Explainable AI in Clinical Decision Support (2020-2026)",
                "workflow_status": res_c.status,
                "elapsed_ms": det_elapsed_ms,
                "canonical_papers": len(papers_c),
                "provider_source_counts": provider_counts,
                "screening_counts": {
                    "included": sum(1 for d in decs_c if d.decision == "included"),
                    "excluded": sum(1 for d in decs_c if d.decision == "excluded"),
                    "needs_human_review": sum(1 for d in decs_c if d.decision == "needs_human_review"),
                },
                "fulltext_docs_parsed": len(docs_c),
                "candidate_gaps_generated": len(gaps_c),
                "counterevidence_assessments": len(ce_c),
                "evidence_level_distribution": level_dist_c,
                "report_readiness": rep_c.readiness_status if rep_c else None,
                "report_adequacy": rep_c.evidence_adequacy_status if rep_c else None,
                "markdown_export_status": md_exp.get("status"),
                "audit_export_status": audit_exp.get("status"),
                "stdio_mcp_traces_count": len(
                    db.scalars(select(McpInvocationTrace).where(McpInvocationTrace.workflow_run_id == run_c.id)).all()
                ),
            }

            # =========================================================================
            # TRACK D — BOUNDED LIVE LLM VERIFICATION (<= 12 req, <= 25k tokens)
            # =========================================================================
            # LLM-01: Direct Gateway Connectivity Check (1 call)
            conn_res = ScientificLLMGateway.execute_json_task(
                phase_tag="LLM-01_connectivity",
                stage_key="connectivity_check",
                system_prompt='Reply strictly with JSON: {"status": "ok", "domain": "scientific_verification"}',
                user_prompt="Verify live connectivity.",
                authorize_llm=True,
                db=db,
                max_tokens=120,
                use_cache=False,
            )
            report["track_d"]["LLM-01_connectivity"] = {
                "succeeded": bool(conn_res and conn_res.get("parsed")),
                "provider": conn_res.get("provider") if conn_res else None,
                "model": conn_res.get("model") if conn_res else None,
                "tokens": conn_res.get("total_tokens") if conn_res else 0,
            }

            # LLM-02: Phase 2 Live Structured Extraction on 1 real L1 paper with abstract (1 call)
            llm_ext_papers = [p for p in papers_c if p.abstract and len(p.abstract.strip()) > 80][:1]
            ext_svc = EvidenceExtractionService(db)
            llm_ext_results = []
            for p in llm_ext_papers:
                ev = await ext_svc.extract_paper_evidence(p.id, authorize_llm=True, force_reextract=True)
                ext_run = db.get(ExtractionRun, ev.extraction_run_id)
                llm_ext_results.append(
                    {
                        "paper_id": p.id,
                        "title": p.title[:100],
                        "extractor_backend": ext_run.extractor_backend if ext_run else None,
                        "passages_count": len(ev.passages or []),
                        "datasets_extracted": len(ev.datasets or []),
                        "findings_extracted": len(ev.findings or []),
                    }
                )
            report["track_d"]["LLM-02_extraction"] = llm_ext_results

            # LLM-03: Phase 6 Live Claim Verification on real gaps (capped via workflow budget policy max=2 calls)
            if gaps_c:
                # Re-use ClaimVerificationOrchestrator on bounded request with <= 2 HTTP calls using temp sub-budget
                cv_budget_run = orch_c.create_workflow_run(
                    req_c.id,
                    execution_mode="autonomous",
                    budget_config={"authorize_llm": True, "max_llm_calls": 2, "max_llm_tokens": 6000},
                )
                WorkflowRepository(db).transition_run_status(cv_budget_run.id, "running")
                from backend.app.services.workflow.llm_gateway import active_workflow_db, active_workflow_run_id
                t1 = active_workflow_run_id.set(cv_budget_run.id)
                t2 = active_workflow_db.set(db)
                cv_budget_hit = False
                try:
                    cv_run = ClaimVerificationOrchestrator(db).verify_request(req_c.id, use_llm=True)
                    cv_status = cv_run.status
                except Exception as exc:
                    cv_budget_hit = "BudgetExceeded" in type(exc).__name__ or "exceeded" in str(exc).lower()
                    cv_status = f"budget_enforced:{exc}"
                finally:
                    active_workflow_db.reset(t2)
                    active_workflow_run_id.reset(t1)
                report["track_d"]["LLM-03_claim_verification"] = {
                    "status": cv_status,
                    "budget_cap_enforced_cleanly": cv_budget_hit or cv_status == "completed",
                    "assessed_claims_in_db": len(
                        db.scalars(select(ClaimVerificationAssessment)).all()
                    ),
                }

            # LLM-04: Phase 7 Live Research Direction Enrichment on 1 gap (1 call)
            if gaps_c:
                rec = GapAssessmentOrchestrator(db).generate_research_direction(gaps_c[0].id, use_llm=True)
                report["track_d"]["LLM-04_direction_generation"] = {
                    "gap_id": gaps_c[0].id,
                    "suggestions_count": len(rec.model_generated_suggestions or []),
                    "eligibility_status": rec.eligibility_status,
                    "sample_suggestion": (rec.model_generated_suggestions or [""])[0][:180],
                }

            # LLM-05: Phase 8 Live Writing Polish on Introduction (1 call)
            if rep_c:
                rep_orch = ReportOrchestrator(db)
                outline = rep_orch.repo.get_latest_outline(rep_c.id)
                sec_keys = [s["section_key"] for s in (outline.sections_spec if outline else [])]
                target_sec = next(
                    (k for k in ("introduction", "literature_synthesis", "abstract") if k in sec_keys),
                    sec_keys[0] if sec_keys else None,
                )
                if target_sec:
                    rep_live_sec = rep_orch.generate_single_section(rep_c.id, target_sec, use_llm=True)
                    report["track_d"]["LLM-05_writing_polish"] = {
                        "report_id": rep_c.id,
                        "section_key": rep_live_sec.section_key,
                        "word_count": len((rep_live_sec.content_markdown or "").split()),
                        "cited_papers_count": (rep_live_sec.evidence_summary or {}).get("cited_papers_count", 0),
                    }

            # LLM-06: Live Bounded Autonomous Workflow (authorize_llm=True, max_llm_calls=3)
            # Shows Phases 1-8 autonomous progression with live LLM + clean pause/completion under tight budget
            req_d = ResearchRequest(
                id="req-live-l1-track-d",
                topic="Explainable Artificial Intelligence in Clinical Decision Support Systems",
                objective="Verify bounded autonomous Phase 1-8 workflow with live LLM enabled",
                domain="Healthcare",
                start_year=2022,
                end_year=2026,
                max_papers=2,
                preferred_databases=["openalex"],
            )
            db.add(req_d)
            db.flush()
            db.add(
                ResearchQuestion(
                    request_id=req_d.id,
                    question_text="Which SHAP explainability methods are validated in clinical decision support?",
                    order_index=1,
                )
            )
            db.commit()
            # Copy fetched openalex papers into req_d? No — let's fetch live openalex with max_papers=2 cleanly
            orch_d = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
            run_d = orch_d.create_workflow_run(
                req_d.id,
                execution_mode="autonomous",
                approval_policy="auto_draft",
                budget_config={"authorize_llm": True, "max_llm_calls": 2, "max_llm_tokens": 9000, "max_provider_queries": 15},
            )
            t_d0 = time.perf_counter()
            res_d = await orch_d.start_run(run_d.id, background=False)
            live_wf_ms = round((time.perf_counter() - t_d0) * 1000.0, 2)
            budget_d = BudgetManager(db).get_budget_status(run_d.id)
            report["track_d"]["LLM-06_live_autonomous_workflow"] = {
                "workflow_run_id": run_d.id,
                "final_status": res_d.status,
                "current_stage_key": res_d.current_stage_key,
                "elapsed_ms": live_wf_ms,
                "budget_used_llm_calls": budget_d.get("used_llm_calls"),
                "budget_used_llm_tokens": budget_d.get("used_llm_tokens"),
            }

            # EVAL-02: Isolated Phase 9 live baseline smoke test (1 candidate gap via connectivity_test profile)
            quota_path = os.path.join(tmpdir, "eval_quota_state.json")
            qm = RequestQuotaManager(state_path=quota_path)
            eval_runner = ExperimentRunner(db, quota_manager=qm)
            ds_list = eval_runner.ds_svc.ensure_default_benchmarks()
            if ds_list and resolved:
                exp = eval_runner.create_experiment(
                    name="Phase 10 Verification Live Baseline Connectivity Smoke",
                    experiment_type="comparative_benchmark",
                    dataset_id=ds_list[0].id,
                    execution_profile="connectivity_test",
                    selected_configurations=["full_framework", "live_llm_single_pass"],
                    include_live_llm=True,
                    llm_config={
                        "provider": resolved[0],
                        "model": resolved[1],
                        "temperature": 0.0,
                        "max_output_tokens": 600,
                        "max_requests_per_experiment": 2,
                        "allow_paid_usage": False,
                        "confirm_free_tier_or_authorized": True,
                        "confirm_data_sharing": True,
                        "use_cache": False,
                        "execution_mode": "fresh",
                        "execution_profile": "connectivity_test",
                    },
                )
                done_exp = await asyncio.to_thread(
                    eval_runner.run_experiment, exp.id, resolved[2]
                )
                report["track_d"]["EVAL-02_phase9_smoke"] = {
                    "experiment_id": done_exp.id,
                    "status": done_exp.status,
                    "configurations": [r.configuration_name for r in (done_exp.runs or [])],
                    "results_count": len(done_exp.results or []),
                    "live_calls_logged_in_quota": qm.get_status().get("requests_succeeded"),
                }

            # Export sanitized artifact snapshots from Track C & D runs into test-artifacts/phase10/
            events_c = list(db.scalars(select(WorkflowEvent).where(WorkflowEvent.workflow_run_id == run_c.id)).all())
            _write_json(
                "workflow-events/sample_run_events.json",
                [{"id": e.id, "type": e.event_type, "severity": e.severity, "message": e.message, "payload": e.payload, "created_at": e.created_at} for e in events_c],
            )
            traces_c = list(db.scalars(select(McpInvocationTrace).where(McpInvocationTrace.workflow_run_id == run_c.id)).all())
            _write_json(
                "mcp-traces/sample_mcp_traces.json",
                [{"id": t.id, "tool": t.tool_name, "transport": t.transport, "status": t.status, "latency_ms": t.latency_ms, "digest": t.arguments_digest} for t in traces_c],
            )
            lineage_c = list(db.scalars(select(ArtifactLineageRecord).where(ArtifactLineageRecord.workflow_run_id == run_c.id)).all())
            _write_json(
                "artifact-lineage/sample_lineage.json",
                [{"id": l.id, "stage": l.stage_key, "type": l.artifact_type, "artifact_id": l.artifact_id, "version": l.version, "is_current": l.is_current} for l in lineage_c],
            )
            _write_json(
                "budget-ledgers/sample_budget_ledger.json",
                {"track_c_deterministic": BudgetManager(db).get_budget_status(run_c.id), "track_d_live_bounded": budget_d},
            )
            _write_json(
                "scientific-samples/sample_claims_gaps_coverage.json",
                {
                    "gaps": [{"id": g.id, "title": g.title, "category": g.category} for g in gaps_c],
                    "counterevidence_count": len(ce_c),
                    "claim_evidence_levels": level_dist_c,
                },
            )
            _write_json("intervention-records/sample_interventions.json", {"track_c_run_id": run_c.id, "interventions": []})

            # LLM-14 comparison summary
            report["track_d"]["LLM-14_det_vs_live_comparison"] = {
                "deterministic_l1_status": res_c.status,
                "deterministic_l1_elapsed_ms": det_elapsed_ms,
                "live_bounded_l1_status": res_d.status,
                "live_bounded_l1_elapsed_ms": live_wf_ms,
                "total_live_llm_gateway_calls": live_counter["calls"],
                "total_live_llm_gateway_tokens": live_counter["tokens"],
                "cap_respected": live_counter["calls"] <= MAX_LIVE_HTTP_CALLS and live_counter["tokens"] <= MAX_LIVE_TOKENS,
            }

            _write_json("test-results/track_cd_live_verification.json", report)
            print(json.dumps(_scrub(report), indent=2, default=str))
            return report
        finally:
            db.close()
            eng.dispose()


if __name__ == "__main__":
    asyncio.run(run_verification())
