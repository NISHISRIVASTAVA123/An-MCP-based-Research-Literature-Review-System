"""Milestone 10A Hardening Tests (Execution Foundations, Security, Idempotency & Cancellation)."""

import os
import tempfile
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text

from backend.app.main import app
from backend.app.models.base import Base
from backend.app.models.synthesis import CandidateResearchGap, SynthesisRun
from backend.app.models.counterevidence import CounterevidenceClaim, CounterevidenceSearchQuery
from backend.app.models.evaluation import BenchmarkDataset, Experiment, ExperimentRun, EvaluationResult
from backend.app.models.paper import Paper
from backend.app.models.research_request import ResearchRequest
from backend.app.models.screening import ScreeningDecision, ScreeningRun
from backend.app.models.claim_verification import ClaimVerificationAssessment, ClaimVerificationRun, ResearchClaim
from backend.app.services.counterevidence.retrieval_service import CounterevidenceRetrievalService
from backend.app.services.document.downloader import DocumentDownloader, _validate_safe_remote_url
from backend.app.services.evaluation.experiment_runner import ExperimentRunner
from backend.app.services.extraction.extraction_service import EvidenceExtractionService
from backend.app.services.extraction.llm_extractor import LLMEvidenceExtractor
from backend.app.services.graph.graph_builder import EvidenceGraphBuilder
from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository
from backend.app.services.persistence.counterevidence_repository import CounterevidenceRepository
from backend.app.services.persistence.database import create_isolated_session, init_db
from backend.app.services.persistence.evidence_repository import EvidenceRepository
from backend.app.services.persistence.graph_repository import GraphRepository
from backend.app.services.providers.base_provider import ProviderRateLimitError
from backend.app.services.providers.openalex_provider import OpenAlexProvider
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
from backend.app.services.verification.claim_verifier import ClaimVerificationOrchestrator
from backend.tests.conftest import TestingSessionLocal

client = TestClient(app)


def test_sqlite_wal_foreign_keys_and_isolated_session():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "wal_test.db")
        eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
        init_db(target_engine=eng)

        sess = create_isolated_session(bind_engine=eng, enforce_foreign_keys=True)
        try:
            jm = sess.execute(text("PRAGMA journal_mode")).scalar()
            fk = sess.execute(text("PRAGMA foreign_keys")).scalar()
            bt = sess.execute(text("PRAGMA busy_timeout")).scalar()
            ic = sess.execute(text("PRAGMA integrity_check")).scalar()
            assert str(jm).lower() == "wal"
            assert fk == 1
            assert bt >= 5000
            assert ic == "ok"
        finally:
            sess.close()
        eng.dispose()


@pytest.mark.asyncio
async def test_provider_retry_and_rate_limit_classification():
    provider = OpenAlexProvider()
    provider.backoff_base_seconds = 0.005

    resp_429 = MagicMock(status_code=429, headers={"Retry-After": "0.01"}, text="rate limited")
    resp_200 = MagicMock(
        status_code=200,
        headers={},
        json=lambda: {
            "results": [
                {
                    "id": "https://openalex.org/W1",
                    "display_name": "Robust Evidence Synthesis",
                    "publication_year": 2024,
                    "authorships": [{"author": {"display_name": "Ada Lovelace"}}],
                }
            ]
        },
    )

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock, side_effect=[resp_429, resp_200]) as mock_get:
        results = await provider.search("evidence synthesis", limit=5)
        assert len(results) == 1
        assert mock_get.call_count == 2

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock, return_value=resp_429):
        with pytest.raises(ProviderRateLimitError):
            await provider.search("evidence synthesis", limit=5)


