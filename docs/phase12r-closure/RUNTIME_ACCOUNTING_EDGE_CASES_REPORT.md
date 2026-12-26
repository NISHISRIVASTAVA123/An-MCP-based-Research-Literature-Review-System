# Phase 12R Stage D — Runtime Accounting Idempotency, Lease Transfer & Recovery Edge Cases (`P12-R04`)

**Status:** `FIXED_AND_VERIFIED`  
**Verification Run:** `pytest -c pytest.ini backend/tests/test_phase12r_runtime_edge_cases.py backend/tests/test_phase12_runtime_budget.py backend/tests/test_phase10d_recovery_lineage.py backend/tests/test_phase10f_interventions_budget.py -q --tb=line -r s` -> **11 passed in 15.92s** (`LLM_ENABLED=false`, offline loopback proxy blocks).

---

## 1. Confirmed Pre-Fix Defects (`P12-R04`)

1. **Lease-Window Overwrite Prior to Recovery Measurement:**
   - In `WorkflowWorker._acquire_lease_and_start()` (`backend/app/services/workflow/workflow_worker.py:L256-L260`), `repo.acquire_worker_lease()` previously overwrote `run.worker_lease_expires_at = now + 120s` *before* `repo.recover_running_stages_runtime(run, now)` inspected `run.worker_lease_expires_at`. Consequently, the bounded recovery ceiling became the new worker's future lease instead of the crashed worker's expired lease, permitting downtime between lease expiry and takeover to be charged against active runtime.
2. **Lack of Per-Attempt Runtime Charge Idempotency:**
   - Duplicate completions (`_complete_stage_and_maybe_gate`), delayed failure handlers (`_handle_stage_failure`), lease-timeout boundary exits (`workflow_worker.py:L635`), or repeated recovery calls (`recover_running_stages_runtime`) on the same `(stage_id, attempt_count)` could double-charge `cumulative_duration_ms` and `committed_active_runtime_seconds`.
   - Furthermore, stale workers holding an outdated `worker_owner` or earlier `expected_attempt` were not consistently rejected before persisting completion/failure transitions or budget charges.
3. **Post-Stage Approval Gate Ordering:**
   - In collaborative and guided runs, `_complete_stage_and_maybe_gate()` created a pending checkpoint / transitioned to `waiting_for_approval` *before* checking `BudgetManager.check_runtime_within_budget()`, allowing runs whose stage had just exhausted `max_total_runtime_seconds` to enter `waiting_for_approval` instead of pausing deterministically at `paused_budget_limit`.

---

## 2. Implemented Corrections

| Component | File & Line Range | Correction |
|---|---|---|
| Additive Schema Tracking | `backend/app/models/workflow.py:L104`, `backend/app/services/persistence/database.py` | Added `WorkflowStageExecution.last_recorded_runtime_attempt` (`Integer`, default `0`, non-nullable) with idempotent `_ADDITIVE_COLUMNS` startup migration. |
| Bounded Pre-Takeover Lease & Idempotent Recovery | `backend/app/services/persistence/workflow_repository.py:L287-L405`, `backend/app/services/workflow/workflow_worker.py:L256-L260` | Captured `prior_lease_exp = run.worker_lease_expires_at` before calling `acquire_worker_lease()`, passed `lease_bound=prior_lease_exp` to `recover_running_stages_runtime()`, and gated both recovery accumulation and `update_stage_status` duration accumulation on `last_recorded_runtime_attempt < attempt_marker`. |
| Ownership, Attempt Fence & Approval Gate Ordering | `backend/app/services/workflow/workflow_worker.py:L213,L224,L409-L434,L635,L683-L696` | Added `expected_attempt` parameter and ownership verification across completion and failure paths; verified `check_runtime_within_budget()` after completed stage persistence *before* transitioning collaborative/guided `needs_approval` stages to `waiting_for_approval`. |

---

## 3. Verified Scenarios (`backend/tests/test_phase12r_runtime_edge_cases.py`)

All 11 scenarios across `test_phase12r_runtime_edge_cases.py` (2 comprehensive tests), `test_phase12_runtime_budget.py` (4 tests), `test_phase10d_recovery_lineage.py` (3 tests), and `test_phase10f_interventions_budget.py` (2 tests) passed:

1. Duplicate completion of the same `(stage_id, attempt_count)` charges active runtime once.
2. Stale worker after lease takeover (`worker-A` after `worker-B` takes lease) cannot commit stage results or budget charges.
3. Recomputed stages preserve prior runtime and accumulate monotonically without decreasing.
4. Repeated `recover_running_stages_runtime()` calls on the same running attempt are idempotent.
5. Pre-takeover `prior_lease_exp` bounds recovery runtime prior to overwriting `worker_lease_expires_at`.
6. Crash recovery + `mark_interrupted_runs_on_startup()` preserves previously consumed runtime and reconciles persisted domain artifacts (`SearchStrategy` / `StrategyQuery`).
7. Idle pause wait (`600s` between runs) adds zero active runtime.
8. Resuming `paused_budget_limit` without raising `max_total_runtime_seconds` remains `paused_budget_limit`.
9. Post-stage runtime exhaustion overrides collaborative/guided `needs_approval` transitions into `paused_budget_limit` without creating dangling pending checkpoints.
10. Permanent/retryable failure handlers obey `expected_attempt` and `last_recorded_runtime_attempt` guards.
11. Lineage invalidation + fast resume strictly increases `elapsed_runtime_seconds`.
