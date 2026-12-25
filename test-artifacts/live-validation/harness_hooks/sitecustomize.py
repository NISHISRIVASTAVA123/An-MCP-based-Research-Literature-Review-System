"""Cross-process cumulative guardrail instrumentation for isolated live validation.

Activated ONLY when RESEARCHMIND_LIVE_GUARD_FILE is set in the environment.
Enforces approved Stage B + Stage C cumulative caps across main runner,
FastAPI server, and spawned MCP stdio child processes without modifying core app code.
"""

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import time
from typing import Any, Dict, Iterator, Optional
from urllib.parse import urlparse

GUARD_FILE = os.environ.get("RESEARCHMIND_LIVE_GUARD_FILE", "").strip()


@contextmanager
def _locked_state() -> Iterator[Dict[str, Any]]:
    path = Path(GUARD_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_suffix(".lock")
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_RDWR)
            break
        except FileExistsError:
            time.sleep(0.02)
    try:
        if path.exists():
            state = json.loads(path.read_text(encoding="utf-8"))
        else:
            state = {
                "started_at_epoch": time.time(),
                "max_runtime_seconds": 600,
                "max_academic_http": 80,
                "used_academic_http": 0,
                "max_llm_http": 5,
                "used_llm_http": 0,
                "max_llm_tokens": 25000,
                "used_llm_tokens": 0,
                "max_llm_rpm": 3,
                "llm_call_timestamps": [],
                "max_fulltext_downloads": 3,
                "used_fulltext_downloads": 0,
                "cached_pdfs": {},
                "max_ce_queries": 10,
                "used_ce_queries": 0,
                "max_initial_canonical_papers": 15,
                "hosted_llm_paused": False,
                "hosted_llm_pause_reason": None,
            }
        yield state
        pending_path = path.with_suffix(".pending")
        pending_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
        os.replace(pending_path, path)
    finally:
        os.close(fd)
        try:
            lock_path.unlink()
        except OSError:
            pass


def _append_jsonl(rel_path: str, row: Dict[str, Any]) -> None:
    root = Path(GUARD_FILE).parent
    target = root / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, default=str) + "\n")


def _is_stage_d() -> bool:
    return os.environ.get("RESEARCHMIND_STAGE_D", "").strip() == "1"


def _check_runtime(state: Dict[str, Any]) -> None:
    if _is_stage_d():
        sd_start = float(state.setdefault("stage_d_started_at_epoch", time.time()))
        sd_max = float(state.setdefault("stage_d_max_runtime_seconds", 600))
        elapsed = time.time() - sd_start
        if elapsed > sd_max:
            raise RuntimeError(
                f"Stage D runtime cap exceeded ({elapsed:.1f}s > {sd_max}s)."
            )
        return
    elapsed = time.time() - float(state.get("started_at_epoch", time.time()))
    if elapsed > float(state.get("max_runtime_seconds", 600)):
        raise RuntimeError(
            f"Cumulative Stage B+C runtime cap exceeded ({elapsed:.1f}s > {state['max_runtime_seconds']}s)."
        )


