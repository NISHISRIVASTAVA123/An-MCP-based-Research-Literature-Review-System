"""Phase 10 FastAPI Routes — Persistent Autonomous MCP Workflow & HITL Control Plane."""

from typing import Any, Dict, List, Optional
import weakref
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from backend.app.core.logging import logger
from backend.app.schemas.workflow import (
    HumanInterventionDiscardRequest,
    HumanInterventionRequest,
    HumanInterventionResponse,
    McpInvocationTraceResponse,
    WorkflowBudgetStatusResponse,
    WorkflowCheckpointDecisionRequest,
    WorkflowCheckpointResponse,
    WorkflowEventResponse,
    WorkflowFinalApprovalRequest,
    WorkflowRunResponse,
    WorkflowStageExecutionResponse,
    WorkflowStartRequest,
)
from backend.app.services.persistence.database import get_db
from backend.app.services.persistence.project_mutation import ProjectMutationConflict
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.workflow.approval_manager import ApprovalManager
from backend.app.services.workflow.budget_manager import BudgetManager
from backend.app.services.workflow.intervention_manager import (
    CrossProjectOwnershipError,
    InterventionManager,
    VersionConflictError,
    WorkflowBoundaryError,
)
from backend.app.services.workflow.pdf_staging import PdfStagingError, stage_pdf_for_workflow_paper
from backend.app.services.document.downloader import MAX_PDF_BYTES
from backend.app.services.workflow.workflow_locks import ensure_no_active_workflow_lock
from backend.app.services.workflow.workflow_orchestrator import WorkflowOrchestrator
from backend.app.services.workflow.workflow_worker import WorkflowWorker

router = APIRouter(prefix="/api", tags=["Autonomous MCP Workflow (Phase 10)"])

_WORKERS_BY_ENGINE: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()


def _get_orchestrator(db: Session) -> WorkflowOrchestrator:
    eng = db.get_bind()
    worker = _WORKERS_BY_ENGINE.get(eng)
    if worker is None:
        worker = WorkflowWorker(bind_engine=eng)
        _WORKERS_BY_ENGINE[eng] = worker
    return WorkflowOrchestrator(db, worker=worker)


def _serialize_run(db: Session, run) -> WorkflowRunResponse:
    bm = BudgetManager(db)
    budget_dict = None
    try:
        budget_dict = WorkflowBudgetStatusResponse(**bm.get_budget_status(run.id))
    except ValueError:
        budget_dict = None

    return WorkflowRunResponse(
        id=run.id,
        research_request_id=run.research_request_id,
        run_number=run.run_number,
        execution_mode=run.execution_mode,
        approval_policy=run.approval_policy,
        status=run.status,
        current_stage_key=run.current_stage_key,
        active_step_id=run.active_step_id,
        configuration_snapshot=run.configuration_snapshot or {},
        checkpoint_policies=run.checkpoint_policies or {},
        recovery_attempt_count=run.recovery_attempt_count,
        worker_owner="leased" if run.worker_owner else None,
        worker_lease_expires_at=run.worker_lease_expires_at,
        started_at=run.started_at,
        paused_at=run.paused_at,
        completed_at=run.completed_at,
        cancelled_at=run.cancelled_at,
        error_message=run.error_message,
        error_details=run.error_details or {},
        created_at=run.created_at,
        updated_at=run.updated_at,
        stages=[WorkflowStageExecutionResponse.model_validate(s) for s in (run.stages or [])],
        checkpoints=[WorkflowCheckpointResponse.model_validate(c) for c in (run.checkpoints or [])],
        budget=budget_dict,
    )


