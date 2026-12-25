# ResearchMind — Coding Agent Execution Handover (Live Validation Continuation)

> Historical Antigravity handover. For the current checkpoint after Free Plan authorization and Track L3 execution, see [progress](LIVE_VALIDATION_PROGRESS.md) and the [final report](FINAL_LIVE_VALIDATION_REPORT.md). Its pending actions below are retained as handover evidence.

**Handover Timestamp:** `2026-12-26T00:45:01+05:30`  
**Campaign ID:** `live-val-20261225-ea0a7b0`  
**Current Checkpoint:** **Stages A, B, C, and D Complete; `LIVE-DEF-01`–`04` & `08` Fixed & Regression-Verified; Hosted Groq (`Track L3`) Paused Pending User Free-Plan Confirmation; No Commits/Pushes Executed.**

---

## 1. Current Git Branch, HEAD, and Working-Tree Status

- **Branch:** `main`
- **HEAD Revision:** `ea0a7b0652001d695fea88b0e540175f2c223a53` (docs commit on `main`; prior CI-verified application commit was `20d3973eec3805172c118f06a98e218d6a7008bd`, GitHub Actions Run `51808465187`).
- **Git Status (`git status --short`):**
  - Modified (`.gitignore` + `10` backend files + `3` Phase 10 test-result JSONs):
    - `M .gitignore`
    - `M backend/app/services/assessment/coverage_service.py`
    - `M backend/app/services/assessment/ranking_and_direction_service.py`
    - `M backend/app/services/graph/normalization_service.py`
    - `M backend/app/services/reporting/export_service.py`
    - `M backend/app/services/reporting/snapshot_and_readiness_service.py`
    - `M backend/app/services/reporting/writing_agent.py`
    - `M backend/app/services/screening/criteria_evaluator.py`
    - `M backend/app/services/synthesis/gap_generator.py`
    - `M backend/app/services/synthesis/theme_service.py`
    - `M backend/app/services/workflow/budget_manager.py`
    - `M test-artifacts/phase10/test-results/closure_bench_and_mcp_overhead.json`
    - `M test-artifacts/phase10/test-results/multigap_recompute_evidence.json`
    - `M test-artifacts/phase10/test-results/track_ab_comprehensive_summary.json`
  - Untracked:
    - `?? backend/tests/test_live_defects_regression.py`
    - `?? docs/live-integration-validation/`
    - `?? test-artifacts/live-validation/`
- **Important Git Constraint:** Do **NOT** commit, push, reset, stash, or discard any files without explicit user authorization.

---

## 2. Validation Stages & Tracks Status

### Completed Tracks
- **Stage A — `Track L0` (`PASSED`):** Isolated validation paths configured under `test-artifacts/live-validation/`, `.gitignore` updated (`pdfs/`, `staging/`, `quota_state.json`), cross-process guardrail hook created in `test-artifacts/live-validation/harness_hooks/sitecustomize.py`. Production `literature_review.db` verified untouched (`23` `research_requests`).
- **Stage B — `Tracks L1, L2, L4` (`PASSED` / `PASSED_WITH_FINDINGS`):**
  - `L1`: OpenAlex (`200 OK`), Crossref (`200 OK`), arXiv (`200 OK`, 0 hits on exact-quoted 5-word topic), Semantic Scholar (`HTTP 429` after 3 retries handled cleanly); `8` raw -> `6` deduplicated + OpenAlex DOI lookup (`10.1109/icicds70526.2026.11604744`).
  - `L2`: Downloaded & PyMuPDF-parsed IEEE Access 20-page open-access PDF (`10.1109/access.2025.3547343`, `2,536,339` bytes).
  - `L4`: Real `mcp_stdio` handshake & discovery of `115` tools.
- **Stage C — `Tracks L4, L5, L8, L9, L10` (`PASSED` / `PASSED_WITH_FINDINGS` / `PASSED_READ_ONLY`):**
  - `L5` & `L4`: Full Playwright Chromium Autonomous run (`Explainable AI for federated clinical prediction`, `2020–2026`) via isolated FastAPI/Uvicorn + `mcp_stdio` (`11/12` stages in `81.34s`, `0` console/page/5xx errors, `13` initial + `20` counterevidence papers, `2` arXiv OA PDFs, `254` events, `12` checkpoints, `289` lineage rows).
  - `L8`: Full scientific & export audit (`7/7` report exports generated); uncovered `LIVE-DEF-01` through `LIVE-DEF-04` and documented them in `LIVE_DEFECT_CONSOLIDATED_REPORT.md` before code changes.
  - `L9`: Timing, cost (`$0.00`), and HTTP telemetry audit; logged `LIVE-DEF-07` telemetry discrepancy (`WorkflowBudgetPolicy.used_provider_queries = 2` vs `23` Stage C wire HTTP attempts).
  - `L10`: Read-only audit of 4 frozen multi-domain benchmarks (`dataset_service.py`) & `false_gap_rate` (`metrics_service.py`).