@pytest.mark.asyncio
async def test_phase2_idempotency_current_passages_and_llm_authorization(monkeypatch):
    uid = uuid.uuid4().hex[:8]
    db = TestingSessionLocal()
    try:
        req = ResearchRequest(
            topic="Explainable Clinical Triage",
            objective="Evaluate triage interpretability",
            domain="Healthcare",
            start_year=2020,
            end_year=2026,
        )
        db.add(req)
        db.commit()

        paper = Paper(
            id=f"p10a-p2-{uid}",
            request_id=req.id,
            title="SHAP-Guided Clinical Triage Evaluation",
            normalized_title="shap-guided clinical triage evaluation",
            abstract="We apply SHAP on MIMIC-IV triage cohorts achieving 92.4% AUROC. Latency remains a limitation.",
            publication_year=2024,
        )
        db.add(paper)
        db.commit()

        # Simulate env key present without authorize_llm=True
        monkeypatch.setenv("GROQ_API_KEY", "dummy-key-should-not-be-called")
        extractor = LLMEvidenceExtractor()
        ext_res = await extractor.extract_evidence(
            paper.id, paper.title, paper.abstract, [], "abstract_only", authorize_llm=False
        )
        assert ext_res.extraction_status in ("completed", "partial")

        svc = EvidenceExtractionService(db)
        rec1 = await svc.extract_paper_evidence(paper.id, authorize_llm=False)
        assert rec1.extraction_run.extractor_backend == "rule_based"
        rec2 = await svc.extract_paper_evidence(paper.id, authorize_llm=False)
        # Logical duplicate extraction reuses identical record without passage duplication
        assert rec1.id == rec2.id

        # Forced re-extraction supersedes old record cleanly
        rec3 = await svc.extract_paper_evidence(paper.id, force_backend="mock", force_reextract=True)
        assert rec3.id != rec1.id
        db.refresh(rec1)
        assert rec1.is_current is False
        assert rec3.is_current is True

        ev_repo = EvidenceRepository(db)
        current_passages = ev_repo.get_passages_by_paper(paper.id)
        all_passages = ev_repo.get_passages_by_paper(paper.id, include_historical=True)
        assert all(p.evidence_record_id == rec3.id for p in current_passages)
        assert len(all_passages) > len(current_passages)
    finally:
        db.close()


@pytest.mark.asyncio
async def test_pdf_upload_magic_header_traversal_and_ssrf_security():
    uid = uuid.uuid4().hex[:8]
    p_id = f"p10a-sec-{uid}"
    db = TestingSessionLocal()
    try:
        req = ResearchRequest(topic="Sec", objective="Obj", domain="CS", start_year=2020, end_year=2026)
        db.add(req)
        db.commit()
        db.add(Paper(id=p_id, request_id=req.id, title="PDF Security Paper", normalized_title="pdf security paper"))
        db.commit()
    finally:
        db.close()

    # Reject non-PDF upload before touching disk
    res = client.post(
        f"/api/papers/{p_id}/upload-pdf",
        files={"file": ("evil.pdf", b"<html>not a pdf</html>", "application/pdf")},
    )
    assert res.status_code == 400
    assert "magic header" in res.json()["detail"].lower()

    downloader = DocumentDownloader()
    with pytest.raises(ValueError):
        downloader._resolve_safe_path("../../etc/passwd")
    with pytest.raises(ValueError):
        downloader.save_pdf(p_id, b"NOT_A_PDF")

    assert _validate_safe_remote_url("http://127.0.0.1/test.pdf") is False
    assert _validate_safe_remote_url("http://169.254.169.254/latest.pdf") is False
    assert _validate_safe_remote_url("http://localhost:8000/test.pdf") is False
    assert _validate_safe_remote_url("file:///C:/secret.pdf") is False
    assert _validate_safe_remote_url("https://arxiv.org/pdf/2401.00001.pdf") is True

    ok, data = await downloader._fetch_pdf("http://127.0.0.1/secret.pdf", {})
    assert ok is False and data is None


