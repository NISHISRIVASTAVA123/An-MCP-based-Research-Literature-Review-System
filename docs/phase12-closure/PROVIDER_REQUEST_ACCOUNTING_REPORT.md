# Phase 12 — Provider HTTP Request Accounting Report (`REV-L03` / `LIVE-DEF-07`)

**Review Finding:** `REV-L03` / `LIVE-DEF-07` (P2)  
**Primary Modules:**
- [`workflow_budget.py`](../../backend/app/models/workflow_budget.py)
- [`database.py`](../../backend/app/services/persistence/database.py)
- [`workflow.py` (schemas)](../../backend/app/schemas/workflow.py)
- [`workflow_repository.py`](../../backend/app/services/persistence/workflow_repository.py)
- [`budget_manager.py`](../../backend/app/services/workflow/budget_manager.py)
- [`base_provider.py`](../../backend/app/services/providers/base_provider.py)
- [`arxiv_provider.py`](../../backend/app/services/providers/arxiv_provider.py)
- [`crossref_provider.py`](../../backend/app/services/providers/crossref_provider.py)
- [`openalex_provider.py`](../../backend/app/services/providers/openalex_provider.py)
- [`semantic_scholar_provider.py`](../../backend/app/services/providers/semantic_scholar_provider.py)
- [`downloader.py`](../../backend/app/services/document/downloader.py)
- [`search_service.py`](../../backend/app/services/literature/search_service.py)
- [`retrieval_service.py`](../../backend/app/services/counterevidence/retrieval_service.py)
- [`counterevidence_orchestrator.py`](../../backend/app/services/counterevidence/counterevidence_orchestrator.py)
- [`scientific_pipeline_adapter.py`](../../backend/app/services/workflow/adapters/scientific_pipeline_adapter.py)

## 1. Semantic Separation: Logical Batches vs Outbound HTTP Attempts
- `max_provider_queries` / `used_provider_queries` remain strictly defined and preserved for backward compatibility as **logical workflow stage/batch dispatches** (e.g., 1 unit per `retrieve_literature` or `retrieve_counterevidence` stage invocation in `McpToolExecutionAdapter`).
- Outbound wire HTTP traffic is now independently metered and enforceable through dedicated additive fields on `WorkflowBudgetPolicy`:
  - `max_provider_http_attempts` (`Optional[int]`) & `used_provider_http_attempts` (`int`): Counts every outbound HTTP GET attempt across academic provider search/DOI operations, pagination, `429` rate-limit retries, `5xx` retries, and request timeouts, while assigning **0 wire attempts** to cache hits (`cache_hits`).
  - `max_pdf_http_attempts` (`Optional[int]`) & `used_pdf_http_attempts` (`int`): Separately accounts and bounds outbound full-text PDF retrieval attempts in `DocumentDownloader._fetch_pdf` (`total_external_http_attempts = used_provider_http_attempts + used_pdf_http_attempts`).
  - `provider_http_telemetry` (`JSON`): Stores sanitized numeric per-provider aggregates (`attempts`, `retries`, `rate_limited`, `timeouts`, `server_errors`, `success`, `cache_hits`, `pdf_attempts`, `pdf_success`, `pdf_blocked`) with zero URLs, API keys, Bearer tokens, or `mailto` emails.

## 2. Architecture & MCP `stdio` Subprocess Propagation
1. **Pre-Dial Atomic Slot Acquisition (`acquire_provider_http_slot`):**
   - Uses loop-scoped per-run `asyncio.Lock` + short-lived isolated DB session (`create_isolated_session(enforce_foreign_keys=False)`) via ambient `active_workflow_run_id` and `active_workflow_db` `contextvars` (set by `tool_execute_workflow_stage_mcp` in both in-memory and `stdio` MCP servers).
   - Enforces `max_provider_http_attempts` and `max_pdf_http_attempts` **before dialing** `httpx.AsyncClient.get`, raising `BudgetExceededError` before issuing the excess wire request.
   - Safe under concurrent `asyncio.gather` provider fan-outs and never commits caller's uncommitted in-flight domain session prematurely.
2. **Clean Exception Propagation (`BudgetExceededError`):**
   - Fixed a critical propagation gap discovered by `HTTP-09` (`stdio` test): all four concrete adapters (`OpenAlexProvider`, `SemanticScholarProvider`, `CrossrefProvider`, `ArxivProvider`), plus `LiteratureSearchService`, `CounterevidenceRetrievalService`, `CounterevidenceOrchestrator`, and `_stage_retrieve_counterevidence`, previously caught generic `Exception` and converted/swallowed `BudgetExceededError` into `ProviderUnavailableError` or empty lists. All paths now re-raise `BudgetExceededError` so `tool_execute_workflow_stage_mcp` -> `McpToolExecutionAdapter` -> `WorkflowWorker` reliably pause the run in `paused_budget_limit`.

## 3. Offline Verification (`HTTP-01`..`HTTP-12`)
Executed completely offline (mocked `httpx.AsyncClient` and proxy-blocked `stdio` MCP subprocess against isolated temp SQLite):
- **Command:** `backend\env\Scripts\python.exe -m pytest -c pytest.ini backend\tests\test_phase12_provider_http_accounting.py backend\tests\test_providers.py backend\tests\test_phase10e_mcp_protocol.py -q --tb=line -r s`
- **Result:** **13 passed in 30.74s** (zero failures, zero skipped).
- Verified `HTTP-01`..`HTTP-12`: logical vs wire separation, all 4 providers (`OpenAlex`, `Semantic Scholar`, `Crossref`, `arXiv`), retries/`429`/timeouts counted accurately, `cache_hits` = 0 HTTP attempts, pre-dial cap blocking, retry abortion on cap exhaustion, counterevidence & PDF HTTP limits/separation, concurrent `asyncio.gather` atomicity, sanitized telemetry, resume preservation, and real MCP `stdio` subprocess cap enforcement + persistence.