- **Stage D — `Tracks L6, L7` & Post-Fix Re-Verification (`PASSED`):**
  - `D0`: Verified patched `ScreeningCriteriaEvaluator` on Stage C's persisted `13`-paper corpus (`Finance` paper `doi_5115eb566c4f982e3bc31dac` changed from `included (0.825)` to **`excluded (0.85)`**).
  - `D1 (L7)`: Live HITL `screening_override` preview, `HTTP 409` stale version token check, `paused_budget_limit` recovery (`LIVE-DEF-08` fix), selective recomputation over `mcp_stdio` (`19` traces, `65` lineage records), generated **`Report v2`** (`repetition_control = 100.0`, PDF `270,716` bytes, `Moderate Coverage 74.0`, `0` Finance / `0` `Unspecified Dataset` gaps), finalized (`HTTP 200`, `completed_with_warnings`), and verified post-finalization immutability (`HTTP 404` on section edit, `HTTP 403` on terminal workflow preview).
  - `D2 (L6a)`: Live Playwright **Collaborative** workflow (`Explainable federated learning in clinical medical imaging`) paused/approved across all `4` gates (`plan_strategy`, `screen_literature`, `assess_gaps`, `final_approval_gate`) -> `completed_with_warnings`, `Manuscript v1 · finalized`, `0` browser errors.
  - `D3 (L6b)`: Live **Guided** workflow (`Explainable AI uncertainty calibration healthcare`) verified direct mutation ownership lock (`PUT /api/research-requests/{id}` -> `HTTP 409`), safe `discard` intervention (`HTTP 200`), stepped `11` sequential checkpoints, and finalized cleanly.

### Pending Validation Tracks / Items
- **`Track L3` — Hosted Groq LLM Verification (`PAUSED_UNVERIFIED_BILLING`):**
  - **Only remaining live execution track.**
  - `5` authorized completion attempts (`openai/gpt-oss-120b`, `<= 25,000` combined tokens, `<= 3 RPM`, `USD 0.00`) have **`0` consumed** (`hosted_llm_paused = true`).
  - Blocked until the user explicitly confirms in chat that their Groq Console organization is on the **Free Plan with paid usage disabled**.
- **Documented Open Limitations (Not Pending Fixes Unless Requested):**
  - `LIVE-DEF-05` (External provider limitation: unauthenticated S2 `HTTP 429`; ScienceDirect `HTTP 403` paywall).
  - `LIVE-DEF-07` (Observability discrepancy: `used_provider_queries` counts logical stage calls `2` vs wire HTTP retries/PDFs).
  - `Track L10` large-scale benchmarking (explicitly excluded by prompt unless separately authorized).

---

## 3. Summary of `LIVE-DEF-01`–`LIVE-DEF-04` (Plus `LIVE-DEF-08`)

*(Detailed 10-field root-cause analysis resides in [`LIVE_DEFECT_CONSOLIDATED_REPORT.md`](LIVE_DEFECT_CONSOLIDATED_REPORT.md) and [`LIVE_DEFECT_REGISTER.md`](LIVE_DEFECT_REGISTER.md).)*

1. **`LIVE-DEF-01` (P2 Application Defect — Screening):** *"Artificial Intelligence in Finance..."* (`doi_5115eb566c4f982e3bc31dac`) was auto-included (`0.825`) on generic overlap (`explainable`, `prediction`) and objective stop-words (`that`, `while`).
   - **Fix:** `backend/app/services/screening/criteria_evaluator.py` — added `_GENERIC_RESEARCH_TOKENS` & expanded `stop_words`; enforces domain/task qualifier overlap before auto-inclusion.
   - **Status:** **FIXED & VERIFIED** (`D0` live corpus check -> `excluded`, `test_live_defects_regression.py` passed).
2. **`LIVE-DEF-02` (P2 Application Defect — Synthesis Placeholders):** `"Unspecified Dataset"` and `"Unspecified Study Design..."` promoted into Themes `3.2`/`3.6`, Rank `#1` gap, and Section 11 datasets.
   - **Fix:** `normalization_service.py` (`is_placeholder_entity`), `theme_service.py`, `gap_generator.py`, `ranking_and_direction_service.py`.
   - **Status:** **FIXED & VERIFIED** (`0` placeholder gaps/themes in `Run #1 v2`, `D2`, `D3`, and unit tests).
