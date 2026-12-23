# Phase 11 Frontend Integration — Verified Backend Contract & Handoff Specification

This specification summarizes the exact persisted Phase 10 REST API, schemas, state machine, mutation locking rules, and open P3 frontend items so the Phase 11 UI redesign can build against verified backend contracts without modifying scientific logic.

---

## 1. Phase 10 Workflow Control Plane Endpoints (`backend/app/api/routes/workflow_routes.py`, prefix `/api`)

| Method | Endpoint | Purpose & Key Params / Body |
|---|---|---|
| `POST` | `/api/research-requests/{request_id}/workflows` | Create & optionally start workflow (`WorkflowStartRequest`: `execution_mode`, `approval_policy`, `checkpoint_policies`, `budget`, `start_immediately`, `background`) |
| `GET` | `/api/research-requests/{request_id}/workflows` | List historical and active `WorkflowRunResponse` entries for a project |
| `GET` | `/api/workflows/{run_id}` | Poll live `WorkflowRunResponse` (`status`, `current_stage_key`, `stages`, `checkpoints`, `budget`) |
| `POST` | `/api/workflows/{run_id}/start` | Start created workflow (`background: bool = True`) |
| `POST` | `/api/workflows/{run_id}/pause` | Pause running workflow (`reason: str`) |
| `POST` | `/api/workflows/{run_id}/resume` | Resume paused/waiting/interrupted/budget-paused workflow (`background: bool = True`) |
| `POST` | `/api/workflows/{run_id}/cancel` | Cancel active or resumable workflow (`reason: str`) |
| `POST` | `/api/workflows/{run_id}/checkpoints/{checkpoint_id}/approve` | Approve gate (`WorkflowCheckpointDecisionRequest`, `auto_resume: bool`, `background: bool`) |
| `POST` | `/api/workflows/{run_id}/checkpoints/{checkpoint_id}/reject` | Reject gate and transition cleanly to `paused` |
| `GET` | `/api/workflows/{run_id}/events` | Ordered event timeline (`after_seq`, `limit` -> `List[WorkflowEventResponse]`) |
| `GET` | `/api/workflows/{run_id}/budget` | Live `WorkflowBudgetStatusResponse` (calls, tokens, queries, cost, elapsed runtime) |
| `GET` | `/api/workflows/{run_id}/mcp-traces` | Persisted `McpInvocationTraceResponse` rows (transport, latency, arguments digest, status) |
| `GET` | `/api/workflows/{run_id}/lineage` | Artifact dependency & version lineage (`stage_key` optional filter) |
| `POST` | `/api/workflows/{run_id}/interventions/preview` | Non-mutating validation + affected-stage impact preview + version token (`HumanInterventionRequest`) |
| `POST` | `/api/workflows/{run_id}/interventions` | Validate & apply confirmed intervention (`409` on stale `expected_version_token`), optionally `auto_recompute` |
| `POST` | `/api/workflows/{run_id}/interventions/discard` | Discard proposed intervention (`HumanInterventionDiscardRequest`, `auto_resume`) cleanly |
| `GET` | `/api/workflows/{run_id}/interventions` | Intervention audit history (`List[HumanInterventionResponse]`) |
| `POST` | `/api/workflows/{run_id}/reports/{report_id}/finalize` | Mandatory human finalization gate (executes validation/staleness gates, resolves `final_approval_gate`) |

---

## 2. State Machine, Stages, Policies & Interventions (`workflow_state_machine.py`, `intervention_manager.py`)

- **Run Status Sets:**
  - `RUN_ACTIVE_STATES`: `{"queued", "running", "cancelling"}`
  - `RUN_LOCK_STATES` (ownership lock enforced across Phases 1–8): `{"queued", "running", "cancelling", "paused", "paused_budget_limit", "waiting_for_approval", "waiting_for_human_input", "interrupted_by_restart"}`
  - `RUN_RESUMABLE_STATES`: `{"created", "paused", "paused_budget_limit", "waiting_for_approval", "waiting_for_human_input", "failed", "interrupted_by_restart"}`
  - `RUN_TERMINAL_STATES`: `{"completed", "completed_with_warnings", "completed_insufficient_evidence", "cancelled"}`
- **Canonical Ordered `WORKFLOW_STAGES` (12 Stages, Phases 1–8):**
  1. `plan_strategy` (P1)
  2. `retrieve_literature` (P1)
  3. `screen_literature` (P2)
  4. `retrieve_documents` (P2)
  5. `extract_evidence` (P2)
  6. `build_evidence_graph` (P3)
  7. `synthesize_literature` (P4)
  8. `retrieve_counterevidence` (P5)
  9. `verify_claims` (P6)
  10. `assess_gaps` (P7)
  11. `generate_report` (P8)
  12. `final_approval_gate` (P8 — always gated before report finalization)
- **Execution Modes & Policies:** `execution_mode` in `{"autonomous", "collaborative", "guided"}`; `approval_policy` in `{"auto_draft", "review_strategy", "collaborative", "strict_checkpoints", "guided"}`.
- **Supported Interventions (`SUPPORTED_INTERVENTIONS`):** `edit_strategy_queries`, `screening_override`, `add_user_paper`, `upload_paper_pdf`, `edit_extracted_evidence`, `edit_candidate_gap`, `override_counterevidence`, `override_claim_verification`, `reject_claim_relationship`, `reclassify_gap_assessment`, `edit_report_section`, `adjust_scope_or_criteria`, `natural_language_instruction`.

---

## 3. Mutation Locking & UI Navigation Expectations (CRITICAL FOR PHASE 11)

1. **Expect HTTP `409 Conflict` on Legacy Phase 1–8 Direct Mutation Endpoints Whenever a Workflow Is in `RUN_LOCK_STATES`:**
   - All mutating Phase 1–8 REST routes (strategy edits, search, screening overrides, PDF upload/retrieval, evidence extraction/passage edits, graph build/sync, gap review, counterevidence searches/reviews, claim generation/verification/reassess/reviews, coverage/gap assessment/ranking/directions, report creation/outline/generate/regenerate/edit/style/validate/finalize, plus `PUT`/`DELETE /api/research-requests/{id}`) return `409` while a workflow owns that `research_request_id` (including paused, waiting_for_approval, budget-paused, and interrupted runs).
   - **Phase 11 UI MUST route edits during a workflow through `/api/workflows/{run_id}/interventions/preview` + `/api/workflows/{run_id}/interventions` (passing `expected_version_token`), NOT legacy Phase 1–8 `POST`/`PUT` endpoints!**
   - **Permitted While Locked:** All `GET` read endpoints (to inspect intermediate results at any stage) and `POST /api/reports/{report_id}/export` (for exporting completed/finalized reports).
2. **Phase 9 Evaluation Isolation:** Keep `/api/evaluation/*` standalone and independent from `/api/workflows/*`; deep links such as `/evaluation/:id/metrics/:slug` remain served cleanly by SPA fallback (`backend/app/main.py`).
3. **Open P3 Frontend Cleanup Handed Off (`DEF-10-12`):**
   - Fix React DevTools static-flag warning on `<HistoryModal>` reload in `src/App.tsx`.
   - Clean up trailing JSX placeholder artifacts (`)}`, `( )`) inside Screening/Synthesis/Counterevidence button `title` tooltips.
