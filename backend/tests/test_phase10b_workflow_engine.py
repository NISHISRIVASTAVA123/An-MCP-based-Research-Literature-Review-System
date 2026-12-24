"""Milestone 10B Tests — Persistent Workflow Engine, Modes, Locks, Checkpoints & Crash Recovery."""

import os
import tempfile
import uuid

import pytest
from sqlalchemy import create_engine

from backend.app.models.research_request import ResearchRequest
from backend.app.models.workflow import WorkflowStageExecution
from backend.app.services.persistence.database import create_isolated_session, init_db
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.workflow.workflow_orchestrator import (
    WorkflowOrchestrator,
    recover_interrupted_workflows_on_startup,
)
from backend.app.services.workflow.workflow_state_machine import (
    WORKFLOW_STAGES,
    validate_run_transition,
)
from backend.app.services.workflow.workflow_worker import WorkflowWorker


@pytest.mark.asyncio
async def test_autonomous_execution_single_active_lock_and_final_approval():
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = create_engine(
            f"sqlite:///{os.path.join(tmpdir, 'wf_10b_auto.db')}",
            connect_args={"check_same_thread": False},
        )
        init_db(target_engine=eng)

        executed_stages = []

        async def stub_handler(sess, request_id, run_id, stage: WorkflowStageExecution):
            executed_stages.append(stage.stage_key)
            return {
                "stage_status": "completed",
                "artifact_ids": [f"art-{stage.stage_key}"],
                "summary": {"ok": True},
                "warnings": [],
            }

        worker = WorkflowWorker(bind_engine=eng)
        db = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(
                id=f"req-10b-{uuid.uuid4().hex[:6]}",
                topic="Autonomous Literature Review",
                objective="Verify end-to-end workflow states",
                domain="AI",
                start_year=2020,
                end_year=2026,
            )
            req2 = ResearchRequest(
                id=f"req2-10b-{uuid.uuid4().hex[:6]}",
                topic="Concurrent Lock Check",
                objective="Verify single active run lock per request",
                domain="AI",
                start_year=2020,
                end_year=2026,
            )
            db.add_all([req, req2])
            db.commit()

            orch = WorkflowOrchestrator(db, worker=worker, stage_handler=stub_handler)
            run = orch.create_workflow_run(req.id, execution_mode="autonomous")
            assert len(run.stages) == len(WORKFLOW_STAGES)
            assert run.approval_policy == "auto_draft"

            # Execute autonomously up to mandatory final approval gate
            run = await orch.start_run(run.id, background=False)
            assert run.status == "waiting_for_approval"
            assert run.current_stage_key == "final_approval_gate"
            assert len(executed_stages) == 11  # Stages 1..11 before final_approval_gate

            # Verify single active run lock on req2 when queued/running
            run2 = orch.create_workflow_run(req2.id, execution_mode="autonomous")
            WorkflowRepository(db).transition_run_status(run2.id, "queued")
            with pytest.raises(ValueError, match="already has active workflow run"):
                orch.create_workflow_run(req2.id, execution_mode="autonomous")

            # Approve final checkpoint on req using validated report finalization (generic bypass must fail)
            pending_cps = WorkflowRepository(db).get_pending_checkpoints(run.id)
            assert len(pending_cps) == 1
            assert pending_cps[0].stage_key == "final_approval_gate"

            with pytest.raises(ValueError, match="final_approval_gate cannot be approved via generic checkpoint approval"):
                await orch.approve_checkpoint(
                    run.id,
                    pending_cps[0].id,
                    decision_by="faculty_reviewer",
                    notes="Bypass attempt",
                    auto_resume=True,
                    background=False,
                )

            from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
            from backend.app.services.workflow.approval_manager import ApprovalManager

            rep_orch = ReportOrchestrator(db)
            rep = rep_orch.generate_complete_report(rep_orch.create_report(req.id).id)
            gen_stage = WorkflowRepository(db).get_stage(run.id, "generate_report")
            WorkflowRepository(db).update_stage_status(gen_stage.id, "completed", output_artifact_ids=[rep.id])
            ApprovalManager(db).finalize_report_with_human_approval(
                run.id, rep.id, reviewer_id="faculty_reviewer", comment="Looks great", **report_confirmation(db, rep)
            )
            completed_run = WorkflowRepository(db).get_run(run.id)
            assert completed_run.status == "completed"
            events = WorkflowRepository(db).list_events(run.id)
            assert [e.sequence_number for e in events] == list(range(1, len(events) + 1))
        finally:
            db.close()
            eng.dispose()


