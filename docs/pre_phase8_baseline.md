# Pre-Phase 8 System Baseline Report

## 1. Repository Architecture Overview
The system is a modular FastAPI + SQLAlchemy 2.0 + SQLite + PyMuPDF + FastMCP + React 19 / TypeScript / Vite application residing at `d:\projects\An-MCP-based-Research-Literature-Review-System`.

### Backend Modules Inspected (`backend/app/`)
- **Entrypoint & Config**: `main.py` (14 FastAPI API routers mounted + optional static `frontend/dist`), `core/config.py` (`Settings` loaded from `.env`), `services/persistence/database.py` (`init_db()` runs `Base.metadata.create_all(bind=engine)`).
- **Phase 1 (Literature Discovery)**: `models/research_request.py`, `models/search_strategy.py`, `models/paper.py`, `models/search_execution.py`, `services/planner/`, `services/providers/` (OpenAlex, Semantic Scholar, Crossref, arXiv), `services/literature/`, `api/routes/research.py`, `strategy.py`, `search.py`, `papers.py`, `exports.py` (CSV/JSON metadata export).
- **Phase 2 (Screening & Evidence Extraction)**: `models/screening.py`, `models/document.py`, `models/evidence.py`, `services/screening/`, `services/document/`, `services/extraction/` (PyMuPDF PDF parsing + zero-fabrication structured extraction + passage page/section anchoring).
- **Phase 3 (Evidence Database & Knowledge Graph)**: `models/graph.py`, `services/graph/` (14-step idempotent builder, entity normalization, integrity validation, 14 graph queries & provenance chains).
- **Phase 4 (Literature Synthesis & Candidate Gaps)**: `models/synthesis.py`, `services/synthesis/` (matrix generator, theme discovery, pattern trends, 9-section deterministic synthesis, 10-category candidate gap generator, human review records).
- **Phase 5 (Explicit Counterevidence Retrieval)**: `models/counterevidence.py`, `services/counterevidence/` (multi-angle adversarial queries, Level 1–4 hierarchy relevance classification, counterevidence profiles).
- **Phase 6 (Evidence-Graph-Based Claim Verification)**: `models/claim_verification.py`, `services/verification/` (9-category claim decomposition, bounded 2-hop graph traversal, contradiction vs context-disagreement analyzer, 6 verification outcomes, reports).
- **Phase 7 (Coverage-Aware Assessment & Opportunity Prioritization)**: `models/gap_assessment.py`, `services/assessment/` (8-dimension coverage engine with `not_assessable` telemetry audit, non-destructive residual refinement, 7-dimension scoring, decision-gated 6-way classification, opportunity ranking, grounded research directions, upstream staleness detection).
- **MCP Server**: `services/mcp/tools.py`, `services/mcp/server.py` (`FastMCP`), and `api/routes/mcp_routes.py` exposing **61 registered tools** prior to Phase 8.

### Frontend Modules Inspected (`frontend/src/`)
- React 19 + TypeScript (`vite build`), `App.tsx` managing 9 workflow steps (`form`, `strategy`, `dashboard`, `screening`, `graph`, `synthesis`, `counterevidence`, `verification`, `assessment`), `components/Header.tsx` (compact scrollable header bar), `components/PhaseRoadmap.tsx` (9-phase sidebar roadmap), and phase-specific workspaces (`GapAssessmentView.tsx`, `ClaimVerificationView.tsx`, etc.).

---

## 2. Database, Dependencies & Existing Findings
- **Pre-Phase 8 Test Baseline**: Executed `backend/env/Scripts/pytest.exe backend/tests/ -q --tb=line` -> **`91 passed, 0 failed`** (`12` pre-existing Pydantic v2 deprecation warnings strictly inside `backend/app/schemas/counterevidence.py` and `counterevidence_routes.py`).
- **Database Migration State**: No `alembic/` migration folder exists in the repository; schema creation uses `Base.metadata.create_all(bind=engine)`. Live `literature_review.db` currently holds 18 populated Phase 1–3 tables (`research_requests: 16`, `papers: 40`, `evidence_passages: 126`, `graph_nodes: 225`, `graph_edges: 270`); Phases 4–7 tables have not been populated in the live SQLite file yet.
- **Installed Packages vs Export Needs**: `pymupdf` (`fitz`) is installed in `backend/env` and supports structured HTML/CSS PDF generation cleanly offline. `python-docx`, `reportlab`, `weasyprint`, `openai`, `groq`, `citeproc`, and `pybtex` are not installed.
- **Existing Report & Export Functionality**: Only raw CSV/JSON paper metadata export exists in `backend/app/api/routes/exports.py` (`GET /api/research-requests/{request_id}/export`), plus Phase 4 comparison table CSV/JSON/Markdown exports.
- **Auth & API Key Status**: No authentication/login system exists in the repository; `config.py` has no external LLM API keys. Phase 8 will maintain deterministic rule-based academic writing with full source traceability by default, plus optional `<paper_content>`-isolated LLM polishing when configured.
- **Minor Pre-Existing Cosmetic Finding**: `backend/app/main.py` lines 89 & 104 still display `"Phase 1: ..."` inside `/api/health` and `/`.

---

## 3. Dependencies Reused by Phase 8
Phase 8 strictly reads (without regenerating or overwriting) persisted records from:
- `ResearchRequest`, `ResearchQuestion`, `SearchStrategy`, `StrategyQuery`, `SearchExecution` (Phase 1)
- `Paper`, `PaperSource`, `ScreeningRun`, `ScreeningDecision`, `FulltextDocument`, `ExtractionRun`, `EvidenceRecord`, `EvidencePassage` (Phase 1–2)
- `GraphNode`, `GraphEdge`, `GraphBuildRun` (Phase 3)
- `SynthesisRun`, `LiteratureTheme`, `LiteraturePattern`, `CandidateResearchGap`, `GapEvidenceLink` (Phase 4)
- `CounterevidenceSearchRun`, `CounterevidenceSearchQuery`, `CounterevidencePublication`, `CounterevidenceAssessment`, `CounterevidenceEvidence`, `CounterevidenceProfile` (Phase 5)
- `ResearchClaim`, `ClaimEvidenceRelationship`, `ClaimVerificationAssessment`, `EvidenceContradiction`, `ClaimVerificationReport` (Phase 6)
- `LiteratureCoverageAssessment`, `CoverageDimension`, `ResearchGapAssessment`, `GapAssessmentDimension`, `ResidualResearchGap`, `ResearchOpportunityRanking`, `ResearchDirectionRecommendation`, `GapAssessmentReview` (Phase 7)
