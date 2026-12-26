"""Crash Recovery & Domain Artifact Reconciliation Service (Phase 10D)."""

from typing import Any, Dict, List, Optional
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.models.claim_verification import ClaimVerificationRun
from backend.app.models.graph import GraphBuildRun
from backend.app.models.report import ResearchReport
from backend.app.models.screening import ScreeningRun
from backend.app.models.search_strategy import SearchStrategy
from backend.app.models.synthesis import SynthesisRun
from backend.app.models.workflow import ResearchWorkflowRun, WorkflowStageExecution
from backend.app.services.persistence.workflow_repository import WorkflowRepository


class RecoveryManager:
    """Handles restart recovery and crash-boundary artifact reconciliation."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = WorkflowRepository(db)

    def recover_interrupted_runs(self) -> List[str]:
        return self.repo.mark_interrupted_runs_on_startup()

    def reconcile_stage_if_already_persisted(
        self,
        run: ResearchWorkflowRun,
        stage: WorkflowStageExecution,
    ) -> Optional[Dict[str, Any]]:
        """Checks whether a crash happened right after domain persistence but before checkpoint write.

        If a completed domain artifact created after `stage.started_at` already exists,
        reconciles the stage cleanly instead of duplicating execution.
        """
        if stage.started_at is None:
            return None

        req_id = run.research_request_id
        started = stage.started_at
        if isinstance(stage.output_summary, dict) and stage.output_summary.get("_reconcile_since"):
            try:
                from datetime import datetime
                started = datetime.fromisoformat(str(stage.output_summary["_reconcile_since"]))
                if started.tzinfo is not None and stage.started_at.tzinfo is None:
                    started = started.replace(tzinfo=None)
            except Exception:
                started = stage.started_at

        artifact_id: Optional[str] = None
        if stage.stage_key == "plan_strategy":
            obj = self.db.scalars(
                select(SearchStrategy).where(
                    SearchStrategy.request_id == req_id,
                    SearchStrategy.updated_at >= started,
                ).limit(1)
            ).first()
            if obj and obj.queries:
                artifact_id = obj.id
        elif stage.stage_key == "screen_literature":
            obj = self.db.scalars(
                select(ScreeningRun).where(
                    ScreeningRun.request_id == req_id,
                    ScreeningRun.executed_at >= started,
                ).order_by(desc(ScreeningRun.executed_at)).limit(1)
            ).first()
            if obj:
                artifact_id = obj.id
        elif stage.stage_key == "build_evidence_graph":
            obj = self.db.scalars(
                select(GraphBuildRun).where(
                    GraphBuildRun.request_id == req_id,
                    GraphBuildRun.created_at >= started,
                    GraphBuildRun.status == "completed",
                ).order_by(desc(GraphBuildRun.created_at)).limit(1)
            ).first()
            if obj:
                artifact_id = obj.id
        elif stage.stage_key == "synthesize_literature":
            obj = self.db.scalars(
                select(SynthesisRun).where(
                    SynthesisRun.research_request_id == req_id,
                    SynthesisRun.created_at >= started,
                    SynthesisRun.status == "completed",
                ).order_by(desc(SynthesisRun.created_at)).limit(1)
            ).first()
            if obj:
                artifact_id = obj.id
        elif stage.stage_key == "verify_claims":
            obj = self.db.scalars(
                select(ClaimVerificationRun).where(
                    ClaimVerificationRun.research_request_id == req_id,
                    ClaimVerificationRun.created_at >= started,
                    ClaimVerificationRun.status == "completed",
                ).order_by(desc(ClaimVerificationRun.created_at)).limit(1)
            ).first()
            if obj:
                artifact_id = obj.id
        elif stage.stage_key == "generate_report":
            obj = self.db.scalars(
                select(ResearchReport).where(
                    ResearchReport.research_request_id == req_id,
                    ResearchReport.created_at >= started,
                    ResearchReport.status.in_(["validated", "needs_review"]),
                ).order_by(desc(ResearchReport.created_at)).limit(1)
            ).first()
            if obj:
                artifact_id = obj.id

        if artifact_id is None:
            return None

        return {
            "stage_status": "completed",
            "artifact_ids": [artifact_id],
            "summary": {"reconciled_after_crash": True, "artifact_id": artifact_id},
            "warnings": [],
        }
