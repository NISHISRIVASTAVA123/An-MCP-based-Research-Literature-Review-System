# Recovery, Retries & Concurrency Verification Report

**Test Cases Covered:** `REC-01`, `REC-02`, `REC-03`, `RET-01`, `RET-02`, `CON-01`, `CON-02`, `CON-03`, `CON-04`

---

## 1. Recovery & Crash Reconciliation (`REC-01..03`)

- **`REC-01` (Backend Startup Recovery):** Verified in `test_startup_recovery_resets_stranded_runs_and_resumes_from_checkpoint` (`test_phase10b_workflow_engine.py`). Runs stranded in `queued` / `running` / `cancelling` across an unexpected process restart are transitioned to `interrupted_by_restart` on startup (`recover_interrupted_workflows_on_startup`) and resume cleanly from the next incomplete stage without re-running Phases 1..k.
- **`REC-02` (Crash Between Domain Commit & Checkpoint Commit):** Verified in `test_crash_after_domain_persistence_reconciles_without_duplicating` (`test_phase10d_recovery_lineage.py`). `RecoveryManager.reconcile_stage_if_already_persisted` detects domain artifacts committed before checkpoint finalization and repairs the stage cleanly without duplicate execution or external re-queries.
- **`REC-03` (Worker Lease Expiration & Ownership Fencing):** Verified in `test_concurrency_lease_expiration_and_manual_mutation_lock` (`test_phase10_comprehensive_verification.py`). Active lease held by `worker-A` blocks `worker-B` (`acquire_worker_lease == False`); expiring `worker_lease_expires_at` permits clean takeover by `worker-B`. Corrected SQLite tz-naive identity-map comparison bug (`DEF-10-11`).

---

## 2. Retry Policies & Failure Classification (`RET-01..02`)

- **`RET-01` (Transient Provider Failures):** Verified in `test_provider_retry_and_rate_limit_classification` (`test_phase10a_hardening.py`) and `test_transient_retry_then_success_and_permanent_failure` (`test_phase10d_recovery_lineage.py`), plus live `HTTP 429` retry backoff observed on Semantic Scholar during Track C. Bounded retries respect `max_stage_retries` and record `stage_retried` events without bypassing `BudgetManager` caps.
- **`RET-02` (Permanent Failures):** Verified `ValueError` schema errors (`0` wasted retries in `test_phase10d_recovery_lineage.py`), HTTP `403` paywall boundary compliance during live Track C (`sciencedirect.com`), and corrupt/scanned PDF classification (`corrupt_unreadable`, `scanned_ocr_required`) in `test_controlled_corpus_scientific_integrity_and_edge_cases`.

---

## 3. Concurrency, Pause/Resume, Cancellation & Manual Mutation Lock (`CON-01..04`)

- **`CON-01` (Concurrent Start Lock):** `test_autonomous_execution_single_active_lock_and_final_approval` and `test_phase10_concurrent_execution_lock_and_background_task` confirm only one active mutating workflow per `ResearchRequest` is allowed, while distinct projects execute independently.
- **`CON-02` & `CON-03` (Pause/Resume & Cancellation):** Verified across `test_phase10g_api_control_plane.py` and `test_phase8_and_phase9_cross_session_cancel_and_resume_dedup`: `pause` stops safely at stage boundaries, `resume` advances deterministically without duplication, and `cancel` prevents scheduling any further stages or report finalization.
- **`CON-04` (Manual REST Mutation Conflict Lock — `DEF-10-04` Fix):** Verified in `test_concurrency_lease_expiration_and_manual_mutation_lock`: while a workflow is active, `POST /api/research-requests/{id}/strategy`, `/search`, `/screening-runs`, `/evidence-graph/build`, and `/synthesis/runs` all return `HTTP 409 Conflict`, routing edits through `/api/workflows/{run_id}/interventions`.