@router.post(
    "/research-requests/{request_id}/workflows",
    response_model=WorkflowRunResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_and_optionally_start_workflow(
    request_id: str,
    payload: WorkflowStartRequest,
    db: Session = Depends(get_db),
):
    orch = _get_orchestrator(db)
    try:
        run = orch.create_workflow_run(
            research_request_id=request_id,
            execution_mode=payload.execution_mode,
            approval_policy=payload.approval_policy,
            checkpoint_policies=payload.checkpoint_policies,
            budget_config=payload.budget.model_dump(),
        )
        if payload.start_immediately:
            run = await orch.start_run(run.id, background=payload.background)
        return _serialize_run(db, run)
    except ValueError as exc:
        msg = str(exc)
        if "already has active workflow run" in msg:
            raise HTTPException(status_code=409, detail=msg)
        if "not found" in msg.lower():
            raise HTTPException(status_code=404, detail=msg)
        raise HTTPException(status_code=400, detail=msg)


@router.get("/research-requests/{request_id}/workflows", response_model=List[WorkflowRunResponse])
def list_request_workflows(request_id: str, db: Session = Depends(get_db)):
    runs = WorkflowRepository(db).list_runs_for_request(request_id)
    return [_serialize_run(db, r) for r in runs]


@router.get("/workflows/{run_id}", response_model=WorkflowRunResponse)
def get_workflow_run(run_id: str, db: Session = Depends(get_db)):
    run = WorkflowRepository(db).get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Workflow run '{run_id}' not found.")
    return _serialize_run(db, run)


@router.post("/workflows/{run_id}/start", response_model=WorkflowRunResponse)
async def start_workflow_run(
    run_id: str,
    background: bool = Query(True),
    db: Session = Depends(get_db),
):
    orch = _get_orchestrator(db)
    try:
        run = await orch.start_run(run_id, background=background)
        return _serialize_run(db, run)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/workflows/{run_id}/pause", response_model=WorkflowRunResponse)
def pause_workflow_run(run_id: str, reason: str = Query("Paused by user"), db: Session = Depends(get_db)):
    orch = _get_orchestrator(db)
    try:
        return _serialize_run(db, orch.pause_run(run_id, reason=reason))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/workflows/{run_id}/resume", response_model=WorkflowRunResponse)
async def resume_workflow_run(
    run_id: str,
    background: bool = Query(True),
    db: Session = Depends(get_db),
):
    orch = _get_orchestrator(db)
    try:
        run = await orch.resume_run(run_id, background=background)
        return _serialize_run(db, run)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/workflows/{run_id}/cancel", response_model=WorkflowRunResponse)
def cancel_workflow_run(run_id: str, reason: str = Query("Cancelled by user"), db: Session = Depends(get_db)):
    orch = _get_orchestrator(db)
    try:
        return _serialize_run(db, orch.cancel_run(run_id, reason=reason))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/workflows/{run_id}/checkpoints/{checkpoint_id}/approve", response_model=WorkflowRunResponse)
async def approve_workflow_checkpoint(
    run_id: str,
    checkpoint_id: str,
    payload: WorkflowCheckpointDecisionRequest,
    auto_resume: bool = Query(True),
    background: bool = Query(True),
    db: Session = Depends(get_db),
):
    orch = _get_orchestrator(db)
    try:
        run = await orch.approve_checkpoint(
            run_id,
            checkpoint_id,
            decision_by=payload.decision_by,
            notes=payload.notes,
            auto_resume=auto_resume,
            background=background,
        )
        return _serialize_run(db, run)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/workflows/{run_id}/checkpoints/{checkpoint_id}/reject", response_model=WorkflowRunResponse)
def reject_workflow_checkpoint(
    run_id: str,
    checkpoint_id: str,
    payload: WorkflowCheckpointDecisionRequest,
    db: Session = Depends(get_db),
):
    orch = _get_orchestrator(db)
    try:
        run = orch.reject_checkpoint(run_id, checkpoint_id, decision_by=payload.decision_by, notes=payload.notes)
        return _serialize_run(db, run)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/workflows/{run_id}/events", response_model=List[WorkflowEventResponse])
def list_workflow_events(
    run_id: str,
    after_seq: int = Query(0, ge=0),
    before_seq: Optional[int] = Query(None, ge=1),
    severity: Optional[str] = Query(None),
    event_type: Optional[str] = Query(None),
    limit: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    if not WorkflowRepository(db).get_run(run_id):
        raise HTTPException(status_code=404, detail=f"Workflow run '{run_id}' not found.")
    events = WorkflowRepository(db).list_events(
        run_id,
        after_seq=after_seq,
        limit=limit,
        before_seq=before_seq,
        severity=severity,
        event_type=event_type,
    )
    return [WorkflowEventResponse.model_validate(e) for e in events]


@router.get("/workflows/{run_id}/budget", response_model=WorkflowBudgetStatusResponse)
def get_workflow_budget(run_id: str, db: Session = Depends(get_db)):
    try:
        return WorkflowBudgetStatusResponse(**BudgetManager(db).get_budget_status(run_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/workflows/{run_id}/mcp-traces", response_model=List[McpInvocationTraceResponse])
def list_workflow_mcp_traces(run_id: str, limit: int = Query(200, ge=1, le=500), db: Session = Depends(get_db)):
    if not WorkflowRepository(db).get_run(run_id):
        raise HTTPException(status_code=404, detail=f"Workflow run '{run_id}' not found.")
    return [McpInvocationTraceResponse.model_validate(t) for t in WorkflowRepository(db).list_mcp_traces(run_id, limit)]


@router.get("/workflows/{run_id}/lineage")
def get_workflow_artifact_lineage(
    run_id: str,
    stage_key: Optional[str] = Query(None),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    repo = WorkflowRepository(db)
    if not repo.get_run(run_id):
        raise HTTPException(status_code=404, detail=f"Workflow run '{run_id}' not found.")
    rows = repo.list_artifact_lineage(run_id, stage_key=stage_key)
    return [
        {
            "id": r.id,
            "stage_key": r.stage_key,
            "artifact_type": r.artifact_type,
            "artifact_id": r.artifact_id,
            "version": r.version,
            "is_current": r.is_current,
            "parent_artifact_ids": r.parent_artifact_ids,
            "superseded_by_id": r.superseded_by_id,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/workflows/{run_id}/interventions/stage-pdf")
async def stage_workflow_pdf_upload(
    run_id: str,
    paper_id: str = Query(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Validates and stages a local browser PDF upload prior to intervention preview/confirm."""
    chunks: List[bytes] = []
    total_bytes = 0
    chunk_size = 1024 * 1024
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > MAX_PDF_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"PDF upload exceeds maximum allowed size ({MAX_PDF_BYTES // (1024 * 1024)} MB).",
            )
        chunks.append(chunk)
    try:
        return stage_pdf_for_workflow_paper(
            db,
            workflow_run_id=run_id,
            paper_id=paper_id,
            filename=file.filename,
            file_bytes=b"".join(chunks),
        )
    except PdfStagingError as exc:
        msg = str(exc)
        code = 403 if "Cross-project" in msg else 404 if "not found" in msg.lower() else 400
        raise HTTPException(status_code=code, detail=msg)


@router.post("/workflows/{run_id}/interventions/preview")
def preview_human_intervention(
    run_id: str,
    payload: HumanInterventionRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    try:
        return InterventionManager(db).validate_and_analyze_impact(
            workflow_run_id=run_id,
            intervention_type=payload.intervention_type,
            target_entity_type=payload.target_entity_type,
            target_entity_id=payload.target_entity_id,
            raw_instruction=payload.raw_instruction,
            structured_payload=payload.structured_payload,
        )
    except CrossProjectOwnershipError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except PdfStagingError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/workflows/{run_id}/interventions", response_model=HumanInterventionResponse)
async def apply_human_intervention(
    run_id: str,
    payload: HumanInterventionRequest,
    background: bool = Query(True),
    db: Session = Depends(get_db),
):
    imgr = InterventionManager(db)
    try:
        rec = imgr.apply_intervention(
            workflow_run_id=run_id,
            intervention_type=payload.intervention_type,
            target_entity_type=payload.target_entity_type,
            target_entity_id=payload.target_entity_id,
            raw_instruction=payload.raw_instruction,
            structured_payload=payload.structured_payload,
            expected_version_token=payload.expected_version_token,
            submitted_by=payload.submitted_by,
        )
    except (VersionConflictError, WorkflowBoundaryError, ProjectMutationConflict) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except CrossProjectOwnershipError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    if rec.status == "rejected":
        raise HTTPException(status_code=400, detail={"errors": rec.validation_errors, "intervention_id": rec.id})

    response = HumanInterventionResponse.model_validate(rec)
    if payload.auto_recompute and rec.impact_analysis.get("affected_stages"):
        orch = _get_orchestrator(db)
        run = WorkflowRepository(db).get_run(run_id)
        if run and run.status in ("paused", "waiting_for_approval", "waiting_for_human_input", "failed", "interrupted_by_restart"):
            try:
                await orch.resume_run(run_id, background=background)
            except ValueError:
                # The committed audit and stale stages remain the recovery
                # boundary if another control request wins or approval is needed.
                logger.info("Workflow %s did not automatically resume after intervention %s.", run_id, rec.id)

    return response


@router.post("/workflows/{run_id}/interventions/discard", response_model=HumanInterventionResponse)
async def discard_human_intervention(
    run_id: str,
    payload: HumanInterventionDiscardRequest,
    background: bool = Query(True),
    db: Session = Depends(get_db),
):
    imgr = InterventionManager(db)
    try:
        rec = imgr.discard_intervention(
            workflow_run_id=run_id,
            raw_instruction=payload.raw_instruction,
            discarded_by=payload.discarded_by,
            reason=payload.reason,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    if payload.auto_resume:
        orch = _get_orchestrator(db)
        run = WorkflowRepository(db).get_run(run_id)
        if run and run.status in ("paused", "waiting_for_human_input"):
            await orch.resume_run(run_id, background=background)
    return HumanInterventionResponse.model_validate(rec)


@router.get("/workflows/{run_id}/interventions", response_model=List[HumanInterventionResponse])
def list_workflow_interventions(run_id: str, db: Session = Depends(get_db)):
    if not WorkflowRepository(db).get_run(run_id):
        raise HTTPException(status_code=404, detail=f"Workflow run '{run_id}' not found.")
    return [HumanInterventionResponse.model_validate(i) for i in WorkflowRepository(db).list_interventions(run_id)]


@router.post("/workflows/{run_id}/reports/{report_id}/finalize")
def finalize_workflow_report(
    run_id: str,
    report_id: str,
    payload: WorkflowFinalApprovalRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    try:
        fin = ApprovalManager(db).finalize_report_with_human_approval(
            workflow_run_id=run_id,
            report_id=report_id,
            reviewer_id=payload.decision_by,
            acknowledged_warnings=payload.acknowledged_warnings,
            comment=payload.notes,
            expected_report_version=payload.expected_report_version,
            expected_snapshot_hash=payload.expected_snapshot_hash,
        )
        run = WorkflowRepository(db).get_run(run_id)
        return {
            "report_id": fin.id,
            "report_version": fin.report_version,
            "status": fin.status,
            "finalized_at": fin.finalized_at,
            "workflow_run_id": run_id,
            "workflow_status": run.status if run else None,
        }
    except ProjectMutationConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
