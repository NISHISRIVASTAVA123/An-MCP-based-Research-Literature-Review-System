"""Milestone 10C Tests — End-to-End Phases 1–8 Pipeline Execution & Insufficiency Branching."""

import os
import tempfile
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import create_engine, select

from backend.app.models.report import ResearchReport
from backend.app.models.research_request import ResearchQuestion, ResearchRequest
from backend.app.services.persistence.database import create_isolated_session, init_db
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.providers.base_provider import RawPaperRecord
from backend.app.services.workflow.dependency_manager import DependencyManager
from backend.app.services.workflow.workflow_orchestrator import WorkflowOrchestrator
from backend.app.services.workflow.workflow_worker import WorkflowWorker


def _sample_raw_papers():
    return [
        RawPaperRecord(
            source_database="openalex",
            external_id="W-10C-1",
            title="Explainable AI for Clinical Sepsis Prediction Using SHAP and Attention",
            authors=["Dr. Alice Smith", "Prof. Bob Lee"],
            abstract=(
                "We propose an explainable clinical sepsis prediction pipeline combining SHAP attributions "
                "and temporal attention on MIMIC-IV ICU cohorts. Evaluated via AUROC (0.91) and Brier Score (0.11). "
                "Limitations include single-hospital cohort bias and lack of external rural clinic validation."
            ),
            publication_year=2024,
            doi="10.1000/10c-1",
            venue="Journal of Biomedical Informatics",
            publication_type="journal-article",
            citation_count=42,
            keywords=["explainable AI", "clinical sepsis", "SHAP", "MIMIC-IV"],
        ),
        RawPaperRecord(
            source_database="arxiv",
            external_id="2402.00010",
            title="Reliable Explainability in Healthcare AI: Benchmark Challenges and Future Directions",
            authors=["Carol Chen", "David Patel"],
            abstract=(
                "Explainable healthcare AI models frequently suffer from calibration drift and unvalidated feature attributions. "
                "We benchmark LIME and SHAP on ICU mortality prediction achieving 88.5% accuracy and 0.86 F1-score. "
                "Future work should evaluate cross-hospital deployment and counterfactual fairness."
            ),
            publication_year=2025,
            doi="10.1000/10c-2",
            venue="arXiv",
            publication_type="preprint",
            citation_count=18,
            keywords=["healthcare AI", "explainability", "LIME", "SHAP"],
        ),
    ]


@pytest.mark.asyncio
async def test_e2e_phases_1_to_8_with_mocked_providers_offline_deterministic():
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = create_engine(
            f"sqlite:///{os.path.join(tmpdir, 'e2e_10c.db')}",
            connect_args={"check_same_thread": False},
        )
        init_db(target_engine=eng)
        db = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(
                id=f"req-10c-{uuid.uuid4().hex[:6]}",
                topic="Explainable AI in Clinical Sepsis Prediction",
                objective="Assess methodological gaps and evidence grounding in clinical XAI",
                domain="Healthcare",
                start_year=2020,
                end_year=2026,
                preferred_databases=["openalex", "arxiv"],
            )
            db.add(req)
            db.flush()
            db.add(
                ResearchQuestion(
                    request_id=req.id,
                    question_text="What evidence gaps exist in cross-hospital validation of clinical XAI?",
                    order_index=1,
                )
            )
            db.commit()

            orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
            run = orch.create_workflow_run(
                req.id,
                execution_mode="autonomous",
                budget_config={"authorize_llm": False, "max_llm_calls": 0, "max_provider_queries": 100},
            )

            sample = _sample_raw_papers()
            with (
                patch(
                    "backend.app.services.providers.openalex_provider.OpenAlexProvider.search",
                    new_callable=AsyncMock,
                    return_value=[sample[0]],
                ),
                patch(
                    "backend.app.services.providers.arxiv_provider.ArxivProvider.search",
                    new_callable=AsyncMock,
                    return_value=[sample[1]],
                ),
                patch(
                    "backend.app.services.providers.semantic_scholar_provider.SemanticScholarProvider.search",
                    new_callable=AsyncMock,
                    return_value=[],
                ),
                patch(
                    "backend.app.services.providers.crossref_provider.CrossrefProvider.search",
                    new_callable=AsyncMock,
                    return_value=[],
                ),
            ):
                executed = await orch.start_run(run.id, background=False)

            assert executed.status == "waiting_for_approval"
            stages_by_key = {s.stage_key: s for s in executed.stages}
            assert stages_by_key["plan_strategy"].status == "completed"
            assert stages_by_key["retrieve_literature"].status == "completed"
            assert stages_by_key["screen_literature"].status == "completed"
            assert stages_by_key["extract_evidence"].status == "completed"
            assert stages_by_key["build_evidence_graph"].status == "completed"
            assert stages_by_key["synthesize_literature"].status == "completed"
            assert stages_by_key["retrieve_counterevidence"].status in ("completed", "completed_with_warnings")
            assert stages_by_key["verify_claims"].status == "completed"
            assert stages_by_key["assess_gaps"].status == "completed"
            assert stages_by_key["generate_report"].status in ("completed", "completed_with_warnings")
            assert stages_by_key["final_approval_gate"].status == "waiting_approval"

            # Verify Phase 8 generated a draft report WITHOUT auto-finalizing
            reps = list(
                db.scalars(select(ResearchReport).where(ResearchReport.research_request_id == req.id)).all()
            )
            assert len(reps) == 1
            assert reps[0].status in ("validated", "needs_review")
            assert reps[0].finalized_at is None

            # Approve final checkpoint via authoritative report finalization
            from backend.app.services.workflow.approval_manager import ApprovalManager
            cps = WorkflowRepository(db).get_pending_checkpoints(executed.id)
            assert len(cps) == 1
            assert cps[0].stage_key == "final_approval_gate"
            ApprovalManager(db).finalize_report_with_human_approval(
                executed.id, reps[0].id, reviewer_id="faculty_reviewer", comment="Validated report approval",
                **report_confirmation(db, reps[0]),
            )
            final_run = WorkflowRepository(db).get_run(executed.id)
            assert final_run.status in ("completed", "completed_with_warnings", "completed_insufficient_evidence")
        finally:
            db.close()
            eng.dispose()