3. **`LIVE-DEF-03` (P3 Application Defect — Formatting, Repetition & PDF Size):** Truncated future-work fragment `"...AI in finance by"` bypassed malformed check; identical RQ1–RQ3 answers & boilerplate (`repetition_control = 40.0`); `9.05 MB` PDF.
   - **Fix:** `gap_generator.py`, `snapshot_and_readiness_service.py`, `writing_agent.py`, `ranking_and_direction_service.py`, `export_service.py` (`doc.subset_fonts()` + `garbage=4, deflate=True, clean=True`).
   - **Status:** **FIXED & VERIFIED** (`Report v2` `repetition_control = 100.0`, PDF `270,716` bytes, differentiated RQs, `test_live_defects_regression.py` passed).
4. **`LIVE-DEF-04` (P3 Application Defect — Coverage Calibration):** `coverage_service.py` awarded `79.8/100` (`high_coverage`) with `0/4` included PDFs, `4` included papers, and `21/27` failed CE queries.
   - **Fix:** `backend/app/services/assessment/coverage_service.py` — added conservative `moderate_coverage` cap (`min(score, 74.0)`) for tiny included corpora, missing included full texts, or `>= 50%` failed CE queries.
   - **Status:** **FIXED & VERIFIED** (`Run #1 v2` request coverage `74.0 / moderate_coverage` + `test_live_defects_regression.py` passed).
5. **`LIVE-DEF-08` (P2 Application Defect — Runtime Budget Idle Accounting, Discovered in Stage D):** Resuming `Run #1` after `18` min human pause triggered `paused_budget_limit` (`1133.97s > 600s`) because `BudgetManager` counted idle pause time since `run.started_at`.
   - **Fix:** `backend/app/services/workflow/budget_manager.py` — sums active stage `duration_ms` plus in-flight `running` stage time.
   - **Status:** **FIXED & VERIFIED** (Resumed `Run #1` cleanly through `D1`).

---

## 4. Regression Tests Executed & Results (After Final Backend Source Edits)

- **Targeted `LIVE-DEF` Regression Suite:**
  - Command: `backend\env\Scripts\python.exe -m pytest backend\tests\test_live_defects_regression.py -q`
  - Result: **`5 passed in 1.31s`**
- **Complete Backend Offline Regression Suite:**
  - Command: `backend\env\Scripts\python.exe -m pytest backend\tests -q`
  - Result: **`216 passed in 237.16s (0:03:57)`** (`0` failed, `0` skipped; includes `211` existing + `5` new tests)
- **Complete Frontend Unit & Build Verification (PowerShell execution policy requires `.cmd` wrappers):**
  - Command: `cd frontend ; npx.cmd vitest run ; npm.cmd run build`
  - Result: **`9 test files, 41 passed (16.89s)`**; **`tsc && vite build` passed in `4.41s`** (`485.33 kB` bundle, `137.89 kB` gzip).

---

## 5. External Budgets & Cumulative Usage Reconciliation

| Resource | Stage B+C Approved / Used | Stage D Approved / Used | Combined Consumed | Remaining Available |
|---|---:|---:|---:|---:|
| Academic HTTP Wire Attempts | `80` / **`39`** | `40` / **`18`** | **`57`** | **`63`** (Stage B+C `41` unused + Stage D `22` unused) |
| Initial Canonical Corpus Limit | `15` / `13` (`Run #1`) | `6` / `12` (`Collab`), `5` (`Guided`) | Within limits | — |
| Accessible OA PDF Downloads | `3` / **`3`** | `2` / **`2`** (`1` OA + `1` `403`) | **`5`** (`4` cached PDFs) | **`0`** (`+0` unused) |
| Counterevidence Search Queries | `10` / **`10`** | `10` / **`10`** | **`20`** | **`0`** (`+0` unused) |
| Hosted Groq Completions | `5` / **`0`** (+1 GET `/models`) | `0` extra / **`0`** | **`0`** | **`5` (PAUSED)** |
| Hosted Combined Tokens | `25,000` / **`0`** | `0` extra / **`0`** | **`0`** | **`25,000` (PAUSED)** |
| Paid Monetary Cost | `USD 0.00` / **`$0.00`** | `USD 0.00` / **`$0.00`** | **`USD 0.00` (Confirmed)** | `USD 0.00` |
| Max Runtime Windows | `600s` / `81.34s` | `600s` / `95.17s` | Completed in window | — |

### Groq Billing Authorization Status (`Track L3`)
- Runtime config: `LLM_ENABLED=true`, `LLM_PROVIDER="groq"`, `LLM_MODEL="openai/gpt-oss-120b"`, `HAS_LLM_API_KEY=true`, `LLM_ALLOW_PAID_USAGE=false`, `LLM_MAX_REQUESTS_PER_MINUTE=3`, `LLM_MAX_REQUESTS_PER_DAY=50`.
- `RequestQuotaManager.check_model_pricing_policy` returns **`free_tier_candidate_unverified_billing`**.
- Read-only `GET https://api.groq.com/openai/v1/models/openai/gpt-oss-120b` returned `200 OK` (`active=true`, `owned_by=OpenAI`), which does not prove Free Plan billing.
- **State in `live_guard_state.json`:** `"hosted_llm_paused": true`. Do **NOT** execute Groq completions until the user confirms Free Plan + paid usage disabled.

