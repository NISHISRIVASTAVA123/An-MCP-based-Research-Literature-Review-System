# Report Generation Workflow (Phase 8)

The Phase 8 pipeline implements a stateful, recoverable 10-step research authoring lifecycle managed by [`ReportOrchestrator`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/reporting/report_orchestrator.py):

1. **Select Research Project**: Researcher opens a `ResearchRequest` from Phases 1–7 in the UI (`ReportGenerationView.tsx`) or passes `request_id` to API/MCP tools.
2. **Validate Prerequisites (`GET /api/research-requests/{id}/report-prerequisites`)**: Inspects exact counts across all 7 prior phases, surfacing explicit `missing_phases` and `warnings` (such as missing full texts, absent Phase 7 assessments, or stale gap assessments) without blocking partial inspection or fabricating missing data.
3. **Configure Report (`POST /api/research-requests/{id}/reports`)**: Sets `title`, `subtitle`, `report_scope`, `report_depth`, `citation_style`, `language`, optional `included_sections`, and user-provided `author_metadata` (never fabricated).
4. **Inspect & Approve Outline (`PUT /api/reports/{id}/outline`)**: Displays planned sections alongside per-section `evidence_availability` (`complete`, `partial`, `missing_upstream_data`). Mandatory disclosures remain locked.
5. **Generate Sections (`POST /api/reports/{id}/generate` or `/sections/{key}/regenerate`)**: Generates sections independently using AST builders; if a section fails, completed sections remain saved and the report status cleanly transitions to `partially_generated` with error details stored per section.
6. **Citation & Reference Validation**: `CitationService` resolves all `[CITE:<paper_id>]` tokens, builds multi-style bibliography entries, and flags unresolved keys or incomplete metadata.
7. **Academic Quality & Evidence Grounding Audit (`POST /api/reports/{id}/validate`)**: Evaluates all 12 transparent quality dimensions and mandatory finalization gates.
8. **Human Review & Section Editing (`PUT /api/reports/{id}/sections/{section_id}`)**: Researchers can edit prose manually (`origin="user_edited"`) or regenerate individual sections (`origin="regenerated"`) while preserving every prior `ReportSectionVersion`.
9. **Finalize (`POST /api/reports/{id}/finalize`)**: Blocked cleanly (`HTTP 422` / `ValueError`) if `critical_failures` exist or if upstream Phases 1–7 changes have marked the report `is_stale=True`.
10. **Multi-Format Export (`POST /api/reports/{id}/export` & `GET /api/report-exports/{export_id}/download`)**: Produces downloadable `.pdf`, `.docx`, `.md`, and `.html` deliverables.
