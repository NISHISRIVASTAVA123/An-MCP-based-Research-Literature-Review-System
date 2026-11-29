# Coverage Scoring Framework & Transparent Mathematical Rules (Phase 7)

This specification documents the exact formulas implemented in [`coverage_service.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/assessment/coverage_service.py) so every UI metric and audit table is deterministically reproducible.

## 1. Per-Dimension Formulas

### `database_coverage`
```text
configured_pool = (set(preferred_databases) | failed_dbs) if preferred_databases else (INTEGRATED_DATABASES | failed_dbs)
target_pool = configured_pool if len(configured_pool) >= 2 else (INTEGRATED_DATABASES | failed_dbs)
raw_ratio = len(searched_ok & target_pool) / max(len(target_pool), 1)
score = clamp(0, 100, raw_ratio * 100.0 - min(35.0, len(failed_dbs) * 15.0))
```

### `search_query_coverage`
Additive breakdown (max 100.0):
- Query volume (`enabled_queries + ce_queries`): `+35.0` if `>= 4`, `+20.0` if `>= 1`
- Keyword/CE angle diversity: `+25.0` if `keywords >= 4 or len(ce_types) >= 2`, else `+12.0` if `keywords >= 1`
- Synonym expansion: `+20.0` if `synonym_groups >= 1 or "synonym_expansion" in ce_types`
- Concept / adversarial breadth: `+20.0` if `concepts >= 2 or len(ce_types) >= 3`
- Failure penalty: `-(failed_ce_queries / total_ce_queries) * 30.0`

### `temporal_coverage`
```text
req_span = max(1, (end_year - start_year) + 1)
covered_years = {y for y in years if start_year <= y <= end_year}
year_ratio = len(covered_years) / req_span
includes_recent = any(y >= end_year - 1 for y in years)
score = clamp(0, 100, year_ratio * 70.0 + (30.0 if includes_recent else 10.0))
```

### `publication_type_coverage`
```text
has_peer_reviewed = any(pt in {"journal", "conference", "journal-article", "proceedings-article", "conference_or_journal", "review"})
score = min(100.0, (45.0 if has_peer_reviewed else 20.0) + min(distinct_types, 3) * 18.3)
```

### `methodological_coverage`
```text
score = min(100.0, distinct_method_and_model_entities * 25.0)
```
*(Sources both active Phase 3 `GraphNode[METHOD/MODEL]` and Phase 2 `EvidenceRecord.methodology`.)*

### `application_domain_coverage`
```text
domain_aligned_ratio = count(papers matching request.domain tokens) / total_papers
score = min(100.0, domain_aligned_ratio * 55.0 + min(distinct_datasets, 3) * 15.0)
```

### `evidence_coverage`
Evaluated strictly over Phase 2 eligible (non-excluded) papers:
```text
score = min(100.0, 40.0 * fulltext_success_rate + 35.0 * evidence_record_rate + 25.0 * verified_or_paged_passage_rate)
```

### `claim_coverage`
```text
assessed_ratio = (total_claims - unassessed_claims) / total_claims
decisive_ratio = (assessed_claims - insufficient_evidence_claims) / total_claims
score = min(100.0, 45.0 * assessed_ratio + 55.0 * decisive_ratio)
```

---

## 2. Coverage Confidence Calculation
`coverage_confidence` is explicitly decoupled from completeness:
```text
conf = len(assessable_dimensions) / 8.0
conf = max(0.15, conf - 0.12 * min(provider_failures, 3))    # if provider_failures > 0
conf = max(0.15, conf - 0.08 * min(ce_query_failures, 3))    # if ce_query_failures > 0
conf = max(0.15, conf - 0.05 * min(failed_fulltext_count, 3))# if failed_fulltext_count > 0
```
- `high`: `conf >= 0.75`
- `moderate`: `0.45 <= conf < 0.75`
- `low`: `conf < 0.45`
