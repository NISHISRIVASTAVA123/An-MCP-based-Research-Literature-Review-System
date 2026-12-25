# Track L6 — Live Collaborative and Guided Execution Validation Report

**Track ID:** `L6`  
**Status:** `PASSED`  
**Source Revision:** `20d3973eec3805172c118f06a98e218d6a7008bd` (+ `LIVE-DEF-01`..`04` & `08` fixes)  
**Evidence Sources:**
- [`stage_d_summary.json`](../../test-artifacts/live-validation/stage_d_summary.json)
- [`stage_d_collab_browser.json`](../../test-artifacts/live-validation/scientific-samples/stage_d_collab_browser.json)
- [`http_audit_stage_d.jsonl`](../../test-artifacts/live-validation/provider-results/http_audit_stage_d.jsonl)
- [`08_stage_d_collaborative_paused.png`](../../test-artifacts/live-validation/screenshots/08_stage_d_collaborative_paused.png)
- [`09_stage_d_collaborative_completed.png`](../../test-artifacts/live-validation/screenshots/09_stage_d_collaborative_completed.png)

---

## 1. Scenario D2 — Live Collaborative Workflow via Playwright Chromium UI

- **Project / Run IDs:** `1d1114c2-6389-4902-9b2b-b6b316f719e0` / `5f965bd1-4b0b-478c-bd79-6468a7cd5477`
- **Configured Topic & Scope:** *"Explainable federated learning in clinical medical imaging"* (`2021–2026`, `Max Candidate Papers = 6`, providers `OpenAlex` + `arXiv`, `authorize_llm = false`, default Collaborative checkpoint gates).
- **Verified Checkpoints Paused & Approved Cleanly (`4 / 4` gates):**
  1. `plan_strategy` (`08_stage_d_collaborative_paused.png` showing Overview paused cleanly at *"Human Review Gate Paused for Your Decision"*)
  2. `screen_literature`
  3. `assess_gaps`
  4. `final_approval_gate` -> finalized via `POST /api/workflows/{runId}/reports/{repId}/finalize` (`expected_report_version` + `expected_snapshot_hash` + acknowledged warnings).
- **Observed Live Outcomes:**
  - `12` initial canonical works, `1` strictly included study (post-`LIVE-DEF-01` fix filtered off-domain noise cleanly), `2` structured extractions, `12` verified passages, `2` clean canonical gaps (*Cross-Methodological Replication...* -> `Promising — Requires Investigation`, *Out-of-Distribution Generalization...* -> `Partially Addressed Gap`), `12/12` stages -> **`completed_with_warnings`**, `Manuscript v1 · finalized` (`09_stage_d_collaborative_completed.png`).
  - Zero runtime browser errors (`consoleErrors = []`, `pageErrors = []`, `serverErrors = []`).

---

## 2. Scenario D3 — Live Guided Execution, Ownership Guards & Discard Lifecycle

- **Project / Run IDs:** `850e2c36-bf09-475e-a74e-c9a10f16ad07` / `ba89b610-d9ad-4ce7-b0ec-b7a5fdcdff6e`
- **Configured Topic & Scope:** *"Explainable AI uncertainty calibration healthcare"* (`2022–2026`, `OpenAlex` + `arXiv`, `max_papers = 5`, `execution_mode = "guided"`, `authorize_llm = false`).
- **Safety & Governance Checks Verified Live:**
  1. Automatic boundary pause after `plan_strategy` (`waiting_for_approval`).
  2. **Workflow Mutation Ownership Guard:** Direct `PUT /api/research-requests/{id}` rejected with **`HTTP 409 Conflict`** (*"Autonomous workflow 'ba89b610...' (status=waiting_for_approval) owns this research request. Use /interventions or /resume instead."*).
  3. **Safe Intervention Discard:** `POST /api/workflows/{id}/interventions/discard` returned **`HTTP 200 OK`** (`status = "discarded"`), preserving existing checkpoints without unintended stage invalidation.
- **Step-by-Step Guided Advancement (`11` consecutive `approval_gate` checkpoints):**
  `plan_strategy` -> `retrieve_literature` -> `screen_literature` -> `retrieve_documents` -> `extract_evidence` -> `build_evidence_graph` -> `synthesize_literature` -> `retrieve_counterevidence` -> `verify_claims` -> `assess_gaps` -> `final_approval_gate`.
- **Final Approval:** Finalized `Report v1` (`dfda5377-2e15-4b86-99cf-83621172800d`) cleanly (`HTTP 200`, `report.status = "finalized"`, `workflow.status = "completed_with_warnings"`).

The continuation checked canonical initial-work counts directly in the campaign database: Collaborative stored 12 and Guided stored 9. Both were below the campaign guard's cap of 15. The configured `max_papers` fields (6 and 5) did not cap the total across providers.
