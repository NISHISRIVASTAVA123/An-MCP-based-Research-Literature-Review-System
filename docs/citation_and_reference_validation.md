# Citation & Reference Validation Specification (Phase 8)

Implemented in [`citation_service.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/reporting/citation_service.py) and [`validation_and_quality_service.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/reporting/validation_and_quality_service.py).

## 1. Style-Independent Canonical Tagging
Report sections store `[CITE:<paper_id>]` inside `content_markdown` and `content_blocks`. Each cited paper generates one `ReportCitation` record holding pre-computed renderings across all 4 supported styles:
- **APA 7th**: In-text `(Author & Author, Year)` / `(Author et al., Year)` and full APA reference entry.
- **IEEE**: Bracketed numeric `[1]`, `[2]` in encounter order with IEEE bibliography entry.
- **Harvard**: Author-year `(Author Year)` with Harvard bibliography entry.
- **Vancouver**: Parenthesized numeric `(1)` in encounter order with numbered Vancouver entry.

Switching citation styles (`PUT /api/reports/{report_id}/citation-style`) updates rendered text and regenerates the References section **without changing any `ReportClaim` provenance or upstream evidence**.

---

## 2. Metadata & Integrity Validation Checks
1. **Unresolved In-Text Citations**: Any `[CITE:<key>]` lacking a matching corpus `Paper` row sets `is_resolved=False`, `is_in_bibliography=False`, adds a `critical_failures` entry, and blocks report finalization.
2. **Missing Metadata Handling (Zero Fabrication)**: When `authors`, `publication_year`, `venue`, or `doi` is absent from retrieved metadata, no values are guessed—`Unknown Author`, `n.d.`, `Venue not reported`, and `[Incomplete metadata: ...]` disclosures are rendered explicitly and flagged via `has_incomplete_metadata=True`.
3. **Unused Corpus / Bibliography Consistency**: `scan_and_build_citations()` compares `cited_ids` against the project's corpus and surfaces `uncited_corpus_papers_count` warnings alongside any `is_in_bibliography and not is_cited_in_text` mismatches.
