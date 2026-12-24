"""Central Phase 10 Persistent Autonomous MCP Workflow Orchestrator."""

from typing import Any, Dict, Optional
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from backend.app.models.research_request import ResearchRequest
from backend.app.models.workflow import ResearchWorkflowRun
from backend.app.services.persistence.database import create_isolated_session
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.workflow.workflow_state_machine import (
    RUN_RESUMABLE_STATES,
    RUN_TERMINAL_STATES,
    resolve_execution_policy,
)
from backend.app.services.mcp.execution_adapter import execute_mcp_workflow_stage
from backend.app.services.workflow.workflow_worker import StageHandler, WorkflowWorker


_GLOBAL_WORKER = WorkflowWorker()


class WorkflowOrchestrator:
    """Single shared orchestration facade for autonomous, collaborative, and guided workflows."""

    def __init__(
        self,
        db: Session,
        worker: Optional[WorkflowWorker] = None,
        stage_handler: Optional[StageHandler] = None,
    ):
        self.db = db
        self.repo = WorkflowRepository(db)
        self.worker = worker or _GLOBAL_WORKER
        self.stage_handler = stage_handler or execute_mcp_workflow_stage

    def create_workflow_run(
        self,
        research_request_id: str,
        execution_mode: str = "autonomous",
        approval_policy: Optional[str] = None,
        checkpoint_policies: Optional[Dict[str, Any]] = None,
        budget_config: Optional[Dict[str, Any]] = None,
    ) -> ResearchWorkflowRun:
        req = self.db.get(ResearchRequest, research_request_id)
        if not req:
            raise ValueError(f"ResearchRequest '{research_request_id}' not found.")

        # Enforce single active/paused/waiting run lock per research request
        active = self.repo.get_blocking_run_for_request(research_request_id)
        if active is not None:
            raise ValueError(
                f"ResearchRequest '{research_request_id}' already has active workflow run '{active.id}' (status={active.status})."
            )

        resolved_mode, resolved_policy, gates = resolve_execution_policy(
            execution_mode=execution_mode,
            approval_policy=approval_policy,
            custom_checkpoint_overrides=checkpoint_policies,
        )

        config_snap = {
            "topic": req.topic,
            "domain": req.domain,
            "start_year": req.start_year,
            "end_year": req.end_year,
            "gate_after_stages": sorted(gates),
        }

        run = self.repo.create_run(
            research_request_id=research_request_id,
            execution_mode=resolved_mode,
            approval_policy=resolved_policy,
            checkpoint_policies=checkpoint_policies or {},
            configuration_snapshot=config_snap,
            budget_config=budget_config or {},
        )
        self.repo.append_event(
            workflow_run_id=run.id,
            event_type="run_created",
            message=f"Created workflow run #{run.run_number} (mode={resolved_mode}, policy={resolved_policy}).",
            payload={"execution_mode": resolved_mode, "approval_policy": resolved_policy},
        )
        self.db.refresh(run)
        return run

    async def start_run(self, run_id: str, background: bool = True) -> ResearchWorkflowRun:
        run = self.repo.get_run(run_id)
        if not run:
            raise ValueError(f"Workflow run '{run_id}' not found.")
        if run.status in RUN_TERMINAL_STATES:
            raise ValueError(f"Cannot start terminal workflow run '{run_id}' (status={run.status}).")

        if run.status in ("created", "paused", "interrupted_by_restart", "failed", "waiting_for_approval", "waiting_for_human_input"):
            run = self.repo.transition_run_status(run_id, "queued")

        if background:
            self.worker.launch_background(run_id, self.stage_handler)
            self.db.refresh(run)
            return run

        executed = await self.worker.execute_run(run_id, self.stage_handler)
        self.db.expire_all()
        return self.repo.get_run(executed.id) or executed

    def pause_run(self, run_id: str, reason: str = "Paused by user") -> ResearchWorkflowRun:
        run = self.repo.get_run(run_id)
        if not run:
            raise ValueError(f"Workflow run '{run_id}' not found.")
        if run.status in RUN_TERMINAL_STATES:
            raise ValueError(f"Cannot pause terminal workflow run '{run_id}' (status={run.status}).")
        if run.status in ("paused", "pausing"):
            return run

        in_flight = (
            self.worker.is_running_in_memory(run_id)
            or any(st.status == "running" for st in (run.stages or []))
            or (run.worker_owner is not None and run.status == "running")
        )
        target = "pausing" if (in_flight and run.status in ("running", "queued")) else "paused"
        updated = self.repo.transition_run_status(run_id, target)
        event_type = "pause_requested" if target == "pausing" else "run_paused"
        msg = (
            f"Safe pause requested while stage is executing: {reason}"
            if target == "pausing"
            else reason
        )
        self.repo.append_event(run_id, event_type, msg, severity="warning")
        return updated

    async def resume_run(self, run_id: str, background: bool = True) -> ResearchWorkflowRun:
        run = self.repo.get_run(run_id)
        if not run:
            raise ValueError(f"Workflow run '{run_id}' not found.")
        if run.status not in RUN_RESUMABLE_STATES:
            raise ValueError(f"Workflow run '{run_id}' in status '{run.status}' is not resumable.")
        for st in run.stages:
            if st.status == "failed":
                self.repo.update_stage_status(st.id, "pending")
        self.repo.append_event(run_id, "run_resumed", f"Resuming workflow run from status '{run.status}'.")
        return await self.start_run(run_id, background=background)

    def cancel_run(self, run_id: str, reason: str = "Cancelled by user") -> ResearchWorkflowRun:
        run = self.repo.get_run(run_id)
        if not run:
            raise ValueError(f"Workflow run '{run_id}' not found.")
        if run.status in ("cancelled", "completed", "completed_with_warnings", "completed_insufficient_evidence"):
            raise ValueError(f"Cannot cancel workflow run '{run_id}' in terminal status '{run.status}'.")

        target = (
            "cancelling"
            if (run.status in ("running", "pausing") and self.worker.is_running_in_memory(run_id))
            else "cancelled"
        )
        updated = self.repo.transition_run_status(run_id, target, error_message=reason)
        self.repo.append_event(run_id, "run_cancelled", f"Cancellation requested ({target}): {reason}", severity="warning")
        return updated

    async def approve_checkpoint(
        self,
        run_id: str,
        checkpoint_id: str,
        decision_by: str = "researcher",
        notes: Optional[str] = None,
        auto_resume: bool = True,
        background: bool = True,
    ) -> ResearchWorkflowRun:
        run = self.repo.get_run(run_id)
        if not run:
            raise ValueError(f"Workflow run '{run_id}' not found.")
        cp = self.repo.get_checkpoint(checkpoint_id)
        if not cp or cp.workflow_run_id != run_id:
            raise ValueError(f"Checkpoint '{checkpoint_id}' not found for workflow run '{run_id}'.")
        if cp.status != "pending_approval":
            raise ValueError(f"Checkpoint '{checkpoint_id}' is '{cp.status}', not pending_approval.")
        if cp.stage_key == "final_approval_gate":
            raise ValueError(
                "final_approval_gate cannot be approved via generic checkpoint approval. "
                "Complete report review & validation and use /api/workflows/{run_id}/reports/{report_id}/finalize."
            )

        self.repo.resolve_checkpoint(checkpoint_id, "approved", decision_by=decision_by, notes=notes)

        self.repo.append_event(
            run_id,
            "approval_granted",
            f"Checkpoint '{cp.stage_key}' approved by {decision_by}.",
            stage_execution_id=cp.stage_execution_id,
            payload={"checkpoint_id": cp.id, "stage_key": cp.stage_key, "notes": notes},
        )
        if auto_resume and run.status == "waiting_for_approval":
            return await self.resume_run(run_id, background=background)
        self.db.refresh(run)
        return run

    def reject_checkpoint(
        self,
        run_id: str,
        checkpoint_id: str,
        decision_by: str = "researcher",
        notes: Optional[str] = None,
    ) -> ResearchWorkflowRun:
        run = self.repo.get_run(run_id)
        if not run:
            raise ValueError(f"Workflow run '{run_id}' not found.")
        cp = self.repo.get_checkpoint(checkpoint_id)
        if not cp or cp.workflow_run_id != run_id:
            raise ValueError(f"Checkpoint '{checkpoint_id}' not found for workflow run '{run_id}'.")
        self.repo.resolve_checkpoint(checkpoint_id, "rejected", decision_by=decision_by, notes=notes)
        updated = self.repo.transition_run_status(
            run_id,
            "paused",
            error_message=f"Checkpoint '{cp.stage_key}' rejected: {notes or 'Requires researcher intervention.'}",
        )
        self.repo.append_event(
            run_id,
            "approval_rejected",
            f"Checkpoint '{cp.stage_key}' rejected by {decision_by}.",
            severity="warning",
            stage_execution_id=cp.stage_execution_id,
            payload={"checkpoint_id": cp.id, "notes": notes},
        )
        return updated


def recover_interrupted_workflows_on_startup(bind_engine: Optional[Engine] = None) -> int:
    """Marks stranded in-flight runs cleanly on server startup so recovery never corrupts DB state."""
    sess = create_isolated_session(bind_engine=bind_engine)
    try:
        recovered = WorkflowRepository(sess).mark_interrupted_runs_on_startup()
        return len(recovered)
    finally:
        sess.close()
