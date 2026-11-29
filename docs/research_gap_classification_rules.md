# Research-Gap Classification Rules & Decision Gates (Phase 7)

Unlike weighted-sum classifiers where high novelty or fluent wording can mask missing evidence or failed API searches, [`GapAssessmentEngine._apply_classification_gates`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/assessment/gap_assessment_engine.py#L492) enforces **strict, ordered, non-compensatory decision gates**.

## The 6 Final Classifications & Trigger Gates

| Priority | Classification Key | Gate Condition | `coverage_gate_applied` |
|---|---|---|---|
| **Gate 1** | `already_addressed_or_substantially_resolved` | `counterevidence_resistance < 35.0`, OR all assessed claims are `contradicted` with zero support/qualification, OR `direct_counterevidence >= 2` with zero remaining supported claims. | `counterevidence_refutation_gate` |
| **Gate 2a** | `inconclusive_due_to_insufficient_coverage` | `coverage_status in ("insufficient_coverage", "not_assessable")`. | `insufficient_coverage_block` |
| **Gate 2b** | `inconclusive_due_to_insufficient_coverage` | `coverage_status == "low_coverage"` AND (`>= 50%` claims are `insufficient_evidence` OR `retrieval_failures` exist OR `evidence_support < 50.0`). | `low_coverage_unverified_block` |
| **Gate 3** | `insufficiently_supported_research_gap` | Coverage is adequate (`moderate`/`high`/`low` without Gate 2 trigger), but `evidence_support < 38.0` and zero claims are `supported`, `partially_supported`, or `qualified`. | `None` |
| **Gate 4** | `partially_addressed_research_gap` | At least one challenging signal (`direct_ce > 0`, `partial_ce > 0`, `contradicted_claims > 0`, `qualified_claims > 0`, or `conflicting_claims > 0`) coexists with at least one surviving/unexplored claim or component. | `residual_narrowing_applied` (when claims narrowed) |
| **Gate 5** | `strong_research_opportunity` | **(Strictly Gated)** Requires ALL of:<br>• `coverage_status == "high_coverage"` OR (`"moderate_coverage"` with score `>= 65.0`)<br>• `coverage_confidence >= 0.65`<br>• `len(retrieval_failures) == 0`<br>• `evidence_support >= 65.0`<br>• `counterevidence_resistance >= 65.0`<br>• `novelty_potential >= 60.0`<br>• `claim_consistency is None or >= 60.0` | `None` |
| **Gate 6** | `promising_requires_further_investigation` | Fallback when meaningful evidence support exists (`ev >= 38`), but strict Gate 5 coverage/confidence/failure/consistency requirements are not met. | `blocked_by_retrieval_failures_or_low_confidence` or `capped_by_low_or_moderate_coverage` |

---

## Anti-Overclaim Guarantees Verified by Automated Tests
1. **Scenario 10 (Failed Academic Providers)**: Even if 7 other dimensions score `100/100`, failed academic providers or CE query failures lower `coverage_confidence` and populate `retrieval_failures`, strictly blocking `strong_research_opportunity`.
2. **Scenario 13 (High Novelty + Insufficient Coverage)**: High novelty or claim support cannot override `low_coverage` or `insufficient_coverage` to produce `strong_research_opportunity`.
3. **Qualified Scope Disclaimer**: Every classification evaluates the gap strictly *against retrieved literature and observed evidence coverage*, never claiming global proof of novelty.
