"""Phase 12 Track 12C (REV-L03 / LIVE-DEF-07): Provider HTTP Request Accounting Tests (HTTP-01..HTTP-12)."""

import json
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.models.counterevidence import CounterevidenceSearchQuery, CounterevidenceSearchRun
from backend.app.models.paper import Paper
from backend.app.models.research_request import ResearchRequest
from backend.app.models.search_strategy import SearchStrategy, StrategyQuery
from backend.app.models.synthesis import CandidateResearchGap, SynthesisRun
from backend.app.services.counterevidence.counterevidence_orchestrator import CounterevidenceOrchestrator
from backend.app.services.counterevidence.retrieval_service import CounterevidenceRetrievalService
from backend.app.services.document.downloader import DocumentDownloader
from backend.app.services.literature.search_service import LiteratureSearchService
from backend.app.services.mcp.execution_adapter import McpToolExecutionAdapter
from backend.app.services.persistence.database import init_db
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.providers.arxiv_provider import ArxivProvider
from backend.app.services.providers.base_provider import ProviderRateLimitError, ProviderTimeoutError
from backend.app.services.providers.crossref_provider import CrossrefProvider
from backend.app.services.providers.openalex_provider import OpenAlexProvider
from backend.app.services.providers.semantic_scholar_provider import SemanticScholarProvider
from backend.app.services.workflow.budget_manager import BudgetExceededError, BudgetManager
from backend.app.services.workflow.llm_gateway import active_workflow_db, active_workflow_run_id
from backend.app.services.workflow.workflow_orchestrator import WorkflowOrchestrator
from backend.app.services.workflow.workflow_worker import WorkflowWorker


def _init_db(tmp_path: Path, name: str = "http_acct.db", dbs=None):
    db_file = tmp_path / name
    eng = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    init_db(eng)
    Sess = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    db = Sess()
    req = ResearchRequest(
        topic="Explainable Federated Clinical Prediction",
        objective="Evaluate provider HTTP accounting across search, retries, CE and PDF download",
        domain="Healthcare",
        start_year=2020,
        end_year=2026,
        max_papers=10,
        preferred_databases=dbs or ["openalex", "semantic_scholar", "crossref", "arxiv"],
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return eng, Sess, db, req


def _make_mock_async_client(handler_fn):
    class _Client:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None, headers=None):
            return await handler_fn(url, params=params, headers=headers)

    return _Client


@pytest.mark.asyncio
async def test_http01_02_04_10_11_logical_vs_wire_cache_concurrency_and_sanitized_telemetry(tmp_path):
    """Covers HTTP-01, HTTP-02, HTTP-04, HTTP-10, HTTP-11."""
    eng, _, db, req = _init_db(tmp_path)
    try:
        strat = SearchStrategy(request_id=req.id, concepts=["xai"], keywords=["federated"], synonyms={}, query_combinations=[])
        db.add(strat)
        db.flush()
        for src in ("openalex", "semantic_scholar", "crossref", "arxiv"):
            db.add(StrategyQuery(strategy_id=strat.id, target_database=src, query_text=f"federated clinical {src}", is_enabled=True))
        db.commit()

        orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
        run = orch.create_workflow_run(
            req.id,
            execution_mode="autonomous",
            budget_config={"max_provider_queries": 5, "max_provider_http_attempts": 20},
        )
        wire_calls = []

        async def fake_get(url, params=None, headers=None):
            wire_calls.append(url)
            if "openalex" in url:
                return httpx.Response(200, json={"results": []})
            if "semanticscholar" in url:
                return httpx.Response(200, json={"data": []})
            if "crossref" in url:
                return httpx.Response(200, json={"message": {"items": []}})
            return httpx.Response(200, text='<?xml version="1.0" encoding="UTF-8"?><feed xmlns="http://www.w3.org/2005/Atom"></feed>')

        async def run_search_stage(_sess, request_id, run_id, _stage):
            tok_run = active_workflow_run_id.set(run_id)
            tok_db = active_workflow_db.set(_sess)
            try:
                svc = LiteratureSearchService()
                for p in svc.providers.values():
                    p.min_request_interval_seconds = 0.0
                    p.backoff_base_seconds = 0.0
                    p._response_cache = {}
                with patch("backend.app.services.providers.base_provider.httpx.AsyncClient", _make_mock_async_client(fake_get)):
                    # First search: 4 parallel provider HTTP calls; Second search (identical): 4 cache hits -> 0 wire calls!
                    await svc.execute_search(_sess, _sess.get(ResearchRequest, request_id))
                    await svc.execute_search(_sess, _sess.get(ResearchRequest, request_id))
                return {"stage_status": "completed", "artifact_ids": [], "summary": {}}
            finally:
                active_workflow_db.reset(tok_db)
                active_workflow_run_id.reset(tok_run)

        repo = WorkflowRepository(db)
        repo.transition_run_status(run.id, "running")
        st = repo.get_stage(run.id, "retrieve_literature")
        repo.update_stage_status(st.id, "running", increment_attempt=True)

        # Simulate 1 logical stage reservation via BudgetManager + execute
        bm = BudgetManager(db)
        res = bm.reserve_budget(run.id, "retrieve_literature", "provider_queries", 1.0)
        bm.commit_reservation(res.id)
        await run_search_stage(db, req.id, run.id, st)

        db.expire_all()
        status = BudgetManager(db).get_budget_status(run.id)
        assert status["used_provider_queries"] == 1
        assert status["used_provider_http_attempts"] == 4
        assert len(wire_calls) == 4
        tel = status["provider_http_telemetry"]
        for prov in ("openalex", "semantic_scholar", "crossref", "arxiv"):
            assert tel[prov]["attempts"] == 1
            assert tel[prov]["cache_hits"] == 1
            assert tel[prov]["success"] == 1
        # HTTP-11: sanitized telemetry never leaks URLs, keys or emails
        serialized = json.dumps(tel).lower()
        assert "mailto=" not in serialized
        assert "api_key" not in serialized
        assert "http" not in serialized
    finally:
        db.close()
        eng.dispose()


