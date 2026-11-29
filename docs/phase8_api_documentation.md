# Phase 8 REST API Documentation

All endpoints are mounted under `/api` via [`report_routes.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/api/routes/report_routes.py).

---

## 1. Prerequisites & Report Lifecycle
| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/research-requests/{request_id}/report-prerequisites` | Inspect Phases 1–7 counts, missing phases, stale assessments & readiness warnings. |
| `POST` | `/api/research-requests/{request_id}/reports` | Create new versioned report draft (`report_scope`, `report_depth`, `citation_style`, `author_metadata`) + outline (`201 Created`). |
| `GET` | `/api/research-requests/{request_id}/reports` | List all report versions (`limit`, `offset`), triggering upstream staleness audit. |
| `GET` | `/api/reports/{report_id}` | Fetch complete report detail (outline, sections, revisions, claims, citations, validation, exports, reviews). |

## 2. Outline & Report Generation
| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/reports/{report_id}/outline/generate` | Regenerate report outline mapped to Phases 1–7 evidence availability. |
| `PUT` | `/api/reports/{report_id}/outline` | Update optional section toggles and optionally approve outline (`approve: true`). |
| `POST` | `/api/reports/{report_id}/generate` | Execute section-by-section AST writing, citation scan & 12-dimension quality validation. |
| `POST` | `/api/reports/{report_id}/cancel` | Mark report cancelled cleanly preserving already-generated sections. |

## 3. Section Editing, Regeneration & Claim Provenance
| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/reports/{report_id}/sections/{section_key}/regenerate` | Regenerate one section preserving prior versions cleanly. |
| `PUT` | `/api/reports/{report_id}/sections/{section_id}` | Save researcher edits (`origin="user_edited"`), preserving system history & re-validating citations. |
| `GET` | `/api/reports/{report_id}/claims` | Paginated retrieval (`limit`, `offset`) of traceable `ReportClaim` records with source passages & page numbers. |

## 4. Citation Styling, Quality Validation & Finalization
| Method | Endpoint | Purpose |
|---|---|---|
| `PUT` | `/api/reports/{report_id}/citation-style` | Switch active style (`APA`, `IEEE`, `Harvard`, `Vancouver`) dynamically without re-generating content. |
| `POST` | `/api/reports/{report_id}/validate` | Re-run citation resolution, evidence grounding, counterevidence integration & 12-dim quality audit. |
| `POST` | `/api/reports/{report_id}/finalize` | Finalize report (returns `422 Unprocessable Entity` if `can_finalize == False` or `is_stale == True`). |

## 5. Multi-Format Export & Safe Binary Download
| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/reports/{report_id}/export` | Render export file (`export_format`: `pdf` \| `docx` \| `markdown` \| `html`; `201 Created`). |
| `GET` | `/api/reports/{report_id}/exports` | List past exports with status, SHA-256 checksums, and safe `/api/report-exports/{id}/download` URLs. |
| `GET` | `/api/report-exports/{export_id}/download` | Stream generated PDF, DOCX, Markdown, or HTML binary file cleanly without exposing server filesystem paths. |
