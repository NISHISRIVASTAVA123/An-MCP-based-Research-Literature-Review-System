# Artifact-Level vs. Stage-Level Recomputation Verification (Closure Section 7)

## 1. Architecture Verified in Source

Inspection of `backend/app/services/workflow/dependency_manager.py`, `backend/app/services/workflow/artifact_lineage.py`, and `backend/app/services/workflow/adapters/scientific_pipeline_adapter.py` confirms that Phase 10 selective invalidation operates at the **workflow stage level** rather than per-gap artifact skipping inside downstream stages:

- `DependencyManager.get_transitive_downstream(["retrieve_counterevidence"])` returns ordered downstream stages `["retrieve_counterevidence", "verify_claims", "assess_gaps", "generate_report", "final_approval_gate"]`.
- `ArtifactLineageService.invalidate_downstream_for_stages` marks downstream `WorkflowStageExecution` rows and stage lineage records stale/invalidated while **preserving all upstream stages** (`plan_strategy`, `retrieve_literature`, `screen_literature`, `retrieve_documents`, `extract_evidence`, `build_evidence_graph`, `synthesize_literature`).
- When downstream stages re-execute, `_stage_retrieve_counterevidence`, `_stage_verify_claims`, and `_stage_assess_gaps` iterate over `_get_current_gaps(db, request_id)` across **all current gaps** of that request (recalculating rankings & request coverage together and creating fresh `is_current=True` versions while marking prior assessments `is_current=False`).

---

## 2. Multi-Gap Empirical Execution (`test_artifact_level_vs_stage_level_recomputation_multigap`)

**Evidence File:** `test-artifacts/phase10/test-results/multigap_recompute_evidence.json`  
**Scenario:** Deterministic 2-paper / 2-gap workflow (`gap_modified = ba8db424-a6a5-42e3-91eb-01d6b2791576`, `gap_sibling = d3c3d752-86c5-40c9-b50a-e21ff4c2dd76`) run to `final_approval_gate`, modified via `edit_candidate_gap` strictly on `gap_modified`, and resumed to `final_approval_gate`.

| Dimension Checked | Observed Before Intervention | Observed After Intervention & Resume | Verdict |
|---|---|---|---|
| **Upstream Stages `1..7` (`plan_strategy` .. `synthesize_literature`)** | Original artifact IDs stored on stage rows | **Identical** (`upstream_preserved: true`; 0 re-executions) | Preserved cleanly |
| **`gap_modified` State (`ba8db424...`)** | `pending_review`, assessment `fba036c9...` | `human_review_status: "edited"`, description updated | Edited & tracked |
| **`gap_sibling` State (`d3c3d752...`)** | `pending_review`, assessment `03c138a6...` | `human_review_status: "pending_review"` (untouched candidate gap row) | Input preserved |
| **Downstream Counterevidence Runs (`Stage 8`)** | 1 run per gap | **2 runs per gap** (`gap_modified` and `gap_sibling` both executed) | Stage-level recompute |
| **Downstream Phase 7 Assessments (`Stage 10`)** | `fba036c9...` (`mod`), `03c138a6...` (`sib`) | Fresh `02c083f8...` (`mod`) & `f5508623...` (`sib`); priors retained with `is_current=False` | Historical versions preserved |
| **Report Draft (`Stage 11`)** | Report v1 | Regenerated reflecting edited gap & current assessments | Consistent snapshot |

---

## 3. Accurate Limitation Statement

Phase 10 delivers **stage-level** selective recomputation (saving upstream Stages `1..7` — previously measured at `81.1%` runtime reduction in `HITL` benchmarks). Inside invalidated Stages `8..10`, sibling candidate gaps are currently recomputed rather than selectively skipped; true **per-gap memoized sub-stage caching** is documented as a future Phase 12 optimization and is not claimed as implemented.
