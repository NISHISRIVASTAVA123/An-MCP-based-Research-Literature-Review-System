# Scientific Workspace Integrity Report - Milestone 11R-D

**Final closure update:** the generated synthetic PDF produced a new page-1 full-text passage after the abstract-only version; the previous version retained abstract provenance. Archived unmatched gaps are excluded from current report snapshots, while historical duplicate aliases and rows remain queryable. A regression verifies that a retired stale assessment cannot block a newly assessed report. Report quality presentation now uses the established zero-to-hundred backend scale. No benchmark annotations or scientific scoring formulas were changed.

**Status:** FIXED AND VERIFIED (`DEF-11-12`, `DEF-11-13`, `DEF-11-21`, `DEF-11-22`)
**Verification:**
- `backend\env\Scripts\pytest.exe backend/tests/test_phase11r_d_counts_and_filters.py` (`2 passed in 0.87s`)
- `npm.cmd run test` (`28 passed` across 7 files including `src/tests/milestone11r_d_workspace.test.tsx`)

---

## 1. DEF-11-12 — Authoritative Corpus & Pipeline Summary Counts (>100 Papers)

- Added `ResearchRequestSummaryMetrics` (`backend/app/schemas/research.py`) and `GET /api/research-requests/{request_id}/summary-metrics` (`backend/app/api/routes/research.py`), computing direct SQL counts across `Paper` (`initial_search`, `counterevidence`, `manual`), latest `ScreeningDecision`, `FulltextDocument`, `EvidenceRecord`, `EvidencePassage`, `GraphNode`, `GraphEdge`, `CandidateResearchGap`, `ResearchGapAssessment`, `ResearchClaim`, and `ResearchReport`.
- Wired `ProjectOverviewPage.tsx` to `getResearchSummaryMetrics` so dashboard totals remain exact when corpora exceed 100 papers.

## 2. DEF-11-13 — Backend Pre-Pagination Corpus Filtering

- Updated `PaperRepository.list_by_request` (`backend/app/services/persistence/repositories.py`) and `GET /api/research-requests/{request_id}/papers` (`backend/app/api/routes/papers.py`) to apply `paper_origin`, `screening_decision` (including `unscreened`), `extraction_status`, and `publication_year` filters in SQL prior to pagination and total calculation.
- Updated `LiteratureWorkspacePage.tsx` with debounced search (`220ms`), URL query parameter synchronization (`useSearchParams`), and full backend filter forwarding.

## 3. DEF-11-21 — Scale-Explicit Metric & Coverage Formatting

- Removed the `score > 1 ? ... : ... * 100` heuristic in `GapDetailPage.tsx` after verifying in `backend/app/services/assessment/gap_assessment_engine.py` that both 7-dimension gap scores and 8-dimension coverage scores use a uniform `0–100` scale.
- Added explicit helpers (`formatZeroToHundredScore`, `formatUnitRatioAsPercent`, `formatCountValue`) in `frontend/src/utils/metricFormatters.ts` and regression-tested boundary values (`0`, `0.5`, `1`, `50`, `100`, `null`).

## 4. DEF-11-22 — Graph Subset Transparency & Claim Link Expansion

- Upgraded `EvidenceWorkspacePage.tsx` to display exact visible-vs-matching-vs-total graph node counts with interactive **"Show +60 Nodes"** and **"Show All"** controls, and added expandable **"Show all N evidence links"** toggles per atomic claim in the Claims & Contradictions tab.
