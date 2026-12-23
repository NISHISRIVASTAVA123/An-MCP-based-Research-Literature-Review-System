"""API Routes for Structured Scientific Evidence and Passage Tracking (Phase 2)."""

from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import EvidencePassage, EvidenceRecord, ExtractionRun
from backend.app.models.paper import Paper
from backend.app.schemas.document import DocumentStatusResponse
from backend.app.services.persistence.database import get_db
from backend.app.services.workflow.workflow_locks import (
    ensure_no_workflow_lock_for_paper,
    ensure_no_workflow_lock_for_passage,
)
from backend.app.services.extraction.extraction_service import EvidenceExtractionService
from backend.app.services.persistence.evidence_repository import EvidenceRepository
from backend.app.schemas.evidence import (
    EvidenceRecordResponse,
    EvidencePassageResponse,
    PassageUpdatePayload,
)

router = APIRouter(tags=["Evidence Extraction"])


@router.post(
    "/api/papers/{paper_id}/extract-evidence",
    response_model=EvidenceRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Trigger structured evidence extraction on a paper",
)
async def extract_evidence(
    paper_id: str,
    backend: Optional[str] = Query(None, description="Extractor backend: auto, rule_based, mock"),
    authorize_llm: bool = Query(False, description="Explicit authorization to call external LLM APIs"),
    force_reextract: bool = Query(False, description="Force creation of a new versioned extraction run"),
    db: Session = Depends(get_db),
):
    """Extracts research objective, methodology, datasets, metrics, findings, limitations, and future work."""
    ensure_no_workflow_lock_for_paper(db, paper_id)
    service = EvidenceExtractionService(db)
    try:
        record = await service.extract_paper_evidence(
            paper_id,
            force_backend=backend,
            authorize_llm=authorize_llm,
            force_reextract=force_reextract,
        )
        passages = service.evidence_repo.get_passages_by_paper(paper_id)
        return EvidenceRecordResponse(
            id=record.id,
            paper_id=record.paper_id,
            extraction_run_id=record.extraction_run_id,
            source_scope=record.extraction_run.source_scope if record.extraction_run else "abstract_only",
            extractor_backend=record.extraction_run.extractor_backend if record.extraction_run else "auto",
            research_objective=record.research_objective,
            methodology=record.methodology,
            datasets=record.datasets,
            evaluation_metrics=record.evaluation_metrics,
            findings=record.findings,
            limitations=record.limitations,
            future_work=record.future_work,
            contributions=record.contributions,
            uncertainties=record.uncertainties,
            is_human_edited=record.is_human_edited,
            human_notes=record.human_notes,
            passages=[
                EvidencePassageResponse(
                    id=p.id,
                    paper_id=p.paper_id,
                    category=p.category,
                    statement=p.statement,
                    verbatim_passage=p.verbatim_passage,
                    page_number=p.page_number,
                    section_heading=p.section_heading,
                    char_start=p.char_start,
                    char_end=p.char_end,
                    verification_status=p.verification_status,
                    user_notes=p.user_notes,
                    created_at=p.created_at,
                )
                for p in passages
            ],
            created_at=record.created_at,
            updated_at=record.updated_at,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Evidence extraction failed: {e}")


@router.get(
    "/api/papers/{paper_id}/evidence",
    response_model=Optional[EvidenceRecordResponse],
    summary="Get latest structured scientific evidence for a paper",
)
def get_paper_evidence(
    paper_id: str,
    db: Session = Depends(get_db),
):
    """Retrieves latest structured scientific evidence and linked source passages."""
    repo = EvidenceRepository(db)
    record = repo.get_latest_evidence_by_paper(paper_id)
    if not record:
        return None

    passages = repo.get_passages_by_paper(paper_id)
    return EvidenceRecordResponse(
        id=record.id,
        paper_id=record.paper_id,
        extraction_run_id=record.extraction_run_id,
        source_scope=record.extraction_run.source_scope if record.extraction_run else "abstract_only",
        extractor_backend=record.extraction_run.extractor_backend if record.extraction_run else "auto",
        research_objective=record.research_objective,
        methodology=record.methodology,
        datasets=record.datasets,
        evaluation_metrics=record.evaluation_metrics,
        findings=record.findings,
        limitations=record.limitations,
        future_work=record.future_work,
        contributions=record.contributions,
        uncertainties=record.uncertainties,
        is_human_edited=record.is_human_edited,
        human_notes=record.human_notes,
        passages=[
            EvidencePassageResponse(
                id=p.id,
                paper_id=p.paper_id,
                category=p.category,
                statement=p.statement,
                verbatim_passage=p.verbatim_passage,
                page_number=p.page_number,
                section_heading=p.section_heading,
                char_start=p.char_start,
                char_end=p.char_end,
                verification_status=p.verification_status,
                user_notes=p.user_notes,
                created_at=p.created_at,
            )
            for p in passages
        ],
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@router.get(
    "/api/papers/{paper_id}/evidence-passages",
    response_model=List[EvidencePassageResponse],
    summary="Get verifiable evidence passages for a paper",
)
def get_evidence_passages(
    paper_id: str,
    db: Session = Depends(get_db),
):
    """Retrieves all verbatim evidence passages linking claims to page and section pointers."""
    repo = EvidenceRepository(db)
    passages = repo.get_passages_by_paper(paper_id)
    return [
        EvidencePassageResponse(
            id=p.id,
            paper_id=p.paper_id,
            category=p.category,
            statement=p.statement,
            verbatim_passage=p.verbatim_passage,
            page_number=p.page_number,
            section_heading=p.section_heading,
            char_start=p.char_start,
            char_end=p.char_end,
            verification_status=p.verification_status,
            user_notes=p.user_notes,
            created_at=p.created_at,
        )
        for p in passages
    ]


@router.put(
    "/api/evidence/passages/{passage_id}",
    response_model=EvidencePassageResponse,
    summary="Update or verify an evidence passage",
)
def update_evidence_passage(
    passage_id: str,
    payload: PassageUpdatePayload,
    db: Session = Depends(get_db),
):
    """Allows user to verify, flag, or correct an extracted claim or verbatim passage."""
    ensure_no_workflow_lock_for_passage(db, passage_id)
    repo = EvidenceRepository(db)
    updated = repo.update_passage(
        passage_id=passage_id,
        verification_status=payload.verification_status,
        statement=payload.statement,
        verbatim_passage=payload.verbatim_passage,
        user_notes=payload.user_notes,
    )
    if not updated:
        raise HTTPException(status_code=404, detail=f"Passage {passage_id} not found")

    return EvidencePassageResponse(
        id=updated.id,
        paper_id=updated.paper_id,
        category=updated.category,
        statement=updated.statement,
        verbatim_passage=updated.verbatim_passage,
        page_number=updated.page_number,
        section_heading=updated.section_heading,
        char_start=updated.char_start,
        char_end=updated.char_end,
        verification_status=updated.verification_status,
        user_notes=updated.user_notes,
        created_at=updated.created_at,
    )


@router.get(
    "/api/research-requests/{request_id}/evidence-library",
    summary="Bulk-load latest evidence records, passages, and document statuses for a project",
)
def get_request_evidence_library(
    request_id: str,
    db: Session = Depends(get_db),
):
    """Avoids N+1 per-paper requests in Literature and Evidence workspaces."""
    paper_ids = list(
        db.scalars(select(Paper.id).where(Paper.request_id == request_id)).all()
    )
    if not paper_ids:
        return {"records": [], "document_statuses": {}}

    docs = list(
        db.scalars(
            select(FulltextDocument)
            .where(FulltextDocument.paper_id.in_(paper_ids))
            .order_by(desc(FulltextDocument.retrieved_at))
        ).all()
    )
    doc_statuses: Dict[str, DocumentStatusResponse] = {}
    for d in docs:
        if d.paper_id in doc_statuses:
            continue
        headings = list(dict.fromkeys([s.get("heading") for s in (d.extracted_sections or []) if s.get("heading")]))
        doc_statuses[d.paper_id] = DocumentStatusResponse(
            paper_id=d.paper_id,
            has_document=True,
            document_id=d.id,
            source_type=d.source_type,
            file_size_bytes=d.file_size_bytes,
            page_count=d.page_count,
            extraction_status=d.extraction_status,
            section_headings=headings,
            total_characters_extracted=len(d.raw_text or ""),
        )

    ev_rows = list(
        db.scalars(
            select(EvidenceRecord)
            .where(EvidenceRecord.paper_id.in_(paper_ids), EvidenceRecord.is_current == True)
            .order_by(desc(EvidenceRecord.created_at))
        ).all()
    )
    seen_papers = set()
    latest_records = []
    for rec in ev_rows:
        if rec.paper_id in seen_papers:
            continue
        seen_papers.add(rec.paper_id)
        latest_records.append(rec)

    rec_ids = [r.id for r in latest_records]
    passages_by_rec: Dict[str, List[EvidencePassageResponse]] = {}
    if rec_ids:
        all_passages = list(
            db.scalars(
                select(EvidencePassage).where(EvidencePassage.evidence_record_id.in_(rec_ids))
            ).all()
        )
        for p in all_passages:
            passages_by_rec.setdefault(p.evidence_record_id, []).append(
                EvidencePassageResponse(
                    id=p.id,
                    paper_id=p.paper_id,
                    category=p.category,
                    statement=p.statement,
                    verbatim_passage=p.verbatim_passage,
                    page_number=p.page_number,
                    section_heading=p.section_heading,
                    char_start=p.char_start,
                    char_end=p.char_end,
                    verification_status=p.verification_status,
                    user_notes=p.user_notes,
                    created_at=p.created_at,
                )
            )

    run_ids = [r.extraction_run_id for r in latest_records if r.extraction_run_id]
    runs_by_id: Dict[str, ExtractionRun] = {}
    if run_ids:
        for run in db.scalars(select(ExtractionRun).where(ExtractionRun.id.in_(run_ids))).all():
            runs_by_id[run.id] = run

    records_out = []
    for rec in latest_records:
        run = runs_by_id.get(rec.extraction_run_id)
        records_out.append(
            EvidenceRecordResponse(
                id=rec.id,
                paper_id=rec.paper_id,
                extraction_run_id=rec.extraction_run_id,
                source_scope=run.source_scope if run else "abstract_only",
                extractor_backend=run.extractor_backend if run else "auto",
                research_objective=rec.research_objective,
                methodology=rec.methodology,
                datasets=rec.datasets,
                evaluation_metrics=rec.evaluation_metrics,
                findings=rec.findings,
                limitations=rec.limitations,
                future_work=rec.future_work,
                contributions=rec.contributions,
                uncertainties=rec.uncertainties,
                is_human_edited=rec.is_human_edited,
                human_notes=rec.human_notes,
                passages=passages_by_rec.get(rec.id, []),
                created_at=rec.created_at,
                updated_at=rec.updated_at,
            )
        )

    return {
        "records": records_out,
        "document_statuses": doc_statuses,
    }

