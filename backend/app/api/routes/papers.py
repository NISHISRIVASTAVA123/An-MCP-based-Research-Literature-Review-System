"""FastAPI routes for Paper exploration, filtering, and inspection."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.services.persistence.database import get_db
from backend.app.services.persistence.repositories import (
    ResearchRequestRepository,
    PaperRepository,
)
from backend.app.schemas.paper import (
    PaperResponse,
    PaperListResponse,
)

router = APIRouter(tags=["Papers"])


def _build_paper_response(p, req=None) -> PaperResponse:
    """Serialize a Paper ORM row with honest timeframe scope annotations."""
    resp = PaperResponse.model_validate(p)
    if req is not None and p.publication_year is not None:
        in_tf = req.start_year <= p.publication_year <= req.end_year
        resp.in_timeframe = in_tf
        if not in_tf:
            resp.publication_scope_note = (
                f"Published in {p.publication_year}, outside requested scope {req.start_year}-{req.end_year}"
            )
    return resp


@router.get("/api/research-requests/{request_id}/papers", response_model=PaperListResponse)
def list_request_papers(
    request_id: str,
    query: Optional[str] = Query(None, description="Search term in title, abstract, or DOI"),
    year_from: Optional[int] = Query(None, description="Minimum publication year"),
    year_to: Optional[int] = Query(None, description="Maximum publication year"),
    publication_year: Optional[int] = Query(None, description="Exact publication year"),
    source_database: Optional[str] = Query(None, description="Filter by source database (openalex, semantic_scholar, crossref, arxiv)"),
    paper_origin: Optional[str] = Query(None, description="Filter by corpus role (initial_search, counterevidence, manual)"),
    screening_decision: Optional[str] = Query(None, description="Filter by latest screening decision (included, excluded, needs_human_review, unscreened)"),
    extraction_status: Optional[str] = Query(None, description="Filter by full-text extraction status (success, partial, scanned_ocr_required, no_access, etc.)"),
    has_abstract_only: Optional[bool] = Query(None, description="Only papers with abstracts"),
    has_pdf_only: Optional[bool] = Query(None, description="Only papers with direct PDF links"),
    sort_by: str = Query("year", description="Field to sort by: year, title, citations, created_at"),
    sort_order: str = Query("desc", description="asc or desc"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    db: Session = Depends(get_db),
):
    """Retrieves normalized academic papers collected for a research review."""
    req_repo = ResearchRequestRepository(db)
    req = req_repo.get_by_id(request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Research request not found.")

    paper_repo = PaperRepository(db)
    papers, total = paper_repo.list_by_request(
        request_id=request_id,
        query=query,
        year_from=year_from,
        year_to=year_to,
        publication_year=publication_year,
        source_database=source_database,
        paper_origin=paper_origin,
        screening_decision=screening_decision,
        extraction_status=extraction_status,
        has_abstract_only=has_abstract_only,
        has_pdf_only=has_pdf_only,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )

    total_pages = (total + page_size - 1) // page_size if total > 0 else 1

    return PaperListResponse(
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        items=[_build_paper_response(p, req) for p in papers],
    )


@router.get("/api/papers/{paper_id}", response_model=PaperResponse)
def get_paper_details(
    paper_id: str,
    db: Session = Depends(get_db),
):
    """Retrieves full normalized metadata and provenance sources for a single paper."""
    paper_repo = PaperRepository(db)
    paper = paper_repo.get_by_id(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found.")
    req = ResearchRequestRepository(db).get_by_id(paper.request_id)
    return _build_paper_response(paper, req)

