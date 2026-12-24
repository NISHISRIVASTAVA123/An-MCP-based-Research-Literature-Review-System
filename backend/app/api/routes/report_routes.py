"""FastAPI REST Endpoints for Phase 8: Research Report Generation, Provenance, Validation & Export."""

import os
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.app.services.persistence.database import get_db
from backend.app.services.workflow.workflow_locks import (
    ensure_no_active_workflow_lock,
    ensure_no_workflow_lock_for_report,
)
from backend.app.services.persistence.report_repository import ReportRepository
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
from backend.app.schemas.report import (
    ReportCreateRequest,
    ReportOutlineUpdateRequest,
    ReportGenerateRequest,
    ReportSectionEditRequest,
    ReportSectionRegenerateRequest,
    ReportReviewRequest,
    ReportStyleChangeRequest,
    ReportExportRequest,
    ReportPrerequisitesResponse,
    ReportOutlineResponse,
    ReportSectionResponse,
    ReportSectionVersionResponse,
    ReportClaimResponse,
    ReportCitationResponse,
    ReportValidationResultResponse,
    ReportExportResponse,
    ReportReviewResponse,
    ResearchReportSummaryResponse,
    ResearchReportDetailResponse,
)

router = APIRouter(prefix="/api", tags=["Research Report Generation (Phase 8)"])


def _serialize_export(exp) -> ReportExportResponse:
    resp = ReportExportResponse.model_validate(exp)
    if exp.status == "completed" and exp.file_path:
        resp.download_url = f"/api/report-exports/{exp.id}/download"
    return resp


def _serialize_report_detail(rep, orch: ReportOrchestrator) -> ResearchReportDetailResponse:
    summary = ResearchReportSummaryResponse.model_validate(rep)
    detail = ResearchReportDetailResponse(
        **summary.model_dump(),
        reviewed_snapshot_hash=orch.reviewed_revision_hash(rep),
        included_sections=rep.included_sections or [],
        keywords=rep.keywords or [],
        author_metadata=rep.author_metadata or {},
        configuration_snapshot=rep.configuration_snapshot or {},
        source_snapshot=rep.source_snapshot or {},
        error_details=rep.error_details,
    )
    if rep.outlines:
        detail.outline = ReportOutlineResponse.model_validate(rep.outlines[-1])
    sec_list: List[ReportSectionResponse] = []
    for s in sorted(rep.sections or [], key=lambda x: x.order_index):
        sr = ReportSectionResponse.model_validate(s)
        sr.rendered_markdown = orch.render_section_markdown(rep, s)
        sr.versions = [ReportSectionVersionResponse.model_validate(v) for v in (s.versions or [])]
        sr.claims = [ReportClaimResponse.model_validate(c) for c in (s.claims or [])]
        sec_list.append(sr)
    detail.sections = sec_list
    detail.citations = [ReportCitationResponse.model_validate(c) for c in (rep.citations or [])]
    if rep.validations:
        detail.latest_validation = ReportValidationResultResponse.model_validate(rep.validations[-1])
    detail.exports = [_serialize_export(e) for e in (rep.exports or [])]
    detail.reviews = [ReportReviewResponse.model_validate(r) for r in (rep.reviews or [])]
    return detail


# ==========================================
# 1. Prerequisites & Report Lifecycle
# ==========================================

