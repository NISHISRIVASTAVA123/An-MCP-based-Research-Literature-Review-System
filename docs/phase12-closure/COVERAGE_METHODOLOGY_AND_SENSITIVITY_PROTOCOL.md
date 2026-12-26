# Phase 12 — Coverage Methodology & Sensitivity Protocol (`REV-L02`)

**Review Finding:** `REV-L02` (P1)  
**Primary Modules:** [`coverage_service.py`](../../backend/app/services/assessment/coverage_service.py), [`test_phase12_coverage_boundaries.py`](../../backend/tests/test_phase12_coverage_boundaries.py)

## 1. Exact `cov-v1.0` Dimension Formulas & Safeguard Constants
All 8 dimensions produce scores in `[0.0, 100.0]` or `not_assessable` (`None`) when upstream telemetry/artifacts are absent:
1. `database_coverage`: `(covered_target_databases / target_pool_size) * 100 - min(35, 15 * failed_provider_count)`
2. `search_query_coverage`: additive `[query_volume (35) + keyword/angle diversity (25) + synonyms (20) + concepts (20)] - failure_penalty`
3. `temporal_coverage`: `min(100, 70 * (covered_years / requested_span) + recent_year_bonus (30 else 10))`
4. `publication_type_coverage`: `min(100, (45 if has_peer_reviewed else 20) + min(distinct_types, 3) * 18.3)`
5. `methodological_coverage`: `min(100, distinct_method_and_model_entities * 25)`
6. `application_domain_coverage`: `min(100, 55 * domain_aligned_paper_ratio + min(distinct_datasets, 3) * 15)`
7. `evidence_coverage`: `min(100, 40 * fulltext_rate + 35 * evidence_record_rate + 25 * passage_verification_rate)`
8. `claim_coverage`: `min(100, 45 * (assessed_claims / total_claims) + 55 * (decisive_non_insufficient_claims / total_claims))`

Status brackets (`_score_to_status`): `>= 75.0 -> high_coverage`, `>= 50.0 -> moderate_coverage`, `>= 25.0 -> low_coverage`, `< 25.0 -> insufficient_coverage`, `None -> not_assessable`.

**Systemic Limitation Gate (explicit constants in `coverage_service.py`):**
- Triggers when ANY holds:
  - `evidence_coverage` status in `{"insufficient_coverage", "low_coverage"}`
  - `0 < included_papers_count <= SYSTEMIC_MIN_INCLUDED_STUDIES_CAP_THRESHOLD (4)`
  - `included_papers_count > 0 and included_fulltext_count == 0`
  - `ce_queries > 0 and ce_query_failures / ce_queries >= SYSTEMIC_CE_FAILURE_RATIO_THRESHOLD (0.50)`
- Effect when overall mean would have scored `high_coverage`: clamps status to `moderate_coverage` and `overall_coverage_score = min(overall_score, SYSTEMIC_MODERATE_SCORE_CAP (74.0))`.
- Small-corpus confidence ceiling: when `included_papers_count <= 1`, `coverage_confidence <= 0.42`.

## 2. Sensitivity Analysis Protocol (For Formal Experiments — Non-Weakened Production)
Production defaults (`cov-v1.0`) remain **strictly unchanged** so conservative safety gates are never weakened. To evaluate sensitivity to threshold choices in post-closure scientific analysis without altering production decisions:
1. **Unconstrained vs Gated Paired Comparison:** Compare `cov-v1.0` against the already implemented `ablation_no_coverage_gates` configuration across all 4 frozen Phase 9 suites (`N=4` domains) reporting `false_gap_rate`, `genuine_gap_recall`, `abstention_rate`, and `gap_accuracy`.
2. **Threshold Perturbation Grid (Offline Evaluation-Only Analysis):**
   - `included_papers` minimum gate: `{2, 4 (cov-v1.0), 6, 8}`
   - `ce_fail_ratio` cap threshold: `{0.35, 0.50 (cov-v1.0), 0.65}`
   - `moderate_score_cap`: `{70.0, 74.0 (cov-v1.0), None}`
   - `single_study_confidence_cap`: `{0.35, 0.42 (cov-v1.0), 0.55}`
3. **Reporting Requirement:** Any threshold modification in an experimental sensitivity run must be tagged with a distinct `methodology_version` (never overwriting `cov-v1.0`), evaluated with identical paired datasets and random seeds, and never applied silently to production Gap Assessment gates.

## 3. Verification Results (Stage E Boundary Matrix)
Executed offline across 13 coverage boundary and single-dimension consistency tests (`COV-01`..`COV-13`):
- Combined Stage E run (`test_phase12_coverage_boundaries.py` + `test_phase12_screening_and_provenance.py` + `test_screening.py` + `test_evidence_extraction.py` + `test_live_defects_regression.py`): **47 passed in 5.31s** (zero failures, zero skipped).
