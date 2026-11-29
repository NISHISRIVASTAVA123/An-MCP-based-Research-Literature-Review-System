# Phase 8 MCP Tools Reference (17 New Tools — 78 System Total)

Registered on `mcp_server` (`academic-literature-review-mcp`) in [`server.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/mcp/server.py), implemented in [`tools.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/mcp/tools.py), and listed in `/api/mcp/tools` ([`mcp_routes.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/api/routes/mcp_routes.py)).

| # | Tool Name | Purpose |
|---|---|---|
| 62 | `prepare_research_report_context` | Prepares normalized Phases 1–7 context prior to report authoring. |
| 63 | `validate_report_prerequisites` | Audits Phases 1–7 data readiness and surfaces missing-phase warnings. |
| 64 | `generate_research_report_outline` | Creates a versioned report draft and editable outline mapped to evidence availability. |
| 65 | `review_research_report_outline` | Updates and approves a report outline before full section writing. |
| 66 | `generate_research_report_section` | Generates one evidence-grounded academic report section cleanly. |
| 67 | `generate_complete_research_report` | Generates all sections, citations, claim provenance, and quality checks for a report. |
| 68 | `regenerate_research_report_section` | Regenerates a specific report section preserving previous revisions. |
| 69 | `validate_report_citations` | Validates in-text citations, unresolved markers, and bibliography correspondence. |
| 70 | `validate_report_evidence_grounding` | Validates claim-to-evidence grounding, counterevidence integration, and provenance. |
| 71 | `validate_report_references` | Checks completeness of bibliography metadata and uncited corpus references. |
| 72 | `assess_report_quality` | Evaluates all 12 transparent academic quality dimensions and mandatory finalization gates. |
| 73 | `get_report_generation_status` | Returns real backend report status, stage, staleness, and per-section states. |
| 74 | `get_research_report` | Retrieves full structured Phase 8 report sections, citations & validation summary. |
| 75 | `get_research_report_history` | Lists all historical and current report versions for a research project. |
| 76 | `finalize_research_report` | Finalizes a report strictly after passing citation, grounding & staleness gates. |
| 77 | `export_research_report` | Renders & persists report exports in `pdf`, `docx`, `markdown`, or `html` format. |
| 78 | `get_report_export_status` | Retrieves export status, SHA-256 hash, size, and safe download URL. |
