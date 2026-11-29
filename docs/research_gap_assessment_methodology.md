# Research-Gap Assessment Methodology (Phase 7)

## 1. End-to-End Assessment Pipeline
Implemented in [`gap_assessment_engine.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/assessment/gap_assessment_engine.py) and [`ranking_and_direction_service.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/assessment/ranking_and_direction_service.py):

1. **Per-Gap Coverage Audit**: Runs `LiteratureCoverageService.assess_coverage(request_id, candidate_gap_id)` evaluating request telemetry + gap-specific Phase 5 counterevidence queries and Phase 6 claim outcomes.
2. **Residual Boundary Extraction**: Invokes `ResidualGapService.analyze_residual_gap()` to separate contradicted/qualified sub-claims from surviving unexplored aspects without overwriting Phase 4's original gap record.
3. **Multi-Phase Signal Collection**: Gathers Phase 4 supporting paper IDs & `GapEvidenceLink` passages, Phase 5 `CounterevidenceProfile` & `CounterevidenceAssessment` counts, Phase 6 `ClaimVerificationAssessment` outcomes & `EvidenceContradiction` conflicts, Phase 3 `GraphNode[DATASET, METRIC, METHOD/MODEL]` availability, and known retrieval failures.
4. **7-Dimension Scoring (0–100 Scale)**: Computes transparent per-dimension subscores alongside stored `calculation_rule` formulas and input evidence references.
5. **Non-Compensatory Decision-Gated Classification**: Routes the gap through sequential classification gates (documented in `decision_rule_trace`).
6. **Actionable Research Direction Recommendation**: Generates methodology proposals, dataset/metric recommendations, and separate `evidence_supported_points` vs `model_generated_suggestions` + `validation_needed_points`.

---

## 2. The 7 Assessment Dimensions & Weights

| Dimension | Weight | Evidence Grounding & Missing-Data Policy |
|---|---|---|
| `evidence_support` | `0.20` | `min(100, min(papers,3)*15 + min(links,3)*12 + verified_claim_support_ratio*25)`. Capped at `75.0` if Phase 6 claims have not yet been generated. |
| `counterevidence_resistance` | `0.20` | Starts at `85.0` (`45.0` conservative floor if Phase 5 counterevidence has never been executed), minus penalties for direct (`-28`), partial (`-12`), contradicted claims (`-22`), and conflicting claims (`-10`). |
| `literature_coverage` | `0.15` | Direct `overall_coverage_score` from the gap's 8-dimension coverage audit (`not_assessable` if `None`). |
| `novelty_potential` | `0.15` | `40 + min(40, unexplored*15) - min(50, addressed*15)`, capped at `20.0` if claims are refuted with zero support. Missing coverage never inflates novelty. |
| `claim_consistency` | `0.12` | `((supported + 0.7*partial + 0.65*qualified - 0.5*contradicted - 0.25*conflicting) / total_claims) * 100`. Marked `not_assessable` when Phase 6 claim count is `0`. |
| `research_significance` | `0.10` | Anchored in independent paper consensus (`min(papers,4)*12.5`), gap category scope (`10`–`20`), and unresolved cross-paper conflict importance (`+10`). |
| `research_feasibility` | `0.08` | Phase 3 Graph benchmark availability (`datasets`, `metrics`, `methods`/`models`)—never penalizes a gap merely because no prior system solved it. |

---

## 3. Upstream Staleness Detection
`GapAssessmentOrchestrator.check_and_mark_staleness()` automatically compares `ResearchGapAssessment.generated_at` against newer timestamps in:
- `Paper.created_at` (Phase 1/5 newly discovered papers),
- `CounterevidenceAssessment.updated_at` (Phase 5 updates),
- `ClaimVerificationAssessment.updated_at` (Phase 6 re-verifications),
- `FulltextDocument.retrieved_at` (Phase 2 newly ingested PDFs).

When newer upstream records exist, `is_stale = True`, `assessment_status = "outdated_reassessment_recommended"`, and `stale_reason` records the exact upstream trigger. Re-assessment creates a new `is_current = True` assessment while preserving earlier versions.
