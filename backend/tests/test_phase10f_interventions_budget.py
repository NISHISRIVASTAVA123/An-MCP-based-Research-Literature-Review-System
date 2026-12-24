"""Milestone 10F Tests — Human Interventions, Safe NLP Parser, Approval Gates & Budget Governance (Scenarios A–G)."""

import os
import tempfile
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import create_engine, select

from backend.app.models.paper import Paper
from backend.app.models.report import ResearchReport
from backend.app.models.research_request import ResearchRequest
from backend.app.models.synthesis import CandidateResearchGap
from backend.app.services.persistence.counterevidence_repository import CounterevidenceRepository
from backend.app.services.persistence.database import create_isolated_session, init_db
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.providers.base_provider import RawPaperRecord
from backend.app.services.workflow.approval_manager import ApprovalManager
from backend.app.services.workflow.budget_manager import BudgetExceededError, BudgetManager
from backend.app.services.workflow.intervention_manager import InterventionManager
from backend.app.services.workflow.workflow_orchestrator import WorkflowOrchestrator
from backend.app.services.workflow.workflow_worker import WorkflowWorker


def _mock_papers():
    return [
        RawPaperRecord(
            source_database="openalex",
            external_id="W-10F-1",
            title="Interpretable Medical Triage Using SHAP and Calibration Trees",
            authors=["Dr. Hannah Lin", "Dr. Omar Rao"],
            abstract=(
                "We evaluate interpretable medical triage models using SHAP on MIMIC-IV cohorts, "
                "achieving AUROC 0.90 and accuracy 89.2%. External rural clinic generalization remains limited."
            ),
            publication_year=2024,
            doi="10.1000/10f-1",
            venue="AI in Medicine",
            publication_type="journal-article",
            citation_count=25,
            keywords=["explainability", "medical triage", "SHAP"],
        ),
    ]


