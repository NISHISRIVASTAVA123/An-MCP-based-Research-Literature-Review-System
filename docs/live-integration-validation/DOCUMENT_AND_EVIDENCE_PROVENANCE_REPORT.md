# Track L2 — Real Full-Text PDF Retrieval, Scientific Extraction & Provenance Report

**Track ID:** `L2`  
**Status:** `PASSED`  
**Source Revision:** `20d3973eec3805172c118f06a98e218d6a7008bd`  
**Evidence Sources:**
- [`stage_b_l2_pdf_audit.json`](../../test-artifacts/live-validation/scientific-samples/stage_b_l2_pdf_audit.json)
- [`detailed_scientific_audit.json`](../../test-artifacts/live-validation/scientific-samples/detailed_scientific_audit.json)
- [`live_guard_state.json`](../../test-artifacts/live-validation/live_guard_state.json)

---

## 1. Real Open-Access PDF Downloads (Cumulative `3 / 3` Approved Limit)

All full-text files were retrieved from legitimate open-access URLs (`%PDF-` magic header verified, SSRF-validated, stored in `test-artifacts/live-validation/pdfs/`):

| Phase / Stage | Paper Title | Source Type | URL | Bytes | Pages | PyMuPDF Status | Extracted Sections Sample |
|---|---|---|---|---:|---:|---|---|
| **Stage B Smoke** | *Federated Explainable AI-Based Alzheimer's Disease Prediction With Multimodal Data* (`10.1109/access.2025.3547343`) | `open_access_url` | `ieeexplore.ieee.org/.../10909101.pdf` | 2,536,339 | 20 | `success` (`81,002` chars) | `Preamble`, `I. INTRODUCTION`, `II. BACKGROUND`, `DATASET`, `DATASETS`, `REFERENCES` |
| **Stage C Workflow** | *Explainability Is in the Mind of the Beholder: Establishing the Foundations of Explainable Artificial Intelligence* (`10.48550/arxiv.2112.14466`) | `arxiv_direct` | `arxiv.org/pdf/2112.14466v2.pdf` | 1,127,779 | 26 | `success` | Layout-aware page blocks (`page_number` 1–26) |
| **Stage C Workflow** | *Causality Learning: A New Perspective for Interpretable Machine Learning* | `arxiv_direct` | `arxiv.org/pdf/2006.16789v2.pdf` | 384,611 | 8 | `success` | Layout-aware page blocks (`page_number` 1–8) |

---

## 2. Scientific Extraction & Provenance Audit (Stage C Corpus)

- **Eligible Screening Cohort (`included` + `needs_human_review`):** `10` of `13` initial papers (the `3` excluded papers were skipped cleanly).
- **Document Availability vs Inclusion Split (Crucial Scientific Finding):**
  - `2 / 10` eligible papers had downloaded & parsed full-text PDFs (`2006.16789v2` and `2112.14466v2`), BOTH of which were screened as `needs_human_review`.
  - **`0 / 4` strictly `included` studies had accessible full-text PDFs** in Stage C (`8` eligible papers fell back to `abstract_only`; `2` initial papers overall were metadata-only). The report and evidence audit accurately disclosed this (`Full-text PDF parsing succeeded for 2/13 papers (0/4 included papers)`).
- **Extraction Engine Attribution:** All `10` `ExtractionRun` records recorded `extractor_backend = "rule_based"` (zero fabricated LLM labels while Groq completions were paused per Instruction #2).
- **Passage-Level Provenance (`63` total `EvidencePassage` rows):**
  - **Breakdown by category:** `methodology (20)`, `finding (14)`, `future_work (12)`, `objective (10)`, `limitation (6)`, `metric (1)`.
  - **Full-text vs Abstract-only separation:** Exactly **27 passages** came from `full_text` extraction runs — all `27 / 27` carry explicit integer `page_number` values (e.g., pages `1, 3, 4, 14` of `Explainability Is in the Mind of the Beholder`) and `section_heading` metadata. The remaining **36 passages** came from `abstract_only` runs — all `36 / 36` have `page_number = null` and `section_heading = "Abstract"`. Zero abstract-only passages were disguised as full-text evidence.

---

## 3. Observed Provenance & Extraction Limitations

- **Synthetic Placeholder Noise (`LIVE-DEF-02`):** In `rule_based` extraction on abstract-only papers lacking named datasets or algorithms, extractor normalized missing entities as `"Unspecified Dataset"` and `"Unspecified Study Design (No specific algorithm extracted)"`. Downstream synthesis (`Stage synthesize_literature`) treated `"Unspecified Dataset"` as a real shared benchmark across 2 papers (`Firouzabadi & Fesahat 2026`, `Biswas 2025`), inflating false theme/gap generation.
- **Page Reference Extraction Fidelity:** Many arXiv preamble/multi-column lines defaulted `section_heading` to `"Preamble"` when headings were numbered non-standardly, though exact `page_number` provenance remained intact.
