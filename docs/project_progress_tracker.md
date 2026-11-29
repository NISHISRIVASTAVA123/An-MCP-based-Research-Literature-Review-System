# Research Project Progress & Roadmap Tracker

**Project Title**: An MCP-Based Multi-Agent Framework for Autonomous Scientific Literature Review and Research Gap Assessment  
**Research Team**: 3 B.Tech Computer Science Students  
**Project Duration**: 12 Weeks Academic Research Capstone  
**Central Hypothesis**:
> *"Does an integrated framework combining explicit counterevidence retrieval, evidence-graph-based claim verification, and coverage-aware research-gap classification reduce the false research-gap rate compared with conventional LLM-based and existing agentic literature-review approaches?"*

---

## 1. Overall 12-Week Roadmap Status

| Phase | Milestone Description | Planned Schedule | Status | Deliverables Complete |
|---|---|---|---|---|
| **Phase 1** | **Research input, search strategy, and academic literature retrieval** | **Weeks 1–2** | 🟢 **COMPLETED** | **12 / 12 Subtasks Done (100%)** |
| **Phase 2** | **Paper screening and structured evidence extraction** | **Weeks 3–4** | 🟢 **COMPLETED** | **7 / 7 Modules Done (100%)** |
| **Phase 3** | **Evidence database and evidence graph construction** | **Weeks 5–6** | 🟢 **COMPLETED** | **6 / 6 Modules Done (100%)** |
| **Phase 4** | **Literature synthesis and baseline candidate research-gap generation** | **Week 7** | 🟢 **COMPLETED** | **8 / 8 Modules Done (100%)** |
| **Phase 5** | **Explicit counterevidence retrieval & evidence traceability** | **Week 8** | 🟢 **COMPLETED** | **7 / 7 Modules Done (100%)** |
| **Phase 6** | **Evidence-graph-based claim verification & contradiction analysis** | **Week 9** | 🟢 **COMPLETED** | **6 / 6 Modules Done (100%)** |
| Phase 7 | Coverage-aware research-gap assessment | Week 10 | ⚪ Queued | 0 / 6 Modules |
| Phase 8 | Autonomous comprehensive report generation | Week 11 | ⚪ Queued | 0 / 7 Modules |
| Phase 9 | Experimental evaluation, ablations & benchmarking | Week 12 | ⚪ Queued | 0 / 10 Metrics |

---

## 2. Phase 1 Implementation Summary (Completed)
- **1.1 Workspace & Backend Core**: FastAPI initialization, Pydantic settings, logging, CORS, error middleware.
- **1.2 Database Schema**: SQLAlchemy 2.0 models for Requests, Questions, Strategies, Queries, Papers, Sources, Executions.
- **1.3 Strategy Generator**: Deterministic concept extraction, keywords, synonyms, query builders.
- **1.4 Academic Providers**: OpenAlex, Semantic Scholar, Crossref, and arXiv API clients with rate-limiting and polite headers.
- **1.5 Deduplication**: Canonical `NormalizedPaper` model, multi-tier deduplication.
- **1.6 REST API & MCP Server**: Comprehensive REST endpoints and Model Context Protocol search tools.
- **1.7 Literature Dashboard**: Academic frontend in React 19 + TypeScript + Vite.

---

## 3. Phase 2 Implementation Summary (Completed)
- **2.1 Automated Paper Screening**: 7-dimension criteria evaluation, multi-stage screening (`title_abstract` -> `full_text` -> `manual_override`), confidence scoring, missing-information tracking, human override mechanism.
- **2.2 PDF Processing & Section Extraction**: arXiv download, open-access resolution, SHA-256 digests, PyMuPDF scientific section demarcation.
- **2.3 Structured Evidence Extraction**: Rule-based extractor, mock extractor, LLM extractor, author-reported vs system-inferred limitation classification.
- **2.4 Verifiable Passage Tracking**: Character offset and page/section anchoring.
- **2.5 Relational Storage**: `screening_runs`, `screening_decisions`, `fulltext_documents`, `extraction_runs`, `evidence_records`, `evidence_passages`.

---

## 4. Phase 3 Implementation Checklist (Completed)

