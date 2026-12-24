"""Approval Policies & Final Human Report Approval Enforcement (Phase 10F / 11R-A)."""

from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.report import ResearchReport
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
from backend.app.services.workflow.artifact_lineage import ArtifactLineageService
from backend.app.services.workflow.workflow_state_machine import RUN_LOCK_STATES, RUN_TERMINAL_STATES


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
        """Executes single authoritative final approval: validates & finalizes report, resolves gate, completes run."""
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

        # Require the exact current report belonging to this workflow context
        if not rep.is_current:
            raise ValueError(
                f"ResearchReport '{report_id}' (v{rep.report_version}) is historical/superseded and cannot be finalized."
            )

        gen_stage = self.repo.get_stage(workflow_run_id, "generate_report")
        if gen_stage and gen_stage.output_artifact_ids:
            if rep.id not in gen_stage.output_artifact_ids:
                raise ValueError(
                    f"ResearchReport '{report_id}' is not the report produced by workflow run '{workflow_run_id}'."
                )

        if expected_report_version is not None and rep.report_version != expected_report_version:
            raise ValueError(
                f"Report version mismatch: expected v{expected_report_version}, got v{rep.report_version}."
            )

        actual_snap_hash = (rep.source_snapshot or {}).get("snapshot_hash")
        if expected_snapshot_hash is not None and actual_snap_hash != expected_snapshot_hash:
            raise ValueError(
                f"Report snapshot mismatch: expected '{expected_snapshot_hash}', got '{actual_snap_hash}'."
            )

        # Must have a pending final_approval_gate checkpoint unless recovering partial completion
        pending_final_cps = [
            cp for cp in self.repo.get_pending_checkpoints(workflow_run_id) if cp.stage_key == "final_approval_gate"
        ]
        if not pending_final_cps and run.status in RUN_TERMINAL_STATES:
            if rep.status == "finalized":
                return rep
            raise ValueError(f"Workflow run '{workflow_run_id}' is already in terminal status '{run.status}'.")

        if not pending_final_cps:
            raise ValueError(
                f"Workflow run '{workflow_run_id}' does not have a pending 'final_approval_gate' approval checkpoint."
            )

        # Guard if report was previously edited / invalidated after generate_report
        rep_orch = ReportOrchestrator(self.db)
        if rep.status == "finalized":
            # Recovery path: report was finalized earlier, checkpoint/workflow completion pending
            self.db.refresh(rep)
            rep_orch.check_and_mark_staleness(rep.research_request_id)
            self.db.refresh(rep)
            if rep.is_stale:
                raise ValueError(
                    f"Finalized ResearchReport '{report_id}' is marked stale after upstream edits and cannot complete approval."
                )
            finalized = rep
        else:
            if run.status not in RUN_LOCK_STATES and run.status != "waiting_for_approval":
                raise ValueError(
                    f"Workflow run '{workflow_run_id}' in status '{run.status}' cannot finalize a draft report."
                )
            finalized = rep_orch.finalize_report(
                report_id=report_id,
                reviewer_id=reviewer_id,
                acknowledged_warnings=acknowledged_warnings,
                comment=comment,
            )

        # Resolve final_approval_gate checkpoint, record lineage, complete final stage & workflow cleanly
        final_stage = self.repo.get_stage(workflow_run_id, "final_approval_gate")
        for cp in pending_final_cps:
            self.repo.resolve_checkpoint(cp.id, "approved", decision_by=reviewer_id, notes=comment)
            if cp.stage_execution_id:
                self.repo.update_stage_status(
                    cp.stage_execution_id,
                    "completed",
                    output_artifact_ids=[finalized.id],
                    output_summary={
                        "finalized_report_id": finalized.id,
                        "report_version": finalized.report_version,
                        "snapshot_hash": (finalized.source_snapshot or {}).get("snapshot_hash"),
                        "approved_by": reviewer_id,
                    },
                )

        if final_stage is not None:
            ArtifactLineageService(self.db).record_stage_outputs(
                workflow_run_id=workflow_run_id,
                research_request_id=run.research_request_id,
                stage=final_stage,
                artifact_ids=[finalized.id],
                input_hash=(finalized.source_snapshot or {}).get("snapshot_hash"),
            )

        self.repo.append_event(
            workflow_run_id,
            "approval_granted",
            f"Human final approval granted for validated report '{finalized.id}' (v{finalized.report_version}) by {reviewer_id}.",
            stage_execution_id=final_stage.id if final_stage else None,
            payload={
                "report_id": finalized.id,
                "report_version": finalized.report_version,
                "reviewer_id": reviewer_id,
            },
        )

        # Transition workflow out of waiting_for_approval into terminal completed state
        if run.status not in RUN_TERMINAL_STATES:
            target_status = self._terminal_outcome_for_run(self.repo.get_stages(workflow_run_id))
            self.repo.transition_run_status(workflow_run_id, target_status, current_stage_key=None)
            self.repo.append_event(
                workflow_run_id,
                "run_completed",
                f"Workflow run finished with status '{target_status}' after validated report finalization.",
                payload={"status": target_status, "finalized_report_id": finalized.id},
            )

        return finalized
