"""Fence scientific commits against the persisted worker lease and stage attempt."""

from sqlalchemy import event, select, update
from sqlalchemy.orm import Session

from backend.app.models.base import utc_now
from backend.app.models.workflow import ResearchWorkflowRun, WorkflowStageExecution


class WorkflowLeaseLost(RuntimeError):
    """This execution no longer has permission to persist workflow work."""


def lease_is_current(run: ResearchWorkflowRun, owner: str) -> bool:
    expires = run.worker_lease_expires_at
    return bool(expires and run.worker_owner == owner and expires > utc_now().replace(tzinfo=expires.tzinfo))


def fence_stage_commits(db: Session, run_id: str, stage_id: str, owner: str, attempt: int) -> None:
    """Check the lease inside the same transaction as each scientific commit."""
    db.info["workflow_fence"] = {"worker_owner": owner, "stage_attempt": attempt}

    @event.listens_for(db, "before_commit")
    def check_lease(session):
        active_attempt = select(WorkflowStageExecution.id).where(
            WorkflowStageExecution.id == stage_id,
            WorkflowStageExecution.workflow_run_id == run_id,
            WorkflowStageExecution.status == "running",
            WorkflowStageExecution.attempt_count == attempt,
        )
        result = session.connection().execute(
            update(ResearchWorkflowRun)
            .where(
                ResearchWorkflowRun.id == run_id,
                ResearchWorkflowRun.worker_owner == owner,
                ResearchWorkflowRun.worker_lease_expires_at > utc_now(),
                ResearchWorkflowRun.status.in_(["running", "pausing", "cancelling"]),
                active_attempt.exists(),
            )
            .values(updated_at=ResearchWorkflowRun.updated_at)
        )
        if result.rowcount != 1:
            raise WorkflowLeaseLost(f"Workflow '{run_id}' no longer owns stage attempt {attempt}.")
