"""Phase 10 Final Targeted Acceptance Closure Verification Suite.

Covers Sections 1, 3, 4, 7, 9, and 10 deterministically in isolated temp SQLite DBs:
- Section 1: Explicit execution_source telemetry distinguishing live LLM, normalized live LLM,
  cached LLM, unconfigured fallback, error fallback, and deterministic rule_based across Phases 2, 6, 7, 8.
- Section 3: Passage-level provenance isolation (DEF-10-06 recheck) ensuring abstract_only passages
  never upgrade to level_1_fulltext_verified or inherit a later FulltextDocument, and rejected/superseded
  passages cannot substantiate claims.
- Section 4: Conflicting mutation locks (HTTP 409) across remaining Phase 2-8 REST routes & direct
  mutating MCP tools across running, paused, waiting_for_approval, paused_budget_limit, and
  interrupted_by_restart states while allowing reads, report exports, and /workflows/*/interventions.
- Section 7: Multi-gap recomputation granularity test empirically documenting stage-level invalidation
  and artifact versioning across modified vs unaffected sibling gaps.
- Section 9 & 10: Post-fix Phase 9 benchmark reproducibility check + deterministic cold stdio vs
  warm stdio session vs memory JSON-RPC vs direct Python service MCP overhead benchmark.
"""

import asyncio
import json
import os
import statistics
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import patch

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.main import app
from backend.app.models.claim_verification import (
    ClaimEvidenceRelationship,
    ClaimVerificationAssessment,
    ClaimVerificationRun,
    ResearchClaim,
)
from backend.app.models.counterevidence import CounterevidenceAssessment, CounterevidenceSearchRun
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import EvidencePassage, EvidenceRecord, ExtractionRun
from backend.app.models.gap_assessment import (
    ResearchDirectionRecommendation,
    ResearchGapAssessment,
)
from backend.app.models.paper import Paper
from backend.app.models.report import ResearchReport
from backend.app.models.research_request import ResearchQuestion, ResearchRequest
from backend.app.models.screening import ScreeningDecision, ScreeningRun
from backend.app.models.synthesis import CandidateResearchGap, GapEvidenceLink, SynthesisRun
from backend.app.models.workflow import ArtifactLineageRecord, ResearchWorkflowRun
from backend.app.services.assessment.ranking_and_direction_service import GapAssessmentOrchestrator
from backend.app.services.document.downloader import DocumentDownloader
from backend.app.services.document.pdf_processor import ScientificPdfProcessor
from backend.app.services.evaluation.experiment_runner import ExperimentRunner
from backend.app.services.evaluation.live_llm.quota_manager import RequestQuotaManager
from backend.app.services.extraction.extraction_service import EvidenceExtractionService
from backend.app.services.graph.graph_query_service import EvidenceGraphQueryService
from backend.app.services.mcp.client import McpProtocolClient
from backend.app.services.mcp.tools import tool_build_evidence_graph, tool_get_graph_statistics
from backend.app.services.persistence.database import (
    create_engine,
    create_isolated_session,
    get_db,
    init_db,
)
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.providers.base_provider import RawPaperRecord
from backend.app.services.reporting.writing_agent import AcademicWritingAgent
from backend.app.services.verification.claim_verifier import ClaimVerificationOrchestrator
from backend.app.services.verification.evidence_classifier import EvidenceClassificationAgent
from backend.app.services.verification.graph_traversal_service import EvidenceGraphTraversalService
from backend.app.services.workflow.intervention_manager import InterventionManager
from backend.app.services.workflow.llm_gateway import ScientificLLMGateway, active_workflow_run_id
from backend.app.services.workflow.workflow_orchestrator import WorkflowOrchestrator
from backend.app.services.workflow.workflow_worker import WorkflowWorker


RESULTS_DIR = Path("test-artifacts/phase10/test-results")


def _make_pdf_bytes(lines: List[str]) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72
    for line in lines:
        page.insert_text((72, y), line, fontsize=11)
        y += 18
    return doc.tobytes()


def _seed_minimal_request_and_paper(db, req_id: str = "req-closure-test") -> tuple[ResearchRequest, Paper]:
    req = ResearchRequest(
        id=req_id,
        topic="Federated Learning Robustness in Clinical Triage",
        objective="Evaluate federated calibration and external clinical validation gaps.",
        domain="Healthcare",
        start_year=2020,
        end_year=2026,
        max_papers=5,
        preferred_databases=["openalex", "arxiv"],
        citation_style="APA",
    )
    db.add(req)
    db.add(ResearchQuestion(request_id=req_id, question_text="Does federated XAI generalize?"))
    paper = Paper(
        id=f"paper-{req_id}",
        request_id=req_id,
        title="Clinical Federated Survival Analysis Across Hospitals",
        normalized_title="clinical federated survival analysis across hospitals",
        authors=["Alice Smith", "Bob Jones"],
        abstract="We evaluate federated Cox models on 3 hospital cohorts using SHAP attribution.",
        publication_year=2024,
        doi="10.1234/closure.001",
        venue="Journal of Clinical AI",
        publication_type="journal-article",
        has_abstract=True,
    )
    db.add(paper)
    db.commit()
    return req, paper