```
[ Phase 3 Progress: 6 / 6 Modules Completed - 100% ]
```

- [x] **Module A: Evidence Graph Data Model & Relational Graph Schema**:
  - 14 semantically typed node entities: `RESEARCH_REQUEST`, `RESEARCH_QUESTION`, `RESEARCH_OBJECTIVE`, `PAPER`, `AUTHOR`, `METHOD`, `MODEL`, `DATASET`, `METRIC`, `FINDING`, `CLAIM`, `LIMITATION`, `FUTURE_DIRECTION`, `EVIDENCE_PASSAGE`.
  - Directional semantic relationships: `HAS_QUESTION`, `HAS_OBJECTIVE`, `INCLUDES_PAPER`, `AUTHORED_BY`, `USES_METHOD`, `USES_MODEL`, `USES_DATASET`, `EVALUATED_USING`, `REPORTS_FINDING`, `REPORTS_CLAIM`, `REPORTS_LIMITATION`, `PROPOSES_FUTURE_DIRECTION`, `HAS_EVIDENCE`, `SUPPORTS`.
  - SQLAlchemy models (`GraphNode`, `GraphEdge`, `EntityAlias`, `GraphBuildRun`, `GraphValidationRecord`) with composite uniqueness constraints and high-speed indexing.
- [x] **Module B: Controlled Entity Normalization & Synonym Resolution Engine**:
  - Conservative resolution policy to prevent false scientific entity merges.
  - Curated dictionaries for methods, model families, metrics, and benchmark datasets.
  - Whitespace, hyphen, underscore, and suffix stemming normalizer.
  - Unverified alias queue (`entity_aliases`) with confidence scoring.
  - Manual entity resolution API (`POST /api/evidence-graph/entity-resolution`) with immediate `manual_user_override` propagation.
- [x] **Module C: Idempotent Graph Construction Pipeline**:
  - Deterministic 14-step pipeline in `EvidenceGraphBuilder`.
  - Strict screening exclusion enforcement: non-included papers are strictly omitted from active graph.
  - Zero-fabrication principle: nodes and edges strictly derived from authenticated Phase 1 & 2 records.
  - Deterministic natural keys (`entity_key`, `edge_key`) ensuring 0 duplicate entities on rebuilds.
  - Reproducibility run logging via `GraphBuildRun`.
- [x] **Module D: Graph Integrity Validation Service**:
  - Automated post-build audit checking claim evidence grounding rate, orphan nodes, and unverified aliases.
  - Real-time integrity status: `valid`, `warning`, `error`.
- [x] **Module E: Semantic Graph Query Engine**:
  - 14 parameterized, safe query operations in `EvidenceGraphQueryService` (papers by method/dataset/model, findings by paper, cross-paper limitations, passage support, shared methods/datasets, unsupported claims, paper subgraph).
  - End-to-end claim provenance tracing linking Claim -> Passage -> Paper -> Document -> Run -> Request (`get_claim_provenance_chain`).
- [x] **Module F: REST API Endpoints & 12 MCP Tools**:
  - 10 dedicated REST API endpoints under `/api/.../evidence-graph` and `/api/evidence-graph/...`.
  - 12 Model Context Protocol tools registered on `mcp_server` for autonomous agent reasoning.
- [x] **Module G: Interactive Evidence Graph Frontend**:
  - SVG visual canvas with node clustering, zoom/pan, search, entity type filter pills, floating legend, slide-over inspector drawer, and claim provenance modal.
  - Integrated into step 5 of research workflow and accessible from screening view.
- [x] **Module H: Automated Tests, Live Verification & Documentation**:
  - **53 / 53 automated tests passing** across Phase 1, Phase 2, and Phase 3 (`backend/tests/`).
  - Phase 3 end-to-end live verification script passing with 0 errors (`backend/scripts/phase3_live_test.py`).
  - Clean frontend production build (`tsc && vite build`) in 4.52s.
  - Complete documentation suite: `phase3_implementation.md`, `evidence_graph_schema.md`, `entity_normalization.md`, `graph_construction_pipeline.md`, `evidence_provenance.md`, `graph_query_reference.md`, `phase3_api_documentation.md`.

