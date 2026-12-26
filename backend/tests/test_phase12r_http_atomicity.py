"""Phase 12R Stage B (P12-R01 & P12-R02): Cross-Process HTTP Atomicity, Stale Lease & Redirect Accounting."""

import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.app.models.base import utc_now
from backend.app.models.research_request import ResearchRequest
from backend.app.models.workflow_budget import WorkflowBudgetPolicy
from backend.app.services.document.downloader import DocumentDownloader
from backend.app.services.persistence.database import init_db
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.providers.base_provider import (
    ProviderUnavailableError,
    UnsafeRedirectError,
    execute_accounted_http_get,
)
from backend.app.services.providers.openalex_provider import OpenAlexProvider
from backend.app.services.workflow.budget_manager import (
    BudgetExceededError,
    BudgetManager,
    acquire_provider_http_slot,
)
from backend.app.services.workflow.llm_gateway import active_workflow_db, active_workflow_run_id
from backend.app.services.workflow.stage_fence import WorkflowLeaseLost
from backend.app.services.workflow.workflow_orchestrator import WorkflowOrchestrator
from backend.app.services.workflow.workflow_worker import WorkflowWorker


def _setup_run(tmp_path: Path, name: str = "r01.db", **budget_cfg):
    db_file = tmp_path / name
    eng = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    init_db(eng)
    Sess = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    db = Sess()
    req = ResearchRequest(
        topic="Atomic Budget Governance",
        objective="Verify cross-process HTTP budget atomicity and redirect accounting",
        domain="Computer Science",
        start_year=2020,
        end_year=2026,
        preferred_databases=["openalex"],
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
    run = orch.create_workflow_run(req.id, execution_mode="autonomous", budget_config=budget_cfg)
    return db_file, eng, Sess, db, req, run


def test_p12_r01_cross_process_sqlite_atomic_last_slot_and_no_unmetered_dispatch(tmp_path: Path):
    """Spawns two independent OS processes racing for the exact last HTTP slot against a single SQLite DB."""
    db_file, eng, Sess, db, req, run = _setup_run(
        tmp_path, name="cross_proc.db", max_provider_http_attempts=1
    )
    run_id = run.id
    db_url = f"sqlite:///{db_file.as_posix()}"
    db.close()
    eng.dispose()

    barrier_file = tmp_path / "go.flag"
    child_code = """
import os, sys, time
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.services.persistence.database import init_db
from backend.app.services.workflow.budget_manager import BudgetManager, BudgetExceededError

db_url, run_id, prov, barrier = sys.argv[1:5]
eng = create_engine(db_url, connect_args={"check_same_thread": False})
Sess = sessionmaker(autocommit=False, autoflush=False, bind=eng)
sess = Sess()
while not os.path.exists(barrier):
    time.sleep(0.005)
try:
    used = BudgetManager(sess).consume_provider_http_attempt(run_id, prov, kind="provider_search")
    print(f"OK:{used}")
except BudgetExceededError:
    print("EXCEEDED")
finally:
    sess.close()
    eng.dispose()
"""
    root_dir = str(Path(__file__).resolve().parents[2])
    env = {**os.environ, "PYTHONPATH": root_dir}
    p1 = subprocess.Popen(
        [sys.executable, "-c", child_code, db_url, run_id, "openalex", str(barrier_file)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )
    p2 = subprocess.Popen(
        [sys.executable, "-c", child_code, db_url, run_id, "crossref", str(barrier_file)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )
    time.sleep(0.2)
    barrier_file.write_text("go", encoding="utf-8")
    out1, err1 = p1.communicate(timeout=20)
    out2, err2 = p2.communicate(timeout=20)
    assert p1.returncode == 0, err1
    assert p2.returncode == 0, err2

    results = sorted([out1.strip(), out2.strip()])
    assert results == ["EXCEEDED", "OK:1"]

    eng2 = create_engine(db_url, connect_args={"check_same_thread": False})
    sess2 = sessionmaker(bind=eng2)()
    try:
        st = BudgetManager(sess2).get_budget_status(run_id)
        assert st["used_provider_http_attempts"] == 1
        assert sum(v.get("attempts", 0) for v in st["provider_http_telemetry"].values()) == 1
    finally:
        sess2.close()
        eng2.dispose()


def test_p12_r01_separate_sessions_telemetry_merge_and_idempotency(tmp_path: Path):
    """Separate DB sessions do not overwrite telemetry, and duplicate attempt_key does not double-charge."""
    db_file, eng, Sess, db, req, run = _setup_run(
        tmp_path, name="multi_sess.db", max_provider_http_attempts=5
    )
    try:
        s_a = Sess()
        s_b = Sess()
        u1 = BudgetManager(s_a).consume_provider_http_attempt(run.id, "openalex", attempt_key="k-oa-1")
        u2 = BudgetManager(s_b).consume_provider_http_attempt(run.id, "crossref", attempt_key="k-cr-1")
        # Duplicate key must return prior count cleanly with zero extra charge
        u_dup = BudgetManager(s_a).consume_provider_http_attempt(run.id, "openalex", attempt_key="k-oa-1")
        s_a.close()
        s_b.close()

        assert sorted([u1, u2]) == [1, 2]
        assert u_dup == u1

        db.expire_all()
        st = BudgetManager(db).get_budget_status(run.id)
        assert st["used_provider_http_attempts"] == 2
        assert st["provider_http_telemetry"]["openalex"]["attempts"] == 1
        assert st["provider_http_telemetry"]["crossref"]["attempts"] == 1
    finally:
        db.close()
        eng.dispose()


@pytest.mark.asyncio
async def test_p12_r01_stale_worker_fence_and_accounting_failure_block_external_dial(tmp_path: Path):
    """Stale worker lease transfer and missing-policy accounting failures abort BEFORE dialing httpx."""
    db_file, eng, Sess, db, req, run = _setup_run(
        tmp_path, name="stale_fence.db", max_provider_http_attempts=5
    )
    dialed = 0

    class _NoDialClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None, headers=None):
            nonlocal dialed
            dialed += 1
            return httpx.Response(200, json={"results": []})

    try:
        repo = WorkflowRepository(db)
        repo.transition_run_status(run.id, "running")
        repo.acquire_worker_lease(run.id, "worker-new-owner")
        st = repo.get_stage(run.id, "retrieve_literature")
        repo.update_stage_status(st.id, "running", increment_attempt=True)

        # Simulated stale worker holding outdated lease name "worker-old-owner"
        db.info["workflow_fence"] = {"worker_owner": "worker-old-owner", "stage_attempt": st.attempt_count}
        tok_run = active_workflow_run_id.set(run.id)
        tok_db = active_workflow_db.set(db)
        try:
            with patch("backend.app.services.providers.base_provider.httpx.AsyncClient", _NoDialClient):
                with pytest.raises(WorkflowLeaseLost):
                    await OpenAlexProvider()._http_get_with_retry("https://api.openalex.org/works", params={"search": "q"})
            assert dialed == 0
            assert BudgetManager(db).get_budget_status(run.id)["used_provider_http_attempts"] == 0

            # Simulated accounting error (missing run policy) also blocks dispatch cleanly
            tok_bad = active_workflow_run_id.set("missing-run-id")
            try:
                with patch("backend.app.services.providers.base_provider.httpx.AsyncClient", _NoDialClient):
                    oa = OpenAlexProvider()
                    oa.max_retries = 0
                    with pytest.raises(ProviderUnavailableError):
                        await oa._http_get_with_retry("https://api.openalex.org/works", params={"search": "q"})
                assert dialed == 0
            finally:
                active_workflow_run_id.reset(tok_bad)
        finally:
            db.info.pop("workflow_fence", None)
            active_workflow_db.reset(tok_db)
            active_workflow_run_id.reset(tok_run)
    finally:
        db.close()
        eng.dispose()


@pytest.mark.asyncio
async def test_p12_r02_redirect_accounting_ssrf_loops_caps_and_credential_scrubbing(tmp_path: Path):
    """Covers all 10 P12-R02 scenarios using both real local HTTP server redirects and mocked SSRF targets."""
    db_file, eng, Sess, db, req, run = _setup_run(
        tmp_path, name="redirects.db", max_pdf_http_attempts=10, max_provider_http_attempts=10
    )

    class _RedirectHandler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def do_GET(self):
            if self.path == "/direct.pdf":
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"%PDF-1.4 direct")
            elif self.path == "/hop1":
                self.send_response(302)
                self.send_header("Location", "/direct.pdf")
                self.end_headers()
            elif self.path == "/multi1":
                self.send_response(302)
                self.send_header("Location", "/multi2")
                self.end_headers()
            elif self.path == "/multi2":
                self.send_response(307)
                self.send_header("Location", "/direct.pdf")
                self.end_headers()
            elif self.path == "/loop_a":
                self.send_response(302)
                self.send_header("Location", "/loop_b")
                self.end_headers()
            elif self.path == "/loop_b":
                self.send_response(302)
                self.send_header("Location", "/loop_a")
                self.end_headers()
            elif self.path.startswith("/chain"):
                idx = int(self.path.replace("/chain", "") or "0")
                self.send_response(302)
                self.send_header("Location", f"/chain{idx + 1}")
                self.end_headers()
            elif self.path == "/paywall_target":
                self.send_response(403)
                self.end_headers()
            elif self.path == "/to_paywall":
                self.send_response(302)
                self.send_header("Location", "/paywall_target")
                self.end_headers()
            else:
                self.send_response(404)
                self.end_headers()

    srv = ThreadingHTTPServer(("127.0.0.1", 0), _RedirectHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"

    tok_run = active_workflow_run_id.set(run.id)
    tok_db = active_workflow_db.set(db)
    # Bypass proxy env vars for local HTTP test server while preserving SSRF logic in separate assertion
    old_no_proxy = os.environ.get("NO_PROXY")
    os.environ["NO_PROXY"] = "127.0.0.1,localhost"
    try:
        dl = DocumentDownloader()
        with patch("backend.app.services.document.downloader._validate_safe_remote_url", return_value=True):
            # 1. Direct success -> 1 attempt
            ok, data = await dl._fetch_pdf(f"{base}/direct.pdf", {})
            assert ok is True and data.startswith(b"%PDF-1.4")
            assert BudgetManager(db).get_budget_status(run.id)["used_pdf_http_attempts"] == 1

            # 2. One redirect -> success -> +2 attempts (total 3)
            ok, data = await dl._fetch_pdf(f"{base}/hop1", {})
            assert ok is True
            assert BudgetManager(db).get_budget_status(run.id)["used_pdf_http_attempts"] == 3

            # 3. Multiple redirects (/multi1 -> /multi2 -> /direct.pdf) -> +3 attempts (total 6)
            ok, data = await dl._fetch_pdf(f"{base}/multi1", {})
            assert ok is True
            assert BudgetManager(db).get_budget_status(run.id)["used_pdf_http_attempts"] == 6

            # 4. Redirect loop (/loop_a -> /loop_b -> /loop_a) -> aborted cleanly at 2 hops (total 8)
            ok, data = await dl._fetch_pdf(f"{base}/loop_a", {})
            assert ok is False
            assert BudgetManager(db).get_budget_status(run.id)["used_pdf_http_attempts"] == 8

            # 5. Failed response after redirect (/to_paywall -> 403) -> +2 attempts (total 10), pdf_blocked=1
            ok, data = await dl._fetch_pdf(f"{base}/to_paywall", {})
            assert ok is False
            st_mid = BudgetManager(db).get_budget_status(run.id)
            assert st_mid["used_pdf_http_attempts"] == 10
            assert st_mid["provider_http_telemetry"]["pdf_downloader"]["pdf_blocked"] == 1

            # 6. Redirect cap exhaustion (max_redirects=5 -> 6 attempts consumed cleanly)
            pol = WorkflowRepository(db).get_budget_policy(run.id)
            pol.max_pdf_http_attempts = 20
            db.commit()
            ok, data = await dl._fetch_pdf(f"{base}/chain0", {})
            assert ok is False
            assert BudgetManager(db).get_budget_status(run.id)["used_pdf_http_attempts"] == 16

            # 7. Budget exhaustion BEFORE next redirect: 1 remaining slot on /hop1 blocks hop 2 before dial!
            pol.max_pdf_http_attempts = 17
            db.commit()
            with pytest.raises(BudgetExceededError) as exc_info:
                await dl._fetch_pdf(f"{base}/hop1", {})
            assert exc_info.value.resource_type == "pdf_http_attempts"
            assert BudgetManager(db).get_budget_status(run.id)["used_pdf_http_attempts"] == 17

        # 8 & 9. Blocked unsafe SSRF redirect targets & cross-origin sensitive header scrubbing (mocked transport)
        seen_requests = []

        class _MockRedirectClient:
            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def get(self, url, params=None, headers=None):
                seen_requests.append((url, dict(headers or {})))
                if url == "https://trusted.example.org/start.pdf":
                    return httpx.Response(302, headers={"Location": "http://127.0.0.1/admin"})
                if url == "https://api.openalex.org/start":
                    return httpx.Response(302, headers={"Location": "https://cdn.otherdomain.org/work.json"})
                return httpx.Response(200, json={"results": []})

        pol = WorkflowRepository(db).get_budget_policy(run.id)
        pol.max_pdf_http_attempts = 25
        pol.max_provider_http_attempts = 10
        db.commit()

        # Real SSRF validator active (no patch!): redirect to http://127.0.0.1/admin must be blocked BEFORE dial!
        with patch("backend.app.services.document.downloader.httpx.AsyncClient", _MockRedirectClient):
            ok, _ = await dl._fetch_pdf("https://trusted.example.org/start.pdf", {})
        assert ok is False
        assert all("127.0.0.1" not in u for u, _ in seen_requests)

        # Provider redirect strips Authorization & x-api-key across origins and counts both hops (2 attempts)
        seen_requests.clear()
        with patch("backend.app.services.providers.base_provider.httpx.AsyncClient", _MockRedirectClient):
            resp = await OpenAlexProvider()._http_get_with_retry(
                "https://api.openalex.org/start",
                headers={"Authorization": "Bearer secret-tok", "x-api-key": "k123", "Accept": "application/json"},
            )
        assert resp.status_code == 200
        assert len(seen_requests) == 2
        hop2_url, hop2_headers = seen_requests[1]
        assert hop2_url == "https://cdn.otherdomain.org/work.json"
        assert "Authorization" not in hop2_headers
        assert "x-api-key" not in hop2_headers
        assert hop2_headers.get("Accept") == "application/json"
        assert BudgetManager(db).get_budget_status(run.id)["used_provider_http_attempts"] == 2
    finally:
        if old_no_proxy is None:
            os.environ.pop("NO_PROXY", None)
        else:
            os.environ["NO_PROXY"] = old_no_proxy
        active_workflow_db.reset(tok_db)
        active_workflow_run_id.reset(tok_run)
        srv.shutdown()
        srv.server_close()
        db.close()
        eng.dispose()