@pytest.mark.asyncio
async def test_e2e_zero_papers_insufficiency_branching():
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = create_engine(
            f"sqlite:///{os.path.join(tmpdir, 'e2e_10c_empty.db')}",
            connect_args={"check_same_thread": False},
        )
        init_db(target_engine=eng)
        db = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(
                id=f"req-10c-empty-{uuid.uuid4().hex[:6]}",
                topic="Ultra Rare Unstudied Quantum Phenomenon",
                objective="Test graceful insufficiency handling",
                domain="Physics",
                start_year=2025,
                end_year=2026,
                preferred_databases=["openalex"],
            )
            db.add(req)
            db.commit()

            orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
            run = orch.create_workflow_run(req.id, execution_mode="autonomous")

            with (
                patch(
                    "backend.app.services.providers.openalex_provider.OpenAlexProvider.search",
                    new_callable=AsyncMock,
                    return_value=[],
                ),
                patch(
                    "backend.app.services.providers.semantic_scholar_provider.SemanticScholarProvider.search",
                    new_callable=AsyncMock,
                    return_value=[],
                ),
                patch(
                    "backend.app.services.providers.crossref_provider.CrossrefProvider.search",
                    new_callable=AsyncMock,
                    return_value=[],
                ),
                patch(
                    "backend.app.services.providers.arxiv_provider.ArxivProvider.search",
                    new_callable=AsyncMock,
                    return_value=[],
                ),
            ):
                executed = await orch.start_run(run.id, background=False)

            assert executed.status == "waiting_for_approval"
            stages_by_key = {s.stage_key: s for s in executed.stages}
            assert stages_by_key["retrieve_literature"].output_summary["insufficient_evidence"] is True
            assert stages_by_key["build_evidence_graph"].status == "skipped"
            assert stages_by_key["synthesize_literature"].status == "skipped"
            assert stages_by_key["assess_gaps"].status == "completed_with_warnings"
            assert stages_by_key["generate_report"].output_summary["insufficient_evidence"] is True

            from backend.app.services.workflow.approval_manager import ApprovalManager
            reps_empty = list(
                db.scalars(select(ResearchReport).where(ResearchReport.research_request_id == req.id)).all()
            )
            assert len(reps_empty) == 1
            ApprovalManager(db).finalize_report_with_human_approval(
                executed.id, reps_empty[0].id, reviewer_id="faculty_reviewer", comment="Verified insufficient evidence report",
                **report_confirmation(db, reps_empty[0]),
            )
            completed = WorkflowRepository(db).get_run(executed.id)
            assert completed.status == "completed_insufficient_evidence"
        finally:
            db.close()
            eng.dispose()


def test_dependency_manager_selective_recomputation_plan():
    plan = DependencyManager.compute_recomputation_plan("override_counterevidence")
    assert plan["root_stages"] == ["verify_claims"]
    assert plan["affected_stages"] == [
        "verify_claims",
        "assess_gaps",
        "generate_report",
        "final_approval_gate",
    ]
    assert "retrieve_literature" in plan["preserved_upstream_stages"]
    assert "build_evidence_graph" in plan["preserved_upstream_stages"]
from backend.tests.workflow_support import report_confirmation
