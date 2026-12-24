"""Test helpers for the authoritative workflow/MCP confirmation contracts."""

from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator


def report_confirmation(db, report):
    return {
        "expected_report_version": report.report_version,
        "expected_snapshot_hash": ReportOrchestrator(db).reviewed_revision_hash(report),
        "acknowledged_warnings": report.validations[-1].warnings if report.validations else [],
    }


def claim_stage_for_protocol_test(db, run_id, stage):
    repo = WorkflowRepository(db)
    repo.transition_run_status(run_id, "running")
    assert repo.acquire_worker_lease(run_id, "protocol-test-worker")
    repo.update_stage_status(stage.id, "running", increment_attempt=True)
    return {
        "request_id": repo.get_run(run_id).research_request_id,
        "run_id": run_id,
        "worker_owner": "protocol-test-worker",
        "stage_attempt": stage.attempt_count,
    }
