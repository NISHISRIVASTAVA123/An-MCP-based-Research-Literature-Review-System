"""Workflow Ownership Lock Helpers Across Phase 1-8 REST Routes and Direct MCP Tools."""

from typing import Any, Dict, Optional
from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.models.claim_verification import (
    ClaimEvidenceRelationship,
    ClaimVerificationAssessment,
    ResearchClaim,
)
from backend.app.models.counterevidence import CounterevidenceAssessment
from backend.app.models.evidence import EvidencePassage
from backend.app.models.gap_assessment import ResearchGapAssessment
from backend.app.models.paper import Paper
from backend.app.models.report import ResearchReport
from backend.app.models.screening import ScreeningDecision, ScreeningRun
from backend.app.models.synthesis import CandidateResearchGap
from backend.app.models.workflow import ResearchWorkflowRun
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.workflow.llm_gateway import active_workflow_run_id


def find_blocking_workflow(db: Session, request_id: Optional[str]) -> Optional[ResearchWorkflowRun]:
    """Returns a blocking workflow owning `request_id` unless current context is that exact workflow."""
    if not request_id:
        return None
    blocking = WorkflowRepository(db).get_blocking_run_for_request(request_id)
    if blocking is None:
        return None
    if active_workflow_run_id.get() == blocking.id:
        return None
    return blocking


def _raise_conflict(blocking: ResearchWorkflowRun) -> None:
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=(
            f"Autonomous workflow '{blocking.id}' (status={blocking.status}) owns this research request. "
            f"Use /api/workflows/{blocking.id}/interventions or /api/workflows/{blocking.id}/resume instead."
        ),
    )


def ensure_no_active_workflow_lock(db: Session, request_id: Optional[str]) -> None:
    """Blocks direct manual mutations while an autonomous workflow owns `request_id` (CON-04)."""
    blocking = find_blocking_workflow(db, request_id)
    if blocking is not None:
        _raise_conflict(blocking)


def ensure_no_workflow_lock_for_paper(db: Session, paper_id: str) -> None:
    req_id = db.scalars(select(Paper.request_id).where(Paper.id == paper_id).limit(1)).first()
    ensure_no_active_workflow_lock(db, req_id)


def ensure_no_workflow_lock_for_passage(db: Session, passage_id: str) -> None:
    req_id = db.scalars(
        select(Paper.request_id)
        .join(EvidencePassage, EvidencePassage.paper_id == Paper.id)
        .where(EvidencePassage.id == passage_id)
        .limit(1)
    ).first()
    ensure_no_active_workflow_lock(db, req_id)


def ensure_no_workflow_lock_for_screening_paper(db: Session, paper_id: str) -> None:
    req_id = db.scalars(
        select(ScreeningRun.request_id)
        .join(ScreeningDecision, ScreeningDecision.run_id == ScreeningRun.id)
        .where(ScreeningDecision.paper_id == paper_id)
        .order_by(desc(ScreeningRun.run_number))
        .limit(1)
    ).first()
    if not req_id:
        req_id = db.scalars(select(Paper.request_id).where(Paper.id == paper_id).limit(1)).first()
    ensure_no_active_workflow_lock(db, req_id)


def ensure_no_workflow_lock_for_gap(db: Session, gap_id: str) -> None:
    req_id = db.scalars(
        select(CandidateResearchGap.research_request_id)
        .where(CandidateResearchGap.id == gap_id)
        .limit(1)
    ).first()
    ensure_no_active_workflow_lock(db, req_id)


def ensure_no_workflow_lock_for_ce_assessment(db: Session, assessment_id: str) -> None:
    req_id = db.scalars(
        select(CandidateResearchGap.research_request_id)
        .join(CounterevidenceAssessment, CounterevidenceAssessment.candidate_gap_id == CandidateResearchGap.id)
        .where(CounterevidenceAssessment.id == assessment_id)
        .limit(1)
    ).first()
    ensure_no_active_workflow_lock(db, req_id)