@pytest.mark.asyncio
async def test_http03_05_06_retries_429_timeout_and_pre_dial_cap_enforcement(tmp_path):
    """Covers HTTP-03, HTTP-05, HTTP-06: retries/429/timeouts counted & cap enforced BEFORE dialing."""
    eng, _, db, req = _init_db(tmp_path, name="http_retry.db")
    try:
        orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
        run = orch.create_workflow_run(
            req.id,
            execution_mode="autonomous",
            budget_config={"max_provider_http_attempts": 2},
        )
        wire_dials = 0

        async def retry_get(url, params=None, headers=None):
            nonlocal wire_dials
            wire_dials += 1
            if wire_dials == 1:
                raise httpx.ReadTimeout("slow upstream")
            return httpx.Response(429, headers={"Retry-After": "0"})

        tok_run = active_workflow_run_id.set(run.id)
        tok_db = active_workflow_db.set(db)
        try:
            oa = OpenAlexProvider()
            oa.max_retries = 2
            oa.backoff_base_seconds = 0.0
            oa.min_request_interval_seconds = 0.0
            with patch("backend.app.services.providers.base_provider.httpx.AsyncClient", _make_mock_async_client(retry_get)):
                with pytest.raises(BudgetExceededError) as exc_info:
                    await oa._http_get_with_retry("https://api.openalex.org/works", params={"search": "test"})
            assert exc_info.value.resource_type == "provider_http_attempts"
            # Attempt 1 timed out (dial 1), retry 1 got 429 (dial 2), retry 2 blocked BEFORE 3rd dial!
            assert wire_dials == 2
        finally:
            active_workflow_db.reset(tok_db)
            active_workflow_run_id.reset(tok_run)

        db.expire_all()
        status = BudgetManager(db).get_budget_status(run.id)
        assert status["used_provider_http_attempts"] == 2
        assert status["provider_http_telemetry"]["openalex"]["timeouts"] == 1
        assert status["provider_http_telemetry"]["openalex"]["rate_limited"] == 1
        assert status["provider_http_telemetry"]["openalex"]["retries"] == 2
    finally:
        db.close()
        eng.dispose()


