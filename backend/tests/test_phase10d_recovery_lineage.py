"""Milestone 10D Tests — Transient Retries, Lineage Versioning, Selective Invalidation & Crash Reconciliation."""

import os
import tempfile
import uuid

import pytest
from sqlalchemy import create_engine

from backend.app.models.base import utc_now
from backend.app.models.research_request import ResearchRequest
from backend.app.models.screening import ScreeningRun
from backend.app.models.workflow import WorkflowStageExecution
from backend.app.services.persistence.database import create_isolated_session, init_db
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.workflow.artifact_lineage import ArtifactLineageService
from backend.app.services.workflow.workflow_orchestrator import (
    WorkflowOrchestrator,
    recover_interrupted_workflows_on_startup,
)
from backend.app.services.workflow.workflow_worker import WorkflowWorker


@pytest.mark.asyncio
async def test_transient_retry_then_success_and_permanent_failure():
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = create_engine(
            f"sqlite:///{os.path.join(tmpdir, 'wf_10d_retry.db')}",
            connect_args={"check_same_thread": False},
        )
        init_db(target_engine=eng)

        attempts_by_stage = {}

        async def flaky_handler(sess, request_id, run_id, stage: WorkflowStageExecution):
            attempts_by_stage[stage.stage_key] = attempts_by_stage.get(stage.stage_key, 0) + 1
            if stage.stage_key == "retrieve_literature" and attempts_by_stage[stage.stage_key] == 1:
                raise TimeoutError("Simulated transient provider timeout")
            if stage.stage_key == "extract_evidence":
                raise ValueError("Permanent schema validation defect")
            return {"stage_status": "completed", "artifact_ids": [f"id-{stage.stage_key}-v1"], "summary": {"ok": True}}

        db = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(topic="Retry Policy", objective="Obj", domain="CS", start_year=2020, end_year=2026)
            db.add(req)
            db.commit()

            orch = WorkflowOrchestrator(
                db,
                worker=WorkflowWorker(bind_engine=eng, retry_base_delay_seconds=0.005),
                stage_handler=flaky_handler,
            )
            run = orch.create_workflow_run(
                req.id,
                execution_mode="autonomous",
                budget_config={"max_stage_retries": 2},
            )
            res = await orch.start_run(run.id, background=False)
            assert res.status == "failed"
            assert res.current_stage_key == "extract_evidence"

            # retrieve_literature retried once and succeeded without failing
            assert attempts_by_stage["retrieve_literature"] == 2
            # extract_evidence failed permanently with 0 wasted retries
            assert attempts_by_stage["extract_evidence"] == 1

            events = WorkflowRepository(db).list_events(run.id)
            assert any(e.event_type == "stage_retried" for e in events)
        finally:
            db.close()
            eng.dispose()


@pytest.mark.asyncio
async def test_artifact_lineage_versioning_and_selective_invalidation():
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = create_engine(
            f"sqlite:///{os.path.join(tmpdir, 'wf_10d_lineage.db')}",
            connect_args={"check_same_thread": False},
        )
        init_db(target_engine=eng)
        executions = []

        async def stub_handler(sess, request_id, run_id, stage: WorkflowStageExecution):
            executions.append(stage.stage_key)
            return {"stage_status": "completed", "artifact_ids": [f"{stage.stage_key}-{len(executions)}"], "summary": {}}

        db = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(topic="Lineage", objective="Obj", domain="AI", start_year=2020, end_year=2026)
            db.add(req)
            db.commit()

            orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng), stage_handler=stub_handler)
            run = orch.create_workflow_run(req.id, execution_mode="autonomous")
            await orch.start_run(run.id, background=False)
            executions.clear()

            # Selectively invalidate starting from retrieve_counterevidence
            lineage = ArtifactLineageService(db)
            plan = lineage.invalidate_downstream_for_stages(run.id, ["retrieve_counterevidence"], reason="Gap edited")
            assert plan["preserved_stages"] == [
                "plan_strategy",
                "retrieve_literature",
                "screen_literature",
                "retrieve_documents",
                "extract_evidence",
                "build_evidence_graph",
                "synthesize_literature",
            ]
            assert plan["affected_stages"] == [
                "retrieve_counterevidence",
                "verify_claims",
                "assess_gaps",
                "generate_report",
                "final_approval_gate",
            ]

            from backend.app.services.workflow.checkpoint_manager import CheckpointManager
            CheckpointManager(db).supersede_checkpoints_for_stages(run.id, plan["affected_stages"])
            resumed = await orch.resume_run(run.id, background=False)
            assert resumed.status == "waiting_for_approval"
            # Upstream stages preserved; ONLY invalidated downstream stages ran!
            assert executions == ["retrieve_counterevidence", "verify_claims", "assess_gaps", "generate_report"]

            ce_lineage = WorkflowRepository(db).list_artifact_lineage(run.id, stage_key="retrieve_counterevidence")
            assert len(ce_lineage) == 2
            versions = sorted([r.version for r in ce_lineage])
            assert versions == [1, 2]
            assert sum(1 for r in ce_lineage if r.is_current) == 1
        finally:
            db.close()
            eng.dispose()


@pytest.mark.asyncio
async def test_crash_after_domain_persistence_reconciles_without_duplicating():
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = create_engine(
            f"sqlite:///{os.path.join(tmpdir, 'wf_10d_recover.db')}",
            connect_args={"check_same_thread": False},
        )
        init_db(target_engine=eng)

        executed = []

        async def stub_handler(sess, request_id, run_id, stage: WorkflowStageExecution):
            executed.append(stage.stage_key)
            return {"stage_status": "completed", "artifact_ids": [stage.stage_key], "summary": {}}

        db = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(topic="Crash Reconcile", objective="Obj", domain="AI", start_year=2020, end_year=2026)
            db.add(req)
            db.commit()

            orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng), stage_handler=stub_handler)
            run = orch.create_workflow_run(req.id, execution_mode="autonomous")
            repo = WorkflowRepository(db)
            repo.transition_run_status(run.id, "running")
            for sk in ("plan_strategy", "retrieve_literature"):
                st = repo.get_stage(run.id, sk)
                repo.update_stage_status(st.id, "completed", increment_attempt=True)

            # Simulate screen_literature persisted ScreeningRun just before crash before checkpoint write
            s_scr = repo.get_stage(run.id, "screen_literature")
            repo.update_stage_status(s_scr.id, "running", increment_attempt=True)
            scr_run = ScreeningRun(
                request_id=req.id,
                total_papers=3,
                included_count=2,
                excluded_count=1,
                review_needed_count=0,
                executed_at=utc_now(),
            )
            db.add(scr_run)
            db.commit()
            run_id = run.id
            scr_run_id = scr_run.id
        finally:
            db.close()

        assert recover_interrupted_workflows_on_startup(bind_engine=eng) == 1

        db2 = create_isolated_session(bind_engine=eng)
        try:
            orch2 = WorkflowOrchestrator(db2, worker=WorkflowWorker(bind_engine=eng), stage_handler=stub_handler)
            resumed = await orch2.resume_run(run_id, background=False)
            assert resumed.status == "waiting_for_approval"

            # screen_literature reconciled existing ScreeningRun without calling stub_handler!
            assert "screen_literature" not in executed
            assert executed[0] == "retrieve_documents"
            st_scr = WorkflowRepository(db2).get_stage(run_id, "screen_literature")
            assert scr_run_id in st_scr.output_artifact_ids
        finally:
            db2.close()
            eng.dispose()
