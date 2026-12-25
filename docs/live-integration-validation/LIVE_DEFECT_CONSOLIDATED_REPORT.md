# ResearchMind — Consolidated Root-Cause Analysis Report: LIVE-DEF-01 Through LIVE-DEF-04

**Campaign ID:** `live-val-20261225-ea0a7b0`  
**Verified Baseline Revision:** `20d3973eec3805172c118f06a98e218d6a7008bd` (`main`, before any application fixes)  
**Stage Reference:** Produced after Stage B + Stage C live validation (`Run #1`, Project `d2deeefa-417d-47c7-895f-ec5079683dbf`) and **prior to** modifying backend application source code.

---

## Summary Verdict on Off-Domain Finance Paper & Application Defects

- **Run #1 Off-Domain Screening Investigation (*"Artificial Intelligence in Finance..."*):** Inspection of full abstract & structured extraction in `live_validation.db` confirms this is a **genuine automated screening defect (`LIVE-DEF-01`)**, NOT an indirectly relevant methodological paper. Its abstract exclusively concerns banking, credit scoring, fraud detection, algorithmic trading, portfolio management, regulatory compliance, and sustainable finance, with **zero mentions** of clinical, medical, healthcare, patient, EHR, or federated learning concepts.
- **Classification of Defects:** All four issues (`LIVE-DEF-01` through `LIVE-DEF-04`) are **confirmed application defects** (specifically in deterministic screening, rule extraction/synthesis filtering, future-work title/report prose deduplication, and coverage weighting calibration), distinct from external provider limitations such as unauthenticated Semantic Scholar `HTTP 429` rate limits (`LIVE-DEF-05`).

---

## `LIVE-DEF-01` — Off-Domain Paper Inclusion During Automated Screening

- **Defect Description:** Automated metadata/abstract screening admitted an off-domain survey paper (*"Artificial Intelligence in Finance: A Systematic Review of Applications, Challenges, and Future Research Directions (2010–2025)"*) as `included` for the research topic *"Explainable AI for federated clinical prediction"*, allowing it to contaminate Phase 2 extraction, Phase 3 graph, Phase 4 candidate gap synthesis, and Phase 7/8 outputs.
- **Severity:** **P2 (High-Impact Scientific Precision Defect / Medium Operational)**
- **Expected Behavior:** Papers lacking alignment with the core domain/clinical/federated qualifiers — or explicitly situated in an unrelated application domain (`finance`, `banking`, `trading`) — must not be auto-admitted as `included` (`confidence >= 0.80`); borderline generic XAI methodology papers should route to `needs_human_review` (`<= 0.55`) or `excluded`.
- **Actual Observed Behavior:** Admitted as `decision = "included"` with `confidence_score = 0.825`, satisfying all 7 evaluated criteria (`"Satisfies topic relevance (50% concept overlap), aligns with research objective and timeframe"`), representing 1 of only 4 included studies (25% corpus contamination).
- **Reproduction Evidence:**
  - DB Record: Paper `doi_5115eb566c4f982e3bc31dac` (`F1000Research`, `2026`, DOI `10.12688/f1000research.184681.1`), `ScreeningDecision` in `test-artifacts/live-validation/live_validation.db`.
  - Downstream Leakage: Generated Candidate Gap #3 (*"Future Research Gap: This review examines the evolving role of AI in finance by"*, assessed `Promising — Requires Investigation`, score `68.5`).
- **Root Cause:** In `backend/app/services/screening/criteria_evaluator.py` (`evaluate_paper`, lines 163–246), `_normalize_tokens("Explainable AI for federated clinical prediction")` yields broad tokens (`explainable`, `federated`, `clinical`, `prediction`). Matching only generic tokens (`explainable` + `prediction` = `2/4 = 0.50 >= 0.40`) satisfied `topic_relevance`, while matching generic review words (`evidence`, `research`, `limitations`, `methods`, `systems`) in the long objective/RQs satisfied `obj_match_ratio >= 0.20` and `rq_matches >= 1`. There is zero domain-anchor requirement or explicit disjoint-domain conflict check.
- **Scientific Impact:** Distorts evidence synthesis, pollutes narrow included corpora with irrelevant findings (`credit scoring`, `fraud detection`), and causes false research-gap generation (`LIVE-DEF-03`).
- **Affected Source Files:** `backend/app/services/screening/criteria_evaluator.py`.
- **Proposed Targeted Correction:**
  1. Distinguish **broad generic research modifiers** (`ai`, `artificial`, `intelligence`, `machine`, `learning`, `deep`, `explainable`, `interpretable`, `model`, `method`, `system`, `framework`, `prediction`, `analysis`, `review`, `survey`, `study`, `data`) from **domain/task qualifier terms** (`federated`, `clinical`, etc.).
  2. When a topic contains `>= 2` domain/task qualifier terms (or distinctive multi-concept qualifiers across topic + objective) and **0** domain-qualifier terms match the paper, never auto-assign `included` — downgrade to `needs_human_review` (if generic methodological overlap exists) or `excluded` (especially when the paper title explicitly declares an unrelated domain absent from the request, such as `finance`, `banking`, `physics`, `athletics`, `taxi`, `agriculture`).
