# Track L8 — Scientific Integrity, Synthesis, Coverage & Report Quality Audit

**Track ID:** `L8`  
**Status:** `PASSED_WITH_FINDINGS` (live Stage D artifacts and final offline replay verified)  
**Source Revision:** `20d3973eec3805172c118f06a98e218d6a7008bd` (+ `LIVE-DEF-01`..`04` & `08` fixes)  
**Evidence Sources:**
- [`detailed_scientific_audit.json`](../../test-artifacts/live-validation/scientific-samples/detailed_scientific_audit.json)
- [`stage_d_summary.json`](../../test-artifacts/live-validation/stage_d_summary.json)
- [`Autonomous_Literature_Review_Research_v1_APA.md`](../../test-artifacts/live-validation/report-exports/45fc2a50-1586-4bdd-ba6f-b63ac8999e99/Autonomous_Literature_Review_Research_v1_APA.md)
- [`Autonomous_Literature_Review_Research_v2_APA.md`](../../test-artifacts/live-validation/report-exports/dbccd129-5cbd-42f2-a958-edf7ecd95a31/Autonomous_Literature_Review_Research_v2_APA.md)

---

## 1. Stage C (`Report v1`) Audit Findings & Live Defect Confirmations

Stage C execution proved that **non-compensatory scientific decision gates** (`Phase 7`) and **evidence provenance disclosure** (`Phase 8`) functioned properly even under deterministic execution:
- Zero gaps falsely promoted to `Strong Research Opportunity` (`3/3` blocked at `Promising` by `blocked_by_retrieval_failures_or_low_confidence`).
- `12/12` atomic claims marked `partially_supported`; `19/20` irrelevant CE hits isolated cleanly into supplementary audit; `7/7` exports succeeded (`markdown`, `html`, `pdf`, `docx`, `audit_json`, `audit_markdown`, `audit_pdf`).
- **Four Real Application Defects Diagnosed in `Report v1`:**
  1. `LIVE-DEF-01`: Off-domain Finance review included (`0.825`), emitting a Finance gap.
  2. `LIVE-DEF-02`: Placeholder `"Unspecified Dataset"` / `"Unspecified Study Design"` promoted into Themes (`3.2`, `3.6`), Rank `#1` gap, and Section 11 datasets.
  3. `LIVE-DEF-03`: Truncated fragment `"...AI in finance by"` bypassed malformed check; `repetition_control = 40.0/100`; PDF weighed `9,051,137` bytes (`~9.05 MB`); RQ1–RQ3 repeated identical excerpts.
  4. `LIVE-DEF-04`: Overall coverage scored `79.8/100` (`high_coverage`) despite `0/4` included full texts and `21/27` CE failures.

---

## 2. Stage D (`Report v2` & Collaborative `D2`) Verification After Minimal Corrections

After implementing surgical fixes (`criteria_evaluator.py`, `normalization_service.py`, `theme_service.py`, `gap_generator.py`, `ranking_and_direction_service.py`, `snapshot_and_readiness_service.py`, `writing_agent.py`, `export_service.py`, `coverage_service.py`), live selective recomputation on `Run #1` (`Report v2`) and live Collaborative UI run (`D2`) directly verified:

| Dimension / Check | `Run #1 v1` (Pre-Fix) | `Run #1 v2` (Post-Fix & Override) | Collaborative `D2` (`5f965bd1`) |
|---|---|---|---|
| Off-domain `Finance` paper (`D0` / `D1`) | `included` -> Gap #3 | **Excluded** -> `0` Finance gaps | N/A (`1` strict clinical imaging study included) |
| `"Unspecified Dataset"` / `"Unspecified Study Design"` gaps & themes | Rank `#1` Gap + Themes `3.2`, `3.6` | **`0` placeholder gaps / themes** | **`0` placeholder gaps / themes** |
| Request Coverage Headline | `79.8/100` (`high_coverage`) | **`74.0/100` (`moderate_coverage`)** | Capped below `high_coverage` cleanly |
| `repetition_control` Score | `40.0/100` (`7` dup paragraphs) | **`100.0/100` (`0` dup paragraphs)** | Verified clean |
| RQ1–RQ3 Differentiation (`Section 4.1`) | Identical 2-study text | RQ3 marked `Insufficient Evidence`; RQ1 and RQ2 still reused the same excerpts | See final replay below |
| PDF Export Size (`PyMuPDF` compression + subset) | `9,051,137` bytes (`9.05 MB`) | **`270,716` bytes (`270 KB`)** | Compact finalized PDF |
| Non-Compensatory Gap Classification | `0` Strong, `3` Promising | `0` Strong, `1` Promising, `1` Partially Addressed | `0` Strong, `1` Promising, `1` Partially Addressed |

*(Minor remaining observation: in `Run #1` `v2` Section 10.1, ranking position badges `#4` and `#5` reflect historical table sequence numbering across recomputations; noted as non-blocking P3.)*

## 3. Continuation audit and final offline replay

- Finalized v2 still displayed extraction sentinels in comparison rows and `Unspecified Dataset (2/3)` as a prominent benchmark in the thematic-trends section. The final source filters those claims upstream and in newly generated reports using already-persisted pattern data. Replaying the same scientific snapshot yielded “No named benchmark datasets were extracted from the selected papers.”
- Finalized v2's first two RQ rows repeated a lead-in from each of the same two abstracts in reverse order. The final report renderer scores question terms in the actual excerpt and labels lexical hits as potentially relevant, even when multiple papers match. On replay, RQ1 and RQ3 showed insufficient evidence and RQ2 showed potentially relevant evidence.
- The current request-level coverage row and the original PDF/Markdown show `74.0 / moderate_coverage`. Stage D's `post_override_coverage` field read an earlier gap-level row (`82.1 / high_coverage`) because the harness queried by request and `is_current` without filtering `candidate_gap_id IS NULL`.
- The actual L3 Phase 2 output included page numbers for six abstract quotes. The patched extractor retained the six source-matching quotes, used the Abstract heading and produced zero page locators on a no-network cache replay. This protects evidence source scope without asserting the model's other extracted statements were scientifically correct.
- A fresh report generated from an isolated copy of the persisted campaign data validated and exported to Markdown and PDF (14 pages, `270,150` bytes; repetition control `100.0`). The original v2 report remained finalized with unchanged export hashes. No hypothesis experiment was launched.

Evidence: [post-fix replay](../../test-artifacts/live-validation/scientific-samples/post_fix_replay.json) and [original hosted sample](../../test-artifacts/live-validation/usage-ledgers/track_l3_results.json).