@pytest.mark.asyncio
async def test_collaborative_and_guided_policies_share_same_engine():
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = create_engine(
            f"sqlite:///{os.path.join(tmpdir, 'wf_10b_collab.db')}",
            connect_args={"check_same_thread": False},
        )
        init_db(target_engine=eng)

        async def stub_handler(sess, request_id, run_id, stage: WorkflowStageExecution):
            return {"stage_status": "completed", "artifact_ids": [], "summary": {"stage": stage.stage_key}}

        worker = WorkflowWorker(bind_engine=eng)
        db = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(topic="Collab Topic", objective="Obj", domain="AI", start_year=2020, end_year=2026)
            db.add(req)
            db.commit()

            orch = WorkflowOrchestrator(db, worker=worker, stage_handler=stub_handler)
            run = orch.create_workflow_run(req.id, execution_mode="collaborative", approval_policy="review_strategy")

            # Stops after plan_strategy
            run = await orch.start_run(run.id, background=False)
            assert run.status == "waiting_for_approval"
            assert run.current_stage_key == "plan_strategy"

            cps = WorkflowRepository(db).get_pending_checkpoints(run.id)
            assert len(cps) == 1
            assert cps[0].stage_key == "plan_strategy"

            # Rejecting moves cleanly to paused without losing completed plan_strategy stage
            paused = orch.reject_checkpoint(run.id, cps[0].id, notes="Refine keywords first")
            assert paused.status == "paused"
            assert WorkflowRepository(db).get_stage(run.id, "plan_strategy").status == "completed"

            # Invalid transition guard
            with pytest.raises(ValueError, match="Invalid workflow state transition"):
                validate_run_transition("cancelled", "running")
        finally:
            db.close()
        eng.dispose()


@pytest.mark.asyncio
async def test_startup_recovery_resets_stranded_runs_and_resumes_from_checkpoint():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "wf_10b_recovery.db")
        eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
        init_db(target_engine=eng)

        executed = []

        async def stub_handler(sess, request_id, run_id, stage: WorkflowStageExecution):
            executed.append(stage.stage_key)
            return {"stage_status": "completed", "artifact_ids": [stage.stage_key], "summary": {"ok": True}}

        db = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(topic="Crash Recovery", objective="Obj", domain="AI", start_year=2020, end_year=2026)
            db.add(req)
            db.commit()

            orch = WorkflowOrchestrator(db)
            run = orch.create_workflow_run(req.id, execution_mode="autonomous")
            repo = WorkflowRepository(db)
            repo.transition_run_status(run.id, "running")
            repo.acquire_worker_lease(run.id, "crashed-worker-99")

            # Simulate crash: plan_strategy completed + checkpoint saved, retrieve_literature still 'running'
            s1 = repo.get_stage(run.id, "plan_strategy")
            s2 = repo.get_stage(run.id, "retrieve_literature")
            repo.update_stage_status(s1.id, "completed", output_artifact_ids=["strat-1"])
            repo.create_checkpoint(run.id, "plan_strategy", stage_execution_id=s1.id)
            repo.update_stage_status(s2.id, "running", increment_attempt=True)
            run_id = run.id
        finally:
            db.close()

        # Simulate server restart recovery
        recovered_count = recover_interrupted_workflows_on_startup(bind_engine=eng)
        assert recovered_count == 1

        db2 = create_isolated_session(bind_engine=eng)
        try:
            repo2 = WorkflowRepository(db2)
            rec_run = repo2.get_run(run_id)
            assert rec_run.status == "interrupted_by_restart"
            assert rec_run.recovery_attempt_count == 1
            assert rec_run.worker_owner is None
            assert repo2.get_stage(run_id, "plan_strategy").status == "completed"
            assert repo2.get_stage(run_id, "retrieve_literature").status == "pending"

            orch2 = WorkflowOrchestrator(db2, worker=WorkflowWorker(bind_engine=eng), stage_handler=stub_handler)
            resumed = await orch2.resume_run(run_id, background=False)
            assert resumed.status == "waiting_for_approval"
            # Completed plan_strategy was NOT re-executed on resume
            assert "plan_strategy" not in executed
            assert executed[0] == "retrieve_literature"
        finally:
            db2.close()
        eng.dispose()
from backend.tests.workflow_support import report_confirmation
