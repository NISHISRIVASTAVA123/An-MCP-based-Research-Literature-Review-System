# Phase 11R - Playwright Real Browser End-to-End Verification Report

## Latest Verified Remote CI & Local State (`20d3973eec3805172c118f06a98e218d6a7008bd`)

- **Remote GitHub Actions ([Run 51808465187](https://github.com/NISHISRIVASTAVA123/An-MCP-based-Research-Literature-Review-System/actions/runs/51808465187)):** `npm run test:e2e` passed **5 passed, 0 failed, 0 skipped** in **46.0 s**; the previously failing comprehensive autonomous browser scenario passed in **29.7 s**.
- **Local Windows confirmation (`20d3973`):** `npm.cmd run test:e2e` passed **5 passed in 48.1 s** after **3 consecutive** isolated targeted repetitions (`31.5 s`, `31.9 s`, `32.8 s`) passed with zero flakiness.

## Historical Earlier Closure Replay (Pre-`20d3973`)

`npm.cmd run test:e2e` against a fresh production build: **5 passed, 0 failed, 0 skipped**, **46.9 s** Playwright time (**54.54 s** command time), exit **0**. No unexpected 5xx, console errors or uncaught page exceptions occurred in the four guarded scenarios. The network recovery scenario deliberately returned HTTP 503 and asserted preservation and recovery.

- **Autonomous:** the isolated MCP stage gates held actual outputs while the browser opened Literature, Evidence, Research Gaps and Report. All four updated without reloading or opening the activity drawer. The same run verified synthetic PDF staging checksum, successful parsing, new full-text page provenance, candidate title and description readback, persisted MCP traces, and the workflow final-approval HTTP contract.
- **Rich corpus:** verified pagination/filtering beyond 100 papers, accessible evidence table and keyboard provenance navigation, rejected/restored claim links, counterevidence review, report rendering and standalone finalization, foreign paper scoping, all four Evaluation Lab routes without starting an experiment, and five responsive widths.
- **Collaborative and Guided:** both reached backend-generated checkpoints; approval advanced the run and Guided rejection left the next stage pending and blocked a direct resume.
- **Navigation and recovery:** an intentional retrieval failure preserved existing literature rows, retry recovered, and a delayed previous-project response could not populate the new workspace.

Earlier candidate runs caught an invalid PDF input locator, a mismatched evidence display assertion, an ambiguous recent-project locator and a scientific blocker caused by an archived gap entering the current report snapshot. These were corrected and replayed. The remainder of this document describes the historical three-scenario harness.

## Harness Architecture
- **Command:** `Set-Location frontend; npm.cmd run test:e2e` (`..\backend\env\Scripts\python.exe e2e/run_e2e.py`)
- **Runtime Environment:** Real FastAPI + Uvicorn server (`127.0.0.1:8125`) serving the compiled `frontend/dist` production SPA against an isolated SQLite database (`test-artifacts/phase11r/e2e.db`), driven by Chromium headless (`playwright-core` `chromium-1223`). External academic provider HTTP calls and LLM extraction were deterministically stubbed via `frontend/e2e/e2e_stubs/sitecustomize.py` (`RESEARCHMIND_E2E_STUB=1`, `LLM_ENABLED=false`). External Google Fonts requests were fulfilled with empty CSS in the offline test environment while keeping runtime console, uncaught page error, and HTTP 5xx assertions strict (`assertClean()`).

## E2E Execution Summary
- **Result:** **`3 passed (32.8s)`**, **`0 failed`**
- **Runtime Guards:** `consoleErrors = []`, `pageErrors = []`, `serverErrors = []` across all 3 tests.

### Real Browser Bugs Discovered & Fixed During E2E Execution
1. **`ProjectWorkspaceLayout.tsx` Status-Transition `AbortError` Race:** Transitioning `workflow.status` from `running` to `waiting_for_approval` triggered `useEffect` cleanup (`controller.abort()`) mid-`Promise.all`, causing `.catch(() => [])` to overwrite fetched MCP traces with `[]`. Fixed by keying polling cleanup on boolean `workflowActive`, switching to `Promise.allSettled`, and skipping state updates when `signal?.aborted`.
2. **`WorkflowActivityDrawer.tsx` MCP Trace Status Badge:** Backend persists `status="succeeded"` while UI checked `tr.status === 'success'`, rendering succeeded traces with a `'danger'` badge. Fixed to accept `'succeeded' | 'success' | 'reconciled'` for `'success'` tone.
3. **`HumanInterventionModal.tsx` Inline-Prop Reset Bug:** Parent re-renders passing inline `initialStructuredPayload` literals triggered `useEffect` resets mid-preview, wiping user input and clearing `preview`. Fixed with `openInitKeyRef` value-based signature tracking.
4. **`frontend/src/services/api.ts` `finalizeResearchReport()` Contract Mismatch:** Sent `{ acknowledged_warnings, finalized_by }` without required `action: 'finalize_report'` from `ReportReviewRequest`, causing HTTP `422` when finalizing non-workflow reports. Fixed payload contract (`action: 'finalize_report'`, `reviewer_id`).

### Covered Scenarios (1–12) & Captured Screenshots (`test-artifacts/phase11r/screenshots/`)
- **Test 1 (`21.6s`) — Scenarios 1, 3, 6, 7, 12:** Settings preference persistence (`1500ms`), New Research creation & Autonomous launch with drawer closed, background stage advancement & Overview update, Literature tab hydration, Documents PDF upload via staged HITL flow + preview + apply + recompute settlement, Activity Drawer `MCP Traces` inspection (`scenario_autonomous_mcp.png`), Gap Reclassification modal preview + apply + recompute.
- **Test 2 (`7.6s`) — Scenarios 4, 5, 8, 9, 10, 11, 12:** Large corpus Overview (`105` initial + `8` counterevidence = `113`), pre-pagination `counterevidence` role filter, Report GFM table, Claim Provenance expansion, Outline approval, Validation Warning acknowledgment, Immutable Report Finalization (`Finalized (Immutable)`), Evidence Graph subset indicator (`Showing 60 of 75 matching nodes` -> `Show All (75)`), Claim 6-link expansion + Reject Link / Restore Link, Gap Detail explicit `0.5/100` & `N/A` formatting (no `50%` inflation), Counterevidence `Mark Not Relevant` -> `Human Reviewed`, cross-project foreign route isolation (`paper-e2e-foreign` blocked), Evaluation Lab (`/evaluation/exp-e2e-1`, `scenario_evaluation_lab.png`), Metric Explorer (`/evaluation/exp-e2e-1/metrics/false_gap_rate`, `scenario_metric_explorer.png`), MCP Execution Traces Audit tab (`/mcp`), responsive viewports (`390x844`, `768x1024`, `1440x900`) & desktop screenshot (`scenario_large_overview_desktop.png`).
- **Test 3 (`1.3s`) — Scenario 2:** Collaborative mode execution, custom approval gate pause (`Awaiting Approval`), checkpoint approval (`Approve & Continue`), and workflow advancement.
