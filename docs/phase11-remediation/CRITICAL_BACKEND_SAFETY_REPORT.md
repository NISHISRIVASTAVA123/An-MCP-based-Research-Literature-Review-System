# Critical Backend Safety Report - Milestone 11R-A

**Final closure update:** the sequential stale-token and synthetic stage-fence evidence below is historical. The [final safety report](FINAL_SAFETY_AND_INTEGRITY_REPORT.md) records the newly reproduced double-confirmation/partial-commit defects, real scientific MCP write fencing, concurrent resume/transfer, and transaction failure recovery.

**Status:** GATE PASSED (All 4 P0 Backend Safety Defects Fixed and Regression-Tested)
**Verification Scope:** `backend/tests/test_phase11r_a_backend_safety.py` + `test_phase10b/c/d/f/g` + `test_phase10_e2e_workflow` + `test_phase10_closure_verification` + `test_phase10_comprehensive_verification` (`32 passed in 187.02s`, `0 failed`, `0 skipped`).

---

## 1. DEF-11-07 — Safe Human Intervention Execution Boundary

### Root Cause
`WorkflowOrchestrator.pause_run` immediately transitioned an active workflow run to `paused`, while `InterventionManager.apply_intervention` only checked `if run.status in ('running', 'queued')`, allowing interventions to race against in-flight worker execution, stale worker commits, or stage completion transitions.

### Implemented Fix
- Added explicit cooperative `'pausing'` state to `RUN_ACTIVE_STATES` and `VALID_RUN_TRANSITIONS` (`queued/running -> pausing -> paused`) in `backend/app/services/workflow/workflow_state_machine.py` and crash-restart recovery (`mark_interrupted_runs_on_startup`) in `backend/app/services/persistence/workflow_repository.py`.
- Updated `WorkflowOrchestrator.pause_run` in `backend/app/services/workflow/workflow_orchestrator.py` so pause requests on active/in-flight runs transition to `'pausing'`, blocking new stage scheduling while allowing the current in-flight operation to reach a safe boundary; idle active runs pause directly to `'paused'`.
- Implemented cooperative `'pausing'` boundary stops and worker lease fencing (`run.worker_owner != self.worker_id`) in `backend/app/services/workflow/workflow_worker.py` (`_prepare_next_stage` and `_complete_stage_and_maybe_gate`).
- Added `WorkflowBoundaryError` (mapped to HTTP `409 Conflict` in `backend/app/api/routes/workflow_routes.py`) and `InterventionManager._assert_safe_boundary` checking `status in ('queued', 'running', 'pausing', 'cancelling')`, non-null `worker_owner`, and running `WorkflowStageExecution` rows before permitting mutation application.

### Regression Evidence
- `test_def_11_07_safe_pause_boundary_and_worker_fencing` verifies synchronization-barrier pause (`paused` requested -> `'pausing'`), HTTP/backend rejection while worker holds lease, in-flight completion without overwriting post-boundary mutations, worker release (`worker_owner is None`, `status == 'paused'`), stale lease fencing returning `False`, and clean application/resume after boundary.

---

## 2. DEF-11-08 — Mandatory Mutation-Bound Intervention Version Tokens

### Root Cause
`InterventionManager.compute_version_token()` previously omitted key downstream tables (`ReportSection`, `ClaimVerificationResult`, `ClaimEvidenceRelationship`, `EvidencePassage`, `DocumentRecord`, `ScreeningDecision`, `ResearchGapAssessment`, etc.), omitted intervention payload bindings, and `apply_intervention()` skipped verification whenever `expected_version_token` was omitted (`None` or empty string).

### Implemented Fix
- Expanded `InterventionManager.compute_version_token` in `backend/app/services/workflow/intervention_manager.py` to hash request metadata, workflow status/lease, search strategy, corpus papers, queries, screening decisions, documents, evidence records & passages, candidate gaps, counterevidence assessments, atomic claims, claim-evidence relationships, gap assessments, reports, report sections, lineage records, plus `(intervention_type, target_entity_type, target_entity_id, normalized_payload)`.
- Enforced mandatory non-empty `expected_version_token` on `apply_intervention()` (raising `VersionConflictError`, mapped to HTTP `409 Conflict`), reserving `allow_internal_without_token: bool = False` strictly for explicit internal programmatic callers (never exposed over HTTP).
- Aligned all 13 `SUPPORTED_INTERVENTIONS` backend handlers, including adding secure PDF staging (`backend/app/services/workflow/pdf_staging.py` + `POST /api/workflows/{run_id}/interventions/stage-pdf`), direct `EvidencePassage` updates, explicit `reject` boolean handling for `reject_claim_relationship`, exact `ReportSection` resolution for `edit_report_section`, and explicit error rejection when a mutation produces no domain change.

