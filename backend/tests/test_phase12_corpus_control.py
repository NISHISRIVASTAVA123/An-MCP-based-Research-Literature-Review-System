"""Phase 12 Track 12D (REV-L04): Canonical Initial Corpus Control Tests (CORP-01..CORP-10)."""

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.app.models.paper import Paper
from backend.app.models.research_request import ResearchRequest
from backend.app.models.search_strategy import SearchStrategy, StrategyQuery
from backend.app.services.literature.search_service import LiteratureSearchService
from backend.app.services.persistence.database import init_db
from backend.app.services.providers.base_provider import RawPaperRecord
from backend.app.services.workflow.adapters.scientific_pipeline_adapter import _stage_retrieve_literature


def _setup_db(tmp_path: Path, max_papers: int = 5):
    eng = create_engine(f"sqlite:///{(tmp_path / 'corp.db').as_posix()}", connect_args={"check_same_thread": False})
    init_db(eng)
    Sess = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    db = Sess()
    req = ResearchRequest(
        topic="Federated Clinical Explainability",
        objective="Evaluate canonical corpus control",
        domain="Healthcare",
        start_year=2020,
        end_year=2026,
        max_papers=max_papers,
        preferred_databases=["openalex", "crossref"],
    )
    db.add(req)
    db.flush()
    strat = SearchStrategy(request_id=req.id, concepts=["xai"], keywords=["federated"], synonyms={}, query_combinations=[])
    db.add(strat)
    db.flush()
    db.add(StrategyQuery(strategy_id=strat.id, target_database="openalex", query_text="q1", is_enabled=True))
    db.add(StrategyQuery(strategy_id=strat.id, target_database="crossref", query_text="q2", is_enabled=True))
    db.commit()
    db.refresh(req)
    return eng, db, req


@pytest.mark.asyncio
async def test_corp01_02_03_04_global_cap_ranking_dedup_and_paratext(tmp_path):
    """Covers CORP-01..04: global initial cap, deterministic quality priority, pre-cap dedup and paratext filter."""
    eng, db, req = _setup_db(tmp_path, max_papers=5)
    try:
        oa_records = [
            RawPaperRecord(source_database="openalex", external_id="oa-paratext", title="Editorial Board & Front Matter", publication_year=2023),
            RawPaperRecord(source_database="openalex", external_id="oa-dup", title="Shared High Impact Paper", doi="10.1000/shared", abstract="Full clinical federated SHAP evaluation.", publication_year=2024, citation_count=50, pdf_url="https://oa.org/shared.pdf"),
            RawPaperRecord(source_database="openalex", external_id="oa-old", title="Out of Window Study", doi="10.1000/old", abstract="Old study abstract.", publication_year=2015, citation_count=500),
            RawPaperRecord(source_database="openalex", external_id="oa-noabs", title="Paper Without Abstract Study", doi="10.1000/noabs", abstract=None, publication_year=2023, citation_count=90),
            RawPaperRecord(source_database="openalex", external_id="oa-1", title="Clinical Federated Model Study One", doi="10.1000/c1", abstract="Clinical XAI findings.", publication_year=2024, citation_count=40),
            RawPaperRecord(source_database="openalex", external_id="oa-2", title="Clinical Federated Model Study Two", doi="10.1000/c2", abstract="More XAI findings.", publication_year=2023, citation_count=20),
        ]
        cr_records = [
            RawPaperRecord(source_database="crossref", external_id="cr-dup", title="Shared High Impact Paper", doi="10.1000/shared", abstract="Full clinical federated SHAP evaluation.", publication_year=2024, citation_count=55),
            RawPaperRecord(source_database="crossref", external_id="cr-1", title="Clinical Federated Model Study Three", doi="10.1000/c3", abstract="Third clinical XAI paper.", publication_year=2022, citation_count=15),
            RawPaperRecord(source_database="crossref", external_id="cr-2", title="Clinical Federated Model Study Four", doi="10.1000/c4", abstract="Fourth clinical XAI paper.", publication_year=2022, citation_count=10),
            RawPaperRecord(source_database="crossref", external_id="cr-low", title="Low Citation Clinical XAI Note", doi="10.1000/low", abstract="Low citation note.", publication_year=2021, citation_count=1),
        ]

        svc = LiteratureSearchService()
        with patch.object(svc.providers["openalex"], "search", new_callable=AsyncMock, return_value=oa_records), \
             patch.object(svc.providers["crossref"], "search", new_callable=AsyncMock, return_value=cr_records):
            res = await svc.execute_search(db, req, max_papers_per_provider=15)

        db.refresh(req)
        assert res["global_initial_corpus_cap"] == 5
        assert res["total_unique_in_batch"] == 8  # 9 research records minus 1 duplicate
        assert res["total_unique_papers"] == 5
        assert res["capped_by_corpus_limit"] == 3
        assert len(req.papers) == 5

        titles = {p.title for p in req.papers}
        assert "Shared High Impact Paper" in titles
        assert "Clinical Federated Model Study One" in titles
        assert "Clinical Federated Model Study Four" in titles
        # Excluded lower-priority items cleanly omitted beyond cap=5
        assert "Paper Without Abstract Study" not in titles
        assert "Out of Window Study" not in titles
        assert "Low Citation Clinical XAI Note" not in titles
        assert "Editorial Board & Front Matter" not in titles
    finally:
        db.close()
        eng.dispose()


