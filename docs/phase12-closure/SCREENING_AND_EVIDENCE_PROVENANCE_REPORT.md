# Phase 12 — Screening Rigor & Evidence Provenance Report (`REV-L05` + `LIVE-DEF-09`)

**Review Items:** `REV-L05` (Research Readiness) & `LIVE-DEF-09` (Abstract vs Full-Text Provenance)  
**Primary Modules:**
- [`criteria_evaluator.py`](../../backend/app/services/screening/criteria_evaluator.py)
- [`llm_extractor.py`](../../backend/app/services/extraction/llm_extractor.py)
- [`extraction_service.py`](../../backend/app/services/extraction/extraction_service.py)
- [`test_phase12_screening_and_provenance.py`](../../backend/tests/test_phase12_screening_and_provenance.py)

## 1. Screening Terminology & Domain Alignment (`SCR-01`..`SCR-14`)
Implemented a 14-case deterministic screening stress suite (`test_scr01_to_scr14_screening_terminology_challenges`) testing `ScreeningCriteriaEvaluator` across:
- Direct in-domain clinical federated XAI (`included`),
- Cross-domain generic methodology traps (`Finance`, `Legal NLP`, `Agriculture` -> `excluded` or non-auto-included),
- Clinical terminology variations (`decentralized hospital` + `interpretable SHAP` -> `included`/`needs_human_review`),
- Indirect methodological transfer (`differential privacy` + `clinical EHR cohorts`),
- Inclusive timeframe edges (`2020`, `2026` -> `included`) and out-of-window rejections (`2018` -> `excluded`),
- Explicit exclusion terms (`animal study`, `keynote summary` -> `excluded`),
- Publication-type mismatch (`book-chapter` -> `excluded`),
- Missing abstracts (gracefully surfaced in `missing_information`, never silent auto-inclusion),
- Mandatory empirical clinical inclusion criteria enforcement.

## 2. Hosted Extraction Quote & Page Provenance (`PROV-01`..`PROV-08`)
### Root Cause Closed in `llm_extractor.py`
Previously (`LIVE-DEF-09`), `LLMEvidenceExtractor` validated `supporting_passage` against abstract text and cleared `page_number` **only** when `source_scope == "abstract_only"`. When `source_scope == "full_text"`, model-supplied `page_number`, `section_heading`, and `supporting_passage` fields were trusted without checking parsed PDF sections (`fulltext_sections`), allowing out-of-range page claims (e.g., `page_number=99` on a 3-page PDF), mismatched page numbers, or ungrounded passages to persist as cited evidence.

### Implemented Fix (`llm_extractor.py:L218-L259`)
When `source_scope == "full_text"`:
1. Normalizes parsed `fulltext_sections` (`page_number`, `heading`, whitespace-normalized `text`) and builds `valid_pages`.
2. Matches each item's `supporting_passage` against sections (preferring the claimed page first, then scanning all parsed pages).
3. If matched on section `S`: retains verbatim quote and reconciles `page_number = S.page_number` and `section_heading = S.heading or claimed_heading`, flagging `normalized = True` if adjusted.
4. If NOT found verbatim in any parsed section: clears fabricated/ungrounded `supporting_passage = None`, `page_number = None`, `section_heading = None` (`normalized = True`).
5. When `supporting_passage` is absent, validates any claimed `page_number` against `valid_pages` and clears invalid/out-of-range pages.

### Verification Results
All 22 tests in `test_phase12_screening_and_provenance.py` (`14` screening + `8` abstract/PyMuPDF full-text provenance cases) and existing screening/extraction/live-defect regression tests passed offline:
- **Combined Stage E Result:** **47 passed in 5.31s** (zero failures, zero skipped).
- Verified abstract-only stripping (`page_number=None`), fabricated quote rejection, multi-page PyMuPDF extraction page reconciliation (`page 1` claim corrected to true `page 2`), out-of-range page `99` rejection, historical abstract-only immutability after full-text upload (`is_current=False` preserves `page_number=None`), and `is_human_edited=True` preservation.
