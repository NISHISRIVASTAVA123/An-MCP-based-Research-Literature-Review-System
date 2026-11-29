# Literature Coverage Methodology (Phase 7)

## 1. Design Principles
Conventional LLM literature-review tools treat a high retrieved paper count as proof of comprehensive literature coverage. In Phase 7 (`backend/app/services/assessment/coverage_service.py`), **Literature Coverage** is explicitly separated into:
- **Completeness (`overall_coverage_score`, 0–100 or `None`)**: Mean score over assessable dimensions.
- **Confidence (`coverage_confidence`, 0.0–1.0 + `high`/`moderate`/`low` label)**: Fraction of assessable dimensions penalized for academic provider failures (`-0.12 * min(provider_failures, 3)`), counterevidence query failures (`-0.08 * min(ce_query_failures, 3)`), and inaccessible/corrupt full-text documents (`-0.05 * min(failed_ft, 3)`).
- **Epistemic Honesty (`not_assessable`)**: Dimensions lacking upstream logs (`SearchExecution`, `SearchStrategy`, `ResearchClaim`, etc.) yield `dimension_score = None` (`dimension_status = "not_assessable"`) rather than `0.0` or fabricated averages.

---

## 2. The 8 Coverage Dimensions

| # | Dimension | Data Sources | Empty / Missing Data Rule |
|---|---|---|---|
| 1 | `database_coverage` | `SearchExecution.provider_statuses`, `PaperSource`, `CounterevidenceSearchQuery` | `not_assessable` if zero execution logs, sources, and CE queries exist. Single-DB searches are benchmarked against `INTEGRATED_DATABASES` (`openalex`, `semantic_scholar`, `crossref`, `arxiv`). |
| 2 | `search_query_coverage` | `SearchStrategy`, `StrategyQuery`, `CounterevidenceSearchQuery` | `not_assessable` if neither strategy nor query records exist. |
| 3 | `temporal_coverage` | `ResearchRequest.start_year`/`end_year`, `Paper.publication_year`, `SearchExecution.executed_at` | `not_assessable` if no papers carry `publication_year`. Separates publication range from `latest_search_executed_at`. |
| 4 | `publication_type_coverage` | `Paper.publication_type`, `Paper.venue` | `not_assessable` if all papers lack venue and publication type metadata. Penalizes preprint-only corpora. |
| 5 | `methodological_coverage` | `GraphNode[METHOD, MODEL]`, `EvidenceRecord.methodology` | `not_assessable` when zero graph method/model entities and zero extraction records exist. |
| 6 | `application_domain_coverage` | `ResearchRequest.domain`, `Paper.title`/`abstract`, `GraphNode[DATASET]`, `EvidenceRecord.datasets` | `not_assessable` when `papers == 0`. Checks domain-token alignment and dataset diversity. |
| 7 | `evidence_coverage` | `FulltextDocument`, `EvidenceRecord`, `EvidencePassage` | Evaluates eligible (non-excluded) papers: full-text extraction rate, structured extraction coverage, and page/verified passage ratio. Returns `0.0` (`insufficient_coverage`) if `eligible_papers == 0`. |
| 8 | `claim_coverage` | `ResearchClaim`, `ClaimVerificationAssessment` | `not_assessable` when zero Phase 6 claims exist for the evaluated scope. |

---

## 3. Overall Coverage Status Thresholds & Gate
- `high_coverage`: `score >= 75.0` (downgraded to `moderate_coverage` if `evidence_coverage` is `low_coverage` or `insufficient_coverage`)
- `moderate_coverage`: `50.0 <= score < 75.0`
- `low_coverage`: `25.0 <= score < 50.0`
- `insufficient_coverage`: `score < 25.0`
- `not_assessable`: `assessable_dimensions_count == 0`
