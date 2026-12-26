# Phase 12 — Runtime Budget Integrity Report (`REV-L01`)

**Review Finding:** `REV-L01` (P1)  
**Primary Modules:**  
- [`workflow_budget.py`](../../backend/app/models/workflow_budget.py)
- [`workflow.py`](../../backend/app/models/workflow.py)
- [`database.py`](../../backend/app/services/persistence/database.py)
- [`workflow_repository.py`](../../backend/app/services/persistence/workflow_repository.py)
- [`budget_manager.py`](../../backend/app/services/workflow/budget_manager.py)
- [`workflow_worker.py`](../../backend/app/services/workflow/workflow_worker.py)
- [`recovery_manager.py`](../../backend/app/services/workflow/recovery_manager.py)
- [`workflow.py` (schemas)](../../backend/app/schemas/workflow.py)

## 1. Root Cause Identified
Before Phase 12:
1. `WorkflowBudgetPolicy.elapsed_runtime_seconds` was recomputed inside `BudgetManager.check_runtime_within_budget()` by summing `s.duration_ms` across `run.stages`.
2. `WorkflowStageExecution.duration_ms` holds only a single per-stage value that `WorkflowRepository.update_stage_status()` **overwrote** on every subsequent attempt — losing runtime consumed by failed attempts, resumed attempts, or selective recomputations after human interventions.
3. `_prepare_next_stage()` transitioned the next stage to `running` and incremented `attempt_count` **before** checking the runtime cap, and if `BudgetExceededError` triggered before execution started, `_pause_for_budget(..., 0.0)` overwrote any prior `duration_ms` with `0.0`.
4. Neither retry backoff sleeps nor slow running stage handlers checked remaining runtime headroom cooperatively, and crash-interrupted `running` stages lost bounded pre-crash active execution time on restart recovery.
5. `check_runtime_within_budget()` was not called after stage completion, so completing the final scientific stage (`generate_report`) over budget could enter `waiting_for_approval` instead of `paused_budget_limit`.

## 2. Implemented Solution
1. **Durable Monotonic Cumulative Accounting:**
   - Added additive column `WorkflowBudgetPolicy.committed_active_runtime_seconds` and `WorkflowStageExecution.cumulative_duration_ms` (via SQLAlchemy models and `_ADDITIVE_COLUMNS` in `database.py`, preserving backward API compatibility of `duration_ms` as the latest attempt's duration).
   - `WorkflowRepository.update_stage_status()` accumulates positive `duration_ms` deltas into `cumulative_duration_ms` without zeroing out prior durations when `duration_ms == 0.0`.
   - `BudgetManager.record_stage_runtime()` monotonically commits active runtime across completed, failed, retried, budget-paused, recovered, and recomputed stage segments.
   - `BudgetManager.compute_active_runtime_seconds()` returns `max(committed, sum(stage.cumulative_duration_ms), sum(stage.duration_ms)) + live_running_stage_seconds`, excluding idle `paused` / `waiting_for_approval` intervals while remaining backward-compatible with fixtures that populate `stage.duration_ms` directly.
2. **Pre-Stage, Retry-Loop, Cooperative Timeout, and Post-Stage Enforcement:**
   - `_prepare_next_stage()` verifies `check_runtime_within_budget()` *before* mutating the next stage into `running` or incrementing `attempt_count`.
   - `WorkflowWorker.execute_run()` enforces remaining runtime headroom before every retry sleep (`delay > remaining`) and bounds async `stage_handler` execution cooperatively via `asyncio.wait(..., timeout=remaining)` to cancel stalled async work without conflating budget timeouts with transient provider `TimeoutError` retries.
   - `_complete_stage_and_maybe_gate()` commits active runtime and enforces `check_runtime_within_budget()` immediately after stage completion so a budget-exceeding final scientific stage pauses cleanly in `paused_budget_limit` after preserving its completed artifact and before entering `final_approval_gate`.
3. **Bounded Crash-Recovery Runtime & Clock Determinism:**
   - `WorkflowRepository.recover_running_stages_runtime()` captures bounded pre-crash active windows (`min(now, worker_lease_expires_at) - started_at`) prior to clearing lease metadata, while preserving `_reconcile_since` in stage metadata so `RecoveryManager.reconcile_stage_if_already_persisted()` still prevents duplicate execution without inflating live runtime deltas.
   - Injected optional `clock` and `now_fn` hooks cleanly into `WorkflowWorker`, `WorkflowRepository`, and `BudgetManager` for zero-sleep deterministic verification.

## 3. Deterministic Verification (`RT-01`..`RT-12`)
Executed offline against isolated temp SQLite storage (`test_phase12_runtime_budget.py`, `test_phase10f_interventions_budget.py`, `test_phase10d_recovery_lineage.py`):
- **Command:** `backend\env\Scripts\python.exe -m pytest -c pytest.ini backend\tests\test_phase12_runtime_budget.py backend\tests\test_phase10f_interventions_budget.py backend\tests\test_phase10d_recovery_lineage.py -q --tb=line -r s`
- **Result:** **9 passed in 14.21s** (zero failures, zero skipped).
- Verified:
  - `RT-01`: Multi-stage active accumulation.
  - `RT-02`: 1,500s + 600s idle `waiting_for_approval` / pause wait excluded cleanly.
  - `RT-03`: Transient retry duration preserved accurately (`3.0s + 2.0s = 5.0s`).
  - `RT-04`: Failed attempt runtime (`5.0s`) + resumed completion (`3.5s`) preserved (`cumulative_duration_ms = 8500.0ms`).
  - `RT-05`: Selective recomputation from `assess_gaps` adds new runtime monotonically (`25.5s -> 27.5s`).
  - `RT-06`: Crash recovery preserves bounded pre-crash lease window (`12.0s`) without charging 30 minutes of server downtime (`1800s`).
  - `RT-07`: Pre-stage budget limit aborts without wiping prior `duration_ms` (`4000.0ms`) or inflating `attempt_count`.
  - `RT-08`: Retry backoff guard prevents sleeping/retrying past remaining budget.
  - `RT-09`: Cooperative `asyncio.wait` stage timeout cleanly cancels runaway async handler and transitions to `paused_budget_limit`.
  - `RT-10`: Final stage completion over budget pauses in `paused_budget_limit` after preserving `generate_report`, before `final_approval_gate`.
  - `RT-11`: Resuming after raising `max_total_runtime_seconds` preserves accumulated runtime and completes within the new limit.
  - `RT-12`: Legacy `stage.duration_ms` direct fixtures act as a safe lower bound in `BudgetManager`.