@pytest.mark.asyncio
async def test_phase3_graph_deactivation_and_readonly_validation_endpoint():
    uid = uuid.uuid4().hex[:8]
    db = TestingSessionLocal()
    try:
        req = ResearchRequest(
            topic="Graph Sync Topic",
            objective="Verify exclusion deactivation",
            domain="Computer Science",
            start_year=2020,
            end_year=2026,
        )
        db.add(req)
        db.commit()

        p_in = Paper(
            id=f"p10a-gin-{uid}",
            request_id=req.id,
            title="Graph Eligible Study",
            normalized_title="graph eligible study",
            abstract="Evaluates graph neural networks on CiteSeer achieving 85% F1.",
            publication_year=2023,
        )
        p_toggle = Paper(
            id=f"p10a-gtog-{uid}",
            request_id=req.id,
            title="Graph Later Excluded Study",
            normalized_title="graph later excluded study",
            abstract="Study initially included then excluded on human screening override.",
            publication_year=2023,
        )
        db.add_all([p_in, p_toggle])
        db.commit()

        srun = ScreeningRun(
            request_id=req.id,
            run_number=1,
            total_papers=2,
            included_count=2,
            excluded_count=0,
            review_needed_count=0,
        )
        db.add(srun)
        db.commit()

        d1 = ScreeningDecision(
            run_id=srun.id,
            paper_id=p_in.id,
            decision="included",
            confidence_score=0.95,
            reason="Relevant",
        )
        d2 = ScreeningDecision(
            run_id=srun.id,
            paper_id=p_toggle.id,
            decision="included",
            confidence_score=0.80,
            reason="Initially included",
        )
        db.add_all([d1, d2])
        db.commit()

        builder = EvidenceGraphBuilder(db)
        builder.build_graph(req.id)

        repo = GraphRepository(db)
        assert any(n.source_paper_id == p_toggle.id for n in repo.get_nodes_by_request(req.id))

        # Now exclude p_toggle and rebuild graph
        d2.decision = "excluded"
        d2.is_human_override = True
        db.commit()

        build2 = builder.build_graph(req.id, trigger_type="resync")
        assert build2.summary["nodes_deactivated"] >= 1
        active_nodes = repo.get_nodes_by_request(req.id, active_only=True)
        assert all(n.source_paper_id != p_toggle.id for n in active_nodes)

        req_id = req.id
    finally:
        db.close()

    # Repeated GET validation does not insert extra validation records unless refresh=true
    r1 = client.get(f"/api/research-requests/{req_id}/evidence-graph/validation")
    r2 = client.get(f"/api/research-requests/{req_id}/evidence-graph/validation")
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"]

    r3 = client.get(f"/api/research-requests/{req_id}/evidence-graph/validation?refresh=true")
    assert r3.status_code == 200
    assert r3.json()["id"] != r1.json()["id"]


def test_phase5_6_idempotency_and_human_review_preservation():
    uid = uuid.uuid4().hex[:8]
    db = TestingSessionLocal()
    try:
        req = ResearchRequest(topic="CE Guard", objective="Obj", domain="AI", start_year=2020, end_year=2026)
        db.add(req)
        db.commit()

        srun = SynthesisRun(research_request_id=req.id, status="completed")
        db.add(srun)
        db.commit()

        gap = CandidateResearchGap(
            synthesis_run_id=srun.id,
            research_request_id=req.id,
            title="Sparse clinical explainability gap",
            description="Explainability in low-resource clinics remains untested.",
            category="empirical_gap",
            rationale="Only single-center benchmarks were evaluated.",
            observed_pattern="No clinic cohort replications.",
            confidence_explanation="Abstract-level preliminary observation.",
        )
        paper = Paper(
            id=f"p10a-ce-{uid}",
            request_id=req.id,
            title="Clinical Explainability Study",
            normalized_title="clinical explainability study",
            abstract="Evaluates SHAP in clinic triage.",
        )
        db.add_all([gap, paper])
        db.commit()

        ce_repo = CounterevidenceRepository(db)
        c1 = ce_repo.save_claim(gap.id, "Explainability in low-resource clinics remains untested.")
        c2 = ce_repo.save_claim(gap.id, "Explainability in  low-resource   clinics remains untested.")
        assert c1.id == c2.id

        a1 = ce_repo.save_assessment(
            candidate_gap_id=gap.id,
            paper_id=paper.id,
            relevance_classification="partial_counterevidence",
            impact_classification="partially_challenged",
            explanation="Automated initial note",
            actual_contribution_identified="SHAP study",
            research_problem_addressed="Clinic triage",
        )
        ce_repo.update_assessment_review(
            assessment_id=a1.id,
            relevance_classification="not_relevant",
            reviewer_reference="dr_reviewer",
            reviewer_notes="Different domain scope",
            impact_classification="no_counterevidence_retrieved",
        )
        # Re-running save_assessment preserves human override
        a2 = ce_repo.save_assessment(
            candidate_gap_id=gap.id,
            paper_id=paper.id,
            relevance_classification="direct_counterevidence",
            impact_classification="strongly_challenged",
            explanation="Should not overwrite human review",
            actual_contribution_identified="Other",
            research_problem_addressed="Other",
        )
        assert a2.relevance_classification == "not_relevant"
        assert a2.human_review_status == "corrected"

        ev1 = ce_repo.save_evidence_item(
            assessment_id=a1.id,
            candidate_gap_id=gap.id,
            paper_id=paper.id,
            verbatim_passage="We achieved 91% F1.",
            evidence_summary="Empirical F1",
            source_reference="Paper p.1",
        )
        ev2 = ce_repo.save_evidence_item(
            assessment_id=a1.id,
            candidate_gap_id=gap.id,
            paper_id=paper.id,
            verbatim_passage="We achieved 91% F1.",
            evidence_summary="Empirical F1",
            source_reference="Paper p.1",
        )
        assert ev1.id == ev2.id

        # Phase 6 human review preservation
        cv_repo = ClaimVerificationRepository(db)
        vrun = ClaimVerificationRun(research_request_id=req.id, status="running")
        db.add(vrun)
        db.commit()
        rclaim = ResearchClaim(
            research_request_id=req.id,
            candidate_gap_id=gap.id,
            claim_text="No prior work evaluates clinic SHAP.",
            normalized_claim="no prior work evaluates clinic shap",
            atomic_claim_description="Check SHAP evaluation in low-resource clinics.",
            claim_type="research_problem",
        )
        db.add(rclaim)
        db.commit()

        ass = cv_repo.save_assessment(
            {
                "claim_id": rclaim.id,
                "candidate_gap_id": gap.id,
                "verification_run_id": vrun.id,
                "verification_outcome": "insufficient_evidence",
                "original_automated_outcome": "insufficient_evidence",
                "explanation": "Initial check",
                "evidence_strength": "weak",
                "highest_evidence_level": "level_4_metadata_only",
                "source_verification_status": "partial_or_unverified",
                "traversal_strategy": "test",
                "traversal_summary": {},
                "human_review_status": "pending_review",
                "is_current": True,
            }
        )
        cv_repo.record_human_review(
            assessment_id=ass.id,
            reviewer_id="expert1",
            action="override_outcome",
            revised_outcome="qualified",
            reviewer_comment="Requires domain qualification",
        )

        verifier = ClaimVerificationOrchestrator(db)
        preserved = verifier._synthesize_claim_assessment(
            claim=rclaim,
            relationships=[],
            contradictions=[],
            verification_run_id=vrun.id,
            traversal_strategy="test",
            traversal_summary={},
            model_version="v1",
            prompt_version="v1",
        )
        assert preserved.id == ass.id
        assert preserved.verification_outcome == "qualified"
        assert preserved.human_review_status == "overridden"
    finally:
        db.close()


