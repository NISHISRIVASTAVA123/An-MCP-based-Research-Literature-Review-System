# API Integration & Minimal Additive Backend Contracts

## 1. Centralized HTTP Normalization ([http.ts](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/services/http.ts))
All Phase 11 workflow, project update, bulk hydration, and MCP catalog requests flow through `apiFetch<T>()` and `ApiError`:
- **`workflow_lock_conflict` (HTTP 409):** Detects active/paused workflow ownership messages (`Workflow '...' owns this research request`) and surfaces intervention routing instead of silent mutation errors.
- **`stale_version_conflict` (HTTP 409):** Detects preview token mismatches (`expected_version_token`) and offers one-click preview refresh inside `HumanInterventionModal`.
- **`validation` (HTTP 400 / 422):** Formats FastAPI validation arrays (`loc: msg`) cleanly.
- **`rate_limit` (429), `not_found` (404), `server` (5xx), `network` (0):** Normalized for predictable UI error states.

## 2. Additive Backend Contracts Preserved & Tested ([test_phase11_integration_contracts.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/tests/test_phase11_integration_contracts.py))
| Endpoint / Schema | Change | Purpose |
|---|---|---|
| `GET /api/research-requests/{request_id}/evidence-library` | New bulk endpoint in `evidence_routes.py` | Returns `{ records, document_statuses }` in 1 HTTP call, eliminating `2N` per-paper calls |
| `PaperResponse` (`backend/app/schemas/paper.py`) + `papers.py` | Added `paper_origin`, computed `in_timeframe`, and `publication_scope_note` | Separates `initial_search` core studies vs `counterevidence` vs out-of-window items honestly |
| `ResearchRequestSummary` (`backend/app/schemas/research.py`) + `research.py` | Added optional summary counts (`initial_papers_count`, `counterevidence_papers_count`, `latest_workflow_*`, `has_report`) | Eliminates extra requests across `MyResearchPage` and `Recent Projects` |

All changes are strictly additive, preserving existing Phase 1–10 routes and contracts (`182 passed` in backend regression).
