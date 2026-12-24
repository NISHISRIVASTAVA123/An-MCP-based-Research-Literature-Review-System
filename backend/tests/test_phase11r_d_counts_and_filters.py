"""Regression tests for Milestone 11R-D authoritative corpus summary counts and pre-pagination filters."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.models.base import Base
from backend.app.models.paper import Paper, PaperSource
from backend.app.models.research_request import ResearchRequest
from backend.app.models.screening import ScreeningRun, ScreeningDecision
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import ExtractionRun, EvidenceRecord, EvidencePassage
from backend.app.services.persistence.database import get_db


@pytest.fixture()
def isolated_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestingSession() as db:
        req = ResearchRequest(
            id="req-large-1",
            topic="Large Scale Clinical Benchmark Review",
            objective="Validate summary counts and backend pre-pagination filters above 100 papers.",
            domain="Healthcare & Clinical AI",
            start_year=2018,
            end_year=2026,
            max_papers=150,
            citation_style="APA",
        )
        db.add(req)

        sr = ScreeningRun(
            id="sr-1",
            request_id=req.id,
            run_number=1,
            criteria_snapshot={},
            total_papers=113,
            included_count=60,
            excluded_count=45,
            review_needed_count=8,
        )
        db.add(sr)

        # Create 105 initial_search papers + 8 counterevidence papers = 113 total (>100)
        for idx in range(105):
            pid = f"p-init-{idx:03d}"
            year = 2024 if idx < 50 else 2021
            p = Paper(
                id=pid,
                request_id=req.id,
                title=f"Clinical Model Study {idx:03d}",
                normalized_title=f"clinical model study {idx:03d}",
                authors=["Dr. Author"],
                publication_year=year,
                has_abstract=True,
                has_pdf=(idx % 2 == 0),
                paper_origin="initial_search",
            )
            db.add(p)
            db.add(
                PaperSource(
                    paper_id=pid,
                    source_database="openalex" if idx % 2 == 0 else "arxiv",
                    external_source_id=pid,
                )
            )
            db.add(
                ScreeningDecision(
                    run_id=sr.id,
                    paper_id=pid,
                    decision="included" if idx < 60 else "excluded",
                    reason="Automated criterion check",
                )
            )
            if idx < 10:
                doc = FulltextDocument(
                    id=f"doc-{idx:03d}",
                    paper_id=pid,
                    source_type="arxiv_direct",
                    extraction_status="success",
                    page_count=8,
                )
                db.add(doc)
                ext_run = ExtractionRun(
                    id=f"ext-{idx:03d}",
                    paper_id=pid,
                    document_id=doc.id,
                    source_scope="full_text",
                    extractor_backend="rule_based",
                )
                db.add(ext_run)
                ev = EvidenceRecord(
                    id=f"ev-{idx:03d}",
                    paper_id=pid,
                    extraction_run_id=ext_run.id,
                )
                db.add(ev)
                db.add(
                    EvidencePassage(
                        id=f"pas-{idx:03d}",
                        evidence_record_id=ev.id,
                        paper_id=pid,
                        category="finding",
                        statement=f"Empirical finding {idx}",
                    )
                )

        for cidx in range(8):
            pid = f"p-ce-{cidx:03d}"
            db.add(
                Paper(
                    id=pid,
                    request_id=req.id,
                    title=f"Counterevidence Study {cidx}",
                    normalized_title=f"counterevidence study {cidx}",
                    authors=["Dr. Challenger"],
                    publication_year=2025,
                    has_abstract=True,
                    paper_origin="counterevidence",
                )
            )
            db.add(
                ScreeningDecision(
                    run_id=sr.id,
                    paper_id=pid,
                    decision="needs_human_review",
                    reason="Counterevidence candidate",
                )
            )
        db.commit()

    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


def test_def_11_12_summary_metrics_above_100_papers(isolated_client):
    res = isolated_client.get("/api/research-requests/req-large-1/summary-metrics")
    assert res.status_code == 200
    data = res.json()
    assert data["total_canonical_papers"] == 113
    assert data["initial_retrieval_papers"] == 105
    assert data["counterevidence_papers"] == 8
    assert data["included_papers"] == 60
    assert data["excluded_papers"] == 45
    assert data["needs_review_papers"] == 8
    assert data["fulltext_documents"] == 10
    assert data["extracted_evidence_records"] == 10
    assert data["evidence_passages"] == 10


def test_def_11_13_pre_pagination_filters(isolated_client):
    # Filter by counterevidence across entire 113-paper corpus
    ce_res = isolated_client.get(
        "/api/research-requests/req-large-1/papers?paper_origin=counterevidence&page=1&page_size=25"
    )
    assert ce_res.status_code == 200
    assert ce_res.json()["total"] == 8
    assert len(ce_res.json()["items"]) == 8
    assert all(item["paper_origin"] == "counterevidence" for item in ce_res.json()["items"])

    # Filter by screening_decision=included
    inc_res = isolated_client.get(
        "/api/research-requests/req-large-1/papers?screening_decision=included&page=2&page_size=25"
    )
    assert inc_res.status_code == 200
    assert inc_res.json()["total"] == 60
    assert inc_res.json()["total_pages"] == 3
    assert len(inc_res.json()["items"]) == 25

    # Filter by extraction_status=success and exact year=2024
    doc_res = isolated_client.get(
        "/api/research-requests/req-large-1/papers?extraction_status=success&publication_year=2024"
    )
    assert doc_res.status_code == 200
    assert doc_res.json()["total"] == 10