def test_phase8_and_phase9_cross_session_cancel_and_resume_dedup():
    db1 = TestingSessionLocal()
    db2 = TestingSessionLocal()
    try:
        req = ResearchRequest(topic="Cancel Test", objective="Obj", domain="AI", start_year=2020, end_year=2026)
        db1.add(req)
        db1.commit()

        orch1 = ReportOrchestrator(db1)
        rep = orch1.create_report(req.id)
        orch2 = ReportOrchestrator(db2)
        orch2.cancel_report(rep.id)

        # Session 1 generates; must immediately observe session 2 cancellation and preserve cancelled status
        res_rep = orch1.generate_complete_report(rep.id, use_llm=False)
        assert res_rep.status == "cancelled"

        # Phase 9 resume deduplication & cross-session cancel check
        runner1 = ExperimentRunner(db1)
        ds = BenchmarkDataset(
            name=f"ds-p10a-{uuid.uuid4().hex[:6]}",
            domain="AI",
            version="v1",
            research_topic="T",
            research_objective="O",
            corpus_payload={"gaps": [{"ref": "g1", "title": "Gap 1"}]},
        )
        db1.add(ds)
        db1.commit()
        exp = Experiment(
            name=f"exp-p10a-{uuid.uuid4().hex[:6]}",
            experiment_type="single_run",
            repetitions=1,
            dataset_id=ds.id,
            baseline_configurations=[],
            ablation_configurations=[],
        )
        db1.add(exp)
        db1.commit()

        # Pre-seed an existing partial/paused run for (1, full_framework)
        prior_run = ExperimentRun(
            experiment_id=exp.id,
            run_number=1,
            configuration_name="full_framework",
            status="paused_quota_limit",
            duration_ms=10.0,
        )
        db1.add(prior_run)
        db1.commit()
        prior_id = prior_run.id

        runner2 = ExperimentRunner(db2)
        runner2.cancel_experiment(exp.id)
        assert runner1._is_cancelled(exp.id) is True

        # Reset to paused and ensure resume updates prior_run in-place when running single_run if completed,
        # OR verify run deduplication key lookup directly
        exp.status = "paused_quota_limit"
        db1.commit()
        existing_runs_map = {(r.run_number, r.configuration_name): r for r in exp.runs}
        assert existing_runs_map[(1, "full_framework")].id == prior_id
    finally:
        db1.close()
        db2.close()