### Regression Evidence
- `test_def_11_08_mandatory_mutation_bound_version_tokens` confirms missing/empty token rejection, single-use token invalidation upon concurrent mutations, invalidation across evidence passage / counterevidence / claim / report section changes, and token rejection under payload or intervention-type tampering.

---

## 3. DEF-11-09 — Complete Cross-Project Ownership, Historical Run & MCP Checks

### Root Cause
Only 2 entity types (`candidate_gap`, `paper`) were checked for cross-project ownership in `InterventionManager`; historical completed workflows on the same project could apply mutations; and `tool_execute_workflow_stage_mcp` trusted caller `request_id` without checking `workflow_run.research_request_id == request_id`.

### Implemented Fix
- Implemented centralized `_get_target_request_id` and `_validate_cross_project_refs` covering all 18 entity types (`search_strategy`, `search_query`, `paper`, `screening_decision`, `document`, `evidence`, `evidence_passage`, `candidate_gap`, `counterevidence_query`, `counterevidence_assessment`, `atomic_claim`, `claim_relationship`, `claim_verification_result`, `gap_assessment`, `report`, `report_section`, `workflow_stage`, `workflow_checkpoint`), plus ID mismatch checks between `target_entity_id` and payload IDs and explicit `CrossProjectOwnershipError` (HTTP `403 Forbidden`).
- Enforced `_assert_workflow_can_mutate` blocking terminal workflows and historical workflows that are no longer the active workflow owner for the project.
- Added strict `wf_run.research_request_id != request_id` verification in `tool_execute_workflow_stage_mcp` (`backend/app/services/mcp/tools.py`).

### Regression Evidence
- `test_def_11_09_cross_project_ownership_historical_runs_and_mcp` tests cross-project rejection across every supported entity type (both HTTP and service layer), terminal/superseded historical workflow rejection, and MCP `workflow_run_id` / `request_id` mismatch rejection.

---

## 4. DEF-11-10 — Single Authoritative Final Report Approval Path

### Root Cause
`WorkflowOrchestrator.approve_checkpoint` allowed callers to resolve `final_approval_gate` directly and transition a run to `completed` without checking report existence, version, snapshot hash, staleness, validation, or finalization via `ReportOrchestrator.finalize_report`.

### Implemented Fix
- Updated `WorkflowOrchestrator.approve_checkpoint` (`backend/app/services/workflow/workflow_orchestrator.py`) to strictly reject `cp.stage_key == "final_approval_gate"`, requiring callers to use `ApprovalManager.finalize_report_with_human_approval` (`POST /api/workflows/{run_id}/reports/{report_id}/finalize`).
- Hardened `ApprovalManager.finalize_report_with_human_approval` (`backend/app/services/workflow/approval_manager.py`) and `WorkflowCheckpointDecisionRequest` (`backend/app/schemas/workflow.py`) to validate: non-cancelled run state, project ownership, pending `final_approval_gate` checkpoint, current non-superseded report provenance belonging to this workflow's `generate_report` stage, optional `expected_report_version` and `expected_snapshot_hash`, report freshness (`not is_stale`), mandatory `ReportOrchestrator.finalize_report` validation, checkpoint resolution, artifact lineage recording, and atomic run completion (`completed` / `completed_with_warnings` / `completed_insufficient_evidence`).

### Regression Evidence
- `test_def_11_10_authoritative_report_finalization` verifies generic checkpoint bypass rejection, non-existent/superseded/cross-project/wrong-run report rejection, stale report rejection, version/hash mismatch rejection, unacknowledged validation failure rejection, and clean authoritative finalization updating report status, checkpoint state, lineage, and workflow terminal status.
