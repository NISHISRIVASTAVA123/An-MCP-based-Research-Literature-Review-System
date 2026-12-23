# Human-in-the-Loop (HITL) Verification Report

**Test Cases Covered:** `HITL-01` through `HITL-10`

---

## 1. Tested Intervention Capabilities & Verified Behaviors

| Case | Scenario | Verification Source | Observed Outcome |
|---|---|---|---|
| **HITL-01** | Screening override (`included` <-> `excluded`) during workflow | `test_phase10f_interventions_budget.py`, `test_phase10g_api_control_plane.py` | Decision history preserved; newly excluded paper removed from active corpus; selective downstream recomputation (`build_evidence_graph..generate_report`) without repeating Phase 1 search. |
| **HITL-02** | Candidate gap refinement (`edit_candidate_gap`) | `test_phase10f_interventions_budget.py`, `test_hitl09_eval03_mcp05_mcp06_and_provenance_chain` | Updated gap wording propagates into downstream Phase 5–8 stages and report draft cleanly. |
| **HITL-03** | Full-text PDF upload / ingestion upgrade | `test_phase10a_hardening.py` + `DEF-10-05` regression | Safe magic-header validation & path sanitization; new full-text extraction supersedes abstract-only scope cleanly without reprocessing unrelated papers. |
| **HITL-04** | Counterevidence relevance override | `test_phase10f_interventions_budget.py` + `test_phase10a_hardening.py` | Human override flag preserved across subsequent synthesis/verification runs (`human_review_status` never overwritten). |
| **HITL-05** | Individual `ClaimEvidenceRelationship` rejection | `test_hitl_version_conflict_discard_and_relationship_rejection` (`DEF-10-03` fix) | `POST /api/workflows/{run_id}/interventions` with `reject_claim_relationship` marks `is_rejected_by_reviewer=True`, invalidates `verify_claims..generate_report`, and excludes rejected links from active support. |
| **HITL-06** | Natural-language instruction conversion (`"set year range 2021-2026"` & scope rules) | `test_phase10f_interventions_budget.py` + Live Browser `UI-01` | Unsafe bypass phrases (`bypass`, `skip counterevidence`, `fabricate`) rejected safely; valid instructions return structured impact preview before mutation and trigger selective recompute on confirmation. |
| **HITL-07** | Stale intervention preview conflict | `test_hitl_version_conflict_discard_and_relationship_rejection` (`DEF-10-02` fix) | Submitting outdated `expected_version_token` after an intervening state mutation returns `HTTP 409 Conflict` with zero conflicting write. |
| **HITL-08** | Discard proposed intervention | `test_hitl_version_conflict_discard_and_relationship_rejection` (`DEF-10-02` fix) | `POST /api/workflows/{run_id}/interventions/discard` returns `HTTP 200`, logs `intervention_discarded`, and preserves `start_year=2020` and all existing checkpoints intact. |
| **HITL-09** | Post-finalization correction & v1 immutability | `test_hitl09_eval03_mcp05_mcp06_and_provenance_chain` | Creating Run #2 (`Run #2`) after v1 finalization leaves finalized `ResearchReport` v1 untouched (`status="finalized"`, SHA-256 export checksum identical before & after), while producing a distinct unapproved v2 report requiring fresh sign-off. |
| **HITL-10** | Repeated successive interventions in one workflow | `test_phase10f_interventions_budget.py` | Multiple sequential edits preserve prior human overrides, recompute only transitive downstream stages, and converge cleanly to `waiting_for_approval`. |