---

## 5. Phase 4 Implementation Checklist (Completed)

```
[ Phase 4 Progress: 8 / 8 Modules Completed - 100% ]
```

- [x] **Module A: Relational Synthesis Schema & Persistence**:
  - 6 production models (`SynthesisRun`, `LiteratureTheme`, `LiteraturePattern`, `CandidateResearchGap`, `GapEvidenceLink`, `HumanReviewRecord`) in `backend/app/models/synthesis.py`.
  - Composite indexes, cascading relationships, and Pydantic v2 schemas in `backend/app/schemas/synthesis.py`.
- [x] **Module B: Dedicated Evidence Retrieval Service (Gatekeeper)**:
  - `EvidenceRetrievalService` querying Phase 3 Evidence Graph and Phase 1-2 stores with strict screening exclusion gatekeeping.
  - Traverses incoming graph edges to attach verifiable source passages to claims and limitations.
- [x] **Module C: Dynamic Paper Comparison Matrix Engine**:
  - `PaperComparisonMatrixService` generating 13-dimensional multi-paper comparison tables.
  - Explicit `"Not reported"` defaults for missing data; serializers for JSON, CSV, and GitHub Markdown.
- [x] **Module D: Research Theme Identification & Pattern Analysis Engine**:
  - `ResearchThemeService` discovering methodological, empirical benchmark, and recurring limitation themes.
  - `PatternAnalysisService` analyzing method frequencies, dataset distributions, evaluation metrics, and publication trends with qualified denominators.
- [x] **Module E: Literature Synthesis Narrative & Structured Engine**:
  - `LiteratureSynthesisEngine` generating publication-ready synthesis across 9 academic sections.
- [x] **Module F: Baseline Candidate Research-Gap Generator**:
  - `CandidateResearchGapGenerator` formulating evidence-grounded candidate gaps across 10 academic categories.
  - Rigorous database reference validation preventing non-existent paper or passage citations.
  - Formulates Phase 5 validation queries for downstream counterevidence retrieval.
- [x] **Module G: Human Review Workspace & 12 MCP Tools**:
  - `SynthesisReviewService` supporting accept, reject, edit, and request_more_evidence actions with immutable audit logs.
  - 10 REST API endpoints under `/api/research-requests/{id}/synthesis/...`.
  - 12 new Model Context Protocol (MCP) tools registered (system total now 32 tools).
- [x] **Module H: React 19 Frontend Dashboard & Automated Test Suite**:
  - `LiteratureSynthesisView.tsx` with 7 sub-views (Overview, Comparison, Themes, Trends, Synthesis, Gaps, History) and Gap Detail Drawer.
  - **62 / 62 automated tests passing** across Phases 1–4 (`pytest`).
  - End-to-end live verification script passing with zero errors (`backend/scripts/phase4_live_test.py`).
  - Complete documentation suite (11 Markdown specifications in `docs/`).

---

## 6. Phase 5 Implementation Summary (Completed)

```
[ Phase 5 Progress: 7 / 7 Modules Completed - 100% ]
```

- [x] **Module A: Candidate Gap Decomposition**:
  - `GapClaimDecomposer` breaks candidate gaps into 3–6 atomic empirical sub-claims (`unexplored_problem`, `missing_methodology`, `missing_dataset_evaluation`, `untested_assumptions`).
- [x] **Module B: Adversarial Multi-Angle Query Generator**:
  - `CounterevidenceQueryGenerator` formulating 4 distinct query types (Direct Counter, Methodology Application, Synonym Expansion, Newer Publications) across 4 academic providers.
- [x] **Module C: Academic Retrieval & Deduplication Service**:
  - `CounterevidenceRetrievalService` querying OpenAlex, Semantic Scholar, Crossref, and arXiv concurrently.
  - Fingerprint deduplication, tag isolation (`discovery_tag="counterevidence_discovered"`), and full-text document discovery.
- [x] **Module D: Relevance Classification & Evidence Hierarchy**:
  - `CounterevidenceRelevanceAssessor` classifying papers into 5 tiers (`direct_counterevidence`, `partial_counterevidence`, `related_evidence`, `not_relevant`, `insufficient_information`).
  - Strict evidence hierarchy enforcing Level 1 (Full-Text) ground truth for authoritative direct counterevidence and flagging Level 2 (Abstract-supported).
