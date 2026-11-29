# Pre-Phase 9 System Baseline Report

## 1. Repository Architecture Overview
Workspace: `d:\projects\An-MCP-based-Research-Literature-Review-System`.
Stack: FastAPI + SQLAlchemy 2.0 + SQLite + PyMuPDF (`pymupdf`) + FastMCP (`mcp`) + React 19 / TypeScript / Vite 6.

### Implemented Phases Verified (Phases 1–8)
1. **Phase 1 — Literature Discovery**: `ResearchRequest`, `ResearchQuestion`, `SearchStrategy`, `StrategyQuery`, `SearchExecution`, `Paper`, `PaperSource`; OpenAlex, Semantic Scholar, Crossref, arXiv adapters; hierarchical DOI/title deduplication.
2. **Phase 2 — Screening & Evidence Extraction**: `ScreeningRun`, `ScreeningDecision`, `FulltextDocument`, `ExtractionRun`, `EvidenceRecord`, `EvidencePassage`; 7-criteria screening + human overrides, PyMuPDF PDF extraction, passage page/section anchoring.
3. **Phase 3 — Evidence Database & Knowledge Graph**: `GraphNode`, `GraphEdge`, `EntityAlias`, `GraphBuildRun`, `GraphValidationRecord`; 14-step idempotent builder, conservative alias normalization, 14 parameterized graph queries & provenance chains.
4. **Phase 4 — Literature Synthesis & Candidate Gaps**: `SynthesisRun`, `LiteratureTheme`, `LiteraturePattern`, `CandidateResearchGap`, `GapEvidenceLink`, `HumanReviewRecord`; 13-dim comparison matrices, theme/trend analysis, 10-category grounded gap formulation.
5. **Phase 5 — Explicit Counterevidence Retrieval**: `CounterevidenceSearchRun`, `CounterevidenceClaim`, `CounterevidenceSearchQuery`, `CounterevidencePublication`, `CounterevidenceAssessment`, `CounterevidenceEvidence`, `CounterevidenceProfile`; 4-angle adversarial queries & Level 1–4 hierarchy.
6. **Phase 6 — Evidence-Graph Claim Verification**: `ClaimVerificationRun`, `ResearchClaim`, `ClaimEvidenceRelationship`, `ClaimVerificationAssessment`, `EvidenceContradiction`, `ClaimVerificationReview`, `ClaimVerificationReport`; 9-category claim decomposition, bounded 2-hop graph traversal, 6 verification outcomes.
7. **Phase 7 — Coverage-Aware Gap Assessment & Prioritization**: `LiteratureCoverageAssessment`, `CoverageDimension`, `ResearchGapAssessment`, `GapAssessmentDimension`, `ResidualResearchGap`, `ResearchOpportunityRanking`, `ResearchDirectionRecommendation`, `GapAssessmentReview`; 8 coverage dimensions (`not_assessable` telemetry handling), non-destructive residual refinement, 7-dimension scoring, decision-gated 6-way classification, upstream staleness checks.
8. **Phase 8 — Academic Report Generation & Export**: `ResearchReport`, `ReportOutline`, `ReportSection`, `ReportSectionVersion`, `ReportClaim`, `ReportCitation`, `ReportValidationResult`, `ReportReview`, `ReportExport`; 17 default sections, style-independent `[CITE:<paper_id>]` markers (APA/IEEE/Harvard/Vancouver), 12 quality dimensions, PDF (PyMuPDF `DocumentWriter`), OOXML DOCX (`zipfile` + XML), Markdown & HTML exports.

---

## 2. Existing Infrastructure, Dependencies & Known Limitations
- **Test Baseline**: `backend/env/Scripts/pytest.exe backend/tests/ -q --tb=line` -> **`107 passed, 0 failed, 0 skipped`** (`49.50s`; `12` pre-existing Pydantic v2 warnings in Phase 5 `counterevidence.py` / `counterevidence_routes.py`, `0` Phase 6–8 warnings).
- **MCP Server**: `mcp_server` (`academic-literature-review-mcp`) registers **78 MCP tools** across Phases 1–8 exposed via `backend/app/services/mcp/server.py` and `/api/mcp/tools`.
- **Database Schema & Live Corpus Audit**:
  - Total defined ORM tables: **55** (initialized via `Base.metadata.create_all(bind=engine)`; no `alembic/` folder present).
  - Live `literature_review.db` retains **18** Phases 1–3 tables (`research_requests: 16`, `papers: 40`, `has_abstract: 40`, `has_pdf: 5`), all inside `Computer Science` / `Computer Science / Artificial Intelligence` (several duplicate test runs). It contains **no multi-domain diversity and no Phases 4–8 evaluation labels**. Therefore Phase 9 introduces a frozen, explicitly labeled 4-domain benchmark suite separate from dev database records.
- **Installed Evaluation Libraries**: `numpy` and `psutil` are installed in `backend/env`. `scipy`, `pandas`, `sklearn`, `statsmodels`, `matplotlib`, `openai`, and `groq` are **not installed**; `config.py` contains no external LLM API keys. Phase 9 implements `numpy`-backed statistics/calibration, `psutil` memory/CPU telemetry, native SVG charts in React, offline deterministic baselines, and `.env`-gated optional LLM hooks.
- **Pre-Existing Cosmetics**: `/api/health` in `main.py` lines 89 & 104 displays Phase 1 text (preserved untouched for backward compatibility).
