# ResearchMind — Scientific Methodology Manifest

**Project:** *An MCP-Based Multi-Agent Framework for Autonomous Scientific Literature Review and Research Gap Assessment*  
**Active Frozen Methodology Versions (Verified in Source):**
- **Coverage Assessment Engine:** `cov-v1.0` (`COVERAGE_METHODOLOGY_VERSION` in [`coverage_service.py`](../../backend/app/services/assessment/coverage_service.py))
- **Research-Gap Assessment Engine:** `p7-v1.0` (`deterministic-phase7-v1.0`, `prompt_version="v1.0-gap-assess"` in [`gap_assessment_engine.py`](../../backend/app/services/assessment/gap_assessment_engine.py))
- **Benchmark Suites:** `v1.0-frozen` (`ds-cs-ai-graphs`, `ds-health-clinical-nlp`, `ds-climate-remote-sensing`, `ds-se-program-repair` in [`dataset_service.py`](../../backend/app/services/evaluation/dataset_service.py))
- **Report Validation & Synthesis:** Non-compensatory evidence-grounding and citation-integrity gates ([`snapshot_and_readiness_service.py`](../../backend/app/services/reporting/snapshot_and_readiness_service.py), [`validation_and_quality_service.py`](../../backend/app/services/reporting/validation_and_quality_service.py))

## 1. Distinction: Design Heuristics vs Literature Standards vs Calibrated Thresholds
1. **Literature & Methodology Standards (Domain-Grounded Principles):**
   - **PRISMA-inspired screening traceability:** Explicit inclusion/exclusion reasons, timeframe/publication-type gating, non-destructive human overrides, and missing-abstract separation (`ScreeningCriteriaEvaluator`, `ScreeningRun`).
   - **5-Level Evidence Hierarchy (`level_1_fulltext_verified` .. `level_5_model_inference`):** Prioritizes parsed full-text verbatim passages with page anchors over abstract-only snippets, metadata, or ungrounded model inference.
   - **Adversarial Counterevidence Separation (`paper_origin="counterevidence"` vs `"initial_search"`):** Refuting works are retrieved specifically to challenge candidate gap assumptions and are evaluated separately from initial topical recall.
   - **6-Way Non-Compensatory Gap Taxonomy (`VALID_CLASSIFICATIONS`):** Prevents a high raw score on novelty or abstract count from masking insufficient literature coverage or direct contradictory evidence.
   - **Evaluation False Research-Gap Rate (`MetricsService.false_gap_rate`):** Proportion of non-gap benchmark items (`expected_is_gap == False`) misclassified as `strong_research_opportunity` or `promising_requires_further_investigation`.

2. **System Design Safeguards / Conservative Heuristics (`cov-v1.0` & `p7-v1.0`):**
   - Explicit conservative thresholds in [`coverage_service.py`](../../backend/app/services/assessment/coverage_service.py) — documented as explicit **system design safeguards**, not external bibliometric theorems:
     - `SYSTEMIC_MIN_INCLUDED_STUDIES_CAP_THRESHOLD = 4` (`inc_cnt <= 4`)
     - `SYSTEMIC_CE_FAILURE_RATIO_THRESHOLD = 0.50` (`ce_fail_ratio >= 0.50`)
     - `SYSTEMIC_MODERATE_SCORE_CAP = 74.0` (caps `high_coverage` at `moderate_coverage`, strictly below `>= 75.0`)
     - `SMALL_CORPUS_CONFIDENCE_CAP_THRESHOLD = 1` with `SMALL_CORPUS_CONFIDENCE_CAP = 0.42`
   - Rationale: During small-sample or provider-degraded reviews (as observed in Stage C/D live validation), an unweighted 8-dimension mean could otherwise reach `>= 75.0` (`high_coverage`) on database/temporal diversity alone while lacking full-text evidence or counterevidence completeness.

3. **Calibrated Operational Bounds:**
   - Screening domain-qualifier guard (`>= 2` domain/task qualifiers beyond `_GENERIC_RESEARCH_TOKENS` with `0` overlap blocks auto-inclusion of cross-domain surveys).
   - Full-text & abstract quote verification in `LLMEvidenceExtractor` requires exact whitespace-normalized substring presence in source text and valid PDF page reconciliation before persisting `EvidencePassage.page_number` / `verbatim_passage`.
