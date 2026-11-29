# Pre-Phase 6 Baseline Report

**Project Title**: An MCP-Based Multi-Agent Framework for Autonomous Scientific Literature Review and Research Gap Assessment  
**Baseline Git Commit**: `1f66125` (`phase 5 implemented`)  
**Evaluation Date**: 2026-11-28  
**Pre-Phase 6 Test Suite Status**: **67 / 67 Tests Passed** (0 Failed, 0 Skipped; 12 Pydantic deprecation warnings)  
**Frontend Build Status**: Clean `tsc && vite build` (453.30 kB bundle in 3.40s)

---

## 1. Implementation Status of Phases 1–5

### Phase 1 — Research Input & Academic Literature Retrieval (Completed)
- **Models**: `ResearchRequest`, `ResearchQuestion`, `SearchStrategy`, `StrategyQuery`, `Paper`, `PaperSource`, `SearchExecution`.
- **Services**: `strategy_generator`, `keyword_expander`, `query_builder`, asynchronous providers (`openalex_provider`, `semantic_scholar_provider`, `crossref_provider`, `arxiv_provider`), `normalization_service`, `deduplication_service`, `search_service`.
- **Features**: Topic/objective/RQ intake, strategy expansion, multi-provider literature retrieval, DOI & normalized-title deduplication, CSV/JSON export.

### Phase 2 — Paper Screening & Structured Evidence Extraction (Completed)
- **Models**: `ScreeningRun`, `ScreeningDecision`, `FulltextDocument`, `ExtractionRun`, `EvidenceRecord`, `EvidencePassage`.
- **Services**: `criteria_evaluator`, `screening_service`, `downloader`, `pdf_processor` (PyMuPDF section demarcation), `rule_extractor`, `llm_extractor` (Groq / OpenAI / rule-based fallback with prompt-injection boundaries), `mock_extractor`, `extraction_service`.
- **Features**: 7-dimension screening, non-destructive human screening overrides, OA/arXiv PDF fetch & upload with SHA-256 checksums, structured evidence extraction, verbatim passage anchoring with page numbers and section headings.

### Phase 3 — Evidence Database & Evidence Graph Construction (Completed)
- **Models**: `GraphNode`, `GraphEdge`, `EntityAlias`, `GraphBuildRun`, `GraphValidationRecord`.
- **Services**: `EvidenceGraphBuilder` (`graph_builder.py`), `EntityNormalizationService` (`normalization_service.py`), `EvidenceGraphQueryService` (`graph_query_service.py`), `GraphValidationService` (`graph_validation_service.py`), `GraphRepository`.
- **Architecture**: Hybrid relational attributed graph with 14 node types (`RESEARCH_REQUEST`, `RESEARCH_OBJECTIVE`, `RESEARCH_QUESTION`, `PAPER`, `AUTHOR`, `METHOD`, `MODEL`, `DATASET`, `METRIC`, `FINDING`, `CLAIM`, `LIMITATION`, `FUTURE_DIRECTION`, `EVIDENCE_PASSAGE`) and deterministic natural-key edge upsert (`USES_METHOD`, `USES_MODEL`, `USES_DATASET`, `EVALUATED_USING`, `REPORTS_FINDING`, `REPORTS_CLAIM`, `REPORTS_LIMITATION`, `PROPOSES_FUTURE_DIRECTION`, `SUPPORTS`, `HAS_EVIDENCE`, `INCLUDES_PAPER`, `AUTHORED_BY`, `HAS_QUESTION`, `HAS_OBJECTIVE`, `ADDRESSED_BY`, `RELATED_TO`). Includes 14 parameterized graph queries and interactive React SVG graph canvas (`EvidenceGraphView.tsx`).

