"""Milestone 10H Comprehensive Verification Suite — Phase 10 Autonomous MCP Workflow Framework."""

import asyncio
import os
import tempfile
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select

from backend.app.main import app
from backend.app.models.report import ResearchReport
from backend.app.models.research_request import ResearchQuestion, ResearchRequest
from backend.app.services.document.downloader import _validate_safe_remote_url
from backend.app.services.persistence.database import create_isolated_session, init_db
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.providers.base_provider import RawPaperRecord
from backend.app.services.workflow.approval_manager import ApprovalManager
from backend.app.services.workflow.budget_manager import BudgetManager
from backend.app.services.workflow.intervention_manager import InterventionManager
from backend.app.services.workflow.workflow_orchestrator import (
    WorkflowOrchestrator,
    recover_interrupted_workflows_on_startup,
)
from backend.app.services.workflow.workflow_worker import WorkflowWorker


@pytest.mark.asyncio
async def test_phase10_concurrent_execution_lock_and_background_task():
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = create_engine(
            f"sqlite:///{os.path.join(tmpdir, 'conc_10h.db')}",
            connect_args={"check_same_thread": False},
        )
        init_db(target_engine=eng)
        db = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(
                id=f"req-10h-c-{uuid.uuid4().hex[:6]}",
                topic="Concurrent Safety Benchmarking",
                objective="Verify background single-worker execution",
                domain="Computer Science",
                start_year=2020,
                end_year=2026,
            )
            db.add(req)
            db.commit()

            async def slow_stub(sess, request_id, run_id, stage):
                await asyncio.sleep(0.01)
                return {"stage_status": "completed", "artifact_ids": [stage.stage_key], "summary": {}}

            worker = WorkflowWorker(bind_engine=eng)
            orch = WorkflowOrchestrator(db, worker=worker, stage_handler=slow_stub)
            run = orch.create_workflow_run(req.id, execution_mode="autonomous")

            # Launch in background & verify double-start guard and active-run lock
            await orch.start_run(run.id, background=True)
            with pytest.raises(ValueError, match="already has active workflow run"):
                orch.create_workflow_run(req.id, execution_mode="autonomous")

            task = worker._tasks.get(run.id)
            if task is not None:
                await asyncio.wait_for(task, timeout=15.0)

            db.expire_all()
            done = WorkflowRepository(db).get_run(run.id)
            assert done.status == "waiting_for_approval"
        finally:
            db.close()
            eng.dispose()


@pytest.mark.asyncio
async def test_phase10_guided_mode_and_report_staleness_gate():
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = create_engine(
            f"sqlite:///{os.path.join(tmpdir, 'guided_10h.db')}",
            connect_args={"check_same_thread": False},
        )
        init_db(target_engine=eng)
        db = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(
                id=f"req-10h-g-{uuid.uuid4().hex[:6]}",
                topic="Autonomous Literature Review in Clinical Triage",
                objective="Evaluate Clinical Triage Models via Guided Checkpoints",
                domain="Healthcare",
                start_year=2020,
                end_year=2026,
                preferred_databases=["openalex"],
            )
            db.add(req)
            db.flush()
            db.add(
                ResearchQuestion(
                    request_id=req.id,
                    question_text="What evidence gaps exist in clinical triage models?",
                    order_index=1,
                )
            )
            db.commit()

            worker = WorkflowWorker(bind_engine=eng)
            orch = WorkflowOrchestrator(db, worker=worker)
            run = orch.create_workflow_run(req.id, execution_mode="guided", approval_policy="guided")
            assert run.approval_policy == "guided"

            sample = [
                RawPaperRecord(
                    source_database="openalex",
                    external_id="W-10H-1",
                    title="Autonomous Literature Review in Clinical Triage Models Using SHAP",
                    authors=["Dr. Priya Nair"],
                    abstract=(
                        "We evaluate clinical triage models using SHAP on hospital cohorts, "
                        "achieving 91.5% accuracy. Generalization to rural clinics remains an open gap."
                    ),
                    publication_year=2024,
                    doi="10.1000/10h-1",
                    venue="JMIR",
                    publication_type="journal-article",
                    citation_count=30,
                    keywords=["clinical triage", "SHAP"],
                )
            ]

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
                # Guided mode stops cleanly right after Stage 1 (plan_strategy)
                r1 = await orch.start_run(run.id, background=False)
                assert r1.status == "waiting_for_approval"
                assert r1.current_stage_key == "plan_strategy"

                # Approve sequentially through remaining stages & final report
                from backend.app.models.report import ResearchReport
                from backend.app.services.workflow.approval_manager import ApprovalManager

                curr = r1
                for _ in range(15):
                    cps = WorkflowRepository(db).get_pending_checkpoints(curr.id)
                    if not cps:
                        break
                    if cps[0].stage_key == "final_approval_gate":
                        latest_rep = db.scalars(
                            select(ResearchReport)
                            .where(ResearchReport.research_request_id == req.id, ResearchReport.is_current == True)
                            .limit(1)
                        ).first()
                        assert latest_rep is not None
                        ApprovalManager(db).finalize_report_with_human_approval(
                            curr.id, latest_rep.id, **report_confirmation(db, latest_rep)
                        )
                        curr = WorkflowRepository(db).get_run(curr.id)
                        break
                    curr = await orch.approve_checkpoint(curr.id, cps[0].id, background=False)
                    if curr.status in ("completed", "completed_with_warnings", "completed_insufficient_evidence"):
                        break

                assert curr.status in ("completed", "completed_with_warnings", "completed_insufficient_evidence")
                traces = WorkflowRepository(db).list_mcp_traces(run.id)
                assert len(traces) >= 8
                assert all(t.status == "succeeded" for t in traces)

            # Verify SSRF guard invariant remains active
            assert _validate_safe_remote_url("http://169.254.169.254/latest/meta-data/") is False
        finally:
            db.close()
            eng.dispose()
from backend.tests.workflow_support import report_confirmation