@pytest.mark.asyncio
async def test_http07_08_12_counterevidence_pdf_tracking_and_resume_preservation(tmp_path):
    """Covers HTTP-07, HTTP-08, HTTP-12: CE & PDF wire limits, separate counters, and resume cumulative count."""
    eng, _, db, req = _init_db(tmp_path, name="http_ce_pdf.db")
    try:
        paper = Paper(request_id=req.id, title="Target Paper", normalized_title="target paper", pdf_url="https://example.org/p.pdf")
        syn = SynthesisRun(research_request_id=req.id, status="completed")
        db.add_all([paper, syn])
        db.flush()
        gap = CandidateResearchGap(
            research_request_id=req.id,
            synthesis_run_id=syn.id,
            title="Gap A",
            description="Desc",
            rationale="Rationale A",
            observed_pattern="Pattern A",
            confidence_explanation="Conf A",
        )
        db.add(gap)
        db.commit()

        orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
        run = orch.create_workflow_run(
            req.id,
            execution_mode="autonomous",
            budget_config={"max_provider_http_attempts": 1, "max_pdf_http_attempts": 1},
        )

        ce_dials = 0
        pdf_dials = 0

        async def ce_get(url, params=None, headers=None):
            nonlocal ce_dials
            ce_dials += 1
            return httpx.Response(200, json={"results": []})

        async def pdf_get(url, params=None, headers=None):
            nonlocal pdf_dials
            pdf_dials += 1
            return httpx.Response(403, content=b"forbidden")

        tok_run = active_workflow_run_id.set(run.id)
        tok_db = active_workflow_db.set(db)
        try:
            # HTTP-08: PDF limit=1 allows 1st attempt (403 recorded cleanly), blocks 2nd before dial
            dl = DocumentDownloader()
            with patch("backend.app.services.document.downloader.httpx.AsyncClient", _make_mock_async_client(pdf_get)):
                with patch("backend.app.services.document.downloader._validate_safe_remote_url", return_value=True):
                    ok, _ = await dl._fetch_pdf("https://example.org/a.pdf", {})
                    assert ok is False
                    with pytest.raises(BudgetExceededError) as p_exc:
                        await dl._fetch_pdf("https://example.org/b.pdf", {})
                    assert p_exc.value.resource_type == "pdf_http_attempts"
            assert pdf_dials == 1

            # HTTP-07: Counterevidence retrieval enforces max_provider_http_attempts=1
            ce_orch = CounterevidenceOrchestrator(db)
            for p in ce_orch.retrieval.providers.values():
                p.min_request_interval_seconds = 0.0
                p.max_retries = 0
            with patch("backend.app.services.providers.base_provider.httpx.AsyncClient", _make_mock_async_client(ce_get)):
                with pytest.raises(BudgetExceededError) as ce_exc:
                    await ce_orch.execute_search_for_gap(gap.id, req.id, databases=["openalex", "crossref"], max_results_per_query=3)
                assert ce_exc.value.resource_type == "provider_http_attempts"
            assert ce_dials == 1

            # HTTP-12: Raise caps and verify existing counts preserved on subsequent call
            pol = WorkflowRepository(db).get_budget_policy(run.id)
            pol.max_provider_http_attempts = 5
            pol.max_pdf_http_attempts = 3
            db.commit()
            with patch("backend.app.services.providers.base_provider.httpx.AsyncClient", _make_mock_async_client(ce_get)):
                await OpenAlexProvider()._http_get_with_retry("https://api.openalex.org/works", params={"search": "next"})

            db.expire_all()
            status = BudgetManager(db).get_budget_status(run.id)
            assert status["used_provider_http_attempts"] == 2
            assert status["used_pdf_http_attempts"] == 1
            assert status["total_external_http_attempts"] == 3
            assert status["provider_http_telemetry"]["pdf_downloader"]["pdf_blocked"] == 1
        finally:
            active_workflow_db.reset(tok_db)
            active_workflow_run_id.reset(tok_run)
    finally:
        db.close()
        eng.dispose()


@pytest.mark.asyncio
async def test_http09_mcp_stdio_propagates_http_attempts_and_budget_exceeded(tmp_path):
    """Covers HTTP-09: genuine MCP stdio subprocess enforces & persists HTTP attempt caps cleanly."""
    eng, _, db, req = _init_db(tmp_path, name="http_stdio.db", dbs=["openalex", "crossref"])
    try:
        strat = SearchStrategy(request_id=req.id, concepts=["xai"], keywords=["federated"], synonyms={}, query_combinations=[])
        db.add(strat)
        db.flush()
        db.add(StrategyQuery(strategy_id=strat.id, target_database="openalex", query_text="q1", is_enabled=True))
        db.add(StrategyQuery(strategy_id=strat.id, target_database="crossref", query_text="q2", is_enabled=True))
        db.commit()

        orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
        # With max_provider_http_attempts=1 and 2 queries in stdio (each attempts loopback proxy fail),
        # stdio subprocess catches BudgetExceededError on 2nd outbound dial and returns _budget_exceeded!
        run = orch.create_workflow_run(
            req.id,
            execution_mode="autonomous",
            budget_config={"max_provider_queries": 5, "max_provider_http_attempts": 1},
        )
        repo = WorkflowRepository(db)
        repo.transition_run_status(run.id, "running")
        repo.acquire_worker_lease(run.id, "stdio-tester")
        st = repo.get_stage(run.id, "retrieve_literature")
        repo.update_stage_status(st.id, "running", increment_attempt=True)

        adapter = McpToolExecutionAdapter(db, transport="stdio", call_timeout_seconds=30.0)
        with pytest.raises(BudgetExceededError) as exc_info:
            await adapter.execute_tool(
                tool_name="workflow_retrieve_literature",
                arguments={"request_id": req.id, "run_id": run.id, "worker_owner": "stdio-tester", "stage_attempt": 1},
                workflow_run_id=run.id,
                stage=st,
            )
        assert exc_info.value.resource_type == "provider_http_attempts"
        db.expire_all()
        status = BudgetManager(db).get_budget_status(run.id)
        assert status["used_provider_http_attempts"] == 1
    finally:
        db.close()
        eng.dispose()