- [x] **Module E: Traceable Source Passage Linker**:
  - `CounterevidenceEvidenceLinker` anchoring verbatim excerpts, section headings, and page coordinates with human audit trails.
- [x] **Module F: Gap Resilience Profile Aggregator**:
  - `CounterevidenceProfileAggregator` synthesizing metric counts, impact classifications (`strongly_challenged` through `unchallenged`), and remaining unresolved sub-claims.
- [x] **Module G: REST Endpoints, MCP Tools, and React 19 Frontend**:
  - 10 REST endpoints with shorthand routes; 7 registered Model Context Protocol tools.
  - Interactive `CounterevidenceView.tsx` with sub-tabs for Claims, Queries, Literature, and Passages.
  - **67 / 67 automated tests passing** across Phases 1–5 (`pytest backend/tests/ -q --tb=line`).

---

## 7. Phase 6 Implementation Summary (Completed)

```
[ Phase 6 Progress: 6 / 6 Modules Completed - 100% ]
```

- [x] **Module A: Relational Claim Verification Models & Schemas**:
  - 7 additive tables (`ClaimVerificationRun`, `ResearchClaim`, `ClaimEvidenceRelationship`, `ClaimVerificationAssessment`, `EvidenceContradiction`, `ClaimVerificationReview`, `ClaimVerificationReport`) preserving Phases 1–5 history.
- [x] **Module B: Claim Decomposition Agent (9 Categories)**:
  - `ClaimDecompositionAgent` breaking candidate gaps into normalized atomic verifiable claims (`research_novelty`, `methodological_limitation`, `research_coverage`, `performance_limitation`, `dataset_limitation`, `application_domain_limitation`, `evaluation_limitation`, `unexplored_combination`, `research_problem`).
- [x] **Module C: Evidence-Graph Retrieval & Projection**:
  - `EvidenceGraphTraversalService` traversing Phase 3 `GraphNode`/`GraphEdge` + Phase 2 passages + Phase 4 `GapEvidenceLink` + Phase 5 counterevidence with bounded 2-hop filtering and projecting `RESEARCH_CLAIM` nodes & typed verification edges onto the existing graph.
- [x] **Module D: 7-Tier Evidence Classification & 5-Level Hierarchy**:
  - `EvidenceClassificationAgent` classifying `supporting`, `contradicting`, `qualifying`, `partially_supporting`, `partially_contradicting`, `neutral_or_related`, `insufficient`, assessing transparent `evidence_strength` (`strong`, `moderate`, `weak`, `insufficient`), and enforcing strict Level 1–5 hierarchy rules.
- [x] **Module E: Cross-Paper Contradiction & Claim Verification Synthesis**:
  - `ContradictionAnalysisAgent` separating dataset/metric/scope context disagreements from genuine direct contradictions.
  - `ClaimVerificationOrchestrator` computing 6 transparent verdicts (`supported`, `contradicted`, `partially_supported`, `qualified`, `insufficient_evidence`, `conflicting_evidence`) and pre-Phase-7 reports.
- [x] **Module F: 16 REST Endpoints, 9 MCP Tools, & React 19 UI**:
  - Total MCP tool count expanded to 48 tools.
  - `ClaimVerificationView.tsx` featuring gap selector, claim dashboard, evidence inspector, SVG subgraph viewer, contradiction comparator, and human review history preserving `original_automated_outcome`.
  - **74 / 74 automated tests passing** across Phases 1–6 (`pytest backend/tests/ -q --tb=line`).

---

## 8. Phase 7 Implementation Summary (Completed)

```
[ Phase 7 Progress: 7 / 7 Modules Completed - 100% ]
```

- [x] **Module A: Additive Phase 7 Schema & Repository**:
  - 8 additive SQLAlchemy models (`LiteratureCoverageAssessment`, `CoverageDimension`, `ResearchGapAssessment`, `GapAssessmentDimension`, `ResidualResearchGap`, `ResearchOpportunityRanking`, `ResearchDirectionRecommendation`, `GapAssessmentReview`) preserving all Phases 1–6 tables.
