"""API Routes for Coverage-Aware Research-Gap Assessment & Prioritization (Phase 7)."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.services.persistence.database import get_db
from backend.app.services.workflow.workflow_locks import (
    ensure_no_active_workflow_lock,
    ensure_no_workflow_lock_for_gap,
    ensure_no_workflow_lock_for_gap_assessment,
)
from backend.app.services.persistence.gap_assessment_repository import GapAssessmentRepository
from backend.app.services.assessment.coverage_service import LiteratureCoverageService
from backend.app.services.assessment.ranking_and_direction_service import GapAssessmentOrchestrator
from backend.app.models.synthesis import CandidateResearchGap
from backend.app.models.claim_verification import ResearchClaim, ClaimVerificationAssessment
from backend.app.schemas.gap_assessment import (
    CoverageAssessmentStartRequest,
    GapAssessmentStartRequest,
    GapRankingRequest,
    GapAssessmentReviewRequest,
    CoverageDimensionResponse,
    LiteratureCoverageAssessmentResponse,
    GapAssessmentDimensionResponse,
    ResidualResearchGapResponse,
    ResearchDirectionRecommendationResponse,
    GapAssessmentReviewResponse,
    ResearchGapAssessmentResponse,
    ResearchOpportunityRankingResponse,
    Phase7ResultsSummaryResponse,
)

router = APIRouter(prefix="/api", tags=["Coverage-Aware Gap Assessment (Phase 7)"])


def _serialize_coverage(cov) -> LiteratureCoverageAssessmentResponse:
    resp = LiteratureCoverageAssessmentResponse.model_validate(cov)
    resp.dimensions = [CoverageDimensionResponse.model_validate(d) for d in (cov.dimensions or [])]
    return resp


def _serialize_gap_assessment(ass, db: Session) -> ResearchGapAssessmentResponse:
    gap = db.get(CandidateResearchGap, ass.candidate_gap_id)
    resp = ResearchGapAssessmentResponse.model_validate(ass)
    resp.gap_title = gap.title if gap else None
    resp.original_gap_description = gap.description if gap else None
    if ass.coverage_assessment:
        resp.coverage_assessment = _serialize_coverage(ass.coverage_assessment)
    resp.dimensions = [GapAssessmentDimensionResponse.model_validate(d) for d in (ass.dimensions or [])]
    if ass.residual_gaps:
        resp.residual_gap = ResidualResearchGapResponse.model_validate(ass.residual_gaps[-1])
    if ass.recommendations:
        resp.recommendation = ResearchDirectionRecommendationResponse.model_validate(ass.recommendations[-1])
    resp.reviews = [GapAssessmentReviewResponse.model_validate(r) for r in (ass.reviews or [])]
    return resp


def _serialize_ranking(rk, db: Session, repo: GapAssessmentRepository) -> ResearchOpportunityRankingResponse:
    gap = db.get(CandidateResearchGap, rk.candidate_gap_id)
    ass = repo.get_gap_assessment(rk.assessment_id)
    resp = ResearchOpportunityRankingResponse.model_validate(rk)
    resp.gap_title = gap.title if gap else None
    resp.original_description = gap.description if gap else None
    resp.refined_description = ass.residual_gap_description if ass else None
    resp.remaining_uncertainties = (ass.missing_information or []) if ass else []
    if ass and ass.recommendations:
        resp.recommended_direction_summary = ass.recommendations[-1].proposed_methodology
    claims = list(
        db.scalars(select(ResearchClaim).where(ResearchClaim.candidate_gap_id == rk.candidate_gap_id)).all()
    )
    sup_cnt = 0
    con_cnt = 0
    for cl in claims:
        ca = db.scalars(
            select(ClaimVerificationAssessment)
            .where(ClaimVerificationAssessment.claim_id == cl.id, ClaimVerificationAssessment.is_current == True)
            .limit(1)
        ).first()
        if ca:
            sup_cnt += ca.supporting_evidence_count
            con_cnt += ca.contradicting_evidence_count
    resp.supporting_evidence_count = sup_cnt
    resp.contradicting_evidence_count = con_cnt
    return resp


# ==========================================
# 1. Coverage Assessment Endpoints
# ==========================================

@router.post(
    "/research-requests/{request_id}/coverage-assessment/start",
    response_model=LiteratureCoverageAssessmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Run multi-dimensional literature coverage assessment for a research request",
)
def start_request_coverage_assessment(
    request_id: str,
    payload: Optional[CoverageAssessmentStartRequest] = None,
    db: Session = Depends(get_db),
):
    ensure_no_active_workflow_lock(db, request_id)
    cfg = payload or CoverageAssessmentStartRequest()
    try:
        cov = LiteratureCoverageService(db).assess_coverage(
            request_id=request_id,
            candidate_gap_id=None,
            methodology_version=cfg.methodology_version,
            include_counterevidence=cfg.include_counterevidence,
            include_claim_verification=cfg.include_claim_verification,
            persist=True,
        )
        return _serialize_coverage(cov)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post(
    "/gaps/{gap_id}/coverage-assessment/start",
    response_model=LiteratureCoverageAssessmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Run literature coverage assessment scoped to a candidate research gap",
)
def start_gap_coverage_assessment(
    gap_id: str,
    payload: Optional[CoverageAssessmentStartRequest] = None,
    db: Session = Depends(get_db),
):
    ensure_no_workflow_lock_for_gap(db, gap_id)
    gap = db.get(CandidateResearchGap, gap_id)
    if not gap:
        raise HTTPException(status_code=404, detail=f"CandidateResearchGap '{gap_id}' not found.")
    cfg = payload or CoverageAssessmentStartRequest()
    cov = LiteratureCoverageService(db).assess_coverage(
        request_id=gap.research_request_id,
        candidate_gap_id=gap.id,
        methodology_version=cfg.methodology_version,
        include_counterevidence=cfg.include_counterevidence,
        include_claim_verification=cfg.include_claim_verification,
        persist=True,
    )
    return _serialize_coverage(cov)


@router.get(
    "/research-requests/{request_id}/coverage-assessments",
    response_model=List[LiteratureCoverageAssessmentResponse],
    summary="List coverage assessments for a research request",
)
def list_coverage_assessments(
    request_id: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    items = GapAssessmentRepository(db).list_coverage_assessments_by_request(request_id)[offset : offset + limit]
    return [_serialize_coverage(c) for c in items]


@router.get(
    "/coverage-assessments/{assessment_id}",
    response_model=LiteratureCoverageAssessmentResponse,
    summary="Get a specific LiteratureCoverageAssessment by ID",
)
def get_coverage_assessment(
    assessment_id: str,
    db: Session = Depends(get_db),
):
    cov = GapAssessmentRepository(db).get_coverage_assessment(assessment_id)
    if not cov:
        raise HTTPException(status_code=404, detail=f"Coverage assessment '{assessment_id}' not found.")
    return _serialize_coverage(cov)


@router.get(
    "/gaps/{gap_id}/coverage-assessment",
    response_model=LiteratureCoverageAssessmentResponse,
    summary="Get the latest LiteratureCoverageAssessment for a candidate gap",
)
def get_gap_coverage_assessment(
    gap_id: str,
    db: Session = Depends(get_db),
):
    cov = GapAssessmentRepository(db).get_current_coverage_for_gap(gap_id)
    if not cov:
        raise HTTPException(status_code=404, detail=f"No coverage assessment found for gap '{gap_id}'.")
    return _serialize_coverage(cov)


# ==========================================
# 2. Research-Gap Assessment & Reassessment
# ==========================================

@router.post(
    "/research-requests/{request_id}/gap-assessment/start",
    response_model=List[ResearchGapAssessmentResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Assess all candidate research gaps in a request integrating Phases 1–6",
)
def start_request_gap_assessment(
    request_id: str,
    payload: Optional[GapAssessmentStartRequest] = None,
    db: Session = Depends(get_db),
):
    ensure_no_active_workflow_lock(db, request_id)
    cfg = payload or GapAssessmentStartRequest()
    try:
        items = GapAssessmentOrchestrator(db).assess_request(
            request_id=request_id,
            use_llm=cfg.use_llm,
            generate_directions=cfg.generate_directions,
            reassess_coverage=cfg.reassess_coverage,
        )
        return [_serialize_gap_assessment(a, db) for a in items]
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gap assessment failed: {str(e)}")


@router.post(
    "/gaps/{gap_id}/gap-assessment/start",
    response_model=ResearchGapAssessmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Run coverage-aware assessment for a single candidate gap",
)
def start_single_gap_assessment(
    gap_id: str,
    payload: Optional[GapAssessmentStartRequest] = None,
    db: Session = Depends(get_db),
):
    ensure_no_workflow_lock_for_gap(db, gap_id)
    cfg = payload or GapAssessmentStartRequest()
    try:
        ass = GapAssessmentOrchestrator(db).assess_single_gap(
            gap_id=gap_id,
            use_llm=cfg.use_llm,
            generate_directions=cfg.generate_directions,
            reassess_coverage=cfg.reassess_coverage,
        )
        return _serialize_gap_assessment(ass, db)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gap assessment failed: {str(e)}")


@router.get(
    "/research-requests/{request_id}/gap-assessments",
    response_model=List[ResearchGapAssessmentResponse],
    summary="List current coverage-aware gap assessments (auto-checking upstream staleness)",
)
def list_gap_assessments(
    request_id: str,
    classification: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    GapAssessmentOrchestrator(db).check_and_mark_staleness(request_id)
    items = GapAssessmentRepository(db).get_current_assessments_by_request(request_id)
    if classification:
        items = [a for a in items if a.final_classification == classification]
    items = items[offset : offset + limit]
    return [_serialize_gap_assessment(a, db) for a in items]


@router.get(
    "/gaps/{gap_id}/assessment",
    response_model=ResearchGapAssessmentResponse,
    summary="Get the current coverage-aware assessment for a candidate gap",
)
def get_gap_assessment(
    gap_id: str,
    db: Session = Depends(get_db),
):
    repo = GapAssessmentRepository(db)
    ass = repo.get_current_gap_assessment(gap_id)
    if not ass:
        raise HTTPException(status_code=404, detail=f"No Phase 7 assessment found for gap '{gap_id}'.")
    GapAssessmentOrchestrator(db).check_and_mark_staleness(ass.research_request_id)
    ass = repo.get_current_gap_assessment(gap_id)
    return _serialize_gap_assessment(ass, db)


@router.post(
    "/gaps/{gap_id}/assessment/reassess",
    response_model=ResearchGapAssessmentResponse,
    summary="Reassess a candidate gap cleanly while preserving assessment & review history",
)
def reassess_gap(
    gap_id: str,
    payload: Optional[GapAssessmentStartRequest] = None,
    db: Session = Depends(get_db),
):
    ensure_no_workflow_lock_for_gap(db, gap_id)
    cfg = payload or GapAssessmentStartRequest()
    try:
        ass = GapAssessmentOrchestrator(db).assess_single_gap(
            gap_id=gap_id,
            use_llm=cfg.use_llm,
            generate_directions=cfg.generate_directions,
            reassess_coverage=True,
        )
        return _serialize_gap_assessment(ass, db)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ==========================================
# 3. Residual Gaps, Rankings & Directions
# ==========================================

@router.get(
    "/gaps/{gap_id}/residual-gap",
    response_model=ResidualResearchGapResponse,
    summary="Retrieve refined residual research gap distinguishing addressed vs unexplored components",
)
def get_residual_gap(
    gap_id: str,
    db: Session = Depends(get_db),
):
    res = GapAssessmentRepository(db).get_latest_residual_gap(gap_id)
    if not res:
        raise HTTPException(status_code=404, detail=f"No residual research gap found for gap '{gap_id}'.")
    return ResidualResearchGapResponse.model_validate(res)


@router.get(
    "/research-requests/{request_id}/residual-gaps",
    response_model=List[ResidualResearchGapResponse],
    summary="List all current residual research gaps for a research request",
)
def list_residual_gaps(
    request_id: str,
    db: Session = Depends(get_db),
):
    items = GapAssessmentRepository(db).get_current_residual_gaps_by_request(request_id)
    return [ResidualResearchGapResponse.model_validate(r) for r in items]


@router.post(
    "/research-requests/{request_id}/gap-ranking/generate",
    response_model=List[ResearchOpportunityRankingResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Generate versioned prioritization rankings across assessed gaps",
)
def generate_gap_ranking(
    request_id: str,
    payload: Optional[GapRankingRequest] = None,
    db: Session = Depends(get_db),
):
    ensure_no_active_workflow_lock(db, request_id)
    cfg = payload or GapRankingRequest()
    repo = GapAssessmentRepository(db)
    rankings = GapAssessmentOrchestrator(db).generate_rankings(
        request_id=request_id,
        sort_by=cfg.sort_by,
        ranking_methodology_version=cfg.ranking_methodology_version,
    )
    return [_serialize_ranking(r, db, repo) for r in rankings]


@router.get(
    "/research-requests/{request_id}/gap-ranking",
    response_model=List[ResearchOpportunityRankingResponse],
    summary="Retrieve ranked candidate research opportunities (with optional dynamic sort dimension)",
)
def get_gap_ranking(
    request_id: str,
    sort_by: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    repo = GapAssessmentRepository(db)
    if sort_by:
        rankings = GapAssessmentOrchestrator(db).generate_rankings(request_id=request_id, sort_by=sort_by)
    else:
        rankings = repo.get_current_rankings(request_id)
    return [_serialize_ranking(r, db, repo) for r in rankings]


@router.get(
    "/gaps/{gap_id}/research-direction",
    response_model=ResearchDirectionRecommendationResponse,
    summary="Retrieve actionable research direction recommendations for a candidate gap",
)
def get_research_direction(
    gap_id: str,
    db: Session = Depends(get_db),
):
    rec = GapAssessmentRepository(db).get_latest_recommendation(gap_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"No research direction generated for gap '{gap_id}'.")
    return ResearchDirectionRecommendationResponse.model_validate(rec)


@router.post(
    "/gaps/{gap_id}/research-direction/generate",
    response_model=ResearchDirectionRecommendationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate evidence-grounded research direction recommendations",
)
def generate_research_direction(
    gap_id: str,
    use_llm: bool = Query(False),
    db: Session = Depends(get_db),
):
    ensure_no_workflow_lock_for_gap(db, gap_id)
    try:
        rec = GapAssessmentOrchestrator(db).generate_research_direction(gap_id=gap_id, use_llm=use_llm)
        return ResearchDirectionRecommendationResponse.model_validate(rec)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ==========================================
# 4. Human Review & Request Results Summary
# ==========================================

@router.put(
    "/gap-assessments/{assessment_id}/review",
    response_model=ResearchGapAssessmentResponse,
    summary="Submit human review decision preserving original automated classification & history",
)
def review_gap_assessment(
    assessment_id: str,
    payload: GapAssessmentReviewRequest,
    db: Session = Depends(get_db),
):
    ensure_no_workflow_lock_for_gap_assessment(db, assessment_id)
    repo = GapAssessmentRepository(db)
    try:
        updated = repo.record_human_review(
            assessment_id=assessment_id,
            reviewer_id=payload.reviewer_id,
            action=payload.action,
            revised_classification=payload.revised_classification,
            revised_description=payload.revised_description,
            reviewer_comment=payload.reviewer_comment,
        )
        # Re-run ranking cleanly when classification was manually adjusted
        if payload.action in ("reclassify", "reject_unsupported"):
            GapAssessmentOrchestrator(db).generate_rankings(updated.research_request_id)
        return _serialize_gap_assessment(updated, db)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get(
    "/research-requests/{request_id}/phase7-results",
    response_model=Phase7ResultsSummaryResponse,
    summary="Retrieve complete Phase 7 coverage-aware assessment overview, classifications, and rankings",
)
def get_phase7_results(
    request_id: str,
    db: Session = Depends(get_db),
):
    orch = GapAssessmentOrchestrator(db)
    orch.check_and_mark_staleness(request_id)
    repo = GapAssessmentRepository(db)

    all_gaps = list(
        db.scalars(
            select(CandidateResearchGap).where(CandidateResearchGap.research_request_id == request_id)
        ).all()
    )
    req_cov = repo.get_current_coverage_for_request(request_id)
    assessments = repo.get_current_assessments_by_request(request_id)
    rankings = repo.get_current_rankings(request_id)

    class_counts: dict = {}
    cov_counts: dict = {}
    stale_cnt = 0
    for a in assessments:
        class_counts[a.final_classification] = class_counts.get(a.final_classification, 0) + 1
        if a.coverage_assessment:
            cs = a.coverage_assessment.coverage_status
            cov_counts[cs] = cov_counts.get(cs, 0) + 1
        if a.is_stale:
            stale_cnt += 1

    return Phase7ResultsSummaryResponse(
        research_request_id=request_id,
        total_candidate_gaps=len(all_gaps),
        assessed_gaps_count=len(assessments),
        unassessed_gaps_count=max(0, len(all_gaps) - len(assessments)),
        stale_assessments_count=stale_cnt,
        classification_counts=class_counts,
        coverage_counts=cov_counts,
        request_coverage=_serialize_coverage(req_cov) if req_cov else None,
        assessments=[_serialize_gap_assessment(a, db) for a in assessments],
        rankings=[_serialize_ranking(r, db, repo) for r in rankings],
    )
