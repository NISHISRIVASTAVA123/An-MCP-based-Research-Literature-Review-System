"""Approval Policies & Final Human Report Approval Enforcement (Phase 10F)."""

from typing import List, Optional
from sqlalchemy.orm import Session

from backend.app.models.report import ResearchReport
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator


class ApprovalManager:
    """Enforces human-in-the-loop stage checkpoints and immutable Phase 8 report finalization gates."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = WorkflowRepository(db)

    def finalize_report_with_human_approval(
        self,
        workflow_run_id: str,
        report_id: str,
        reviewer_id: str = "researcher",
        acknowledged_warnings: Optional[List[str]] = None,
        comment: Optional[str] = None,
    ) -> ResearchReport:
        """Executes explicit human finalization only after report readiness & quality gates pass."""
        run = self.repo.get_run(workflow_run_id)
        if not run:
            raise ValueError(f"Workflow run '{workflow_run_id}' not found.")
        rep = self.db.get(ResearchReport, report_id)
        if not rep or rep.research_request_id != run.research_request_id:
            raise ValueError(f"ResearchReport '{report_id}' does not belong to workflow run '{workflow_run_id}'.")

        rep_orch = ReportOrchestrator(self.db)
        finalized = rep_orch.finalize_report(
            report_id=report_id,
            reviewer_id=reviewer_id,
            acknowledged_warnings=acknowledged_warnings,
            comment=comment,
        )

        # Resolve final_approval_gate checkpoint if awaiting approval
        for cp in self.repo.get_pending_checkpoints(workflow_run_id):
            if cp.stage_key == "final_approval_gate":
                self.repo.resolve_checkpoint(cp.id, "approved", decision_by=reviewer_id, notes=comment)
                if cp.stage_execution_id:
                    self.repo.update_stage_status(
                        cp.stage_execution_id,
                        "completed",
                        output_artifact_ids=[finalized.id],
                        output_summary={"finalized_report_id": finalized.id, "approved_by": reviewer_id},
                    )
                self.repo.append_event(
                    workflow_run_id,
                    "approval_granted",
                    f"Human final approval granted for report '{finalized.id}' by {reviewer_id}.",
                    stage_execution_id=cp.stage_execution_id,
                    payload={"report_id": finalized.id, "reviewer_id": reviewer_id},
                )
        return finalized
