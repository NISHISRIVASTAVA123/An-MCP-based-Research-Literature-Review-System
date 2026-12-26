# Phase 12 — Canonical Corpus Control & Retrieval Semantics (`REV-L04`)

**Review Finding:** `REV-L04` (P2)  
**Primary Modules:**
- [`search_service.py`](../../backend/app/services/literature/search_service.py)
- [`research.py` (schemas)](../../backend/app/schemas/research.py)
- [`search.py` (schemas)](../../backend/app/schemas/search.py)
- [`search.py` (routes)](../../backend/app/api/routes/search.py)
- [`scientific_pipeline_adapter.py`](../../backend/app/services/workflow/adapters/scientific_pipeline_adapter.py)

## 1. Root Cause Identified
In Stage C/D live campaigns, requests configured with `max_papers=6` and `max_papers=5` persisted `12` and `9` canonical papers respectively (`REV-L04`), because `LiteratureSearchService.execute_search()` previously treated `request.max_papers` only as a per-provider-query fetch limit (`min(request.max_papers, 30)`) rather than a global initial canonical corpus limit after cross-provider deduplication.

## 2. Explicit Retrieval & Corpus Control Contract
1. **Global Initial Canonical Cap (`request.max_papers`):**
   - `ResearchRequest.max_papers` (when `enforce_global_canonical_cap=True`, default) enforces an explicit ceiling on total `paper_origin="initial_search"` canonical papers stored for a research request.
   - `max_papers_per_provider` remains the optional per-provider query fetch limit (`min(request.max_papers, 30)` if unspecified), allowing higher raw recall across databases before deduplication and canonical selection.
2. **Pre-Cap Deduplication & Deterministic Ranking (`_corpus_selection_sort_key`):**
   - Records first pass through timeframe/paratext normalization (`is_research_article`), batch deduplication, and matching against existing DB records (via `id`, normalized DOI, or normalized title) so repeat searches enrich metadata (`abstract`, `doi`, `citation_count`) without duplicating or wasting cap slots.
   - Remaining capacity (`max(0, request.max_papers - existing_initial_count)`) selects new candidates deterministically by:
     1) `in_timeframe` (descending),
     2) `has_abstract` (descending),
     3) metadata richness (`len(sources) + has_doi + has_pdf`, descending),
     4) `citation_count` (descending),
     5) `(normalized_title, doi, id)` ascending tiebreak.
3. **Preserved Exemptions & Historical Safety:**
   - Phase 5 counterevidence papers (`paper_origin="counterevidence"`) and manual human-uploaded papers (`paper_origin="manual"`) are exempt from `max_papers` so counterevidence discovery and user corrections are never blocked.
   - Historical projects whose existing persisted corpus already exceeds `max_papers` are never truncated or deleted retroactively (`remaining_slots = 0`).
   - `execute_search` and `_stage_retrieve_literature` surface `total_unique_in_batch`, `capped_by_corpus_limit`, `global_initial_corpus_cap`, `canonical_initial_papers_count`, and clear cap disclosure warnings.

## 3. Verification (`CORP-01`..`CORP-10`)
- **Command:** `backend\env\Scripts\python.exe -m pytest -c pytest.ini backend\tests\test_phase12_corpus_control.py backend\tests\test_normalization_and_deduplication.py backend\tests\test_api_endpoints.py -q --tb=line -r s`
- **Result:** **12 passed in 1.71s** (zero failures, zero skipped).