@pytest.mark.asyncio
async def test_llm_execution_source_telemetry_distinguishes_live_normalized_cached_and_fallbacks():
    """Section 1: Persisted traces and backend labels explicitly distinguish live, normalized, cached, and fallback."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "llm_telemetry.db")
        eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
        init_db(target_engine=eng)
        db = create_isolated_session(bind_engine=eng, enforce_foreign_keys=False)
        try:
            req, paper = _seed_minimal_request_and_paper(db, "req-sec1-llm")
            svc = EvidenceExtractionService(db)

            # 1a. Unauthorized -> rule_based (0 gateway calls)
            with patch.object(ScientificLLMGateway, "_post_chat_completion") as mock_http:
                rec_rule = await svc.extract_paper_evidence(paper.id, authorize_llm=False)
                assert rec_rule.extraction_run.extractor_backend == "rule_based"
                assert mock_http.call_count == 0

            # 1b. Clean Live JSON response -> llm_live:groq
            clean_payload = {
                "research_objective": {"problem_statement": "Evaluate federated clinical triage."},
                "methodologies": [{"approach_name": "FedAvg", "approach_type": "empirical", "baselines_compared": ["Local"]}],
                "datasets": [{"dataset_name": "MIMIC-IV"}],
                "evaluation_metrics": [{"metric_name": "AUROC", "reported_value": "0.89"}],
                "findings": [{"finding_statement": "FedAvg improved multi-site AUROC."}],
                "limitations": [{"limitation_text": "No rural hospital sites.", "limitation_type": "author_reported"}],
                "future_work": [{"direction_text": "Test on prospective ICU sites."}],
                "contributions": ["Multi-site federated study."],
                "uncertainties": [],
            }
            with patch.object(ScientificLLMGateway, "resolve_provider_config", return_value=("groq", "openai/gpt-oss-120b", "k")), \
                 patch.object(
                     ScientificLLMGateway,
                     "_post_chat_completion",
                     return_value={
                         "content": json.dumps(clean_payload),
                         "input_tokens": 110,
                         "output_tokens": 90,
                         "total_tokens": 200,
                         "provider": "groq",
                         "model": "openai/gpt-oss-120b",
                     },
                 ):
                rec_live = await svc.extract_paper_evidence(paper.id, authorize_llm=True, force_reextract=True)
                assert rec_live.extraction_run.extractor_backend == "llm_live:groq"

            # 1c. Identical input re-extracted with authorize_llm=True & force_reextract=True -> hits cache -> llm_cached:groq
            with patch.object(ScientificLLMGateway, "resolve_provider_config", return_value=("groq", "openai/gpt-oss-120b", "k")), \
                 patch.object(ScientificLLMGateway, "_post_chat_completion") as mock_http_cached:
                rec_cached = await svc.extract_paper_evidence(paper.id, authorize_llm=True, force_reextract=True)
                assert rec_cached.extraction_run.extractor_backend == "llm_cached:groq"
                assert mock_http_cached.call_count == 0

            # 1d. Nullable live LLM payload coerced cleanly (reported_value=None) -> llm_live_norm:groq
            paper.abstract = paper.abstract + " Extended cohort analysis."
            db.commit()
            nullable_payload = dict(clean_payload)
            nullable_payload["evaluation_metrics"] = [{"metric_name": "Calibration", "reported_value": None}]
            with patch.object(ScientificLLMGateway, "resolve_provider_config", return_value=("groq", "openai/gpt-oss-120b", "k")), \
                 patch.object(
                     ScientificLLMGateway,
                     "_post_chat_completion",
                     return_value={
                         "content": json.dumps(nullable_payload),
                         "input_tokens": 115,
                         "output_tokens": 95,
                         "total_tokens": 210,
                         "provider": "groq",
                         "model": "openai/gpt-oss-120b",
                     },
                 ):
                rec_norm = await svc.extract_paper_evidence(paper.id, authorize_llm=True, force_reextract=True)
                assert rec_norm.extraction_run.extractor_backend == "llm_live_norm:groq"

            # 1e. Unconfigured credentials fallback -> rule_fallback_unconfigured
            with patch.object(ScientificLLMGateway, "resolve_provider_config", return_value=None):
                rec_unconf = await svc.extract_paper_evidence(paper.id, authorize_llm=True, force_reextract=True)
                assert rec_unconf.extraction_run.extractor_backend == "rule_fallback_unconfigured"

            # 1f. Live HTTP error fallback -> rule_fallback_on_error (mutate abstract to avoid cache hit from 1d)
            paper.abstract = paper.abstract + " Error fallback trigger."
            db.commit()
            with patch.object(ScientificLLMGateway, "resolve_provider_config", return_value=("groq", "openai/gpt-oss-120b", "k")), \
                 patch.object(ScientificLLMGateway, "_post_chat_completion", side_effect=RuntimeError("HTTP 502")):
                rec_err = await svc.extract_paper_evidence(paper.id, authorize_llm=True, force_reextract=True)
                assert rec_err.extraction_run.extractor_backend == "rule_fallback_on_error"

            # 1g. Phase 6 classifier, Phase 7 direction, Phase 8 writing polish record explicit execution_source
            srun = SynthesisRun(research_request_id=req.id, status="completed", selected_paper_ids=[paper.id])
            db.add(srun)
            db.commit()
            gap = CandidateResearchGap(
                research_request_id=req.id,
                synthesis_run_id=srun.id,
                title="Cross-site clinical shift gap",
                category="generalisation_gap",
                description="Limited prospective rural hospital evaluation.",
                rationale="No rural ICU cohorts evaluated.",
                observed_pattern="Limited rural generalization.",
                confidence_explanation="Grounded in test fixture.",
                supporting_paper_ids=[paper.id],
                is_current=True,
            )
            db.add(gap)
            db.commit()
            claim = ResearchClaim(
                research_request_id=req.id,
                candidate_gap_id=gap.id,
                claim_text="Federated clinical models lack rural hospital evaluation.",
                normalized_claim="federated clinical models lack rural hospital evaluation",
                claim_type="methodological_limitation",
                atomic_claim_description="Rural hospital external validation is missing.",
                research_domain="Healthcare",
                supporting_paper_ids=[paper.id],
            )
            db.add(claim)
            db.commit()

            # Phase 6 fallback when unconfigured -> deterministic_fallback
            with patch.object(ScientificLLMGateway, "resolve_provider_config", return_value=None):
                agent = EvidenceClassificationAgent(db)
                rels = agent.classify_and_persist_candidates(
                    claim,
                    [{
                        "paper_id": paper.id,
                        "paper": paper,
                        "evidence_level": "level_3_abstract_supported",
                        "verification_status": "abstract_supported",
                        "source_quotation": paper.abstract,
                        "evidence_summary": paper.abstract,
                        "origin_hint": "phase4_supporting",
                    }],
                    use_llm=True,
                )
                assert len(rels) == 1
                assert "[source=deterministic_fallback]" in (rels[0].strength_explanation or "")

            # Phase 7 live direction enrichment
            ass = GapAssessmentOrchestrator(db).assess_single_gap(gap.id, use_llm=False, generate_directions=False)
            with patch.object(ScientificLLMGateway, "resolve_provider_config", return_value=("groq", "openai/gpt-oss-120b", "k")), \
                 patch.object(
                     ScientificLLMGateway,
                     "_post_chat_completion",
                     return_value={
                         "content": json.dumps({"suggestions": ["Run prospective rural audit."], "expected_contribution": "Establishes rural reliability."}),
                         "input_tokens": 90,
                         "output_tokens": 40,
                         "total_tokens": 130,
                         "provider": "groq",
                         "model": "openai/gpt-oss-120b",
                     },
                 ):
                dir_orch = GapAssessmentOrchestrator(db)
                rec_dir = dir_orch.generate_research_direction(gap.id, use_llm=True)
                assert "[source=llm_live]" in rec_dir.feasibility_notes

            # Phase 8 WritingAgent / ReportOrchestrator persists llm_execution_source cleanly inside ReportSection.evidence_summary
            from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
            rep_orch = ReportOrchestrator(db)
            rep = rep_orch.create_report(req.id)
            with patch.object(ScientificLLMGateway, "resolve_provider_config", return_value=None):
                sec = rep_orch.generate_single_section(rep.id, "introduction", use_llm=True)
                assert sec.evidence_summary["llm_execution_source"] == "deterministic_fallback"
        finally:
            db.close()
            eng.dispose()


def test_passage_level_provenance_isolation_after_later_fulltext_upload():
    """Section 3 (DEF-10-06 recheck): Earlier abstract passages stay abstract-only after a later PDF is added."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "provenance_recheck.db")
        eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
        init_db(target_engine=eng)
        db = create_isolated_session(bind_engine=eng, enforce_foreign_keys=False)
        try:
            req, paper = _seed_minimal_request_and_paper(db, "req-sec3-prov")

            # Step 1: Historical abstract-only ExtractionRun with user_verified passage (NO PDF yet)
            run_abs = ExtractionRun(
                paper_id=paper.id,
                document_id=None,
                source_scope="abstract_only",
                extractor_backend="rule_based",
                status="completed",
            )
            db.add(run_abs)
            db.flush()
            rec_abs = EvidenceRecord(
                extraction_run_id=run_abs.id,
                paper_id=paper.id,
                is_current=True,  # Test 1: even while current, abstract run must NEVER become fulltext_verified!
                research_objective={"problem_statement": "Evaluate federated triage."},
            )
            db.add(rec_abs)
            db.flush()
            p_abs = EvidencePassage(
                evidence_record_id=rec_abs.id,
                paper_id=paper.id,
                category="finding",
                statement="SHAP attribution improved clinician trust in federated triage.",
                verbatim_passage="We evaluate federated Cox models on 3 hospital cohorts using SHAP attribution.",
                page_number=None,
                section_heading="Abstract",
                verification_status="user_verified",
            )
            db.add(p_abs)

            # Synthesis gap + link pointing specifically to historical abstract passage p_abs
            srun = SynthesisRun(research_request_id=req.id, status="completed", selected_paper_ids=[paper.id])
            db.add(srun)
            db.flush()
            gap = CandidateResearchGap(
                research_request_id=req.id,
                synthesis_run_id=srun.id,
                title="Federated attribution gap",
                category="generalisation_gap",
                description="SHAP attribution across external hospital cohorts.",
                rationale="Requires external hospital evaluation.",
                observed_pattern="Limited cohort diversity.",
                confidence_explanation="Grounded in test fixture.",
                supporting_paper_ids=[paper.id],
                is_current=True,
            )
            db.add(gap)
            db.flush()
            db.add(GapEvidenceLink(
                candidate_gap_id=gap.id,
                paper_id=paper.id,
                evidence_id=p_abs.id,
                relationship_type="supporting_evidence",
                contribution_explanation="Historical abstract support.",
            ))
            claim = ResearchClaim(
                research_request_id=req.id,
                candidate_gap_id=gap.id,
                claim_text="Federated SHAP attribution lacks external hospital cohorts.",
                normalized_claim="federated shap attribution lacks external hospital cohorts",
                claim_type="research_coverage",
                atomic_claim_description="SHAP attribution tested only on 3 cohorts.",
                research_domain="Healthcare",
                related_methodologies=["SHAP"],
                supporting_paper_ids=[paper.id],
            )
            db.add(claim)
            db.commit()

            # Step 2: Later full-text PDF is uploaded for the SAME paper, with its OWN fulltext run/record/passages
            ft_doc = FulltextDocument(
                paper_id=paper.id,
                source_type="user_upload",
                file_path=os.path.join(tmpdir, "dummy.pdf"),
                file_size_bytes=2048,
                file_hash_sha256="abc123",
                extraction_status="success",
                page_count=4,
                extracted_sections=[{"page_number": 2, "heading": "Methods", "text": "SHAP computed on 3 cohorts."}],
                raw_text="SHAP computed on 3 cohorts.",
            )
            db.add(ft_doc)
            db.flush()

            run_ft = ExtractionRun(
                paper_id=paper.id,
                document_id=ft_doc.id,
                source_scope="full_text",
                extractor_backend="llm_live:groq",
                status="completed",
            )
            db.add(run_ft)
            db.flush()
            rec_ft = EvidenceRecord(
                extraction_run_id=run_ft.id,
                paper_id=paper.id,
                is_current=True,
                research_objective={"problem_statement": "Full-text federated survival study."},
                methodology={"items": [{"approach_name": "SHAP", "approach_type": "interpretability", "baselines_compared": []}]},
                findings=[{"finding_statement": "SHAP feature rankings shifted under non-IID hospital inputs."}],
                limitations=[{"limitation_text": "External hospital cohorts remain limited.", "limitation_type": "author_reported"}],
            )
            db.add(rec_ft)
            db.flush()

            p_ft_rejected = EvidencePassage(
                evidence_record_id=rec_ft.id,
                paper_id=paper.id,
                category="finding",
                statement="Rejected spurious claim from SHAP methods table.",
                verbatim_passage="Bad OCR table row.",
                page_number=2,
                section_heading="Methods",
                verification_status="flagged_incorrect",
            )
            p_ft_valid = EvidencePassage(
                evidence_record_id=rec_ft.id,
                paper_id=paper.id,
                category="finding",
                statement="SHAP stability decreased in cohort 3 due to covariate shift.",
                verbatim_passage="SHAP feature rankings shifted under non-IID hospital inputs (page 3).",
                page_number=3,
                section_heading="Results",
                verification_status="machine_extracted",
            )
            db.add_all([p_ft_rejected, p_ft_valid])
            db.commit()

            # Ensure screening decision + GraphNode connectivity exist so HOP 2 traverses its current passages
            srun_prov = ScreeningRun(
                request_id=req.id, run_number=1, total_papers=1, included_count=1, excluded_count=0, review_needed_count=0
            )
            db.add(srun_prov)
            db.flush()
            db.add(ScreeningDecision(
                run_id=srun_prov.id, paper_id=paper.id, decision="included", stage="abstract",
                reason="On-topic", confidence_score=0.95,
            ))
            db.commit()
            from backend.app.services.graph.graph_builder import EvidenceGraphBuilder
            EvidenceGraphBuilder(db).build_graph(req.id, trigger_type="closure_test")
            # Keep rec_abs as historical still-current link ONLY for testing non-promotion of abstract passages
            db.commit()

            # Check traversal while abstract record is still referenced via gap_link
            trav_svc = EvidenceGraphTraversalService(db)
            trav = trav_svc.retrieve_evidence_for_claim(claim)
            by_pid_passage = {c["evidence_passage_id"]: c for c in trav["candidates"] if c["evidence_passage_id"]}

            # Old abstract-only user_verified passage MUST remain level_3_abstract_supported and have NO source_document_id!
            assert p_abs.id in by_pid_passage
            assert by_pid_passage[p_abs.id]["evidence_level"] == "level_3_abstract_supported"
            assert by_pid_passage[p_abs.id]["source_document_id"] is None
            assert by_pid_passage[p_abs.id]["has_fulltext_doc"] is False

            # Direct hierarchy check also enforces ExtractionRun scope isolation even if ft_doc is passed in
            direct_lvl, _ = trav_svc._determine_evidence_level(paper, passage=p_abs, ft_doc=ft_doc)
            assert direct_lvl == "level_3_abstract_supported"

            # Rejected passage cannot appear
            assert p_ft_rejected.id not in by_pid_passage

            # Valid current full-text passage references exact ExtractionRun & ft_doc and is level_1_fulltext_verified
            assert p_ft_valid.id in by_pid_passage
            assert by_pid_passage[p_ft_valid.id]["evidence_level"] == "level_1_fulltext_verified"
            assert by_pid_passage[p_ft_valid.id]["source_document_id"] == ft_doc.id
            assert by_pid_passage[p_ft_valid.id]["evidence_record_id"] == rec_ft.id

            # Step 3: Supersede rec_abs (is_current=False) -> historical abstract passage can no longer contribute!
            rec_abs.is_current = False
            db.commit()
            trav2 = trav_svc.retrieve_evidence_for_claim(claim)
            active_passages = {c["evidence_passage_id"] for c in trav2["candidates"] if c["evidence_passage_id"]}
            assert p_abs.id not in active_passages
            assert p_ft_valid.id in active_passages
        finally:
            db.close()
            eng.dispose()