@pytest.mark.asyncio
async def test_corp05_06_07_08_09_10_re_search_exemptions_historical_and_stage_adapter(tmp_path):
    """Covers CORP-05..10: repeat search enrichment, CE/manual exemptions, historical preservation, uncapped flag, adapter disclosure."""
    eng, db, req = _setup_db(tmp_path, max_papers=3)
    try:
        # Pre-seed 1 manual paper + 1 counterevidence paper + 1 initial_search paper lacking abstract
        p_init = Paper(
            id="init-1",
            request_id=req.id,
            title="Existing Clinical Federated Study",
            normalized_title="existing clinical federated study",
            doi="10.1000/exist",
            has_abstract=False,
            paper_origin="initial_search",
        )
        p_manual = Paper(
            id="man-1",
            request_id=req.id,
            title="Researcher Uploaded Study",
            normalized_title="researcher uploaded study",
            paper_origin="manual",
        )
        p_ce = Paper(
            id="ce-1",
            request_id=req.id,
            title="Adversarial Counterevidence Study",
            normalized_title="adversarial counterevidence study",
            paper_origin="counterevidence",
        )
        db.add_all([p_init, p_manual, p_ce])
        db.commit()

        # Batch returns matching DOI with new abstract + 4 brand-new candidates.
        # Remaining initial_search capacity = 3 - 1 = 2 new initial papers (+ existing p_init updated = 3 total initial, 5 total incl. manual+CE).
        oa_records = [
            RawPaperRecord(source_database="openalex", external_id="oa-exist", title="Existing Clinical Federated Study", doi="10.1000/exist", abstract="Enriched abstract.", publication_year=2023, citation_count=99),
            RawPaperRecord(source_database="openalex", external_id="oa-n1", title="New Study Alpha", doi="10.1000/n1", abstract="Alpha.", publication_year=2024, citation_count=30),
            RawPaperRecord(source_database="openalex", external_id="oa-n2", title="New Study Beta", doi="10.1000/n2", abstract="Beta.", publication_year=2024, citation_count=20),
            RawPaperRecord(source_database="openalex", external_id="oa-n3", title="New Study Gamma", doi="10.1000/n3", abstract="Gamma.", publication_year=2024, citation_count=10),
        ]
        svc = LiteratureSearchService()
        with patch.object(svc.providers["openalex"], "search", new_callable=AsyncMock, return_value=oa_records), \
             patch.object(svc.providers["crossref"], "search", new_callable=AsyncMock, return_value=[]):
            res = await svc.execute_search(db, req, max_papers_per_provider=10)

        db.expire_all()
        all_papers = list(db.scalars(select(Paper).where(Paper.request_id == req.id)).all())
        init_papers = [p for p in all_papers if p.paper_origin == "initial_search"]
        assert len(init_papers) == 3  # CORP-06: manual & CE exempt from initial cap!
        assert len(all_papers) == 5
        assert res["capped_by_corpus_limit"] == 1
        refreshed_init = db.get(Paper, "init-1")
        assert refreshed_init.abstract == "Enriched abstract."  # CORP-05: matched paper enriched without consuming slot

        # CORP-07: Historical project exceeding cap (set max_papers=2 while 3 initial exist) must NOT delete existing!
        req.max_papers = 2
        db.commit()
        oa_extra = [
            RawPaperRecord(source_database="openalex", external_id="oa-n4", title="New Study Delta", doi="10.1000/n4", abstract="Delta.", publication_year=2025, citation_count=100),
        ]
        with patch.object(svc.providers["openalex"], "search", new_callable=AsyncMock, return_value=oa_extra), \
             patch.object(svc.providers["crossref"], "search", new_callable=AsyncMock, return_value=[]):
            res2 = await svc.execute_search(db, req)
        db.expire_all()
        init_after = [p for p in db.scalars(select(Paper).where(Paper.request_id == req.id)).all() if p.paper_origin == "initial_search"]
        assert len(init_after) == 3
        assert res2["capped_by_corpus_limit"] == 1

        # CORP-09: Uncapped explicit override persists Delta cleanly
        with patch.object(svc.providers["openalex"], "search", new_callable=AsyncMock, return_value=oa_extra), \
             patch.object(svc.providers["crossref"], "search", new_callable=AsyncMock, return_value=[]):
            res3 = await svc.execute_search(db, req, enforce_global_canonical_cap=False)
        assert res3["capped_by_corpus_limit"] == 0
        init_uncapped = [p for p in db.scalars(select(Paper).where(Paper.request_id == req.id)).all() if p.paper_origin == "initial_search"]
        assert len(init_uncapped) == 4

        # CORP-10: Stage adapter surfaces cap disclosure warning
        req.max_papers = 4
        db.commit()
        oa_more = [
            RawPaperRecord(source_database="openalex", external_id="oa-n5", title="New Study Epsilon", doi="10.1000/n5", abstract="Epsilon.", publication_year=2025, citation_count=80),
        ]
        with patch("backend.app.services.providers.openalex_provider.OpenAlexProvider.search", new_callable=AsyncMock, return_value=oa_more), \
             patch("backend.app.services.providers.crossref_provider.CrossrefProvider.search", new_callable=AsyncMock, return_value=[]):
            stage_res = await _stage_retrieve_literature(db, req.id, "run-1")
        assert stage_res["summary"]["capped_by_corpus_limit"] == 1
        assert any("capped at global limit" in w for w in stage_res["warnings"])
    finally:
        db.close()
        eng.dispose()