@router.get(
    "/research-requests/{request_id}/report-prerequisites",
    response_model=ReportPrerequisitesResponse,
    summary="Inspect Phases 1–7 availability and warnings prior to report generation",
)
def get_report_prerequisites(request_id: str, db: Session = Depends(get_db)):
    try:
        return ReportOrchestrator(db).check_prerequisites(request_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get(
    "/research-requests/{request_id}/report-snapshot",
    summary="Inspect immutable canonical report snapshot, population counts, and readiness",
)
def get_report_snapshot(request_id: str, db: Session = Depends(get_db)):
    try:
        return ReportOrchestrator(db).snapshot_svc.build_snapshot_and_readiness(request_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post(
    "/research-requests/{request_id}/reports",
    response_model=ResearchReportDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new versioned report draft and initial outline",
)
def create_report(
    request_id: str,
    payload: Optional[ReportCreateRequest] = None,
    db: Session = Depends(get_db),
):
    ensure_no_active_workflow_lock(db, request_id)
    cfg = payload or ReportCreateRequest()
    orch = ReportOrchestrator(db)
    try:
        rep = orch.create_report(
            request_id=request_id,
            title=cfg.title,
            subtitle=cfg.subtitle,
            report_scope=cfg.report_scope,
            report_depth=cfg.report_depth,
            citation_style=cfg.citation_style,
            language=cfg.language,
            included_sections=cfg.included_sections,
            author_metadata=cfg.author_metadata,
        )
        return _serialize_report_detail(rep, orch)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get(
    "/research-requests/{request_id}/reports",
    response_model=List[ResearchReportSummaryResponse],
    summary="List versioned research reports for a project (checks upstream staleness)",
)
def list_reports(
    request_id: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    orch = ReportOrchestrator(db)
    orch.check_and_mark_staleness(request_id)
    reps = orch.repo.list_reports(request_id, limit=limit, offset=offset)
    return [ResearchReportSummaryResponse.model_validate(r) for r in reps]


@router.get(
    "/reports/{report_id}",
    response_model=ResearchReportDetailResponse,
    summary="Retrieve full research report including sections, citations, provenance & validations",
)
def get_report(report_id: str, db: Session = Depends(get_db)):
    orch = ReportOrchestrator(db)
    rep = orch.repo.get_report(report_id)
    if not rep:
        raise HTTPException(status_code=404, detail=f"ResearchReport '{report_id}' not found.")
    orch.check_and_mark_staleness(rep.research_request_id)
    db.refresh(rep)
    return _serialize_report_detail(rep, orch)


# ==========================================
# 2. Outline & Complete / Section Generation
# ==========================================

@router.post(
    "/reports/{report_id}/outline/generate",
    response_model=ReportOutlineResponse,
    summary="Regenerate proposed report outline mapped to Phases 1–7 availability",
)
def regenerate_outline(report_id: str, db: Session = Depends(get_db)):
    ensure_no_workflow_lock_for_report(db, report_id)
    try:
        out = ReportOrchestrator(db).generate_outline(report_id)
        return ReportOutlineResponse.model_validate(out)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.put(
    "/reports/{report_id}/outline",
    response_model=ReportOutlineResponse,
    summary="Update and optionally approve a report outline before full writing",
)
def update_outline(report_id: str, payload: ReportOutlineUpdateRequest, db: Session = Depends(get_db)):
    ensure_no_workflow_lock_for_report(db, report_id)
    try:
        out = ReportOrchestrator(db).update_outline(
            report_id=report_id,
            sections_spec=payload.sections_spec,
            approve=payload.approve,
            approved_by=payload.approved_by,
        )
        return ReportOutlineResponse.model_validate(out)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post(
    "/reports/{report_id}/generate",
    response_model=ResearchReportDetailResponse,
    summary="Generate complete academic report sections, citations & quality validation",
)
def generate_complete_report(
    report_id: str,
    payload: Optional[ReportGenerateRequest] = None,
    db: Session = Depends(get_db),
):
    ensure_no_workflow_lock_for_report(db, report_id)
    orch = ReportOrchestrator(db)
    rep = orch.repo.get_report(report_id)
    if not rep:
        raise HTTPException(status_code=404, detail=f"ResearchReport '{report_id}' not found.")
    cfg = payload or ReportGenerateRequest()
    if cfg.report_scope:
        rep.report_scope = cfg.report_scope
        rep.is_partial = cfg.report_scope != "complete_report"
    if cfg.report_depth:
        rep.report_depth = cfg.report_depth
    if cfg.citation_style:
        rep.citation_style = cfg.citation_style
    if cfg.language:
        rep.language = cfg.language
    if cfg.included_sections is not None:
        rep.included_sections = cfg.included_sections
    if cfg.title:
        rep.title = cfg.title
    if cfg.subtitle is not None:
        rep.subtitle = cfg.subtitle
    if cfg.author_metadata is not None:
        rep.author_metadata = cfg.author_metadata
    db.commit()

    rep = orch.generate_complete_report(report_id=report_id, use_llm=cfg.use_llm)
    return _serialize_report_detail(rep, orch)


@router.post(
    "/reports/{report_id}/cancel",
    response_model=ResearchReportSummaryResponse,
    summary="Cancel report generation cleanly preserving completed sections",
)
def cancel_report(report_id: str, db: Session = Depends(get_db)):
    ensure_no_workflow_lock_for_report(db, report_id)
    try:
        rep = ReportOrchestrator(db).cancel_report(report_id)
        return ResearchReportSummaryResponse.model_validate(rep)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ==========================================
# 3. Section Editing, Regeneration & Claim Provenance
# ==========================================

@router.post(
    "/reports/{report_id}/sections/{section_key}/regenerate",
    response_model=ReportSectionResponse,
    summary="Generate or regenerate a single report section preserving prior revisions",
)
def regenerate_section(
    report_id: str,
    section_key: str,
    payload: Optional[ReportSectionRegenerateRequest] = None,
    db: Session = Depends(get_db),
):
    ensure_no_workflow_lock_for_report(db, report_id)
    orch = ReportOrchestrator(db)
    cfg = payload or ReportSectionRegenerateRequest()
    try:
        if cfg.report_depth:
            rep_obj = orch.repo.get_report(report_id)
            if rep_obj:
                rep_obj.report_depth = cfg.report_depth
                db.commit()
        sec = orch.generate_single_section(report_id=report_id, section_key=section_key, use_llm=cfg.use_llm)
        rep = orch.repo.get_report(report_id)
        sr = ReportSectionResponse.model_validate(sec)
        sr.rendered_markdown = orch.render_section_markdown(rep, sec) if rep else sec.content_markdown
        sr.versions = [ReportSectionVersionResponse.model_validate(v) for v in (sec.versions or [])]
        sr.claims = [ReportClaimResponse.model_validate(c) for c in (sec.claims or [])]
        return sr
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.put(
    "/reports/{report_id}/sections/{section_id}",
    response_model=ReportSectionResponse,
    summary="Save user edit on a section preserving previous system/manual versions",
)
def edit_section(
    report_id: str,
    section_id: str,
    payload: ReportSectionEditRequest,
    db: Session = Depends(get_db),
):
    ensure_no_workflow_lock_for_report(db, report_id)
    orch = ReportOrchestrator(db)
    try:
        sec = orch.edit_section(
            report_id=report_id,
            section_id=section_id,
            content_markdown=payload.content_markdown,
            title=payload.title,
            edited_by=payload.edited_by,
            edit_reason=payload.edit_reason,
        )
        rep = orch.repo.get_report(report_id)
        sr = ReportSectionResponse.model_validate(sec)
        sr.rendered_markdown = orch.render_section_markdown(rep, sec) if rep else sec.content_markdown
        sr.versions = [ReportSectionVersionResponse.model_validate(v) for v in (sec.versions or [])]
        sr.claims = [ReportClaimResponse.model_validate(c) for c in (sec.claims or [])]
        return sr
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get(
    "/reports/{report_id}/claims",
    response_model=List[ReportClaimResponse],
    summary="Retrieve all traceable claim-to-evidence provenance entries in a report",
)
def list_report_claims(
    report_id: str,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    rep = ReportRepository(db).get_report(report_id)
    if not rep:
        raise HTTPException(status_code=404, detail=f"ResearchReport '{report_id}' not found.")
    claims = list(rep.claims or [])[offset:offset + limit]
    return [ReportClaimResponse.model_validate(c) for c in claims]


# ==========================================
# 4. Citation Styling, Validation, Review & Finalization
# ==========================================

@router.put(
    "/reports/{report_id}/citation-style",
    response_model=ResearchReportDetailResponse,
    summary="Switch rendered citation style (APA, IEEE, Harvard, Vancouver) without regenerating analysis",
)
def update_citation_style(report_id: str, payload: ReportStyleChangeRequest, db: Session = Depends(get_db)):
    ensure_no_workflow_lock_for_report(db, report_id)
    orch = ReportOrchestrator(db)
    try:
        rep = orch.change_citation_style(report_id, payload.citation_style)
        return _serialize_report_detail(rep, orch)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post(
    "/reports/{report_id}/validate",
    response_model=ReportValidationResultResponse,
    summary="Execute citation integrity, evidence grounding, and 12-dimension quality checks",
)
def validate_report(report_id: str, db: Session = Depends(get_db)):
    ensure_no_workflow_lock_for_report(db, report_id)
    try:
        val = ReportOrchestrator(db).validate_report(report_id)
        return ReportValidationResultResponse.model_validate(val)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post(
    "/reports/{report_id}/finalize",
    response_model=ResearchReportDetailResponse,
    summary="Finalize a validated report (blocked if critical failures or staleness exist)",
)
def finalize_report(
    report_id: str,
    payload: Optional[ReportReviewRequest] = None,
    db: Session = Depends(get_db),
):
    ensure_no_workflow_lock_for_report(db, report_id)
    orch = ReportOrchestrator(db)
    cfg = payload or ReportReviewRequest(action="finalize_report")
    try:
        rep = orch.finalize_report(
            report_id=report_id,
            reviewer_id=cfg.reviewer_id,
            acknowledged_warnings=cfg.acknowledged_warnings,
            comment=cfg.comment,
        )
        return _serialize_report_detail(rep, orch)
    except ValueError as e:
        status_code = 404 if "not found" in str(e).lower() else 422
        raise HTTPException(status_code=status_code, detail=str(e))


# ==========================================
# 5. Multi-Format Export & Safe Binary Download
# ==========================================

@router.post(
    "/reports/{report_id}/export",
    response_model=ReportExportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Export report to PDF, DOCX, Markdown, or HTML preserving structure and citations",
)
def export_report(
    report_id: str,
    payload: Optional[ReportExportRequest] = None,
    db: Session = Depends(get_db),
):
    cfg = payload or ReportExportRequest()
    try:
        exp = ReportOrchestrator(db).export_report(
            report_id=report_id,
            export_format=cfg.export_format,
            citation_style=cfg.citation_style,
        )
        return _serialize_export(exp)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get(
    "/reports/{report_id}/exports",
    response_model=List[ReportExportResponse],
    summary="List export history for a report",
)
def list_exports(report_id: str, db: Session = Depends(get_db)):
    exps = ReportRepository(db).list_exports(report_id)
    return [_serialize_export(e) for e in exps]


@router.get(
    "/report-exports/{export_id}/download",
    summary="Download generated report file safely without exposing server file paths",
)
def download_export(export_id: str, db: Session = Depends(get_db)):
    exp = ReportRepository(db).get_export(export_id)
    if not exp or exp.status != "completed" or not exp.file_path or not os.path.exists(exp.file_path):
        raise HTTPException(status_code=404, detail="Generated export file not available.")
    return FileResponse(
        path=exp.file_path,
        filename=exp.file_name,
        media_type=exp.media_type,
    )