def test_expanded_workflow_mutation_locks_across_paused_waiting_and_phase2_to_8_routes_and_mcp():
    """Section 4: All Phase 1-8 conflicting REST routes and direct MCP mutations respect workflow locks."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "locks_recheck.db")
        eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
        init_db(target_engine=eng)
        db = create_isolated_session(bind_engine=eng, enforce_foreign_keys=False)

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        try:
            req, paper = _seed_minimal_request_and_paper(db, "req-sec4-locks")
            srun_screen = ScreeningRun(
                request_id=req.id, run_number=1, total_papers=1, included_count=1, excluded_count=0, review_needed_count=0
            )
            db.add(srun_screen)
            db.flush()
            db.add(ScreeningDecision(
                run_id=srun_screen.id,
                paper_id=paper.id,
                decision="included",
                stage="abstract",
                reason="On-topic",
                confidence_score=0.9,
            ))
            erun = ExtractionRun(paper_id=paper.id, source_scope="abstract_only", extractor_backend="rule_based", status="completed")
            db.add(erun)
            db.flush()
            erec = EvidenceRecord(extraction_run_id=erun.id, paper_id=paper.id, is_current=True)
            db.add(erec)
            db.flush()
            epass = EvidencePassage(
                evidence_record_id=erec.id, paper_id=paper.id, category="finding", statement="Sample finding.",
            )
            db.add(epass)
            syn = SynthesisRun(research_request_id=req.id, status="completed", selected_paper_ids=[paper.id])
            db.add(syn)
            db.flush()
            gap = CandidateResearchGap(
                research_request_id=req.id, synthesis_run_id=syn.id, title="Gap Lock", category="methodological_gap",
                description="Gap desc", rationale="Lock rationale.", observed_pattern="Lock pattern.",
                confidence_explanation="Lock confidence.", supporting_paper_ids=[paper.id], is_current=True,
            )
            db.add(gap)
            db.flush()
            ce_run = CounterevidenceSearchRun(
                candidate_gap_id=gap.id, research_request_id=req.id, status="completed"
            )
            db.add(ce_run)
            db.flush()
            ce_ass = CounterevidenceAssessment(
                search_run_id=ce_run.id, candidate_gap_id=gap.id, paper_id=paper.id,
                relevance_classification="related_evidence",
                actual_contribution_identified="Related evaluation findings.",
                research_problem_addressed="Clinical triage generalization.",
                explanation="Related.",
            )
            db.add(ce_ass)
            claim = ResearchClaim(
                research_request_id=req.id, candidate_gap_id=gap.id,
                claim_text="Claim text", normalized_claim="claim text",
                claim_type="research_problem", atomic_claim_description="Claim text", research_domain="Healthcare",
            )
            db.add(claim)
            db.flush()
            cv_run = ClaimVerificationRun(research_request_id=req.id, status="completed")
            db.add(cv_run)
            db.flush()
            cass = ClaimVerificationAssessment(
                claim_id=claim.id, candidate_gap_id=gap.id, verification_run_id=cv_run.id,
                verification_outcome="partially_supported", evidence_strength="moderate", explanation="Mocked.",
            )
            crel = ClaimEvidenceRelationship(
                claim_id=claim.id, paper_id=paper.id, graph_relationship_type="PARTIALLY_SUPPORTS",
                evidence_classification="partially_supporting", evidence_strength="moderate",
                evidence_level="level_3_abstract_supported", explanation="Mocked.",
            )
            rep = ResearchReport(
                research_request_id=req.id, report_version=1, title="Lock Report", citation_style="APA", status="draft"
            )
            db.add_all([cass, crel, rep])
            db.commit()
            gass = GapAssessmentOrchestrator(db).assess_single_gap(gap.id, use_llm=False, generate_directions=False)

            wf = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng)).create_workflow_run(req.id, execution_mode="autonomous")
            db.commit()

            client = TestClient(app)

            conflicting_calls = [
                ("PUT", f"/api/research-requests/{req.id}", {"topic": "Hijacked Topic"}),
                ("DELETE", f"/api/research-requests/{req.id}", None),
                ("PUT", f"/api/research-requests/{req.id}/strategy", {"keywords": ["hijack"]}),
                ("PUT", f"/api/papers/{paper.id}/screening-decision", {"decision": "excluded", "reviewer_notes": "override notes"}),
                ("POST", f"/api/papers/{paper.id}/retrieve-full-text", None),
                ("POST", f"/api/papers/{paper.id}/extract-evidence", None),
                ("PUT", f"/api/evidence/passages/{epass.id}", {"verification_status": "user_verified"}),
                ("POST", f"/api/research-requests/{req.id}/evidence-graph/synchronize", None),
                ("POST", f"/api/research-requests/{req.id}/synthesis/candidate-gaps/{gap.id}/review", {"review_action": "accept"}),
                ("POST", f"/api/research-requests/{req.id}/counterevidence/search-all", {}),
                ("PUT", f"/api/counterevidence/assessments/{ce_ass.id}", {"relevance_classification": "not_relevant"}),
                ("POST", f"/api/research-requests/{req.id}/claim-verification/start", {}),
                ("PUT", f"/api/claim-verification/relationships/{crel.id}/review", {"reject": True, "reviewer_notes": "rejected notes"}),
                ("POST", f"/api/research-requests/{req.id}/gap-assessment/start", {}),
                ("PUT", f"/api/gap-assessments/{gass.id}/review", {"reviewer_id": "u", "action": "confirm"}),
                ("POST", f"/api/research-requests/{req.id}/reports", {}),
                ("POST", f"/api/reports/{rep.id}/finalize", {"action": "finalize_report"}),
            ]

            for lock_state in ("running", "paused", "waiting_for_approval", "paused_budget_limit", "interrupted_by_restart"):
                wf.status = lock_state
                db.commit()

                for method, path, body in conflicting_calls:
                    resp = client.request(method, path, json=body) if body is not None else client.request(method, path)
                    assert resp.status_code == 409, f"[{lock_state}] Expected 409 on {method} {path}, got {resp.status_code}: {resp.text}"

                # Direct MCP tool outside active workflow context must return conflict dict
                mcp_res = tool_build_evidence_graph(req.id, db=db)
                assert mcp_res.get("error") == "workflow_lock_conflict"
                assert mcp_res.get("workflow_run_id") == wf.id

                # Legitimate read-only endpoints & export remain allowed
                assert client.get(f"/api/research-requests/{req.id}").status_code == 200
                assert client.get(f"/api/workflows/{wf.id}").status_code == 200
                exp_resp = client.post(f"/api/reports/{rep.id}/export", json={"export_format": "markdown"})
                assert exp_resp.status_code in (200, 201)

            # Active workflow context itself IS permitted to mutate via MCP stage execution
            tok = active_workflow_run_id.set(wf.id)
            try:
                allowed_res = tool_build_evidence_graph(req.id, db=db)
                assert allowed_res.get("status") == "completed"
            finally:
                active_workflow_run_id.reset(tok)
        finally:
            app.dependency_overrides.pop(get_db, None)
            db.close()
            eng.dispose()


@pytest.mark.asyncio
async def test_artifact_level_vs_stage_level_recomputation_multigap():
    """Section 7: Empirically measures multi-gap edit_candidate_gap invalidation granularity."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "multigap_recompute.db")
        eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
        init_db(target_engine=eng)
        db = create_isolated_session(bind_engine=eng, enforce_foreign_keys=False)
        try:
            req = ResearchRequest(
                id="req-multigap-sec7",
                topic="Explainable Federated Medical AI",
                objective="Assess federated XAI across clinical domains.",
                domain="Healthcare",
                start_year=2020,
                end_year=2026,
                max_papers=5,
                preferred_databases=["openalex", "arxiv"],
            )
            db.add(req)
            db.commit()

            pdf_bytes = _make_pdf_bytes([
                "Explainable Federated Learning for Sepsis Prediction",
                "Methodology: SHAP and LIME applied with FedAvg on MIMIC-IV.",
                "Limitation: External multi-hospital shift not evaluated on ImageNet or rural clinics.",
            ])
            fake_papers = [
                RawPaperRecord(
                    source_database="openalex",
                    external_id="MG-01",
                    title="Explainable Federated Medical AI for Clinical Sepsis Prediction",
                    authors=["Dr. Jane Doe"],
                    abstract="Explainable Federated Medical AI using FedAvg and SHAP on MIMIC-IV; rural clinic generalization remains untested.",
                    publication_year=2024,
                    doi="10.1234/mg-01",
                    venue="Clinical Informatics",
                    publication_type="journal-article",
                    citation_count=20,
                    pdf_url="https://example.org/mg01.pdf",
                ),
                RawPaperRecord(
                    source_database="arxiv",
                    external_id="MG-02",
                    title="Explainable Federated Medical AI Attention Networks Across Heterogeneous Benchmarks",
                    authors=["Dr. Alan Roe"],
                    abstract="Explainable Federated Medical AI attention classifiers on clinical cohorts lack prospective validation.",
                    publication_year=2025,
                    doi="10.1234/mg-02",
                    venue="arXiv",
                    publication_type="preprint",
                    citation_count=5,
                ),
            ]

            with patch(
                "backend.app.services.providers.openalex_provider.OpenAlexProvider.search",
                return_value=[fake_papers[0]],
            ), patch(
                "backend.app.services.providers.arxiv_provider.ArxivProvider.search",
                return_value=[fake_papers[1]],
            ), patch(
                "backend.app.services.providers.crossref_provider.CrossrefProvider.search",
                return_value=[],
            ), patch(
                "backend.app.services.providers.semantic_scholar_provider.SemanticScholarProvider.search",
                return_value=[],
            ), patch.object(
                DocumentDownloader,
                "retrieve_paper_pdf",
                return_value=(True, "open_access_url", pdf_bytes, "Downloaded", "https://example.org/mg01.pdf"),
            ):
                orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
                run = orch.create_workflow_run(
                    req.id,
                    execution_mode="autonomous",
                    checkpoint_policies={"gate_after_stages": ["synthesize_literature"]},
                    budget_config={"authorize_llm": False, "max_llm_calls": 0},
                )
                # Run until checkpoint after synthesize_literature, ensure 2 gaps exist, then finish to final_approval_gate
                run = await orch.start_run(run.id, background=False)
                assert run.status == "waiting_for_approval"

                gaps_pre = list(
                    db.scalars(
                        select(CandidateResearchGap)
                        .where(CandidateResearchGap.research_request_id == req.id, CandidateResearchGap.is_current == True)
                        .order_by(CandidateResearchGap.created_at.asc())
                    ).all()
                )
                if len(gaps_pre) < 2:
                    syn_run = db.scalars(
                        select(SynthesisRun).where(SynthesisRun.research_request_id == req.id)
                    ).first()
                    if syn_run is None:
                        all_pids = [p.id for p in db.scalars(select(Paper).where(Paper.request_id == req.id)).all()]
                        syn_run = SynthesisRun(research_request_id=req.id, status="completed", selected_paper_ids=all_pids)
                        db.add(syn_run)
                        db.flush()
                    all_pids = [p.id for p in db.scalars(select(Paper).where(Paper.request_id == req.id)).all()]
                    if len(gaps_pre) == 0:
                        db.add(CandidateResearchGap(
                            research_request_id=req.id,
                            synthesis_run_id=syn_run.id,
                            title="Out-of-Distribution Generalization Gap Across Rural Cohorts",
                            category="generalisation_gap",
                            description="External clinical generalization remains unverified across rural centers.",
                            rationale="Seeded gap 1.",
                            observed_pattern="Observed rural generalization limitation.",
                            confidence_explanation="Seeded confidence.",
                            supporting_paper_ids=[all_pids[0]],
                            is_current=True,
                        ))
                    db.add(CandidateResearchGap(
                        research_request_id=req.id,
                        synthesis_run_id=syn_run.id,
                        title="Unexplored Prospective Validation of Attention Networks",
                        category="evaluation_gap",
                        description="Attention classifiers lack prospective multi-center evaluation.",
                        rationale="Seeded gap 2.",
                        observed_pattern="Observed prospective validation limitation.",
                        confidence_explanation="Seeded confidence.",
                        supporting_paper_ids=[all_pids[0]],
                        is_current=True,
                    ))
                    db.commit()

                cps = WorkflowRepository(db).get_pending_checkpoints(run.id)
                run = await orch.approve_checkpoint(run.id, cps[0].id, auto_resume=True, background=False)
                assert run.status == "waiting_for_approval"
                assert run.current_stage_key == "final_approval_gate"

                current_gaps = list(
                    db.scalars(
                        select(CandidateResearchGap)
                        .where(CandidateResearchGap.research_request_id == req.id, CandidateResearchGap.is_current == True)
                        .order_by(CandidateResearchGap.created_at.asc())
                    ).all()
                )
                assert len(current_gaps) >= 2
                gap_mod, gap_sib = current_gaps[0], current_gaps[1]

                before_state = {
                    "plan_strategy_artifacts": list(
                        next(s.output_artifact_ids for s in run.stages if s.stage_key == "plan_strategy") or []
                    ),
                    "synthesize_literature_artifacts": list(
                        next(s.output_artifact_ids for s in run.stages if s.stage_key == "synthesize_literature") or []
                    ),
                    "gap_mod_id": gap_mod.id,
                    "gap_sib_id": gap_sib.id,
                    "ce_runs_before": {
                        r.candidate_gap_id: r.id
                        for r in db.scalars(
                            select(CounterevidenceSearchRun).where(CounterevidenceSearchRun.research_request_id == req.id)
                        ).all()
                    },
                    "assessments_before": {
                        a.candidate_gap_id: a.id
                        for a in db.scalars(
                            select(ResearchGapAssessment).where(
                                ResearchGapAssessment.research_request_id == req.id,
                                ResearchGapAssessment.is_current == True,
                            )
                        ).all()
                    },
                    "claims_before": db.scalars(
                        select(ClaimVerificationAssessment.id).where(
                            ClaimVerificationAssessment.candidate_gap_id.in_([gap_mod.id, gap_sib.id]),
                            ClaimVerificationAssessment.is_current == True,
                        )
                    ).all(),
                }

                # Modify ONLY gap_mod and resume
                imgr = InterventionManager(db)
                gap_payload = {
                    "title": "Out-of-Distribution Shift Under Federated Non-IID Rural Cohorts",
                    "description": "Updated gap description focusing strictly on federated non-IID rural ICU shift.",
                }
                gap_prev = imgr.validate_and_analyze_impact(
                    run.id, "edit_candidate_gap", "candidate_gap", gap_mod.id, None, gap_payload
                )
                iv = imgr.apply_intervention(
                    workflow_run_id=run.id,
                    intervention_type="edit_candidate_gap",
                    target_entity_type="candidate_gap",
                    target_entity_id=gap_mod.id,
                    structured_payload=gap_payload,
                    expected_version_token=gap_prev["preview_snapshot_hash"],
                )
                assert iv.impact_analysis["affected_stages"] == [
                    "retrieve_counterevidence",
                    "verify_claims",
                    "assess_gaps",
                    "generate_report",
                    "final_approval_gate",
                ]
                run = await orch.resume_run(run.id, background=False)
                assert run.status == "waiting_for_approval"

                db.expire_all()
                after_plan = list(
                    next(s.output_artifact_ids for s in run.stages if s.stage_key == "plan_strategy") or []
                )
                after_syn = list(
                    next(s.output_artifact_ids for s in run.stages if s.stage_key == "synthesize_literature") or []
                )
                # Upstream Stages 1-7 NOT recomputed
                assert after_plan == before_state["plan_strategy_artifacts"]
                assert after_syn == before_state["synthesize_literature_artifacts"]

                gap_mod_after = db.get(CandidateResearchGap, gap_mod.id)
                gap_sib_after = db.get(CandidateResearchGap, gap_sib.id)
                assert gap_mod_after.human_review_status == "edited"
                assert "non-IID rural ICU" in gap_mod_after.description
                assert gap_sib_after.human_review_status != "edited"

                ce_runs_after_all = list(
                    db.scalars(
                        select(CounterevidenceSearchRun)
                        .where(CounterevidenceSearchRun.research_request_id == req.id)
                        .order_by(CounterevidenceSearchRun.created_at.asc())
                    ).all()
                )
                ass_after_current = {
                    a.candidate_gap_id: a.id
                    for a in db.scalars(
                        select(ResearchGapAssessment).where(
                            ResearchGapAssessment.research_request_id == req.id,
                            ResearchGapAssessment.is_current == True,
                        )
                    ).all()
                }
                # Stage-level recomputation creates fresh current downstream assessments for both gaps inside invalidated stages
                assert ass_after_current[gap_mod.id] != before_state["assessments_before"][gap_mod.id]
                assert ass_after_current[gap_sib.id] != before_state["assessments_before"][gap_sib.id]
                assert len([r for r in ce_runs_after_all if r.candidate_gap_id == gap_mod.id]) == 2
                assert len([r for r in ce_runs_after_all if r.candidate_gap_id == gap_sib.id]) == 2

                # Historical superseded assessment preserved with is_current=False
                prev_sib_ass = db.get(ResearchGapAssessment, before_state["assessments_before"][gap_sib.id])
                assert prev_sib_ass is not None and prev_sib_ass.is_current is False

                RESULTS_DIR.mkdir(parents=True, exist_ok=True)
                (RESULTS_DIR / "multigap_recompute_evidence.json").write_text(
                    json.dumps(
                        {
                            "granularity": "stage_level",
                            "upstream_preserved": after_plan == before_state["plan_strategy_artifacts"] and after_syn == before_state["synthesize_literature_artifacts"],
                            "affected_stages": iv.impact_analysis["affected_stages"],
                            "gap_modified": {"id": gap_mod.id, "human_review_status": gap_mod_after.human_review_status, "assessment_before": before_state["assessments_before"][gap_mod.id], "assessment_after": ass_after_current[gap_mod.id]},
                            "gap_sibling": {"id": gap_sib.id, "human_review_status": gap_sib_after.human_review_status, "assessment_before": before_state["assessments_before"][gap_sib.id], "assessment_after": ass_after_current[gap_sib.id]},
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )
        finally:
            db.close()
            eng.dispose()


@pytest.mark.asyncio
async def test_phase9_post_fix_benchmark_reproducibility_and_mcp_cold_vs_warm_overhead():
    """Sections 9 & 10: Isolated post-fix Phase 9 check + Cold vs Warm stdio vs Memory vs Direct MCP timing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "phase9_mcp_bench.db")
        eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
        init_db(target_engine=eng)
        db = create_isolated_session(bind_engine=eng, enforce_foreign_keys=False)
        try:
            # Section 9: Post-fix deterministic comparative benchmark on CS/AI dataset
            quota_path = os.path.join(tmpdir, "quota.json")
            qm = RequestQuotaManager(state_path=quota_path)
            runner = ExperimentRunner(db, quota_manager=qm)
            ds_list = runner.ds_svc.ensure_default_benchmarks()
            cs_ds = next((d for d in ds_list if d.id == "ds-cs-ai-graphs"), ds_list[0])
            exp = runner.create_experiment(
                name="Closure Post-Fix Deterministic Reproducibility Check",
                experiment_type="comparative_benchmark",
                dataset_id=cs_ds.id,
                execution_profile="custom",
                selected_configurations=["full_framework", "ablation_no_counterevidence", "baseline_d_summary"],
                include_live_llm=False,
            )
            done = runner.run_experiment(exp.id)
            assert done.status == "completed"
            by_cfg: Dict[str, Dict[str, float]] = {}
            for row in done.results:
                by_cfg.setdefault(row.configuration_name, {})[row.metric_name] = row.metric_value

            assert by_cfg["full_framework"]["false_gap_rate"] == 0.0
            assert by_cfg["full_framework"]["gap_accuracy"] > by_cfg["baseline_d_summary"]["gap_accuracy"]
            assert by_cfg["ablation_no_counterevidence"]["false_gap_rate"] > by_cfg["full_framework"]["false_gap_rate"]

            # Seed one minimal request so tool_get_graph_statistics reads real SQLite rows during MCP bench
            req, _ = _seed_minimal_request_and_paper(db, "req-mcp-bench")
            db_url = f"sqlite:///{db_path}"

            # Section 10: Cold stdio subprocess vs Warm stdio session reuse vs Warm memory JSON-RPC vs Direct call (0 LLM calls)
            cold_samples_ms: List[float] = []
            for idx in range(3):
                t0 = time.perf_counter()
                await McpProtocolClient(transport="stdio", database_url=db_url, call_timeout_seconds=30.0).call_tool(
                    "get_graph_statistics", {"request_id": req.id}, correlation_id=f"cold-{idx}"
                )
                cold_samples_ms.append(round((time.perf_counter() - t0) * 1000.0, 2))

            warm_stdio_connect_ms: float = 0.0
            warm_stdio_samples_ms: List[float] = []
            stdio_client_obj = McpProtocolClient(transport="stdio", database_url=db_url, call_timeout_seconds=30.0)
            t_conn0 = time.perf_counter()
            async with stdio_client_obj.open_session() as sess:
                warm_stdio_connect_ms = round((time.perf_counter() - t_conn0) * 1000.0, 2)
                for _ in range(5):
                    t0 = time.perf_counter()
                    res = await sess.call_tool("get_graph_statistics", {"request_id": req.id})
                    assert not getattr(res, "isError", False)
                    warm_stdio_samples_ms.append(round((time.perf_counter() - t0) * 1000.0, 2))

            warm_mem_samples_ms: List[float] = []
            mem_client_obj = McpProtocolClient(transport="memory", bind_engine=eng, call_timeout_seconds=30.0)
            async with mem_client_obj.open_session() as mem_sess:
                for _ in range(5):
                    t0 = time.perf_counter()
                    res = await mem_sess.call_tool("get_graph_statistics", {"request_id": req.id})
                    assert not getattr(res, "isError", False)
                    warm_mem_samples_ms.append(round((time.perf_counter() - t0) * 1000.0, 2))

            direct_samples_ms: List[float] = []
            for _ in range(5):
                t0 = time.perf_counter()
                stat = tool_get_graph_statistics(req.id, db=db)
                assert stat["request_id"] == req.id
                direct_samples_ms.append(round((time.perf_counter() - t0) * 1000.0, 2))

            assert statistics.mean(warm_stdio_samples_ms) < statistics.mean(cold_samples_ms)

            RESULTS_DIR.mkdir(parents=True, exist_ok=True)
            (RESULTS_DIR / "closure_bench_and_mcp_overhead.json").write_text(
                json.dumps(
                    {
                        "post_fix_phase9_cs_ai": by_cfg,
                        "mcp_overhead_measurements_ms": {
                            "cold_stdio_call": {
                                "n": len(cold_samples_ms),
                                "samples_ms": cold_samples_ms,
                                "mean_ms": round(statistics.mean(cold_samples_ms), 2),
                                "median_ms": round(statistics.median(cold_samples_ms), 2),
                            },
                            "warm_stdio_session_init_ms": warm_stdio_connect_ms,
                            "warm_stdio_per_call": {
                                "n": len(warm_stdio_samples_ms),
                                "samples_ms": warm_stdio_samples_ms,
                                "mean_ms": round(statistics.mean(warm_stdio_samples_ms), 2),
                                "median_ms": round(statistics.median(warm_stdio_samples_ms), 2),
                            },
                            "warm_memory_jsonrpc_per_call": {
                                "n": len(warm_mem_samples_ms),
                                "samples_ms": warm_mem_samples_ms,
                                "mean_ms": round(statistics.mean(warm_mem_samples_ms), 2),
                                "median_ms": round(statistics.median(warm_mem_samples_ms), 2),
                            },
                            "direct_python_service_call": {
                                "n": len(direct_samples_ms),
                                "samples_ms": direct_samples_ms,
                                "mean_ms": round(statistics.mean(direct_samples_ms), 2),
                                "median_ms": round(statistics.median(direct_samples_ms), 2),
                            },
                        },
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
        finally:
            db.close()
            eng.dispose()
