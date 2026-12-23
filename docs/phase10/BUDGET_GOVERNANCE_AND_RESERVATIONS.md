# Persistent Budget Governance & Atomic Reservations

Implemented in [workflow_budget.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/models/workflow_budget.py) and [budget_manager.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/workflow/budget_manager.py).

## 1. Default Safe-Offline Configuration
By default, new workflow runs start with:
* `authorize_llm = False`
* `max_llm_calls = 0`, `max_llm_tokens = 0`, `max_estimated_cost_usd = 0.0`
* `max_provider_queries = 200`
* `max_stage_retries = 2`
* `max_total_runtime_seconds = 1800`

External LLM extractors/verifiers (`LLMEvidenceExtractor`) are explicitly blocked unless `authorize_llm=True` and call budget permits, preventing silent external API consumption from environment variables.

## 2. Two-Phase Atomic Reservation Lifecycle
1. `reserve_budget(run_id, stage_key, resource_type, amount)` verifies `used + sum(active reserved) + requested <= cap`, inserting a `WorkflowBudgetReservation(status="reserved")`. Raises `BudgetExceededError` immediately if exceeded.
2. On stage completion, `commit_reservation()` transitions status to `committed` and increments `used_*` on `WorkflowBudgetPolicy`.
3. On transient failure or cancellation, `release_reservation()` marks `status="released"`, preventing double-charging across retries.
4. When a `BudgetExceededError` occurs inside `WorkflowWorker`, the run cleanly saves a `crash_safe_checkpoint` and transitions to `paused_budget_limit` (resumable after increasing budget or reviewing partial outputs).