- [x] **Module B: 8-Dimension Literature Coverage Engine**:
  - `LiteratureCoverageService` auditing database breadth, query diversity, temporal span, publication types, methodologies, application domains, full-text/passage evidence, and claim verification with explicit `not_assessable` (`None`) handling and decoupled `coverage_confidence`.
- [x] **Module C: Non-Destructive Residual Gap Identification**:
  - `ResidualGapService` partitioning Phase 5 counterevidence and Phase 6 claim outcomes (`contradicted`, `qualified`, `supported`, `unresolved`) while preserving original Phase 4 descriptions verbatim.
- [x] **Module D: 7-Dimension Scoring & Decision-Gated 6-Way Classification**:
  - `GapAssessmentEngine` computing transparent 0–100 dimension scores and applying non-compensatory classification gates blocking `strong_research_opportunity` whenever coverage or provider reliability is inadequate.
- [x] **Module E: Ranking, Actionable Directions & Upstream Staleness**:
  - `GapAssessmentOrchestrator` generating prioritized opportunity rankings (respecting human overrides and supporting `sort_by` dimension sorting), evidence-grounded methodology/dataset proposals, and automatic upstream staleness detection (`check_and_mark_staleness`).
- [x] **Module F: 18 REST Endpoints, 13 MCP Tools (61 Total) & React 19 UI**:
  - 18 endpoints under `/api`, 13 Phase 7 MCP tools (expanding total MCP server tools to `61`), compact scrollable workflow header (`Header.tsx`), clickable roadmap (`PhaseRoadmap.tsx`), and full `GapAssessmentView.tsx` interactive workspace.
- [x] **Module G: Automated Tests, E2E Demo & Documentation Suite**:
  - **91 / 91 automated tests passing** across Phases 1–7 (`pytest backend/tests/ -q --tb=line`, including all 17 Phase 7 tests).
  - Clean `tsc && vite build` frontend bundle (`dist/`) and passing `backend/scripts/phase7_live_test.py`.
  - Complete Phase 7 specification suite in `docs/`.

---

## 9. Phase 8 Implementation Summary (Completed)

```
[ Phase 8 Progress: 7 / 7 Modules Completed - 100% ]
```

- [x] **Module A: Additive Phase 8 Schema & Persistence**:
  - 9 additive SQLAlchemy models (`ResearchReport`, `ReportOutline`, `ReportSection`, `ReportSectionVersion`, `ReportClaim`, `ReportCitation`, `ReportValidationResult`, `ReportReview`, `ReportExport`) expanding total schema to 55 tables without altering Phases 1–7 records.
- [x] **Module B: Read-Only Research Context & Editable Outline Service**:
  - `ResearchContextService` auditing Phases 1–7 prerequisites, included vs excluded studies, and full-text boundaries; `ReportOutlineService` mapping 7 configurable scopes across 17 academic sections.
- [x] **Module C: Evidence-Grounded Academic Writing Agent & Provenance**:
  - `AcademicWritingAgent` emitting canonical AST `content_blocks`, style-independent `[CITE:<paper_id>]` markers, explicit missing-data disclosures, and `ReportClaim` records linking every claim to source passages and page coordinates.
- [x] **Module D: Citation Styling & 12-Dimension Quality Validation**:
  - `CitationService` supporting APA 7th, IEEE, Harvard, and Vancouver dynamically; `ReportValidationService` auditing 12 individual quality dimensions and blocking finalization on unresolved citations, overclaims, omitted counterevidence, altered Phase 7 classifications, or upstream staleness.
- [x] **Module E: Unified AST Multi-Format Exporters (PDF, DOCX, Markdown, HTML)**:
  - `ReportExportService` generating validated multi-page PDFs (built-in PyMuPDF `DocumentWriter`/`Story` with headers & page numbers), zero-dependency OOXML DOCX files, sanitized HTML with clickable `#ref-` citation anchors, and Markdown.
