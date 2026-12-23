# Autonomous Workflow Execution, Live Activity & HITL Documentation

## 1. Unified Execution Launch (`NewResearchPage.tsx`)
Researchers define their core research topic, objective, domain, timeframe, and optional questions without pre-filled hardcoded defaults. Three clear execution mode cards map directly to Phase 10 backend policies:
- **Autonomous:** `execution_mode='autonomous'`, `approval_policy='auto_draft'`
- **Collaborative (Recommended):** `execution_mode='collaborative'`, `approval_policy='collaborative'`
- **Guided:** `execution_mode='guided'`, `approval_policy='guided'`

Paid/live LLM usage defaults to disabled (`authorize_llm: false`, `max_llm_calls: 0`), preventing unintended external token consumption. Partial creation failures preserve `createdRequestId` so retry launches the workflow without duplicating the project record.

## 2. Live Activity & Incremental Polling (`WorkflowActivityDrawer.tsx`)
- Uses `listWorkflowEvents(runId, afterSeq, limit, signal)` to fetch only incremental events (`sequence_number`).
- Uses `AbortController` cleanup on close/unmount and stores parent sync callbacks via `useRef` to ensure zero render-triggered polling loops when runs are paused, waiting for approval, or completed.
- Exposes Pause, Resume, Cancel (with `ConfirmDialog`), Checkpoint Approve/Reject cards, live MCP invocation traces (`McpInvocationTrace`), and Budget Governance counters (`WorkflowBudgetStatus`).

## 3. Contextual Human-in-the-Loop Interventions (`HumanInterventionModal.tsx`)
- Supports structured overrides (`screening_override`, `edit_strategy_queries`, `add_user_paper`, `edit_extracted_evidence`, `edit_candidate_gap`, `reclassify_gap_assessment`, `override_counterevidence`, `reject_claim_relationship`, `edit_report_section`) and `natural_language_instruction`.
- Executes `POST /interventions/preview` first to inspect stage-level impact analysis (`preserved_upstream_stages`, `affected_stages`) and obtain `preview_snapshot_hash`.
- Sends `expected_version_token` on Confirm & Apply; recovers gracefully from `HTTP 409 stale_version_conflict` by offering one-click preview refresh; supports `discardWorkflowIntervention` without mutating scientific records.
