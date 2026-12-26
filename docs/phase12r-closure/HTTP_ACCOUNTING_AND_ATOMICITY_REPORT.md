# Phase 12R — HTTP Budget Atomicity & Redirect Accounting Report (`P12-R01` & `P12-R02`)

## Part A — `P12-R01`: Cross-Process / Multi-Session HTTP Budget Atomicity

### 1. Root Cause Confirmed
In Phase 12, `BudgetManager.consume_provider_http_attempt()` and `record_provider_http_outcome()` serialized coroutines only inside a single Python event loop via an in-process `asyncio.Lock`, and then performed read-modify-write in Python (`pol = self.get_policy(...)`, `if used + 1 > cap: ...`, `pol.used_provider_http_attempts = used + 1`). Across independent processes (such as `mcp_stdio` workers) or separate DB sessions sharing one SQLite database:
- Concurrent readers could observe the same pre-increment `used` value and both pass the cap check on the final slot.
- Concurrent telemetry updates could overwrite each other's `provider_http_telemetry` JSON keys.
- In `acquire_provider_http_slot()`, when `active_workflow_run_id` was bound to a run ID whose `WorkflowBudgetPolicy` row was missing (`None`), it silently returned `None` and allowed unmetered outbound HTTP dispatch.
- Stale worker leases were checked only at MCP stage entry rather than right before external HTTP dispatch.

### 2. Implemented Solution
1. **Write-First DB Locking & Conditional SQL Update ([budget_manager.py](../../backend/app/services/workflow/budget_manager.py)):**
   - Added `_acquire_policy_write_lock()` issuing a write-first `UPDATE workflow_budget_policies SET updated_at = :now WHERE workflow_run_id = :rid` on SQLite (acquiring SQLite's RESERVED/writer lock cleanly up to `PRAGMA busy_timeout=5000` *before* reading any snapshot state, avoiding WAL read-upgrade snapshot conflicts) and `SELECT ... FOR UPDATE` on RDBMS dialects like PostgreSQL.
   - Executed conditional SQL increments: `UPDATE workflow_budget_policies SET used_<kind> = used_<kind> + 1 WHERE workflow_run_id = :rid AND (max_<kind> IS NULL OR used_<kind> < max_<kind>)`, rolling back and raising `BudgetExceededError` if `rowcount == 0`.
   - Re-read fresh committed telemetry under the held write lock before merging per-provider keys, preventing concurrent overwrites across sessions or OS processes.
2. **Idempotency Receipts & Stale Worker Fencing ([workflow_budget.py](../../backend/app/models/workflow_budget.py)):**
   - Added `WorkflowHttpAttemptReceipt` (`UNIQUE(workflow_run_id, attempt_key)`) checked inside the write lock so duplicate `attempt_key` evaluations return the previously committed count with zero double-charging.
   - `_verify_worker_fence()` checks active lease ownership (`worker_owner`, `worker_lease_expires_at > utc_now()`, matching `running` `attempt_count`) inside the same transaction whenever `wf_db.info["workflow_fence"]` is present, raising `WorkflowLeaseLost` prior to dialing `httpx`.
3. **Fail-Closed Accounting Guard:** Removed the silent `return None` when `active_workflow_run_id` is bound but `WorkflowBudgetPolicy` is missing, ensuring accounting failures block unmetered external dispatch.
4. **Concurrency Scope & Limits:** Concurrency guarantees are established and tested for **SQLite** (single-writer transaction lock + WAL + `busy_timeout=5000`) across separate DB sessions and independent OS processes. PostgreSQL `.with_for_update()` support is coded by dialect check and was **not** live-tested against a PostgreSQL server in this offline closure.

---

## Part B — `P12-R02`: HTTP Redirect Hop Accounting & SSRF/Header Scrubbing

### 1. Root Cause Confirmed
`DocumentDownloader._fetch_pdf()` previously used `httpx.AsyncClient(timeout=20.0, follow_redirects=True, max_redirects=5)`, consuming only 1 PDF HTTP slot before `client.get()` and running `_validate_safe_remote_url(final_url)` **after** `httpx` had already contacted redirect destinations. Multi-hop redirects could consume up to 5 extra unmetered wire requests, contact internal/localhost redirect targets prior to post-hoc SSRF rejection, or forward sensitive headers cross-origin.

### 2. Implemented Solution
- Added shared `execute_accounted_http_get()`, `is_safe_remote_http_url()`, and `_headers_for_redirect()` in [base_provider.py](../../backend/app/services/providers/base_provider.py), used by both `BaseAcademicProvider._http_get_with_retry()` (`max_redirects=3`) and `DocumentDownloader._fetch_pdf()` (`max_redirects=5`) ([downloader.py](../../backend/app/services/document/downloader.py)):
  - Disables implicit redirects (`follow_redirects=False` on `AsyncClient` so existing client mocks remain 100% compatible).
  - Pre-validates initial URL and every `Location` target via `is_safe_remote_http_url()` (blocking non-HTTP(S) schemes, localhost, `.local`/`.internal`, loopback, private, link-local, reserved, and IPv4-mapped IPv6 addresses *before* acquiring slots or dialing).
  - Acquires an atomic wire HTTP slot via `acquire_provider_http_slot()` **before every hop** (charging initial request and each redirect hop separately to `used_pdf_http_attempts` or `used_provider_http_attempts`, recording sanitized `redirects` telemetry).
  - Detects and aborts redirect cycles (`RedirectLoopError`), enforces `max_redirects` (`RedirectLimitError`), strips `Authorization` / `Proxy-Authorization` / `Cookie` / `x-api-key` headers across differing `(scheme, host, port)` origins, and preserves `MAX_PDF_BYTES`, `%PDF-` magic header, and `401`/`403` paywall checks.

---

## Part C — Verification Evidence (`P12-R01` & `P12-R02`)
- **Command:** `backend\env\Scripts\python.exe -m pytest -c pytest.ini backend\tests\test_phase12r_http_atomicity.py backend\tests\test_phase12_provider_http_accounting.py backend\tests\test_providers.py backend\tests\test_phase10a_hardening.py -q --tb=line -r s`
- **Result:** **21 passed in 19.65s** (zero failures, zero skipped).
- **Verified Scenarios:**
  - Two OS processes (`subprocess.Popen` + synchronized barrier on SQLite) racing for `max_provider_http_attempts=1`: strictly one `OK:1`, one `EXCEEDED`, final DB `used_provider_http_attempts == 1`.
  - Independent DB sessions merging distinct providers in `provider_http_telemetry` without overwrites, plus `attempt_key` idempotency (`0` double-charge).
  - Stale worker fence (`WorkflowLeaseLost`) and missing-policy accounting error blocking `httpx` dial (`dialed == 0`).
  - Real loopback `ThreadingHTTPServer` redirect scenarios: direct `200` (`1` hop), single redirect (`2` hops), multi-hop `302 -> 307 -> 200` (`3` hops), loop abort (`2` hops), paywall `302 -> 403` (`2` hops, `pdf_blocked=1`), `max_redirects=5` exhaustion (`6` hops), budget exhaustion *before* hop 2 (`BudgetExceededError`), SSRF `302 -> http://127.0.0.1/admin` blocked before dial, and cross-origin `Authorization`/`x-api-key` stripping on provider redirect.
