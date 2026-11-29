# Phase 8 Implementation Report: Complete Research Report Generation & Export

## 1. Objective & Scope Boundary
Phase 8 adds an **Evidence-Traceable Research Report Generation & Multi-Format Export Engine** on top of verified Phases 1–7 outputs. It transforms stored corpus records, extracted evidence, knowledge graph relations, thematic synthesis, counterevidence profiles, claim verifications, literature coverage audits, and coverage-aware gap rankings into publication-structured, editable, and independently verifiable reports.

Phase 8 strictly stops prior to **Phase 9** (experimental evaluation & comparative ablation benchmarks).

---

## 2. Additive Database Schema (`backend/app/models/report.py`)
Nine additive SQLAlchemy 2.0 tables extend the 46 existing Phases 1–7 tables to **55 tables total** without dropping or mutating any historical rows:

| Table | ORM Model | Purpose |
|---|---|---|
| `research_reports` | `ResearchReport` | Versioned report header, scope, depth, citation style, snapshot timestamps, real generation stage, and staleness tracking. |
| `report_outlines` | `ReportOutline` | Ordered editable outline specs annotated with per-section upstream evidence availability and missing-phase warnings. |
| `report_sections` | `ReportSection` | Materialized sections storing canonical `[CITE:<paper_id>]` Markdown alongside unified AST `content_blocks`. |
| `report_section_versions` | `ReportSectionVersion` | Immutable revision history separating `system_generated`, `regenerated`, and `user_edited` revisions. |
| `report_claims` | `ReportClaim` | Fine-grained provenance records linking generated claims to Phase 2–7 IDs, papers, passages, and page coordinates. |
| `report_citations` | `ReportCitation` | Style-independent citation registry holding pre-rendered APA 7th, IEEE, Harvard, and Vancouver strings + completeness flags. |
| `report_validation_results` | `ReportValidationResult` | Stores citation/grounding checks, 12 individual quality dimensions, warnings, critical failures, and finalization gate verdicts. |
| `report_reviews` | `ReportReview` | Immutable human-in-the-loop review log covering outline approval, edits, and report finalization. |
| `report_exports` | `ReportExport` | Tracks rendered `pdf`, `docx`, `markdown`, and `html` files with SHA-256 hashes and isolated failure state. |

---

## 3. Modular Reporting Architecture (`backend/app/services/reporting/`)
1. **`ResearchContextService` (`context_service.py`)**: Strictly read-only normalization of Phases 1–7 records + prerequisite checks distinguishing excluded, included, abstract-only, and full-text papers.
2. **`ReportOutlineService` (`outline_service.py`)**: Generates configurable outlines across 7 scopes and 17 default sections while protecting mandatory disclosure sections.
3. **`AcademicWritingAgent` (`writing_agent.py`)**: Deterministic evidence-first section generator emitting AST `content_blocks`, style-agnostic `[CITE:<paper_id>]` tags, explicit missing-data markers, and `ReportClaim` provenance objects (with optional `<paper_content>`-isolated LLM grammar polish when keys exist).
4. **`CitationService` (`citation_service.py`)**: Resolves in-text markers against corpus `Paper` rows, renders APA/IEEE/Harvard/Vancouver styles dynamically without re-authoring sections, and detects incomplete bibliographic fields.
5. **`ReportValidationService` (`validation_and_quality_service.py`)**: Evaluates 12 transparent quality dimensions and enforces hard finalization blocks for unresolved citations, unsupported overclaims, omitted Phase 5 counterevidence, or altered Phase 7 classifications.
6. **`ReportExportService` (`export_service.py`)**: Renders PDF (via PyMuPDF `DocumentWriter`/`Story` with page numbering), DOCX (zero-dependency OOXML ZIP package), sanitized HTML (with `#ref-...` citation anchors), and Markdown from the unified section AST.
7. **`ReportOrchestrator` (`report_orchestrator.py`)**: Stateful lifecycle coordinator handling retries, section edits, style switching, upstream staleness detection (`check_and_mark_staleness`), and safe export persistence.

---

## 4. API, MCP & React Frontend Summary
- **REST Endpoints**: 17 dedicated endpoints mounted in [`report_routes.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/api/routes/report_routes.py) under `/api`.
- **MCP Integration**: 17 Phase 8 tools registered in `mcp_server` ([`server.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/mcp/server.py)) expanding `/api/mcp/tools` to **78 total tools**.
- **Frontend UI**: Added step `10` (`Report`) to [`Header.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/Header.tsx), updated [`PhaseRoadmap.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/PhaseRoadmap.tsx), and implemented [`ReportGenerationView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/ReportGenerationView.tsx) with clean `tsc && vite build`.