### Phase 4 — Literature Synthesis & Baseline Candidate Research-Gap Generation (Completed)
- **Models**: `SynthesisRun`, `LiteratureTheme`, `LiteraturePattern`, `CandidateResearchGap`, `GapEvidenceLink`, `HumanReviewRecord`.
- **Services**: `EvidenceRetrievalService`, `PaperComparisonMatrixService`, `ResearchThemeService`, `PatternAnalysisService`, `LiteratureSynthesisEngine`, `CandidateResearchGapGenerator`, `SynthesisReviewService`, `SynthesisOrchestrator`.
- **Features**: Screening-gatekept retrieval, 13-dimension paper comparison matrix (JSON/CSV/Markdown), theme & pattern analytics, 9-section narrative synthesis, 10-category candidate gaps linked via `gap_evidence_links`, human review workspace (`LiteratureSynthesisView.tsx`).

### Phase 5 — Explicit Counterevidence Retrieval & Traceability (Completed)
- **Models**: `CounterevidenceSearchRun`, `CounterevidenceClaim`, `CounterevidenceSearchQuery`, `CounterevidencePublication`, `CounterevidenceAssessment`, `CounterevidenceEvidence`, `CounterevidenceProfile`.
- **Services**: `GapClaimDecomposer`, `CounterevidenceQueryGenerator`, `CounterevidenceRetrievalService`, `CounterevidenceRelevanceAssessor`, `CounterevidenceEvidenceLinker`, `CounterevidenceProfileAggregator`, `CounterevidenceOrchestrator`, `CounterevidenceRepository`.
- **Architecture**: Breaks candidate gaps into 3–6 empirical claims, formulates multi-angle queries (`direct_counter`, `methodology_application`, `synonym_expansion`, `newer_publications`), retrieves & tags newly discovered papers (`discovery_tag="counterevidence_discovered"`), enforces an evidence hierarchy (`level_1_fulltext_passage`, `level_2_abstract_supported`, `level_3_metadata_only`, `level_4_model_inference`), anchors verbatim passages (`counterevidence_evidence_items`), computes resilience profiles (`strongly_challenged` to `inconclusive`), and exposes interactive review UI (`CounterevidenceView.tsx`).

---

## 2. Database Schema & Migration State

- **Migration Strategy / Head**: There is **no Alembic migration directory** in the repository. Persistence initialization uses additive SQLAlchemy 2.0 `Base.metadata.create_all(bind=engine)` via `init_db()` in `backend/app/services/persistence/database.py`. Adding new models creates new tables without modifying or destroying existing tables or rows.
- **Defined ORM Tables Across Phases 1–5 (31 tables total)**:
  - Phase 1 (7): `research_requests`, `research_questions`, `search_strategies`, `strategy_queries`, `papers`, `paper_sources`, `search_executions`
  - Phase 2 (6): `screening_runs`, `screening_decisions`, `fulltext_documents`, `extraction_runs`, `evidence_records`, `evidence_passages`
  - Phase 3 (5): `graph_nodes`, `graph_edges`, `entity_aliases`, `graph_build_runs`, `graph_validation_records`
  - Phase 4 (6): `synthesis_runs`, `literature_themes`, `literature_patterns`, `candidate_research_gaps`, `gap_evidence_links`, `human_review_records`
  - Phase 5 (7): `counterevidence_search_runs`, `counterevidence_claims`, `counterevidence_search_queries`, `counterevidence_publications`, `counterevidence_assessments`, `counterevidence_evidence_items`, `counterevidence_profiles`
- **Live SQLite Database Snapshot (`literature_review.db`, 909,312 bytes)**:
  - Currently holds Phase 1–3 populated tables: `research_requests` (16), `research_questions` (22), `papers` (40), `screening_runs` (14), `screening_decisions` (37), `extraction_runs` (19), `evidence_records` (19), `evidence_passages` (126), `graph_nodes` (225), `graph_edges` (270), `entity_aliases` (8), `graph_build_runs` (13), `graph_validation_records` (7). Phase 4 and Phase 5 tables are initialized automatically on server startup via `init_db()`.

---

## 3. Existing API & MCP Functionality

- **FastAPI Routers Mounted in `backend/app/main.py`**:
  - `research`, `strategy`, `search`, `papers`, `exports`, `mcp_routes`, `screening_routes`, `document_routes`, `evidence_routes`, `graph_routes`, `synthesis_routes`, `counterevidence_routes`.
