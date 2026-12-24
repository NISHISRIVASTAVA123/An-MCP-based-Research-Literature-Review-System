"""FastAPI routes for Research Requests."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models.paper import Paper
from backend.app.models.screening import ScreeningRun, ScreeningDecision
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import EvidenceRecord, EvidencePassage
from backend.app.models.graph import GraphNode, GraphEdge
from backend.app.models.synthesis import CandidateResearchGap
from backend.app.models.claim_verification import ResearchClaim
from backend.app.models.gap_assessment import ResearchGapAssessment
from backend.app.models.report import ResearchReport
from backend.app.services.persistence.database import get_db
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.workflow.workflow_locks import ensure_no_active_workflow_lock
from backend.app.services.persistence.repositories import (
    ResearchRequestRepository,
    PaperRepository,
)
from backend.app.schemas.research import (
    ResearchRequestCreate,
    ResearchRequestUpdate,
    ResearchRequestResponse,
    ResearchRequestSummary,
    ResearchRequestSummaryMetrics,
    ResearchQuestionResponse,
)

router = APIRouter(prefix="/api/research-requests", tags=["Research Requests"])


@router.post("", response_model=ResearchRequestResponse, status_code=status.HTTP_201_CREATED)
def create_research_request(
    payload: ResearchRequestCreate,
    db: Session = Depends(get_db),
):
    """Creates a new research review request with validated questions and scope."""
    repo = ResearchRequestRepository(db)
    request_data = payload.model_dump(exclude={"research_questions"})
    questions = payload.research_questions

    created = repo.create(request_data, questions)
    return created


@router.get("", response_model=List[ResearchRequestSummary])
def list_research_requests(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    """Lists saved research requests with summary statistics."""
    repo = ResearchRequestRepository(db)
    paper_repo = PaperRepository(db)
    wf_repo = WorkflowRepository(db)
    requests = repo.list(skip=skip, limit=limit)

    summaries = []
    for req in requests:
        paper_count = paper_repo.get_count_by_request(req.id)
        init_count = int(
            db.scalar(
                select(func.count(Paper.id)).where(
                    Paper.request_id == req.id,
                    Paper.paper_origin != "counterevidence",
                )
            )
            or 0
        )
        ce_count = max(0, paper_count - init_count)
        latest_wf = wf_repo.get_latest_run_for_request(req.id)
        has_rep = bool(
            db.scalars(
                select(ResearchReport.id).where(ResearchReport.research_request_id == req.id).limit(1)
            ).first()
        )
        summaries.append(
            ResearchRequestSummary(
                id=req.id,
                topic=req.topic,
                objective=req.objective,
                domain=req.domain,
                start_year=req.start_year,
                end_year=req.end_year,
                max_papers=req.max_papers,
                created_at=req.created_at,
                updated_at=req.updated_at,
                total_papers=paper_count,
                initial_papers_count=init_count,
                counterevidence_papers_count=ce_count,
                total_questions=len(req.questions),
                has_strategy=req.strategy is not None,
                latest_workflow_id=latest_wf.id if latest_wf else None,
                latest_workflow_status=latest_wf.status if latest_wf else None,
                latest_execution_mode=latest_wf.execution_mode if latest_wf else None,
                latest_stage_key=latest_wf.current_stage_key if latest_wf else None,
                has_report=has_rep,
            )
        )
    return summaries


@router.get("/{request_id}", response_model=ResearchRequestResponse)
def get_research_request(
    request_id: str,
    db: Session = Depends(get_db),
):
    """Retrieves a specific research request by ID."""
    repo = ResearchRequestRepository(db)
    paper_repo = PaperRepository(db)
    req = repo.get_by_id(request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Research request not found.")

    paper_count = paper_repo.get_count_by_request(req.id)

    response = ResearchRequestResponse.model_validate(req)
    response.has_strategy = req.strategy is not None
    response.has_retrieved_papers = paper_count > 0
    response.total_papers_count = paper_count
    return response


@router.get("/{request_id}/summary-metrics", response_model=ResearchRequestSummaryMetrics)
def get_research_request_summary_metrics(
    request_id: str,
    db: Session = Depends(get_db),
):
    """Returns authoritative SQL aggregate counts for overview dashboards without pagination truncation."""
    req = ResearchRequestRepository(db).get_by_id(request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Research request not found.")

    total_papers = int(
        db.scalar(select(func.count(Paper.id)).where(Paper.request_id == request_id)) or 0
    )
    ce_papers = int(
        db.scalar(
            select(func.count(Paper.id)).where(
                Paper.request_id == request_id,
                Paper.paper_origin == "counterevidence",
            )
        )
        or 0
    )
    manual_papers = int(
        db.scalar(
            select(func.count(Paper.id)).where(
                Paper.request_id == request_id,
                Paper.paper_origin == "manual",
            )
        )
        or 0
    )
    initial_papers = max(0, total_papers - ce_papers - manual_papers)

    latest_sr_id = db.scalar(
        select(ScreeningRun.id)
        .where(ScreeningRun.request_id == request_id)
        .order_by(ScreeningRun.run_number.desc(), ScreeningRun.executed_at.desc())
        .limit(1)
    )
    included_papers = 0
    excluded_papers = 0
    needs_review_papers = 0
    if latest_sr_id:
        included_papers = int(
            db.scalar(
                select(func.count(ScreeningDecision.id)).where(
                    ScreeningDecision.run_id == latest_sr_id,
                    ScreeningDecision.decision == "included",
                )
            )
            or 0
        )
        excluded_papers = int(
            db.scalar(
                select(func.count(ScreeningDecision.id)).where(
                    ScreeningDecision.run_id == latest_sr_id,
                    ScreeningDecision.decision == "excluded",
                )
            )
            or 0
        )
        needs_review_papers = int(
            db.scalar(
                select(func.count(ScreeningDecision.id)).where(
                    ScreeningDecision.run_id == latest_sr_id,
                    ScreeningDecision.decision == "needs_human_review",
                )
            )
            or 0
        )
    unscreened_papers = max(0, total_papers - included_papers - excluded_papers - needs_review_papers)

    fulltext_documents = int(
        db.scalar(
            select(func.count(FulltextDocument.id))
            .join(Paper, FulltextDocument.paper_id == Paper.id)
            .where(Paper.request_id == request_id)
        )
        or 0
    )
    extracted_evidence_records = int(
        db.scalar(
            select(func.count(EvidenceRecord.id))
            .join(Paper, EvidenceRecord.paper_id == Paper.id)
            .where(Paper.request_id == request_id)
        )
        or 0
    )
    evidence_passages = int(
        db.scalar(
            select(func.count(EvidencePassage.id))
            .join(EvidenceRecord, EvidencePassage.evidence_record_id == EvidenceRecord.id)
            .join(Paper, EvidenceRecord.paper_id == Paper.id)
            .where(Paper.request_id == request_id)
        )
        or 0
    )
    graph_nodes = int(
        db.scalar(
            select(func.count(GraphNode.id)).where(
                GraphNode.request_id == request_id,
                GraphNode.is_active.is_(True),
            )
        )
        or 0
    )
    graph_edges = int(
        db.scalar(select(func.count(GraphEdge.id)).where(GraphEdge.request_id == request_id))
        or 0
    )
    candidate_gaps = int(
        db.scalar(
            select(func.count(CandidateResearchGap.id)).where(
                CandidateResearchGap.research_request_id == request_id
            )
        )
        or 0
    )
    assessed_gaps = int(
        db.scalar(
            select(func.count(ResearchGapAssessment.id)).where(
                ResearchGapAssessment.research_request_id == request_id,
                ResearchGapAssessment.is_current.is_(True),
            )
        )
        or 0
    )
    claims_count = int(
        db.scalar(
            select(func.count(ResearchClaim.id)).where(
                ResearchClaim.research_request_id == request_id
            )
        )
        or 0
    )
    current_reports_count = int(
        db.scalar(
            select(func.count(ResearchReport.id)).where(
                ResearchReport.research_request_id == request_id,
                ResearchReport.is_current.is_(True),
            )
        )
        or 0
    )

    return ResearchRequestSummaryMetrics(
        request_id=request_id,
        total_canonical_papers=total_papers,
        initial_retrieval_papers=initial_papers,
        counterevidence_papers=ce_papers,
        manual_papers=manual_papers,
        included_papers=included_papers,
        excluded_papers=excluded_papers,
        needs_review_papers=needs_review_papers,
        unscreened_papers=unscreened_papers,
        fulltext_documents=fulltext_documents,
        extracted_evidence_records=extracted_evidence_records,
        evidence_passages=evidence_passages,
        graph_nodes=graph_nodes,
        graph_edges=graph_edges,
        candidate_gaps=candidate_gaps,
        assessed_gaps=assessed_gaps,
        claims_count=claims_count,
        current_reports_count=current_reports_count,
    )


@router.put("/{request_id}", response_model=ResearchRequestResponse)
def update_research_request(
    request_id: str,
    payload: ResearchRequestUpdate,
    db: Session = Depends(get_db),
):
    """Updates an existing research request."""
    ensure_no_active_workflow_lock(db, request_id)
    repo = ResearchRequestRepository(db)
    paper_repo = PaperRepository(db)

    update_dict = payload.model_dump(exclude_unset=True, exclude={"research_questions"})
    questions = payload.research_questions

    updated = repo.update(request_id, update_dict, questions)
    if not updated:
        raise HTTPException(status_code=404, detail="Research request not found.")

    paper_count = paper_repo.get_count_by_request(updated.id)
    res = ResearchRequestResponse.model_validate(updated)
    res.has_strategy = updated.strategy is not None
    res.has_retrieved_papers = paper_count > 0
    res.total_papers_count = paper_count
    return res


@router.delete("/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_research_request(
    request_id: str,
    db: Session = Depends(get_db),
):
    """Deletes a research request and all related strategies, queries, and papers."""
    ensure_no_active_workflow_lock(db, request_id)
    repo = ResearchRequestRepository(db)
    success = repo.delete(request_id)
    if not success:
        raise HTTPException(status_code=404, detail="Research request not found.")
    return None

