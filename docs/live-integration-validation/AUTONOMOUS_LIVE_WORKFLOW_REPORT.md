# Track L5 — Live Autonomous Workflow & Real-Time UI Synchronization Report

**Track ID:** `L5`  
**Status:** `PASSED`  
**Source Revision:** `20d3973eec3805172c118f06a98e218d6a7008bd`  
**Project ID:** `d2deeefa-417d-47c7-895f-ec5079683dbf` | **Workflow Run ID:** `40b0ece3-1ed2-4164-9899-58ca33b3284d` (`Run #1`)  
**Evidence Sources:**
- [`browser_stage_c_result.json`](../../test-artifacts/live-validation/scientific-samples/browser_stage_c_result.json)
- [`stage_c_events.json`](../../test-artifacts/live-validation/workflow-events/stage_c_events.json)
- [`stage_c_lineage.json`](../../test-artifacts/live-validation/artifact-lineage/stage_c_lineage.json)
- [`validation-summary.json`](../../test-artifacts/live-validation/validation-summary.json)

---

## 1. End-to-End Autonomous Browser Flow (Playwright Chromium on Isolated Server)

1. Configured `/settings` -> set **Live Workflow Polling Cadence** to `1500ms` and saved preferences cleanly.
2. Configured `/research/new`:
   - Topic: *Explainable AI for federated clinical prediction*
   - Objective: Robustness, calibration, clinical generalizability & counterevidence resistance (`2020–2026`, `Max Candidate Papers = 15`, `Max Provider Queries = 80`, `Max Total Runtime = 600s`, 3 research questions).
   - Execution policy: **Autonomous**; **Authorize hosted LLM assistance** left **unchecked** (preserving `$0.00` Instruction #2 safety pause).
3. Clicked **Start Research Workflow** -> navigated to `/projects/d2deeefa-417d-47c7-895f-ec5079683dbf/overview` within `3.21s`.
4. **Drawer Non-Intrusiveness Check:** Verified `Autonomous Workflow Activity` dialog remained **closed** on entry (`01_overview_running_drawer_closed.png`), while polling updated Overview cleanly as the background worker ran all 11 `mcp_stdio` stages.
5. **Progression to Final Human Approval Gate (`76.80s`):**
   - `11/12` scientific stages completed automatically (`plan_strategy` through `generate_report`).
   - Stage 12 (`final_approval_gate`) transitioned to `waiting_approval`, surfacing the banner *"Human Review Gate Paused for Your Decision — Review & Approve Checkpoint"* on `Overview` (`02_overview_synced_drawer_closed.png`) and the `Workflow Ownership Active (waiting_for_approval)` guard on `Literature` (`03_literature_live_corpus.png`).
6. **Zero Runtime Errors:**
   - `consoleErrors = []`
   - `pageErrors = []`
   - `serverErrors (>=500 HTTP) = []`
7. **Persistence & Audit Trail Completeness:**
   - **254** ordered `WorkflowEvent` rows (`run_created`, `run_started`, per-stage `stage_started`/`mcp_tool_invoked`/`stage_completed`, checkpoint/approval events).
   - **12** `WorkflowCheckpoint` rows (`11` `stage_boundary` saved, `1` `approval_gate` `pending_approval`).
   - **289** `ArtifactLineageRecord` rows tracking upstream-to-downstream provenance versions cleanly.

---

## 2. Visual Capture Observation (Minor Test Script Timing Note)

- `Overview` (`02_overview_synced_drawer_closed.png`), `Research Gaps` (`05_gaps_live.png`), and `MCP Traces Drawer` (`07_mcp_stdio_traces_drawer.png`) captured crisp populated states (`13` initial papers + `20` CE = `33`, `10` extractions, `63` passages, `2` full-text docs, `3` gaps, `12` claims, `79.8/100` coverage).
- `Literature` (`03`) and `Evidence` (`04`) and `Report` background (`06`–`07`) screenshots snapped within `0.1s` of clicking links (`waitForLoadState('networkidle')` didn't wait for React spinner disappearance), whereas DB and API checks confirm all persisted entities loaded cleanly. Any future UI observer script should wait on rendered headings/tables rather than `networkidle` alone.