---

## 6. Isolated Validation Environment, Artifacts, Processes & Historical Files

- **Production Database (DO NOT MODIFY):** `d:\projects\An-MCP-based-Research-Literature-Review-System\literature_review.db` (`23` `research_requests`).
- **Isolated Runtime Paths (`test-artifacts/live-validation/`):**
  - `live_validation.db` (contains `Run #1` `d2deeefa...`, `Collab` `1d1114c2...`, `Guided` `850e2c36...`)
  - `live_guard_state.json` (persistent cross-process Stage B+C+D budget & pause state)
  - `harness_hooks/sitecustomize.py` (enforces caps & `RESEARCHMIND_FORCE_MCP_STDIO=1` cleanly)
  - `pdfs/` (incl. `reusable_cache/` with `4` OA PDFs), `staging/`, `report-exports/`, `quota_state.json` (git-ignored)
  - `provider-results/http_audit.jsonl`, `provider-results/http_audit_stage_d.jsonl`, `provider-results/stage_b_l1.json`
  - `scientific-samples/detailed_scientific_audit.json`, `scientific-samples/stage_b_l2_pdf_audit.json`, `scientific-samples/browser_stage_c_result.json`, `scientific-samples/stage_d_collab_browser.json`
  - `validation-summary.json`, `stage_d_summary.json`, `usage-ledgers/groq_preflight_check.json`
  - `mcp-traces/`, `workflow-events/`, `artifact-lineage/`, `screenshots/01..09.png`, `execution-logs/`
- **Active Processes / Background Tasks:** **None** (`No background tasks are currently running`; isolated Uvicorn/Chromium processes exited cleanly after `run_stage_bc.py` & `run_stage_d.py`).
- **Historical Phase 10 JSONs Modified During Full `pytest` Run:**
  - `test-artifacts/phase10/test-results/closure_bench_and_mcp_overhead.json`
  - `test-artifacts/phase10/test-results/multigap_recompute_evidence.json`
  - `test-artifacts/phase10/test-results/track_ab_comprehensive_summary.json`
  - These were rewritten automatically by `test_phase10_comprehensive_verification.py` / `test_phase10_closure_verification.py` during the `216 passed` run. Ask the user before running `git checkout -- test-artifacts/phase10/` or staging them.

---

## 7. Remaining Documentation & Exact Next Action

### Remaining Documentation Tasks (After `Track L3` Runs)
- After executing the 5 paused Groq completion calls (once user confirms Free Plan), update:
  - `docs/live-integration-validation/LIVE_LLM_EXECUTION_AND_USAGE_REPORT.md` (actual token counts, latency, attribution `llm_live` vs `llm_cached` vs `deterministic_fallback`, budget ledger reconciliation)
  - `docs/live-integration-validation/LIVE_DEFECT_REGISTER.md` (`LIVE-DEF-06` -> resolved/closed)
  - `docs/live-integration-validation/LIVE_VALIDATION_PROGRESS.md` & `FINAL_LIVE_VALIDATION_REPORT.md`

### Exact Next Action & Command (STOP GATE FIRST)
1. **Wait for explicit user confirmation** on:
   - (a) Groq Console organization is on the **Free Plan with paid usage disabled**,
   - (b) Whether to keep or restore `test-artifacts/phase10/test-results/*.json`, and
   - (c) Whether to commit/push changes after `Track L3` (plus optional `v1.0.0-engineering` tag).
2. **Immediately after user confirms Groq Free Plan**, create a small isolated Stage D/L3 runner `test-artifacts/live-validation/run_track_l3_groq.py` (enforcing `hosted_llm_paused = False` inside `live_guard_state.json`, `max_llm_http = 5`, `max_llm_tokens = 25000`, `max_llm_rpm = 3`, `LLM_ALLOW_PAID_USAGE = false`, bound to `live_validation.db` + `sitecustomize.py`, testing `ScientificLLMGateway` across Phase 2 extraction / Phase 6 claim verification / Phase 7 gap direction / Phase 8 manuscript polishing on existing real corpus papers with `0` extra academic HTTP calls) and execute outside sandbox for Groq network access:
   ```powershell
   backend\env\Scripts\python.exe test-artifacts\live-validation\run_track_l3_groq.py
   ```
   *(If user declines or Groq remains unconfirmed/billed, leave `Track L3` as `PAUSED_UNVERIFIED_BILLING` and proceed only to Git commit/push decision upon explicit approval.)*