- **MCP Server (`backend/app/services/mcp/server.py`)**:
  - Uses `FastMCP` (`mcp.server.fastmcp`) with `39` registered tools across Phases 1–5:
    - Phase 1: 6 search/strategy tools
    - Phase 2: 2 screening/extraction tools
    - Phase 3: 12 evidence graph & normalization tools
    - Phase 4: 12 synthesis & candidate gap tools
    - Phase 5: 7 counterevidence tools (`generate_counterevidence_queries`, `search_counterevidence`, `get_counterevidence_search_status`, `get_counterevidence_publications`, `assess_counterevidence_relevance`, `extract_counterevidence_evidence`, `get_counterevidence_profile`)
  - Web discovery endpoint: `GET /api/mcp/tools`.

---

## 4. Pre-Phase 6 Test Results (`pytest backend/tests/ -q --tb=line`)

| Phase | Test Modules | Passed | Failed | Skipped | Status |
|---|---|---:|---:|---:|---|
| Phase 1 | `test_research_input.py`, `test_strategy_generation.py`, `test_normalization_and_deduplication.py`, `test_providers.py`, `test_api_endpoints.py` | 24 | 0 | 0 | Pass |
| Phase 2 | `test_screening.py`, `test_pdf_processing.py`, `test_evidence_extraction.py`, `test_phase2_api_endpoints.py` | 18 | 0 | 0 | Pass |
| Phase 3 | `test_entity_normalization.py`, `test_graph_construction.py`, `test_graph_queries.py`, `test_graph_api.py` | 11 | 0 | 0 | Pass |
| Phase 4 | `test_synthesis_data_and_retrieval.py`, `test_comparison_matrix_and_themes.py`, `test_pattern_analysis_and_gap_generation.py`, `test_synthesis_api_and_mcp.py` | 9 | 0 | 0 | Pass |
| Phase 5 | `test_counterevidence.py` | 5 | 0 | 0 | Pass |
| **Total** | **18 Active Test Files** | **67** | **0** | **0** | **100% Pass** |

---

## 5. Known Bugs, Warnings, and Limitations

1. **Pydantic v2 Deprecation Warnings (12 warnings)**: `backend/app/schemas/counterevidence.py` uses class-based `Config` (`orm_mode = True` style) and `backend/app/api/routes/counterevidence_routes.py` calls `.from_orm()`. Retained untouched for strict Phase 5 preservation; Phase 6 schemas will use Pydantic v2 `ConfigDict(from_attributes=True)` and `model_validate()`.
2. **Legacy SQLite Migration Gap**: Because the repo uses `Base.metadata.create_all(bind=engine)` without Alembic, additive new tables are created safely, while altering columns on existing tables would require manual `ALTER TABLE` scripts. Therefore, Phase 6 must avoid destructive changes to existing tables and store Phase 6 entities in dedicated additive tables (and additive graph nodes/edges in `graph_nodes`/`graph_edges`).
3. **Working Tree Hygiene Prior to Phase 6**: At initial inspection, the working tree contained 0-byte empty placeholder files for Phase 6 (`test_claim_verification.py` etc.) and uncommitted regressions on 11 tracked files reverting Phase 5 edits. The 11 tracked files were restored cleanly from `HEAD` (`1f66125`) before running the baseline suite.
4. **LLM Offline Fallback**: `LLMEvidenceExtractor` falls back to deterministic rule-based extraction when `GROQ_API_KEY` or `OPENAI_API_KEY` is unset. Phase 6 will maintain the same deterministic + optional LLM architecture so offline/test execution is 100% reproducible without external API keys.
5. **Phase 5 Evidence Graph Separation**: Phase 5 counterevidence publications and evidence items are stored in Phase 5 tables (`counterevidence_publications`, `counterevidence_assessments`, `counterevidence_evidence_items`) and are not yet automatically projected into `graph_nodes` / `graph_edges` as `CONTRADICTS` / `QUALIFIES` / `SUPPORTS` edges relative to decomposed claims. Phase 6 will bridge Phase 2–5 evidence onto the existing Phase 3 graph cleanly and additively.