def ensure_no_workflow_lock_for_claim(db: Session, claim_id: str) -> None:
    req_id = db.scalars(
        select(ResearchClaim.research_request_id).where(ResearchClaim.id == claim_id).limit(1)
    ).first()
    ensure_no_active_workflow_lock(db, req_id)


def ensure_no_workflow_lock_for_claim_assessment(db: Session, assessment_id: str) -> None:
    req_id = db.scalars(
        select(ResearchClaim.research_request_id)
        .join(ClaimVerificationAssessment, ClaimVerificationAssessment.claim_id == ResearchClaim.id)
        .where(ClaimVerificationAssessment.id == assessment_id)
        .limit(1)
    ).first()
    ensure_no_active_workflow_lock(db, req_id)


def ensure_no_workflow_lock_for_claim_relationship(db: Session, relationship_id: str) -> None:
    req_id = db.scalars(
        select(ResearchClaim.research_request_id)
        .join(ClaimEvidenceRelationship, ClaimEvidenceRelationship.claim_id == ResearchClaim.id)
        .where(ClaimEvidenceRelationship.id == relationship_id)
        .limit(1)
    ).first()
    ensure_no_active_workflow_lock(db, req_id)


def ensure_no_workflow_lock_for_gap_assessment(db: Session, assessment_id: str) -> None:
    req_id = db.scalars(
        select(ResearchGapAssessment.research_request_id)
        .where(ResearchGapAssessment.id == assessment_id)
        .limit(1)
    ).first()
    ensure_no_active_workflow_lock(db, req_id)


def ensure_no_workflow_lock_for_report(db: Session, report_id: str) -> None:
    req_id = db.scalars(
        select(ResearchReport.research_request_id).where(ResearchReport.id == report_id).limit(1)
    ).first()
    ensure_no_active_workflow_lock(db, req_id)


def check_mcp_mutation_lock(
    db: Session,
    *,
    request_id: Optional[str] = None,
    paper_id: Optional[str] = None,
    gap_id: Optional[str] = None,
    claim_id: Optional[str] = None,
    ce_assessment_id: Optional[str] = None,
    report_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Returns a structured conflict dict if a state-mutating MCP tool is invoked outside active workflow ownership."""
    resolved_req_id = request_id
    if not resolved_req_id and paper_id:
        resolved_req_id = db.scalars(select(Paper.request_id).where(Paper.id == paper_id).limit(1)).first()
    if not resolved_req_id and gap_id:
        resolved_req_id = db.scalars(
            select(CandidateResearchGap.research_request_id).where(CandidateResearchGap.id == gap_id).limit(1)
        ).first()
    if not resolved_req_id and claim_id:
        resolved_req_id = db.scalars(
            select(ResearchClaim.research_request_id).where(ResearchClaim.id == claim_id).limit(1)
        ).first()
    if not resolved_req_id and ce_assessment_id:
        resolved_req_id = db.scalars(
            select(CandidateResearchGap.research_request_id)
            .join(CounterevidenceAssessment, CounterevidenceAssessment.candidate_gap_id == CandidateResearchGap.id)
            .where(CounterevidenceAssessment.id == ce_assessment_id)
            .limit(1)
        ).first()
    if not resolved_req_id and report_id:
        resolved_req_id = db.scalars(
            select(ResearchReport.research_request_id).where(ResearchReport.id == report_id).limit(1)
        ).first()

    blocking = find_blocking_workflow(db, resolved_req_id)
    if blocking is None:
        return None
    return {
        "error": "workflow_lock_conflict",
        "research_request_id": resolved_req_id,
        "workflow_run_id": blocking.id,
        "workflow_status": blocking.status,
        "detail": (
            f"Autonomous workflow '{blocking.id}' (status={blocking.status}) owns request '{resolved_req_id}'. "
            f"Direct state-mutating MCP tool calls outside the active stage context are blocked."
        ),
    }
