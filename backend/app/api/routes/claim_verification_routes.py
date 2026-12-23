"""API Routes for Evidence-Graph-Based Claim Verification & Contradiction Analysis (Phase 6)."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.services.persistence.database import get_db
from backend.app.services.workflow.workflow_locks import (
    ensure_no_active_workflow_lock,
    ensure_no_workflow_lock_for_claim,
    ensure_no_workflow_lock_for_claim_assessment,
    ensure_no_workflow_lock_for_claim_relationship,
    ensure_no_workflow_lock_for_gap,
)
from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository
from backend.app.services.verification.claim_decomposer import ClaimDecompositionAgent
from backend.app.services.verification.graph_traversal_service import EvidenceGraphTraversalService
from backend.app.services.verification.claim_verifier import ClaimVerificationOrchestrator
from backend.app.models.paper import Paper
from backend.app.models.synthesis import CandidateResearchGap
from backend.app.schemas.claim_verification import (
    ClaimVerificationStartRequest,
    ClaimReassessRequest,
    ClaimVerificationReviewRequest,
    EvidenceRelationshipRejectRequest,
    ClaimVerificationRunResponse,
    ResearchClaimResponse,
    ClaimEvidenceRelationshipResponse,
    EvidenceContradictionResponse,
    ClaimVerificationAssessmentResponse,
    ClaimVerificationReviewResponse,
    ClaimWithVerificationResponse,
    ClaimSubgraphResponse,
    ClaimVerificationReportResponse,
    RequestVerificationSummaryResponse,
)

router = APIRouter(prefix="/api", tags=["Claim Verification (Phase 6)"])


def _enrich_relationship(rel, db: Session) -> ClaimEvidenceRelationshipResponse:
    paper = db.get(Paper, rel.paper_id)
    base = ClaimEvidenceRelationshipResponse.model_validate(rel)
    base.paper_title = paper.title if paper else rel.paper_id
    base.paper_doi = paper.doi if paper else None
    base.paper_year = paper.publication_year if paper else None
    return base


def _enrich_contradiction(c, db: Session) -> EvidenceContradictionResponse:
    pa = db.get(Paper, c.publication_a_id)
    pb = db.get(Paper, c.publication_b_id)
    base = EvidenceContradictionResponse.model_validate(c)
    base.publication_a_title = pa.title if pa else c.publication_a_id
    base.publication_b_title = pb.title if pb else c.publication_b_id
    return base


def _build_claim_bundle(claim, db: Session, repo: ClaimVerificationRepository) -> ClaimWithVerificationResponse:
    cur = repo.get_current_assessment(claim.id)
    hist = repo.get_assessment_history(claim.id)
    rels = [_enrich_relationship(r, db) for r in repo.get_relationships_by_claim(claim.id, include_rejected=True)]
    cons = [_enrich_contradiction(c, db) for c in repo.get_contradictions_by_claim(claim.id)]

    def _to_ass_resp(a) -> ClaimVerificationAssessmentResponse:
        resp = ClaimVerificationAssessmentResponse.model_validate(a)
        resp.reviews = [ClaimVerificationReviewResponse.model_validate(rv) for rv in (a.reviews or [])]
        return resp

    return ClaimWithVerificationResponse(
        claim=ResearchClaimResponse.model_validate(claim),
        current_assessment=_to_ass_resp(cur) if cur else None,
        evidence_relationships=rels,
        contradictions=cons,
        assessment_history=[_to_ass_resp(h) for h in hist],
    )


# ==========================================
# 1. Claim Generation & Retrieval
# ==========================================

@router.post(
    "/research-requests/{request_id}/gaps/{gap_id}/claims/generate",
    response_model=List[ResearchClaimResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Decompose a candidate research gap into atomic verifiable claims",
)
def generate_atomic_claims_for_gap(
    request_id: str,
    gap_id: str,
    db: Session = Depends(get_db),
):
    ensure_no_active_workflow_lock(db, request_id)
    gap = db.get(CandidateResearchGap, gap_id)
    if not gap or gap.research_request_id != request_id:
        raise HTTPException(status_code=404, detail=f"Candidate gap '{gap_id}' not found for request '{request_id}'.")
    try:
        claims = ClaimDecompositionAgent(db).decompose_gap(gap_id)
        return [ResearchClaimResponse.model_validate(c) for c in claims]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Claim decomposition failed: {str(e)}")


@router.get(
    "/gaps/{gap_id}/claims",
    response_model=List[ClaimWithVerificationResponse],
    summary="List decomposed atomic claims and verification status for a candidate gap",
)
def list_gap_claims(
    gap_id: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    repo = ClaimVerificationRepository(db)
    claims = repo.get_claims_by_gap(gap_id)[offset : offset + limit]
    return [_build_claim_bundle(c, db, repo) for c in claims]


@router.get(
    "/claims/{claim_id}",
    response_model=ClaimWithVerificationResponse,
    summary="Get full claim details, current assessment, evidence relationships, and history",
)
def get_claim_details(
    claim_id: str,
    db: Session = Depends(get_db),
):
    repo = ClaimVerificationRepository(db)
    claim = repo.get_claim(claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail=f"Claim '{claim_id}' not found.")
    return _build_claim_bundle(claim, db, repo)


# ==========================================
# 2. Verification Runs & Execution
# ==========================================

@router.post(
    "/research-requests/{request_id}/claim-verification/start",
    response_model=ClaimVerificationRunResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start evidence-graph claim verification across all candidate gaps of a research request",
)
def start_request_claim_verification(
    request_id: str,
    payload: Optional[ClaimVerificationStartRequest] = None,
    db: Session = Depends(get_db),
):
    ensure_no_active_workflow_lock(db, request_id)
    cfg = payload or ClaimVerificationStartRequest()
    try:
        run = ClaimVerificationOrchestrator(db).verify_request(
            request_id=request_id,
            initiated_by=cfg.initiated_by,
            max_traversal_depth=cfg.max_traversal_depth,
            use_llm=cfg.use_llm,
            model_version=cfg.model_version,
            prompt_version=cfg.prompt_version,
        )
        return ClaimVerificationRunResponse.model_validate(run)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Claim verification failed: {str(e)}")


@router.post(
    "/gaps/{gap_id}/claim-verification/start",
    response_model=ClaimVerificationRunResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start evidence-graph claim verification for a single candidate gap",
)
def start_gap_claim_verification(
    gap_id: str,
    payload: Optional[ClaimVerificationStartRequest] = None,
    db: Session = Depends(get_db),
):
    ensure_no_workflow_lock_for_gap(db, gap_id)
    cfg = payload or ClaimVerificationStartRequest()
    try:
        run = ClaimVerificationOrchestrator(db).verify_gap(
            gap_id=gap_id,
            initiated_by=cfg.initiated_by,
            max_traversal_depth=cfg.max_traversal_depth,
            use_llm=cfg.use_llm,
            model_version=cfg.model_version,
            prompt_version=cfg.prompt_version,
        )
        return ClaimVerificationRunResponse.model_validate(run)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gap claim verification failed: {str(e)}")


@router.get(
    "/research-requests/{request_id}/claim-verification/runs",
    response_model=List[ClaimVerificationRunResponse],
    summary="List claim verification runs for a research request",
)
def list_verification_runs(
    request_id: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    runs = ClaimVerificationRepository(db).get_runs_by_request(request_id)[offset : offset + limit]
    return [ClaimVerificationRunResponse.model_validate(r) for r in runs]


@router.get(
    "/claim-verification/runs/{run_id}",
    response_model=ClaimVerificationRunResponse,
    summary="Get status and metrics of a claim verification run",
)
def get_verification_run(
    run_id: str,
    db: Session = Depends(get_db),
):
    run = ClaimVerificationRepository(db).get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Verification run '{run_id}' not found.")
    return ClaimVerificationRunResponse.model_validate(run)


# ==========================================
# 3. Evidence Relationships, Graph & Contradictions
# ==========================================

@router.get(
    "/claims/{claim_id}/evidence",
    response_model=List[ClaimEvidenceRelationshipResponse],
    summary="List evidence relationships and source passages mapped to a claim",
)
def get_claim_evidence(
    claim_id: str,
    classification: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    repo = ClaimVerificationRepository(db)
    if not repo.get_claim(claim_id):
        raise HTTPException(status_code=404, detail=f"Claim '{claim_id}' not found.")
    rels = repo.get_relationships_by_claim(claim_id, include_rejected=True)
    if classification:
        rels = [r for r in rels if r.evidence_classification == classification]
    rels = rels[offset : offset + limit]
    return [_enrich_relationship(r, db) for r in rels]


@router.get(
    "/claims/{claim_id}/evidence-graph",
    response_model=ClaimSubgraphResponse,
    summary="Retrieve the claim-specific evidence subgraph from the Phase 3 Evidence Graph",
)
def get_claim_evidence_subgraph(
    claim_id: str,
    db: Session = Depends(get_db),
):
    try:
        subgraph = EvidenceGraphTraversalService(db).get_claim_subgraph(claim_id)
        return ClaimSubgraphResponse(**subgraph)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get(
    "/claims/{claim_id}/contradictions",
    response_model=List[EvidenceContradictionResponse],
    summary="List cross-paper contradiction and divergence records for a claim",
)
def get_claim_contradictions(
    claim_id: str,
    db: Session = Depends(get_db),
):
    repo = ClaimVerificationRepository(db)
    if not repo.get_claim(claim_id):
        raise HTTPException(status_code=404, detail=f"Claim '{claim_id}' not found.")
    cons = repo.get_contradictions_by_claim(claim_id)
    return [_enrich_contradiction(c, db) for c in cons]


# ==========================================
# 4. Assessments, Reassessment, & Human Review
# ==========================================

@router.get(
    "/claims/{claim_id}/verification",
    response_model=ClaimVerificationAssessmentResponse,
    summary="Get the current claim-level verification outcome and explanation",
)
def get_claim_verification(
    claim_id: str,
    db: Session = Depends(get_db),
):
    repo = ClaimVerificationRepository(db)
    ass = repo.get_current_assessment(claim_id)
    if not ass:
        raise HTTPException(status_code=404, detail=f"No verification assessment found for claim '{claim_id}'.")
    resp = ClaimVerificationAssessmentResponse.model_validate(ass)
    resp.reviews = [ClaimVerificationReviewResponse.model_validate(rv) for rv in (ass.reviews or [])]
    return resp


@router.post(
    "/claims/{claim_id}/verification/reassess",
    response_model=ClaimVerificationAssessmentResponse,
    summary="Reassess a claim (preserving prior verification assessments in audit history)",
)
def reassess_claim(
    claim_id: str,
    payload: Optional[ClaimReassessRequest] = None,
    db: Session = Depends(get_db),
):
    ensure_no_workflow_lock_for_claim(db, claim_id)
    cfg = payload or ClaimReassessRequest()
    try:
        ass = ClaimVerificationOrchestrator(db).reassess_claim(
            claim_id=claim_id,
            initiated_by=cfg.initiated_by,
            revised_claim_text=cfg.revised_claim_text,
            revised_claim_type=cfg.revised_claim_type,
            max_traversal_depth=cfg.max_traversal_depth,
        )
        resp = ClaimVerificationAssessmentResponse.model_validate(ass)
        resp.reviews = [ClaimVerificationReviewResponse.model_validate(rv) for rv in (ass.reviews or [])]
        return resp
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.put(
    "/claim-verification/assessments/{assessment_id}/review",
    response_model=ClaimVerificationAssessmentResponse,
    summary="Submit human review decision preserving original automated outcome",
)
def review_claim_assessment(
    assessment_id: str,
    payload: ClaimVerificationReviewRequest,
    db: Session = Depends(get_db),
):
    ensure_no_workflow_lock_for_claim_assessment(db, assessment_id)
    repo = ClaimVerificationRepository(db)
    try:
        if payload.rejected_relationship_id:
            repo.update_relationship_rejection(
                payload.rejected_relationship_id,
                reject=True,
                reviewer_notes=payload.reviewer_comment,
            )
        if payload.revised_claim_text and payload.action == "edit_claim":
            ass = repo.get_assessment(assessment_id)
            if ass:
                claim = repo.get_claim(ass.claim_id)
                if claim:
                    claim.claim_text = payload.revised_claim_text.strip()
                    claim.normalized_claim = ClaimDecompositionAgent(db).normalize_claim_text(claim.claim_text)
                    claim.atomic_claim_description = claim.claim_text
                    claim.version += 1
                    db.flush()

        updated = repo.record_human_review(
            assessment_id=assessment_id,
            reviewer_id=payload.reviewer_id,
            action=payload.action,
            revised_outcome=payload.revised_outcome,
            reviewer_comment=payload.reviewer_comment,
        )
        resp = ClaimVerificationAssessmentResponse.model_validate(updated)
        resp.reviews = [ClaimVerificationReviewResponse.model_validate(rv) for rv in (updated.reviews or [])]
        return resp
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.put(
    "/claim-verification/relationships/{relationship_id}/review",
    response_model=ClaimEvidenceRelationshipResponse,
    summary="Reject or confirm an individual evidence relationship for a claim",
)
def review_evidence_relationship(
    relationship_id: str,
    payload: EvidenceRelationshipRejectRequest,
    db: Session = Depends(get_db),
):
    ensure_no_workflow_lock_for_claim_relationship(db, relationship_id)
    repo = ClaimVerificationRepository(db)
    updated = repo.update_relationship_rejection(
        relationship_id,
        reject=payload.reject,
        reviewer_notes=payload.reviewer_notes,
    )
    if not updated:
        raise HTTPException(status_code=404, detail=f"Evidence relationship '{relationship_id}' not found.")
    return _enrich_relationship(updated, db)


# ==========================================
# 5. Claim Verification Reports (Pre-Phase 7)
# ==========================================

@router.get(
    "/gaps/{gap_id}/claim-verification/report",
    response_model=Optional[ClaimVerificationReportResponse],
    summary="Retrieve the structured claim verification report for a candidate research gap",
)
def get_gap_verification_report(
    gap_id: str,
    db: Session = Depends(get_db),
):
    repo = ClaimVerificationRepository(db)
    report = repo.get_latest_report_by_gap(gap_id)
    if not report:
        return None

    gap = db.get(CandidateResearchGap, gap_id)
    claims = repo.get_claims_by_gap(gap_id)
    resp = ClaimVerificationReportResponse.model_validate(report)
    resp.gap_title = gap.title if gap else None
    resp.gap_description = gap.description if gap else None
    resp.claims = [_build_claim_bundle(c, db, repo) for c in claims]
    return resp


@router.get(
    "/research-requests/{request_id}/claim-verification/report",
    response_model=RequestVerificationSummaryResponse,
    summary="Retrieve request-wide claim verification summary and all gap verification reports",
)
def get_request_verification_report(
    request_id: str,
    db: Session = Depends(get_db),
):
    repo = ClaimVerificationRepository(db)
    gaps = list(
        db.scalars(
            select(CandidateResearchGap).where(CandidateResearchGap.research_request_id == request_id)
        ).all()
    )
    reports = repo.get_latest_reports_by_request(request_id)
    outcome_counts = {
        "supported": 0,
        "contradicted": 0,
        "partially_supported": 0,
        "qualified": 0,
        "insufficient_evidence": 0,
        "conflicting_evidence": 0,
    }
    report_responses: List[ClaimVerificationReportResponse] = []
    total_claims = 0
    total_contradictions = 0

    for rep in reports:
        gap = db.get(CandidateResearchGap, rep.candidate_gap_id)
        claims = repo.get_claims_by_gap(rep.candidate_gap_id)
        r_resp = ClaimVerificationReportResponse.model_validate(rep)
        r_resp.gap_title = gap.title if gap else None
        r_resp.gap_description = gap.description if gap else None
        r_resp.claims = [_build_claim_bundle(c, db, repo) for c in claims]
        report_responses.append(r_resp)

        total_claims += rep.total_claims
        total_contradictions += rep.contradictions_count
        outcome_counts["supported"] += rep.supported_claims
        outcome_counts["contradicted"] += rep.contradicted_claims
        outcome_counts["partially_supported"] += rep.partially_supported_claims
        outcome_counts["qualified"] += rep.qualified_claims
        outcome_counts["insufficient_evidence"] += rep.insufficient_evidence_claims
        outcome_counts["conflicting_evidence"] += rep.conflicting_evidence_claims

    return RequestVerificationSummaryResponse(
        research_request_id=request_id,
        total_gaps=len(gaps),
        verified_gaps=len(report_responses),
        total_claims=total_claims,
        outcome_counts=outcome_counts,
        total_contradictions=total_contradictions,
        reports=report_responses,
    )
