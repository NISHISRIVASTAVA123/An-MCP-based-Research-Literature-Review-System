# Phase 12R — Strict Full-Text Evidence Provenance Report (`P12-R03`)

**Priority:** P1  
**Primary Modules Modified:**
- [`llm_extractor.py`](../../backend/app/services/extraction/llm_extractor.py)
- [`graph_builder.py`](../../backend/app/services/graph/graph_builder.py)
- [`graph_traversal_service.py`](../../backend/app/services/verification/graph_traversal_service.py)

## 1. Confirmed Defects Reproduced & Fixed
1. **Concern A — Page Number Without Supporting Quotation (`llm_extractor.py`):**
   - *Before:* In `source_scope == "full_text"`, missing/empty `supporting_passage` only cleared `page_number` if `page_number` was outside `valid_pages`, leaving LLM-supplied page numbers and section headings attached whenever the page index existed in the PDF.
   - *Fix:* Missing or empty `supporting_passage` now unconditionally clears `page_number = None`, `section_heading = None`, and `supporting_passage = None` (marking `normalized = True`), while preserving the scientific claim text itself as unverified.
2. **Concern B — Unsupported Section Heading (`llm_extractor.py`):**
   - *Before:* `v_heading = matched_sec["heading"] or claimed_heading` retained LLM-proposed headings whenever the parsed document section lacked a heading.
   - *Fix:* Removed fallback to LLM `claimed_heading`; `section_heading` is retained **only** from cleaned parsed section headings (otherwise `None`).
3. **Multi-Page Repeated Quotations (`llm_extractor.py`):**
   - *Before:* `next(...)` arbitrarily selected the first matching page when identical text appeared across multiple pages.
   - *Fix:* Counts distinct matching pages; when `len(distinct_pages) > 1`, resolves a page only if a verified parsed `heading` matching `claimed_heading` uniquely identifies one page. Otherwise keeps the verified quotation with `page_number = None`.
4. **Downstream Graph & Claim Promotion Guards:**
   - **Phase 3 Graph Builder (`graph_builder.py:L257`):** Replaced `f"[p.{passage.page_number or 1} {passage.section_heading or 'Body'}]"` with `[unlocated]` when location fields are `None` so graph node labels never fabricate `p.1 Body`.
   - **Phase 6 Graph Traversal (`graph_traversal_service.py:L124, L361, L676`):** Stopped substituting paraphrased `passage.statement` into `source_quotation`, and restricted automated `level_1_fulltext_verified` promotion to passages with **both** `page_number is not None` and `bool(passage.verbatim_passage)` (or explicit `user_verified`), preventing quote-less claims from reaching `level_1_fulltext_verified` / `strong`.

## 2. Verification (`test_phase12r_strict_provenance.py` + Stage C Suite)
- **Command:** `backend\env\Scripts\python.exe -m pytest -c pytest.ini backend\tests\test_phase12r_strict_provenance.py backend\tests\test_phase12_screening_and_provenance.py backend\tests\test_claim_verification.py backend\tests\test_graph_construction.py backend\tests\test_evidence_extraction.py -q --tb=line -r s`
- **Result:** **30 passed in 12.86s** (zero failures, zero skipped).
- Verified all 13 provenance scenarios (unique match + whitespace normalization, wrong page correction, fabricated quote, missing quote + valid page 2, missing quote + invalid page 99, unheaded page 2, fabricated heading, multi-page repeated quote across pp. 3–4, unpaged appendix section, abstract-only immutability, non-fabricated Phase 3 graph labels, and Phase 6 non-promotion of unquoted claims).