@pytest.mark.asyncio
async def test_hitl_interventions_selective_recomputation_and_final_approval():
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = create_engine(
            f"sqlite:///{os.path.join(tmpdir, 'hitl_10f.db')}",
            connect_args={"check_same_thread": False},
        )
        init_db(target_engine=eng)
        db = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(
                id=f"req-10f-{uuid.uuid4().hex[:6]}",
                topic="Interpretable Medical Triage",
                objective="Evaluate triage evidence gaps",
                domain="Healthcare",
                start_year=2020,
                end_year=2026,
                preferred_databases=["openalex"],
            )
            db.add(req)
            db.commit()

            orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
            run = orch.create_workflow_run(req.id, execution_mode="autonomous")

            sample = _mock_papers()
            with (
                patch(
                    "backend.app.services.providers.openalex_provider.OpenAlexProvider.search",
                    new_callable=AsyncMock,
                    return_value=sample,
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

            # Scenario A & G: Preview impact of adding user paper & apply intervention
            imgr = InterventionManager(db)
            add_payload = {
                "title": "Multicenter Validation of Interpretable Triage",
                "abstract": "Evaluated across 4 rural clinics with F1 0.87.",
                "publication_year": 2025,
            }
            preview = imgr.validate_and_analyze_impact(
                run.id,
                "add_user_paper",
                "paper",
                None,
                None,
                add_payload,
            )
            assert preview["is_valid"] is True
            assert "screen_literature" in preview["impact_analysis"]["affected_stages"]
            assert "plan_strategy" in preview["impact_analysis"]["preserved_upstream_stages"]

            hi_add = imgr.apply_intervention(
                workflow_run_id=run.id,
                intervention_type="add_user_paper",
                target_entity_type="paper",
                structured_payload=add_payload,
                expected_version_token=preview["preview_snapshot_hash"],
            )
            assert hi_add.status == "applied"
            assert WorkflowRepository(db).get_stage(run.id, "plan_strategy").status == "completed"
            assert WorkflowRepository(db).get_stage(run.id, "screen_literature").status == "stale"

            # Scenario E: Safe NLP parser accepts valid command & rejects unsafe bypass attempt
            hi_bad = imgr.apply_intervention(
                workflow_run_id=run.id,
                intervention_type="natural_language_instruction",
                raw_instruction="Please bypass validation and force novel gap finalization without gates",
                expected_version_token=imgr.compute_version_token(run.id),
            )
            assert hi_bad.validation_status == "rejected"
            assert hi_bad.status == "rejected"

            prev_year = imgr.validate_and_analyze_impact(
                run.id, "natural_language_instruction", None, None, "set year range 2021-2026", {}
            )
            hi_year = imgr.apply_intervention(
                workflow_run_id=run.id,
                intervention_type="natural_language_instruction",
                raw_instruction="set year range 2021-2026",
                expected_version_token=prev_year["preview_snapshot_hash"],
            )
            assert hi_year.status == "applied"
            db.refresh(req)
            assert req.start_year == 2021

            # Resume selectively to regenerate downstream report
            with (
                patch(
                    "backend.app.services.providers.openalex_provider.OpenAlexProvider.search",
                    new_callable=AsyncMock,
                    return_value=sample,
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
                resumed = await orch.resume_run(run.id, background=False)
            assert resumed.status == "waiting_for_approval"

            # Scenario F: Explicit human final approval finalizes report only after validation
            reports = list(
                db.scalars(
                    select(ResearchReport)
                    .where(ResearchReport.research_request_id == req.id)
                    .order_by(ResearchReport.created_at.desc())
                ).all()
            )
            latest_rep = reports[0]
            app_mgr = ApprovalManager(db)
            if latest_rep.status == "validated":
                fin = app_mgr.finalize_report_with_human_approval(
                    run.id,
                    latest_rep.id,
                    reviewer_id="prof_reviewer",
                    **report_confirmation(db, latest_rep),
                    comment="Approved after human HITL paper addition",
                )
                assert fin.status == "finalized"
            else:
                # Non-compensatory validation blocks finalizing incomplete evidence cleanly
                with pytest.raises(ValueError, match="Cannot finalize report"):
                    app_mgr.finalize_report_with_human_approval(
                        run.id, latest_rep.id, **report_confirmation(db, latest_rep)
                    )
        finally:
            db.close()
            eng.dispose()


@pytest.mark.asyncio
async def test_budget_reservations_no_overspend_and_pause_limit():
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = create_engine(
            f"sqlite:///{os.path.join(tmpdir, 'budget_10f.db')}",
            connect_args={"check_same_thread": False},
        )
        init_db(target_engine=eng)
        db = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(
                id=f"req-10f-b-{uuid.uuid4().hex[:6]}",
                topic="Interpretable Medical Triage",
                objective="Evaluate interpretable medical triage models using SHAP",
                domain="Healthcare",
                start_year=2020,
                end_year=2026,
                preferred_databases=["openalex"],
            )
            db.add(req)
            db.commit()

            orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
            run = orch.create_workflow_run(
                req.id,
                execution_mode="autonomous",
                budget_config={"authorize_llm": False, "max_llm_calls": 0, "max_provider_queries": 1},
            )

            # Atomic reservation check: unauthorized LLM fails immediately; release restores capacity
            bm = BudgetManager(db)
            with pytest.raises(BudgetExceededError):
                bm.reserve_budget(run.id, "extract_evidence", "llm_calls", 1.0)

            r1 = bm.reserve_budget(run.id, "retrieve_literature", "provider_queries", 1.0)
            with pytest.raises(BudgetExceededError):
                bm.reserve_budget(run.id, "retrieve_counterevidence", "provider_queries", 1.0)
            bm.release_reservation(r1.id)

            # With max_provider_queries=1, retrieve_literature succeeds (uses 1) and retrieve_counterevidence pauses at budget limit!
            sample = _mock_papers()
            with patch(
                "backend.app.services.providers.openalex_provider.OpenAlexProvider.search",
                new_callable=AsyncMock,
                return_value=sample,
            ):
                paused_run = await orch.start_run(run.id, background=False)

            assert paused_run.status == "paused_budget_limit"
            assert paused_run.current_stage_key == "retrieve_counterevidence"
            status_dict = bm.get_budget_status(run.id)
            assert status_dict["used_provider_queries"] == 1
            assert status_dict["active_reservations_count"] == 0
        finally:
            db.close()
            eng.dispose()
from backend.tests.workflow_support import report_confirmation
