# Crash Recovery, Transient Retries & Reconciliation

Implemented across [workflow_worker.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/workflow/workflow_worker.py), [retry_policy.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/workflow/retry_policy.py), [checkpoint_manager.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/workflow/checkpoint_manager.py), and [recovery_manager.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/workflow/recovery_manager.py).

## 1. Bounded Transient Retry Policy
* **Transient Failures:** `ProviderRateLimitError`, `ProviderTimeoutError`, `ProviderUnavailableError`, `httpx.TimeoutException`/`ConnectError`/`NetworkError`, `TimeoutError`, `asyncio.TimeoutError`, and SQLite lock/busy `OperationalError` trigger bounded exponential backoff + jitter up to `max_stage_retries`, emitting `stage_retried` events.
* **Permanent Failures:** Validation/domain `ValueError` and authorization errors fail immediately without wasting retries.

## 2. Startup Crash Recovery ([main.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/main.py))
`recover_interrupted_workflows_on_startup()` executes during FastAPI lifespan startup:
* Runs stranded in `queued` or `running` transition to `interrupted_by_restart` (incrementing `recovery_attempt_count`), stranded `cancelling` runs finalize to `cancelled`, worker leases clear, active `running` stages reset to `pending` while keeping original `started_at`, completed checkpoints remain intact, and a `run_recovered` event is appended.

## 3. Crash-Boundary Artifact Reconciliation
When resuming a crashed stage (`attempt_count > 1`) or handling an MCP timeout (`McpInvocationTimeoutError`), `RecoveryManager.reconcile_stage_if_already_persisted()` checks `SearchStrategy`, `ScreeningRun`, `GraphBuildRun`, `SynthesisRun`, `ClaimVerificationRun`, and `ResearchReport` timestamps (`>= stage.started_at`). If the artifact already committed before the crash, it reconciles the stage/trace cleanly without duplicate execution.
