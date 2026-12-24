"""Checkpoint Manager for Stage Boundaries, Approvals, and Safe Resume (Phase 10D)."""

from typing import Any, Dict, List, Optional
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.models.workflow import WorkflowCheckpoint
from backend.app.services.persistence.workflow_repository import WorkflowRepository


class CheckpointManager:
    """Manages stage checkpoints, artifact version snapshots, and resume targets."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = WorkflowRepository(db)

    def save_stage_checkpoint(
        self,
        workflow_run_id: str,
        stage_execution_id: str,
        stage_key: str,
        stage_status: str,
        summary: Dict[str, Any],
        artifact_versions: Dict[str, Any],
        needs_approval: bool = False,
    ) -> WorkflowCheckpoint:
        return self.repo.create_checkpoint(
            workflow_run_id=workflow_run_id,
            stage_execution_id=stage_execution_id,
            stage_key=stage_key,
            checkpoint_type="approval_gate" if needs_approval else "stage_boundary",
            status="pending_approval" if needs_approval else "saved",
            state_snapshot={"stage_status": stage_status, "summary": summary},
            artifact_versions=artifact_versions,
        )

    def get_latest_checkpoint(
        self,
        workflow_run_id: str,
        stage_key: Optional[str] = None,
    ) -> Optional[WorkflowCheckpoint]:
        stmt = select(WorkflowCheckpoint).where(WorkflowCheckpoint.workflow_run_id == workflow_run_id)
        if stage_key:
            stmt = stmt.where(WorkflowCheckpoint.stage_key == stage_key)
        stmt = stmt.order_by(desc(WorkflowCheckpoint.created_at)).limit(1)
        return self.db.scalars(stmt).first()

    def supersede_checkpoints_for_stages(self, workflow_run_id: str, stage_keys: List[str]) -> int:
        if not stage_keys:
            return 0
        stmt = select(WorkflowCheckpoint).where(
            WorkflowCheckpoint.workflow_run_id == workflow_run_id,
            WorkflowCheckpoint.stage_key.in_(stage_keys),
            WorkflowCheckpoint.status.in_(["saved", "pending_approval", "approved", "rejected"]),
        )
        rows = list(self.db.scalars(stmt).all())
        for cp in rows:
            cp.status = "superseded"
        if rows:
            self.db.commit()
        return len(rows)
