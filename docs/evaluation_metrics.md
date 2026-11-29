# Evaluation Metrics Registry (Phases 1–9)

Implemented in [`metrics_service.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/evaluation/metrics_service.py) and exposed at `GET /api/evaluation/metrics/registry`.

| Metric | Phase Scope | Formula / Rule | Range |
|---|---|---|---|
| `precision_at_k` / `recall_at_k` / `f1_score` | Phases 1, 2, 3, 5, 6 | Standard set-overlap precision, recall & harmonic F1 over top-K or reference IDs | `0.0 - 1.0` |
| `mrr` | Phases 1, 5 | `(1/Q) * sum(1 / rank_first_relevant)` | `0.0 - 1.0` |
| `ndcg_at_k` | Phases 1, 7 | `DCG@K / IDCG@K` over graded relevance scores | `0.0 - 1.0` |
| `macro_f1` | Phase 7 | Mean per-class F1 across all reference gap classes (prevents class imbalance inflation) | `0.0 - 1.0` |
| **`false_gap_rate`** | **Central Hypothesis** | `FP_strong_or_promising / total_non_gap_cases` (lower = better) | `0.0 - 1.0` |
| `evidence_grounding_rate` & `citation_precision` | Phase 8 | Verified substantive report claims / total substantive claims; resolved citations | `0.0 - 1.0` |
| `brier_score` & `ece` | Calibration | Mean squared probability error; weighted absolute gap between bin confidence & accuracy | `0.0 - 1.0` (lower = better) |
| `cohens_kappa` & `fleiss_kappa` | Human Eval | Chance-corrected inter-rater agreement for 2 or N+ human reviewers | `-1.0 - 1.0` |
