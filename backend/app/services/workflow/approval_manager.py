"""Approval Policies & Final Human Report Approval Enforcement (Phase 10F / 11R-A)."""

from typing import List, Optional
from sqlalchemy.orm import Session

from backend.app.models.report import ResearchReport
from backend.app.services.persistence.project_mutation import project_mutation
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
from backend.app.services.workflow.artifact_lineage import ArtifactLineageService
from backend.app.services.workflow.workflow_state_machine import RUN_TERMINAL_STATES


class ApprovalManager:
    """Enforces human-in-the-loop stage checkpoints and immutable Phase 8 report finalization gates."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = WorkflowRepository(db)

    def _terminal_outcome_for_run(self, stages) -> str:
        has_warnings = any(
            s.status == "completed_with_warnings" or bool(s.warnings)
            for s in stages
            if s.stage_key != "final_approval_gate"
        )
        insufficient = any(
            isinstance(s.output_summary, dict) and s.output_summary.get("insufficient_evidence")
            for s in stages
            if s.stage_key != "final_approval_gate"
        )
        if insufficient:
            return "completed_insufficient_evidence"
        if has_warnings:
            return "completed_with_warnings"
        return "completed"

    def finalize_report_with_human_approval(
        self,
        workflow_run_id: str,
        report_id: str,
        reviewer_id: str = "researcher",
        acknowledged_warnings: Optional[List[str]] = None,
        comment: Optional[str] = None,
        expected_report_version: Optional[int] = None,
        expected_snapshot_hash: Optional[str] = None,
    ) -> ResearchReport:
        if expected_report_version is None or not expected_snapshot_hash:
            raise ValueError("Report version and reviewed snapshot hash are required for final approval.")
        with project_mutation(self.db, run_id=workflow_run_id) as unit:
            ApprovalManager(unit)._finalize(
                workflow_run_id, report_id, reviewer_id, acknowledged_warnings,
                comment, expected_report_version, expected_snapshot_hash,
            )
        return self.db.get(ResearchReport, report_id)

    def _finalize(
        self, workflow_run_id, report_id, reviewer_id, acknowledged_warnings,
        comment, expected_report_version, expected_snapshot_hash,
    ) -> None:
        run = self.repo.get_run(workflow_run_id)
        if not run:
            raise ValueError(f"Workflow run '{workflow_run_id}' not found.")

        if run.status == "cancelled":
            raise ValueError(f"Cannot finalize report via cancelled workflow run '{workflow_run_id}'.")

        blocking = self.repo.get_blocking_run_for_request(run.research_request_id)
        if blocking is not None and blocking.id != run.id:
            raise ValueError(
                f"Workflow '{workflow_run_id}' does not own research request '{run.research_request_id}'; "
                f"active owner is '{blocking.id}' (status={blocking.status})."
            )

        rep = self.db.get(ResearchReport, report_id)
        if not rep or rep.research_request_id != run.research_request_id:
            raise ValueError(f"ResearchReport '{report_id}' does not belong to workflow run '{workflow_run_id}'.")

        if rep.report_version != expected_report_version:
            raise ValueError(
                f"Report version mismatch: expected v{expected_report_version}, got v{rep.report_version}."
            )

        approval = {
            "finalized_report_id": rep.id,
            "report_version": rep.report_version,
            "reviewed_snapshot_hash": expected_snapshot_hash,
            "source_snapshot_hash": (rep.source_snapshot or {}).get("snapshot_hash"),
            "approved_by": reviewer_id,
        }
        if run.status in RUN_TERMINAL_STATES:
            if rep.status == "finalized" and any(
                cp.stage_key == "final_approval_gate"
                and cp.status == "approved"
                and cp.state_snapshot.get("final_approval") == approval
                for cp in run.checkpoints
            ):
                return
            raise ValueError(f"Workflow run '{workflow_run_id}' has already reached '{run.status}'.")

        if run.status != "waiting_for_approval" or run.worker_owner is not None or any(
            stage.status == "running" for stage in run.stages
        ):
            raise ValueError("Final approval requires the workflow to be waiting with no worker lease or running stage.")
        if not rep.is_current:
            raise ValueError(f"ResearchReport '{report_id}' is historical/superseded and cannot be finalized.")
        gen_stage = self.repo.get_stage(workflow_run_id, "generate_report")
        if (
            gen_stage is None
            or gen_stage.status not in {"completed", "completed_with_warnings"}
            or gen_stage.output_artifact_ids != [rep.id]
        ):
            raise ValueError(f"ResearchReport '{report_id}' is not the identified report produced by this workflow.")

        final_stage = self.repo.get_stage(workflow_run_id, "final_approval_gate")
        if final_stage is None:
            raise ValueError("Workflow is missing its final approval stage.")
        pending_final_cps = [
            cp for cp in self.repo.get_pending_checkpoints(workflow_run_id)
            if cp.stage_key == "final_approval_gate" and cp.stage_execution_id == final_stage.id
        ]
        if final_stage.status != "waiting_approval" or len(pending_final_cps) != 1:
            raise ValueError(
                f"Workflow run '{workflow_run_id}' does not have an eligible pending final approval checkpoint."
            )

        rep_orch = ReportOrchestrator(self.db)
        if rep_orch.reviewed_revision_hash(rep) != expected_snapshot_hash:
            raise ValueError("Reviewed report snapshot mismatch. Reload and review the current manuscript.")
        rep_orch.check_and_mark_staleness(run.research_request_id)
        current_snapshot = rep_orch.snapshot_svc.build_snapshot_and_readiness(run.research_request_id)
        if rep.is_stale or approval["source_snapshot_hash"] != current_snapshot["snapshot_hash"]:
            raise ValueError("The report's upstream scientific snapshot is stale. Regenerate and review the report.")

        if rep.status == "finalized":
            # Older releases committed finalization before completing the workflow.
            # Only reconcile with current, persisted validation and explicit approval.
            validation = rep.validations[-1] if rep.validations else None
            if validation is None or not validation.can_finalize:
                raise ValueError("The previously finalized report has no eligible validation to reconcile.")
            if set(validation.warnings or []) - set(acknowledged_warnings or []):
                raise ValueError("Acknowledge all report validation warnings before final approval.")
            finalized = rep
        else:
            finalized = rep_orch._finalize_report(
                report_id=report_id,
                reviewer_id=reviewer_id,
                acknowledged_warnings=acknowledged_warnings,
                comment=comment,
                require_acknowledgment=True,
            )
            if rep_orch.reviewed_revision_hash(finalized) != expected_snapshot_hash:
                raise ValueError("Validation changed the reviewed manuscript. Review an updated report before finalizing.")

        cp = pending_final_cps[0]
        cp.state_snapshot = {**cp.state_snapshot, "final_approval": approval}
        self.repo.resolve_checkpoint(cp.id, "approved", decision_by=reviewer_id, notes=comment)
        self.repo.update_stage_status(
            final_stage.id, "completed", output_artifact_ids=[finalized.id], output_summary=approval
        )
        ArtifactLineageService(self.db).record_stage_outputs(
            workflow_run_id=workflow_run_id,
            research_request_id=run.research_request_id,
            stage=final_stage,
            artifact_ids=[finalized.id],
            input_hash=expected_snapshot_hash,
        )

        self.repo.append_event(
            workflow_run_id,
            "approval_granted",
            f"Human final approval granted for validated report '{finalized.id}' (v{finalized.report_version}) by {reviewer_id}.",
            stage_execution_id=final_stage.id,
            payload={
                "report_id": finalized.id,
                "report_version": finalized.report_version,
                "reviewer_id": reviewer_id,
            },
        )

        target_status = self._terminal_outcome_for_run(self.repo.get_stages(workflow_run_id))
        self.repo.transition_run_status(workflow_run_id, target_status)
        self.repo.append_event(
            workflow_run_id,
            "run_completed",
            f"Workflow run finished with status '{target_status}' after validated report finalization.",
            payload={"status": target_status, "finalized_report_id": finalized.id},
        )
