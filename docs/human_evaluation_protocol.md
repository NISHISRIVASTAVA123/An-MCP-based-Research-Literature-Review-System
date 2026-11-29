# Blinded Human Evaluation Protocol & Inter-Rater Agreement

## 1. Design Principles
- **Zero Synthetic Scores**: Phase 9 never generates simulated human scores. Until independent reviewers submit assessments through the Evaluation Dashboard or `/api/evaluation/human-evaluations`, summary endpoints honestly report `status = "pending_human_annotation"` and `kappa = null`.
- **Blinded Coding**: Outputs are identified via opaque labels (e.g., `System_Alpha`, `System_Beta`) in the UI rather than revealing `full_framework` vs `baseline_d_summary`.

## 2. Ten-Dimension Likert Rubric (1–5 Scale)
Defined in `HUMAN_EVAL_DIMENSIONS` (`backend/app/services/evaluation/experiment_runner.py`):
1. `literature_relevance` — Topical alignment of included publications.
2. `thematic_synthesis` — Clarity and completeness of recurring literature themes.
3. `study_comparison` — Fidelity of methodological/dataset cross-study matrices.
4. `evidence_interpretation` — Accuracy of quantitative and qualitative summaries.
5. `counterevidence_handling` — Explicit integration of refuting or qualifying studies.
6. `claim_verification` — Verifiability and epistemic caution in verdict assignment.
7. `gap_defensibility` — Justification of remaining open gaps vs addressed claims.
8. `future_recommendations` — Actionability of suggested research directions.
9. `citation_correctness` — Accuracy of `[CITE:...]` references and bibliography entries.
10. `overall_usefulness` — Overall scientific utility for literature review authoring.

## 3. Inter-Rater Reliability Metrics
Implemented in `MetricsService` (`backend/app/services/evaluation/metrics_service.py`):
- **Cohen's Kappa (`cohens_kappa`)**: Pairwise chance-corrected agreement between two reviewers.
- **Fleiss' Kappa (`fleiss_kappa`)**: Multi-rater chance-corrected agreement across 3+ reviewers rating shared items.
- **Observed Baseline Status (`reports/phase9_observed_results.json`)**: `submissions_count = 0`, `cohens_kappa = null`, `fleiss_kappa = null` (`pending_human_annotation`).