- **Issue Type:** **Confirmed Application Defect** (Screening Criteria Evaluator).

---

## `LIVE-DEF-02` — Synthetic Sentinel Strings (`"Unspecified Dataset"`, `"Unspecified Study Design"`) Promoted as Real Research Entities & Gaps

- **Defect Description:** Placeholder fallback strings emitted by deterministic extraction when papers lack named algorithms or benchmarks were treated as real empirical entities in the Evidence Graph, Theme Identification, Gap Synthesis, and Future Directions.
- **Severity:** **P2 (Medium Scientific Validity Defect)**
- **Expected Behavior:** Fallback indicators of missing metadata (`"Unspecified Dataset"`, `"Unspecified Study Design..."`) should remain metadata/coverage warnings only — never promoted into named Themes, cross-tabulation `"Dataset Benchmark Gaps"`, or `"Suggested Datasets"` in Future Research Directions.
- **Actual Observed Behavior:** Emitted Theme `3.2 Empirical Evaluation on Unspecified Dataset`, Theme `3.6 Unspecified Study Design (No specific algorithm extracted) Methodological Framework`, Rank **#1** Candidate Gap (`priority = 88.8`): *"Underexplored Evaluation of DenseNet on Unspecified Dataset Benchmark"*, and Section 11 recommendation: *"(Datasets suggested from observed corpus: Unspecified Dataset)"*.
- **Reproduction Evidence:** `detailed_scientific_audit.json` (`themes_count = 7`, `candidate_gaps[1]`), `Autonomous_Literature_Review_Research_v1_APA.md` Sections `3.2`, `3.6`, `9.2`, `10.1`, `11.1–11.3`.
- **Root Cause:** `RuleBasedEvidenceExtractor.extract_evidence` (`rule_extractor.py`, lines 266–309) emits placeholder items `"Unspecified Study Design (No specific algorithm extracted)"` and `"Unspecified Dataset"` whenever keywords `"dataset"`/`"corpus"` appear without matching `KNOWN_DATASETS`. Neither `ResearchThemeService.identify_themes` (`theme_service.py`), `CandidateResearchGapGenerator._generate_from_method_dataset_intersections` (`gap_generator.py`), nor `RankingAndDirectionService` (`ranking_and_direction_service.py`) filters out placeholder/sentinel entity names.
- **Scientific Impact:** Fabricates nonsensical benchmark gaps (pairing `DenseNet` against `"Unspecified Dataset"` as Rank #1 priority!), misleading researchers reading Themes, Gaps, and Directions.
- **Affected Source Files:**
  - `backend/app/services/synthesis/gap_generator.py`
  - `backend/app/services/synthesis/theme_service.py`
  - `backend/app/services/assessment/ranking_and_direction_service.py`
  - *(Preserving `rule_extractor.py` structured metadata while preventing downstream entity promotion, or avoiding graph/dataset node promotion of sentinel strings.)*
- **Proposed Targeted Correction:** Add a shared `is_placeholder_entity_name(name)` helper filtering sentinel labels (`"unspecified"`, `"not reported"`, `"none reported"`, `"unknown"`, `"unspecified study design..."`, `"unspecified dataset"`) inside `ResearchThemeService.identify_themes`, `CandidateResearchGapGenerator._generate_from_method_dataset_intersections`, and `RankingAndDirectionService` `observed_datasets` / `observed_methods` selection so un-named datasets/designs are accurately disclosed as missing metadata rather than promoted to benchmark/method gaps.
- **Issue Type:** **Confirmed Application Defect** (Extraction-to-Synthesis Sentinel Handling).

---

## `LIVE-DEF-03` — Truncated Future-Work Gap Titles, Report Body Repetition (`40.0/100`), & 9.05 MB PDF Output

- **Defect Description:** Combined Phase 4/8 presentation & coherence defects observed in live Run #1:
  1. A truncated abstract sentence fragment (`"...AI in finance by"`) became an unflagged Gap Title bypassing malformed-title detection (`malformed_canonical_gaps_count = 0`).
  2. Report validation scored `repetition_control = 40.0/100` (`critical_issue`: `7` duplicate paragraphs), plus Section `4.1 Evidence-Grounded Answers to Research Questions` output identical 2-paper snippets verbatim across RQ1, RQ2, and RQ3.
  3. Generated standard PDF (`Autonomous_Literature_Review_Research_v1_APA.pdf`) measured `9,051,137` bytes (`~9.05 MB`) despite `39 KB` of Markdown prose.
- **Severity:** **P3 (Low-to-Medium Report Quality Defect)**
- **Expected Behavior:** Future-direction gap titles trim meta-introductory clauses (`"This review examines..."`) and dangling prepositions including `"by"`; RQ1–RQ3 answers match question-specific terms/passages; Section 9 & Section 11 avoid repeating identical >90-char boilerplate paragraphs across entries (`repetition_control >= 85`); exported PDFs use compressed/subsetted streams.
- **Actual Observed Behavior:** Gap #3 title read `"Future Research Gap: This review examines the evolving role of AI in finance by"`; Section 4.1 repeated identical text across RQ1/RQ2/RQ3; Sections 9 (`2x`) and 11 (`5x`) emitted `7` exact duplicate paragraphs (`repetition_control = 40.0/100`); PDF weighed `9.05 MB`.
- **Reproduction Evidence:** `Autonomous_Literature_Review_Research_v1_APA.md` Sections `4.1`, `9`, `11`; `detailed_scientific_audit.json` (`quality_dimensions.repetition_control.score = 40.0`); `Autonomous_Literature_Review_Research_v1_APA.pdf` (`9,051,137` bytes).
- **Root Cause:**
  1. `gap_generator.py` (`_clean_future_direction_title`, line 419) & `snapshot_and_readiness_service.py` (`is_malformed_gap_title`, line 100): trailing preposition list lacked `"by"`, `"as"`, `"from"`, `"into"`, `"on"`, `"via"`, and meta-clause stripper lacked `"this review examines..."` / `"this study examines..."`.
  2. `writing_agent.py` lines 883–901 (RQ matching used unweighted `any(t in ev_blob)` in fixed study order so all RQs matched the first 2 studies verbatim) & `ranking_and_direction_service.py` / `writing_agent.py` Section 9 & 11 emitted identical boilerplate blocks (`"Retrieved studies address baseline architectures..."`, `"Develop a targeted extension..."`, `"Phase 7 Final Classification: ..."`).
  3. `export_service.py` line 408 (`doc.save(final_buf)` without `garbage=4, deflate=True` / `subset_fonts()`).
- **Scientific Impact:** Reduces manuscript readability, signals automated boilerplate in RQ answering & future work, triggers `critical_issue` in Phase 8 self-validation, and yields oversized PDF artifacts.
- **Affected Source Files:**
  - `backend/app/services/synthesis/gap_generator.py`
  - `backend/app/services/reporting/snapshot_and_readiness_service.py`
  - `backend/app/services/reporting/writing_agent.py`
  - `backend/app/services/assessment/ranking_and_direction_service.py`
  - `backend/app/services/reporting/export_service.py`
- **Proposed Targeted Correction:**
  1. Expand dangling preposition/conjunction list (`by`, `as`, `from`, `into`, `on`, `via`, etc.) and meta-intro patterns in `_clean_future_direction_title` and `is_malformed_gap_title`.
  2. Score papers/passages per RQ by keyword overlap count and extract question-matched sentence pieces in `writing_agent.py`; include gap title / specific evidence context in Section 9 classification line and Section 11 direction narratives (`ranking_and_direction_service.py` + `writing_agent.py`) so distinct gaps produce non-duplicate paragraphs.
  3. Enable `doc.subset_fonts()` (safe guarded) + `doc.save(final_buf, garbage=4, deflate=True)` in `export_service.py`.
- **Issue Type:** **Confirmed Application Defect** (Synthesis Formatting & Reporting Rendering).

---

## `LIVE-DEF-04` — Phase 7 Overall Coverage Score Optimism (`79.8/100`, `high_coverage`) on Small/Partial Corpus

- **Defect Description:** Phase 7 awarded `overall_coverage_score = 79.8/100` (`coverage_status = "high_coverage"`, `confidence = 0.64`) on a corpus of only `13` initial papers where `4` were `included`, **`0 / 4` included papers had full-text PDFs** (`2 / 10` eligible papers overall), `3` academic DBs experienced failures, and `21 / 27` counterevidence queries failed.
- **Severity:** **P3 (Low-to-Medium Calibration Defect — Mitigated at Classification Gate)**
- **Expected Behavior:** When `0 / 4` included papers have full-text PDFs, overall included corpus is tiny (`<= 4` included studies), or >50% of counterevidence queries / providers failed, `coverage_status` must not report `"high_coverage"` (`>= 75`); `high_coverage` should reflect strong evidence depth on included studies as well as query/provider reliability. *(Note: Non-compensatory gap gates separately blocked `Strong Research Opportunity`, preserving classification conservatism.)*
- **Actual Observed Behavior:** `overall_coverage_score = 79.8`, `coverage_status = "high_coverage"`, driven by `methodological_coverage = 100.0` (counting `>= 4` abstract keywords), `claim_coverage = 100.0`, `publication_type_coverage = 99.9`, and `temporal_coverage = 90.0` while `evidence_coverage = 53.7` (just above the `50.0` gate).
- **Reproduction Evidence:** `detailed_scientific_audit.json` (`coverage_overall`, `coverage_dimensions`), `Autonomous_Literature_Review_Research_v1_APA.md` Section `8`.
- **Root Cause:** `LiteratureCoverageService.assess_coverage` (`coverage_service.py`, lines 102–112) only capped `high_coverage -> moderate_coverage` when `evidence_coverage` was `"insufficient_coverage"` or `"low_coverage"` (`< 50`), omitting checks on `included` full-text ratio (`0/4`), provider/CE reliability (`provider_failures > 0` or `ce_fail_ratio > 0.5`), and small included sample size (`<= 4`). Additionally, `_eval_evidence_coverage` scored `25%` on passage verification against `eligible_papers` (where two `needs_human_review` arXiv papers lifted score above `50` even though `0/4` included studies had PDFs!).
- **Scientific Impact:** Presents an overly optimistic numeric headline (`79.8/100 High Coverage`) alongside `Preliminary Assessment (Limited Preliminary Evidence)` in report headers, though non-compensatory gap gates still blocked premature gap promotion (`0` Strong Research Opportunity).
- **Affected Source Files:** `backend/app/services/assessment/coverage_service.py`.
- **Proposed Targeted Correction:** Add conservative non-compensatory coverage-status caps (without lowering gap classification gates or making gaps easier to pass!): cap `coverage_status` at `"moderate_coverage"` when `(ce_fail_ratio >= 0.5)` OR `(included_papers_count <= 4)` OR `(included papers fulltext_count == 0 and included_papers_count > 0)`, and cap score proportionally (`min(overall_score, 74.0)`) when those systemic evidence-depth / retrieval limitations hold — ensuring `coverage_status` matches scientific reality without altering Phase 7 gap thresholds.
- **Issue Type:** **Confirmed Application Defect** (Coverage Aggregation Gate Calibration).

## Final closure against the working tree

| Defect | Implemented change | Verification and scientific effect |
|---|---|---|
| `LIVE-DEF-01` | Screening guards against generic-only matches when multiple domain/task qualifiers are present; objective stop-words no longer count as evidence of alignment. | D0 rejected the Finance survey at `0.85` and the selective recomputation omitted its gap. The regression includes a positive clinical match. This checks the reproduced false inclusion, not general screening recall. |
| `LIVE-DEF-02` | Shared sentinel detection covers themes, candidate benchmark intersections, directions and study-pattern aggregates. Report rendering presents missing fields as unreported and recalculates method/dataset interpretations from structured frequencies when opening historical patterns for a new report. | Stage D v2 removed the invalid gaps/themes. The continuation found that v2 prose still called `Unspecified Dataset` a benchmark; targeted tests and local replay show that neither the aggregate nor a new report promotes it. Real named datasets stay counted. |
| `LIVE-DEF-03` | Title cleanup and readiness reject malformed fragments; gap text avoids repeated boilerplate; PDF subsetting/compression reduce size. RQ matching scores individual excerpts and presents lexical hits as potentially relevant evidence. | v2 had `100/100` repetition control and a readable 270,716-byte PDF. The continuation found that RQ1/RQ2 still repeated the same passages in a different order. The final replay surfaced potential evidence only for RQ2 and marked RQ1/RQ3 insufficient; the regenerated 14-page PDF was 270,150 bytes. |
| `LIVE-DEF-04` | Apply the conservative overall coverage cap to a tiny included sample, missing included full text, or ≥50% failed counterevidence queries. The eight dimensions and separate non-compensatory classification gates remain in use. | The finalized v2 and current **request-level** SQLite record show `74.0 / moderate_coverage`, down from `79.8 / high_coverage`; no Strong Research Opportunity was promoted. The historical D1 summary's `82.1` is an older gap-level score, not the v2 request headline. |

Verification used the [targeted regression suite](../../backend/tests/test_live_defects_regression.py), the original [Stage D evidence](../../test-artifacts/live-validation/stage_d_summary.json), and the [post-fix cache/report replay](../../test-artifacts/live-validation/scientific-samples/post_fix_replay.json). The finalized v2 artifacts were preserved. `LIVE-DEF-08` and the additional L3 provenance defect `LIVE-DEF-09` are tracked in the [defect register](LIVE_DEFECT_REGISTER.md).
