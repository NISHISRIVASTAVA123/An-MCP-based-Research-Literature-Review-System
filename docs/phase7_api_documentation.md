# Phase 7 REST API & MCP Tool Reference

All endpoints are mounted under `/api` via [`gap_assessment_routes.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/api/routes/gap_assessment_routes.py), bringing total registered MCP tools to **61 tools** across Phases 1–7.

---

## 1. Phase 7 REST Endpoints (18 Endpoints)

### Coverage Assessment (5 Endpoints)
| Method | Path | Description |
|---|---|---|
| `POST` | `/api/research-requests/{request_id}/coverage-assessment/start` | Execute 8-dimension coverage audit for a research request (`201 Created`). |
| `POST` | `/api/gaps/{gap_id}/coverage-assessment/start` | Execute coverage audit scoped to a specific candidate gap (`201 Created`). |
| `GET` | `/api/research-requests/{request_id}/coverage-assessments` | List historical and current coverage assessments (`limit`, `offset`). |
| `GET` | `/api/coverage-assessments/{assessment_id}` | Fetch one coverage assessment with all 8 `CoverageDimension` details. |
| `GET` | `/api/gaps/{gap_id}/coverage-assessment` | Fetch latest current coverage assessment for a candidate gap. |

### Gap Assessment & Residual Gaps (7 Endpoints)
| Method | Path | Description |
|---|---|---|
| `POST` | `/api/research-requests/{request_id}/gap-assessment/start` | Assess all candidate gaps in a request and auto-refresh rankings (`201 Created`). |
| `POST` | `/api/gaps/{gap_id}/gap-assessment/start` | Assess a single candidate gap (`201 Created`). |
| `GET` | `/api/research-requests/{request_id}/gap-assessments` | List current gap assessments (`limit`, `offset`). |
| `GET` | `/api/gaps/{gap_id}/assessment` | Retrieve current assessment, 7 dimensions, residual gap, direction, and reviews. |
| `POST` | `/api/gaps/{gap_id}/assessment/reassess` | Re-run coverage, residual refinement, scoring & classification preserving prior versions. |
| `GET` | `/api/gaps/{gap_id}/residual-gap` | Retrieve latest non-destructive residual research-gap record. |
| `GET` | `/api/research-requests/{request_id}/residual-gaps` | List all residual gaps across a research request (`limit`, `offset`). |

### Opportunity Ranking, Directions, Review & Summary (6 Endpoints)
| Method | Path | Description |
|---|---|---|
| `POST` | `/api/research-requests/{request_id}/gap-ranking/generate` | Generate prioritized versioned ranking snapshot (`201 Created`). |
| `GET` | `/api/research-requests/{request_id}/gap-ranking` | Retrieve rankings; accepts optional `?sort_by=<dimension_name>` dynamic sorting. |
| `GET` | `/api/gaps/{gap_id}/research-direction` | Retrieve actionable research direction recommendation. |
| `POST` | `/api/gaps/{gap_id}/research-direction/generate` | Generate grounded research direction (`?use_llm=false\|true`, `201 Created`). |
| `PUT` | `/api/gap-assessments/{assessment_id}/review` | Submit human review (`confirm`, `reclassify`, `approve_refined_gap`, `reject_unsupported`, `request_reassessment`), preserving `original_automated_classification`. |
| `GET` | `/api/research-requests/{request_id}/phase7-results` | Consolidated overview running automatic upstream staleness detection + counts. |

---

## 2. Phase 7 Model Context Protocol (MCP) Tools (13 Tools -> Total 61 Tools)
Implemented in [`tools.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/mcp/tools.py) and registered in [`server.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/mcp/server.py) & [`mcp_routes.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/api/routes/mcp_routes.py):

| # | MCP Tool Name | Description |
|---|---|---|
| 49 | `assess_literature_coverage` | Run 8-dimension coverage audit for a request or candidate gap. |
| 50 | `evaluate_database_coverage` | Audit academic database breadth and provider failure impacts. |
| 51 | `evaluate_search_query_coverage` | Audit keyword diversity, synonym expansion, and query angle breadth. |
| 52 | `evaluate_temporal_coverage` | Compare corpus publication span against target window and search timestamp. |
| 53 | `evaluate_methodological_coverage` | Audit method/model entity diversity from Phase 2 & Phase 3 Graph. |
| 54 | `evaluate_claim_coverage` | Evaluate Phase 6 atomic claim verification completeness. |
| 55 | `assess_candidate_research_gap` | Run full coverage-aware assessment + residual refinement + direction. |
| 56 | `identify_residual_research_gap` | Extract addressed vs unexplored residual gap components. |
| 57 | `classify_research_gap` | Assign decision-gated 6-category final gap classification. |
| 58 | `score_research_gap_dimensions` | Return all 7 transparent 0–100 dimension scores and calculation rules. |
| 59 | `rank_research_opportunities` | Compute prioritized opportunity ranking (supports `sort_by` dimension). |
| 60 | `generate_research_direction` | Generate evidence-grounded methodology & evaluation strategy recommendations. |
| 61 | `get_gap_assessment_report` | Fetch full current Phase 7 coverage, residual gap & classification report. |
