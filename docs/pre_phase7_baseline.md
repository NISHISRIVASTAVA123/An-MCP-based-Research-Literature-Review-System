# Pre-Phase 7 Baseline Report

**Project Title**: An MCP-Based Multi-Agent Framework for Autonomous Scientific Literature Review and Research Gap Assessment  
**Evaluation Date**: 2026-11-28  
**Pre-Phase 7 Regression Status**: **74 / 74 Tests Passed** (0 Failed, 0 Skipped; 12 Pydantic v2 deprecation warnings from pre-existing Phase 5 schemas)  
**Frontend Build Status**: Clean `tsc && vite build` (`dist/assets/index-D8JveGrc.js` 485.21 kB in 3.37s)

---

## 1. Implementation Status of Phases 1–6

- **Phase 1 (Research Input & Discovery — Complete)**: `ResearchRequest`, `ResearchQuestion`, `SearchStrategy`, `StrategyQuery`, `SearchExecution`, `Paper`, `PaperSource`; multi-provider retrieval (OpenAlex, Semantic Scholar, Crossref, arXiv), DOI/title deduplication, CSV/JSON export.
- **Phase 2 (Screening & Evidence Extraction — Complete)**: `ScreeningRun`, `ScreeningDecision`, `FulltextDocument`, `ExtractionRun`, `EvidenceRecord`, `EvidencePassage`; 7-dimension screening with human overrides, PyMuPDF full-text section parsing, deterministic + LLM extraction fallback, passage ground-truth anchoring.
- **Phase 3 (Evidence Database & Evidence Graph — Complete)**: `GraphNode`, `GraphEdge`, `EntityAlias`, `GraphBuildRun`, `GraphValidationRecord`; 14-step idempotent builder (`EvidenceGraphBuilder`), conservative normalization, 14 predefined safe graph queries (`EvidenceGraphQueryService`), integrity audits, SVG graph canvas.
- **Phase 4 (Literature Synthesis & Candidate Gaps — Complete)**: `SynthesisRun`, `LiteratureTheme`, `LiteraturePattern`, `CandidateResearchGap`, `GapEvidenceLink`, `HumanReviewRecord`; 13-dimension paper comparison matrix, theme/pattern analytics, 10-category candidate gap generation, human review workflow.
- **Phase 5 (Counterevidence Retrieval — Complete)**: `CounterevidenceSearchRun`, `CounterevidenceClaim`, `CounterevidenceSearchQuery`, `CounterevidencePublication`, `CounterevidenceAssessment`, `CounterevidenceEvidence`, `CounterevidenceProfile`; multi-angle adversarial queries, `counterevidence_discovered` tagging, 5-tier evidence hierarchy, resilience profiles.
- **Phase 6 (Evidence-Graph Claim Verification — Complete)**: `ClaimVerificationRun`, `ResearchClaim`, `ClaimEvidenceRelationship`, `ClaimVerificationAssessment`, `EvidenceContradiction`, `ClaimVerificationReview`, `ClaimVerificationReport`; 5-agent verification workflow decomposing gaps into 9 atomic claim categories, bounded 2-hop traversal + `RESEARCH_CLAIM` graph projection, 7-tier evidence classification, 6 cross-paper contradiction categories, 6 claim verification outcomes, human review preserving automated originals.

---

## 2. Database Schema & Migration State

- **Migration Strategy / Head**: There is **no Alembic migration directory**. All schemas initialize additively via `Base.metadata.create_all(bind=engine)` inside `init_db()` (`backend/app/services/persistence/database.py`). No destructive resets or column alterations are used.
- **Total Defined ORM Tables Across Phases 1–6**: **38 tables** (Phases 1–5: 31 tables + Phase 6: 7 tables).
- **Live SQLite Snapshot (`literature_review.db`)**: Contains `18` active tables populated from earlier manual/Phase 1–3 sessions (`research_requests`: 16, `research_questions`: 22, `papers`: 40, `screening_runs`: 14, `screening_decisions`: 37, `extraction_runs`: 19, `evidence_records`: 19, `evidence_passages`: 126, `graph_nodes`: 225, `graph_edges`: 270, `entity_aliases`: 8, `graph_build_runs`: 13, `graph_validation_records`: 7; `search_strategies`: 0, `strategy_queries`: 0, `search_executions`: 0).
- **Important Implication for Phase 7**: Because older/seeded requests may have `0` `search_executions` or `search_strategies`, Phase 7 coverage calculation MUST treat missing execution logs as `not_assessable` (lowering coverage confidence cleanly) rather than crashing or hallucinating scores.

---

## 3. Existing Literature Coverage, Gaps, Claims, APIs & MCP Summary

- **Coverage Metadata Available**: `ResearchRequest.preferred_databases`, `publication_types`, `start_year`, `end_year`; `SearchStrategy.concepts/keywords/synonyms`; `StrategyQuery`; `SearchExecution.provider_statuses`, `queries_executed`, `executed_at`; `Paper.publication_year`, `publication_type`, `sources`; `FulltextDocument.extraction_status`; `EvidencePassage`; `CounterevidenceSearchRun`, `CounterevidenceSearchQuery`, `CounterevidenceProfile`; `ClaimVerificationReport`.
- **FastAPI Routers Active**: 13 routers including `claim_verification_routes.py` (16 endpoints) and `counterevidence_routes.py` (10 endpoints).
- **MCP Server (`mcp_server`)**: **48 registered MCP tools** across Phases 1–6.
- **Gap Scoring / Classification Pre-Existing**: Phase 4 assigns only `CandidateResearchGap.preliminary_confidence`; Phase 5 assigns `impact_assessment`; Phase 6 assigns claim-level `verification_outcome`s. No final Phase 7 coverage-aware gap classification, residual gap refinement, or opportunity ranking exists yet.

---

## 4. Pre-Phase 7 Quiet Mode Regression Results (`pytest backend/tests/ -q --tb=line`)

| Phase | Test Status | Passed | Failed | Skipped |
|---|---|---:|---:|---:|
| Phase 1 | Passed | 24 | 0 | 0 |
| Phase 2 | Passed | 18 | 0 | 0 |
| Phase 3 | Passed | 11 | 0 | 0 |
| Phase 4 | Passed | 9 | 0 | 0 |
| Phase 5 | Passed | 5 | 0 | 0 |
| Phase 6 | Passed | 7 | 0 | 0 |
| **Total** | **100% Pass** | **74** | **0** | **0** |

---

## 5. Known Bugs & Limitations

1. **12 Pydantic v2 Deprecation Warnings**: From pre-existing `backend/app/schemas/counterevidence.py` (`class Config`) and `backend/app/api/routes/counterevidence_routes.py` (`.from_orm()`). Preserved untouched to protect Phase 5; Phase 7 will strictly use `ConfigDict(from_attributes=True)` and `model_validate()`.
2. **Legacy SQLite Migration Absence**: Additive new tables initialize via `create_all()`; no Alembic version table exists.
3. **Top Stepper Real Estate**: `frontend/src/components/Header.tsx` currently displays 8 full horizontal steps; adding Step 9 requires compacting step pills and making `PhaseRoadmap.tsx` clickable to avoid header overflow.