- [x] **Module F: 17 REST Endpoints, 17 MCP Tools (78 Total) & React 19 UI**:
  - Mounted under `/api` in `report_routes.py`; registered on `mcp_server` (`78` total tools); added interactive `ReportGenerationView.tsx`, header Step `10: Report`, and clickable Phase 8 roadmap item.
- [x] **Module G: Automated Tests, E2E Demo & Documentation Suite**:
  - **107 / 107 automated tests passing** across Phases 1–8 (`pytest backend/tests/ -q --tb=line`, including all 16 Phase 8 tests covering Scenarios 1–20 + REST APIs + 17 MCP tools).
  - Clean `tsc && vite build` frontend bundle and passing `backend/scripts/phase8_live_test.py`.
  - Complete 14-document Phase 8 specification suite in `docs/`.

---

## 10. Phase 9 Implementation Summary (Completed)

```
[ Phase 9 Progress: 7 / 7 Modules Completed - 100% ]
```

- [x] **Module A: Additive 7-Table Schema & Persistence**:
  - Added 7 SQLAlchemy models (`BenchmarkDataset`, `BenchmarkAnnotation`, `Experiment`, `ExperimentRun`, `EvaluationResult`, `HumanEvaluationRecord`, `Phase9ComparisonReport`) raising total schema to `62` tables while leaving Phases 1–8 and live `literature_review.db` (`16` requests, `40` papers) completely untouched.
- [x] **Module B: 4-Domain Frozen Benchmark Suite & Leakage Isolation**:
  - `BenchmarkDatasetService` curated frozen datasets (`ds-cs-ai-graphs`, `ds-health-clinical-nlp`, `ds-climate-remote-sensing`, `ds-se-program-repair`; `8` gap items across `4` domains) plus `snapshot_existing_request` and schema/freeze validation.
- [x] **Module C: Metrics, Confidence Calibration & Zero-SciPy NumPy Statistics**:
  - `MetricsService` (`METRIC_REGISTRY`, Precision/Recall@K, MRR, nDCG@K, Macro-F1, **False Gap Rate**, Grounding/Citation Integrity, Brier Score, ECE bins, Cohen's & Fleiss' kappa) and `StatisticalAnalysisService` (bootstrap CIs, paired Cohen's `d`, exact binomial McNemar with `low_power_warning`, paired permutation test, Bonferroni correction).
- [x] **Module D: Comparative Baselines, Controlled Ablations, MCP & Robustness Benchmarks**:
  - `BaselineAndAblationRunner` running `full_framework`, Baselines `B`/`C`/`D`, and 4 controlled ablations (`no_counterevidence`, `no_claim_verification`, `no_coverage_gates`, `no_evidence_graph`) inside isolated `StaticPool` SQLite sandboxes, plus `McpAndRobustnessEvaluator` measuring `96` MCP tools (`1.633 ms` mean wrapper overhead) and `3/3` (`1.0`) stress recovery.
- [x] **Module E: Experiment Runner, Multi-Format Exports & Genuine Blinded Human Rubric**:
  - `ExperimentRunner` executing multi-seed repetitions, exporting JSON/CSV/Markdown/PDF (PyMuPDF), and preserving `pending_human_annotation` honestly until blinded reviewer scores are submitted.
- [x] **Module F: 17 Evaluation REST Endpoints, 18 MCP Tools (96 Total) & React 19 Dashboard**:
  - Mounted `/api/evaluation/*` in `evaluation_routes.py`, registered 18 Phase 9 MCP tools (`96` total), and added `EvaluationDashboardView.tsx` with native SVG grouped charts, statistical tables, calibration bins, MCP/stress views & blinded human rubric form (header Step `11: Benchmark`).
- [x] **Module G: Automated Tests, Live Benchmark Report & 19-Doc Specification Suite**:
  - **114 / 114 automated tests passing** (`pytest backend/tests/ -q --tb=line`, including `7/7` Phase 9 tests), clean `vite build` (`1609` modules), passing `phase9_live_test.py` (`reports/phase9_observed_results.json` & `reports/phase9_experimental_evaluation_report.md`), and complete 19-document Phase 9 specification suite in `docs/`.

---

## 11. Project Completion Status
- **Phases 1–9 (Final Phase)**: **100% Complete**.


