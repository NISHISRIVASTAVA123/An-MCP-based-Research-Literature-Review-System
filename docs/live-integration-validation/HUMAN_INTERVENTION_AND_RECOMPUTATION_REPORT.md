# Track L7 — Live Human Intervention, Selective Recomputation & Report Approval Validation Report

**Track ID:** `L7`  
**Status:** `PASSED`  
**Source Revision:** `20d3973eec3805172c118f06a98e218d6a7008bd` (+ `LIVE-DEF-01`..`04` & `08` fixes)  
**Project / Run IDs:** `d2deeefa-417d-47c7-895f-ec5079683dbf` / `40b0ece3-1ed2-4164-9899-58ca33b3284d` (`Run #1`, reused real Stage C corpus)  
**Evidence Sources:**
- [`stage_d_summary.json`](../../test-artifacts/live-validation/stage_d_summary.json)
- [`Autonomous_Literature_Review_Research_v2_APA.md`](../../test-artifacts/live-validation/report-exports/dbccd129-5cbd-42f2-a958-edf7ecd95a31/Autonomous_Literature_Review_Research_v2_APA.md)

---

## 1. Investigation of Run #1 Off-Domain Finance Paper (`D0`)

Before touching any manual override on Run #1:
- Inspected the full abstract & extraction record of `doi_5115eb566c4f982e3bc31dac` (*"Artificial Intelligence in Finance: A Systematic Review of Applications, Challenges, and Future Research Directions (2010–2025)"*, `F1000Research`). Confirmed zero clinical/medical/federated terms — confirming **`LIVE-DEF-01`** as a genuine automated screening defect rather than an indirectly relevant clinical study.
- Re-evaluating the persisted `13`-paper real Stage C corpus with the corrected `ScreeningCriteriaEvaluator` (zero external HTTP calls) returned:
  - `doi_5115eb566c4f982e3bc31dac` (*AI in Finance*): **`excluded`** (`confidence = 0.85`, unsatisfied = `["topic_domain_alignment", "topic_relevance"]`, *"Insufficient domain alignment: paper lacks core topic qualifiers (clinical, federat)..."*).
  - Same exclusion cleanly applied to `Interpretable Machine Learning in Physics`, `Imputation Uncertainty...`, `Comprehensible AI on Knowledge Graphs`, etc., while genuine clinical/medical XAI papers remained `included` / `needs_human_review`.

---

## 2. Live HITL Intervention, Optimistic Concurrency, Selective Recomputation & Lineage (`D1`)

1. **Impact Preview & Dependency Invalidation Scope:**
   - Previewed `screening_override` (`doi_5115eb566c4f982e3bc31dac` -> `excluded`) cleanly before mutation:
   - **Preserved Upstream Stages:** `plan_strategy`, `retrieve_literature`, `screen_literature` (zero redundant search API queries).
   - **Invalidated Downstream Stages:** `retrieve_documents`, `extract_evidence`, `build_evidence_graph`, `synthesize_literature`, `retrieve_counterevidence`, `verify_claims`, `assess_gaps`, `generate_report`, `final_approval_gate`.
2. **Stale Version Token Rejection (`409 Conflict`):** Submitting an intervention with `expected_version_token = "bogus-stale-token"` was rejected cleanly (`HTTP 409`, *"Stale intervention conflict: preview token ... does not match current state ..."*).
3. **Runtime Budget Pause & Recovery Discovery (`LIVE-DEF-08`):** During initial Stage D resume (`task-7866`), `Run #1` transitioned cleanly to crash-safe `paused_budget_limit` at `retrieve_documents` because `BudgetManager.check_runtime_within_budget` measured total wall-clock elapsed (`1133.97s > 600s`) including the 18-minute idle human pause between Stage C and Stage D. After correcting `BudgetManager` to accumulate active stage durations instead of idle wait time, `POST /api/workflows/{run_id}/resume` recovered and completed recomputation cleanly over `mcp_stdio` (`19` total persisted `mcp_stdio` traces and `65` lineage records).
4. **Before-vs-After Scientific Comparison (`Report v1` vs `Report v2`):**

| Audit Metric | `Report v1` (Stage C Pre-Fix) | `Report v2` (Stage D Post-Fix & Override) |
|---|---|---|
| Included Studies (`13` initial) | `4` (contaminated by Finance) | **`3`** (`Finance` excluded) |
| Candidate Gaps Synthesized | `3` (incl. `Unspecified Dataset` & `...finance by`) | **`2`** (*OOD Generalization*, *Cross-Methodological Replication*) |
| Placeholder Themes (`Unspecified *`) | `2` (`3.2`, `3.6`) | **`0`** |
| Coverage Headline | `79.8/100` (`high_coverage`) | **`74.0/100`** (`moderate_coverage`) |
| `repetition_control` Score | `40.0/100` (`critical_issue`) | **`100.0/100`** |
| Exported PDF Size | `9,051,137` bytes (`9.05 MB`) | **`270,716` bytes (`270 KB`)** |

5. **Exact Report Approval & Post-Finalization Immutability:**
   - Finalized `Report v2` (`dbccd129-5cbd-42f2-a958-edf7ecd95a31`) via `POST /api/workflows/{run_id}/reports/{v2_id}/finalize` with `expected_report_version=2`, `expected_snapshot_hash`, and acknowledged warnings -> `HTTP 200`, `workflow.status = "completed_with_warnings"`.
   - Verified post-finalization immutability: `PUT /api/reports/{v2_id}/sections/{sec0_id}` was blocked cleanly (HTTP `404`), and subsequent `POST /api/workflows/{run_id}/interventions/preview` on terminal workflow returned `HTTP 403`.