def _install_live_guards() -> None:
    if not GUARD_FILE:
        return
    try:
        import httpx
        from backend.app.services.counterevidence.retrieval_service import CounterevidenceRetrievalService
        from backend.app.services.document.downloader import DocumentDownloader
        from backend.app.services.literature.search_service import LiteratureSearchService
        from backend.app.services.providers.base_provider import ProviderUnavailableError
        from backend.app.services.workflow.budget_manager import BudgetExceededError
        from backend.app.services.workflow.llm_gateway import ScientificLLMGateway
        from backend.app.services.mcp.execution_adapter import McpToolExecutionAdapter
    except Exception:
        return

    if os.environ.get("RESEARCHMIND_FORCE_MCP_STDIO", "").strip() == "1":
        orig_adapter_init = McpToolExecutionAdapter.__init__

        def _stdio_adapter_init(self, db, transport=None, call_timeout_seconds: float = 90.0):
            orig_adapter_init(self, db, transport=transport or "stdio", call_timeout_seconds=call_timeout_seconds)
            self.transport = "stdio"

        McpToolExecutionAdapter.__init__ = _stdio_adapter_init  # type: ignore[method-assign]

    # 1. Intercept ALL external httpx.AsyncClient.get attempts (providers, pagination, retries, PDFs)
    orig_async_get = httpx.AsyncClient.get

    async def _guarded_async_get(self, url, *args, **kwargs):
        url_str = str(url)
        host = (urlparse(url_str).hostname or "").lower()
        if host in ("127.0.0.1", "localhost", "::1", ""):
            return await orig_async_get(self, url, *args, **kwargs)

        with _locked_state() as state:
            _check_runtime(state)
            if _is_stage_d():
                used = int(state.setdefault("stage_d_used_academic_http", 0))
                cap = int(state.setdefault("stage_d_max_academic_http", 40))
                if used >= cap:
                    raise ProviderUnavailableError(
                        host or "external",
                        f"Approved Stage D academic HTTP cap ({cap}) reached.",
                    )
                state["stage_d_used_academic_http"] = used + 1
                attempt_no = used + 1
            else:
                used = int(state["used_academic_http"])
                cap = int(state["max_academic_http"])
                if used >= cap:
                    raise ProviderUnavailableError(
                        host or "external",
                        f"Approved cumulative academic HTTP cap ({cap}) reached.",
                    )
                state["used_academic_http"] = used + 1
                attempt_no = used + 1

        t0 = time.perf_counter()
        status_code = None
        err_msg = None
        try:
            resp = await orig_async_get(self, url, *args, **kwargs)
            status_code = resp.status_code
            return resp
        except Exception as exc:
            err_msg = f"{type(exc).__name__}: {str(exc)[:180]}"
            raise
        finally:
            audit_rel = "provider-results/http_audit_stage_d.jsonl" if _is_stage_d() else "provider-results/http_audit.jsonl"
            _append_jsonl(
                audit_rel,
                {
                    "attempt_no": attempt_no,
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "host": host,
                    "path": urlparse(url_str).path[:120],
                    "status_code": status_code,
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    "error": err_msg,
                },
            )

    httpx.AsyncClient.get = _guarded_async_get  # type: ignore[method-assign]

    # 2. Enforce initial canonical corpus cap (<= 15) and conservative per-provider limit
    orig_exec_search = LiteratureSearchService.execute_search

    async def _guarded_exec_search(self, db, request, queries_to_run=None, max_papers_per_provider=None):
        with _locked_state() as state:
            _check_runtime(state)
            cap = int(state.get("max_initial_canonical_papers", 15))
        per_src = max_papers_per_provider or max(1, min(cap, 4))
        if queries_to_run is None and request.strategy and request.strategy.queries:
            enabled = [q for q in request.strategy.queries if q.is_enabled]
            # Preserve 1 enabled query per provider (max 4 providers) to conserve HTTP budget
            by_db = {}
            for q in enabled:
                if q.target_database not in by_db:
                    by_db[q.target_database] = q
            queries_to_run = list(by_db.values())
        res = await orig_exec_search(self, db, request, queries_to_run=queries_to_run, max_papers_per_provider=per_src)
        # Enforce initial canonical corpus count <= cap cleanly
        db.refresh(request)
        init_papers = [
            p for p in request.papers if getattr(p, "paper_origin", "initial_search") == "initial_search"
        ]
        if len(init_papers) > cap:
            excess = init_papers[cap:]
            for p in excess:
                db.delete(p)
            db.commit()
            db.refresh(request)
            if isinstance(res, dict):
                res["canonical_capped_to"] = cap
                res["unique_canonical_papers"] = len(request.papers)
        return res

    LiteratureSearchService.execute_search = _guarded_exec_search  # type: ignore[method-assign]

    # 3. Enforce cumulative full-text PDF download cap (<= 3) + cache reuse across Stage B/C
    orig_retrieve_pdf = DocumentDownloader.retrieve_paper_pdf

    async def _guarded_retrieve_pdf(self, paper):
        key_src = paper.pdf_url or paper.url or paper.id
        cache_key = hashlib.sha256(key_src.encode("utf-8")).hexdigest()[:16]
        with _locked_state() as state:
            _check_runtime(state)
            cached = state.get("cached_pdfs", {}).get(cache_key)
            if cached and Path(cached["file_path"]).exists():
                content = Path(cached["file_path"]).read_bytes()
                return True, cached["source_type"], content, "Reused cached open-access PDF", cached.get("source_url")
            if _is_stage_d():
                used = int(state.setdefault("stage_d_used_fulltext_downloads", 0))
                cap = int(state.setdefault("stage_d_max_fulltext_downloads", 2))
                if used >= cap:
                    return False, None, None, f"Approved Stage D full-text download cap ({cap}) reached", None
                state["stage_d_used_fulltext_downloads"] = used + 1
            else:
                used = int(state["used_fulltext_downloads"])
                cap = int(state["max_fulltext_downloads"])
                if used >= cap:
                    return False, None, None, f"Approved cumulative full-text download cap ({cap}) reached", None
                state["used_fulltext_downloads"] = used + 1

        ok, src_type, content, msg, src_url = await orig_retrieve_pdf(self, paper)
        if ok and content:
            cache_dir = Path(GUARD_FILE).parent / "pdfs" / "reusable_cache"
            cache_dir.mkdir(parents=True, exist_ok=True)
            cache_file = cache_dir / f"{cache_key}.pdf"
            cache_file.write_bytes(content)
            with _locked_state() as state:
                state.setdefault("cached_pdfs", {})[cache_key] = {
                    "file_path": str(cache_file),
                    "source_type": src_type or "open_access_url",
                    "source_url": src_url,
                }
        return ok, src_type, content, msg, src_url

    DocumentDownloader.retrieve_paper_pdf = _guarded_retrieve_pdf  # type: ignore[method-assign]

    # 4. Enforce cumulative Counterevidence query cap (<= 10)
    orig_ce_query = CounterevidenceRetrievalService.execute_query

    async def _guarded_ce_query(self, query_model, research_request_id, limit=10, start_year=None, end_year=None):
        with _locked_state() as state:
            _check_runtime(state)
            if _is_stage_d():
                used = int(state.setdefault("stage_d_used_ce_queries", 0))
                cap = int(state.setdefault("stage_d_ce_active_ceiling", state.setdefault("stage_d_max_ce_queries", 10)))
                cap = min(cap, int(state.setdefault("stage_d_max_ce_queries", 10)))
                if used >= cap:
                    self.repo.update_query_execution(
                        query_id=query_model.id,
                        status="failed",
                        results_count=0,
                        error_message=f"Approved Stage D counterevidence query cap ({cap}) reached.",
                    )
                    return []
                state["stage_d_used_ce_queries"] = used + 1
            else:
                used = int(state["used_ce_queries"])
                cap = int(state["max_ce_queries"])
                if used >= cap:
                    self.repo.update_query_execution(
                        query_id=query_model.id,
                        status="failed",
                        results_count=0,
                        error_message=f"Approved cumulative counterevidence query cap ({cap}) reached.",
                    )
                    return []
                state["used_ce_queries"] = used + 1
        return await orig_ce_query(self, query_model, research_request_id, limit=limit, start_year=start_year, end_year=end_year)

    CounterevidenceRetrievalService.execute_query = _guarded_ce_query  # type: ignore[method-assign]

    # 5. Enforce cumulative hosted LLM cap (<= 5 calls, <= 25000 tokens, <= 3 RPM, pause guard)
    orig_llm_post = ScientificLLMGateway._post_chat_completion.__func__

    @classmethod  # type: ignore[misc]
    def _guarded_llm_post(cls, provider, model, api_key, system_prompt, user_prompt, **kwargs):
        with _locked_state() as state:
            _check_runtime(state)
            if state.get("hosted_llm_paused"):
                raise BudgetExceededError("hosted_llm_paused", 0, 1)
            used_calls = int(state["used_llm_http"])
            cap_calls = int(state["max_llm_http"])
            used_toks = int(state["used_llm_tokens"])
            cap_toks = int(state["max_llm_tokens"])
            if used_calls >= cap_calls:
                raise BudgetExceededError("llm_calls", cap_calls, used_calls + 1)
            if used_toks >= cap_toks:
                raise BudgetExceededError("llm_tokens", cap_toks, used_toks)
            now = time.time()
            rpm = max(1, int(state.get("max_llm_rpm", 3)))
            recent = [ts for ts in state.get("llm_call_timestamps", []) if now - ts < 60.5]
            sleep_for = (60.5 - (now - min(recent))) if len(recent) >= rpm else 0.0
        if sleep_for > 0:
            time.sleep(sleep_for)
        with _locked_state() as state:
            used_calls = int(state["used_llm_http"])
            cap_calls = int(state["max_llm_http"])
            if used_calls >= cap_calls:
                raise BudgetExceededError("llm_calls", cap_calls, used_calls + 1)
            state["used_llm_http"] = used_calls + 1
            state.setdefault("llm_call_timestamps", []).append(time.time())
            call_no = used_calls + 1

        t0 = time.perf_counter()
        try:
            res = orig_llm_post(cls, provider=provider, model=model, api_key=api_key, system_prompt=system_prompt, user_prompt=user_prompt, **kwargs)
            tot = int(res.get("total_tokens", 0))
            with _locked_state() as state:
                state["used_llm_tokens"] = int(state["used_llm_tokens"]) + tot
            _append_jsonl(
                "usage-ledgers/llm_http_ledger.jsonl",
                {
                    "call_no": call_no,
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "provider": provider,
                    "model": res.get("model") or model,
                    "input_tokens": res.get("input_tokens"),
                    "output_tokens": res.get("output_tokens"),
                    "total_tokens": tot,
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    "status": "succeeded",
                },
            )
            return res
        except Exception as exc:
            _append_jsonl(
                "usage-ledgers/llm_http_ledger.jsonl",
                {
                    "call_no": call_no,
                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "provider": provider,
                    "model": model,
                    "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    "status": "failed",
                    "error": f"{type(exc).__name__}: {str(exc)[:180]}",
                },
            )
            raise

    ScientificLLMGateway._post_chat_completion = _guarded_llm_post  # type: ignore[assignment]


_install_live_guards()
