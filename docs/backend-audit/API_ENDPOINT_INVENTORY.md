# Complete Backend API Endpoint Inventory (`137` Unique Paths / `148` Operations)

Verified directly from `backend.app.main.app.openapi()` + router inspections (`VERIFIED IN SOURCE`). Note: `spa_fallback` (`GET /{full_path:path}`, `include_in_schema=False`) brings total registered route handlers to `149`.

**Legend — Execution Type:** Every endpoint executes strictly **within the HTTP request lifecycle** (`Synchronous Request-Response` via FastAPI threadpool or `Async Request-Response` coroutine). **0 BackgroundTasks, Queued Jobs, Streams, or Scheduled endpoints exist.**

## Summary of Control & Status Endpoints
* **Initiates Scientific Operations:** 29 `POST` endpoints across Phases 1–9.
* **Supports Cancellation:** `POST /api/reports/{report_id}/cancel` (`report_routes.py:235`), `POST /api/evaluation/experiments/{experiment_id}/cancel` (`evaluation_routes.py:309`). **Phases 1–7 have ZERO cancellation support.**
* **Supports Resume:** `POST /api/evaluation/experiments/{experiment_id}/resume` (`evaluation_routes.py:278`) **only**.
* **Supports Retry:** `POST /api/gaps/{gap_id}/assessment/reassess`, `POST /api/claims/{claim_id}/verification/reassess`, `POST /api/reports/{report_id}/sections/{section_key}/regenerate`, `POST .../outline/generate` (manual localized re-runs; no retry queue).
* **Progress / Job Tracking:** None beyond static persisted run status (`GET /api/research-requests/{id}/search-history`, `screening-runs`, `evidence-graph/build-history`, `synthesis/runs`, `counterevidence/runs`, `claim-verification/runs`, `reports`, `evaluation/experiments/{id}`).

## Full Endpoint Inventory by Phase

| Phase | HTTP | Endpoint | Router File | Handler | Mutates? | Execution Type | Purpose |
|---|---|---|---|---|---|---|---|
| Sys | `GET` | `/api/health` | `main.py` | `health_check` | No | Sync | Liveness check |
| MCP | `GET` | `/api/mcp/tools` | `mcp_routes.py` | `list_mcp_tools` | No | Sync | Static 96-tool catalog JSON (no runtime MCP lookup) |
| P1 | `POST` | `/api/research-requests` | `research.py` | `create_research_request` | Yes | Sync | Create project & RQs |
| P1 | `GET` | `/api/research-requests` | `research.py` | `list_research_requests` | No | Sync | List saved projects |
| P1 | `GET` | `/api/research-requests/{request_id}` | `research.py` | `get_research_request` | No | Sync | Fetch single project details |
| P1 | `PUT` | `/api/research-requests/{request_id}` | `research.py` | `update_research_request` | Yes | Sync | Update topic/criteria/scope *(unused by UI)* |
| P1 | `DELETE` | `/api/research-requests/{request_id}` | `research.py` | `delete_research_request` | Yes | Sync | Cascade delete project |
| P1 | `POST` | `/api/research-requests/{request_id}/strategy` | `strategy.py` | `generate_strategy` | Yes | Sync | Deterministic concept/query strategy plan |
| P1 | `GET` | `/api/research-requests/{request_id}/strategy` | `strategy.py` | `get_strategy` | No | Sync | Fetch persisted strategy |
| P1 | `PUT` | `/api/research-requests/{request_id}/strategy` | `strategy.py` | `update_strategy` | Yes | Sync | Human edits queries/keywords |
| P1 | `POST` | `/api/research-requests/{request_id}/search` | `search.py` | `execute_search` | Yes | **Async** | Multi-provider concurrent `asyncio.gather` retrieval + dedup |
| P1 | `GET` | `/api/research-requests/{request_id}/search-history` | `search.py` | `get_search_history` | No | Sync | Historical `SearchExecution` records |
| P1 | `GET` | `/api/research-requests/{request_id}/papers` | `papers.py` | `list_request_papers` | No | Sync | Filter/sort/paginated canonical corpus |
| P1 | `GET` | `/api/papers/{paper_id}` | `papers.py` | `get_paper_details` | No | Sync | Single paper + provenance sources |
| P1 | `GET` | `/api/research-requests/{request_id}/export` | `exports.py` | `export_papers` | No | Sync | Stream corpus CSV / JSON |
| P2 | `POST` | `/api/research-requests/{request_id}/screening-runs` | `screening_routes.py` | `create_screening_run` | Yes | Sync | Automated 7-dim rule screening across corpus |
| P2 | `GET` | `/api/research-requests/{request_id}/screening-runs` | `screening_routes.py` | `list_screening_runs` | No | Sync | Historical `ScreeningRun` rows |
| P2 | `GET` | `/api/research-requests/{request_id}/screening-results` | `screening_routes.py` | `get_screening_results` | No | Sync | Fetch `ScreeningDecision`s |
| P2 | `PUT` | `/api/papers/{paper_id}/screening-decision` | `screening_routes.py` | `override_screening_decision` | Yes | Sync | HITL decision override |
| P2 | `POST` | `/api/papers/{paper_id}/retrieve-full-text` | `document_routes.py` | `retrieve_full_text` | Yes | **Async** | Single-paper PDF fetch (`httpx` 20s) + PyMuPDF parse |
| P2 | `POST` | `/api/papers/{paper_id}/upload-pdf` | `document_routes.py` | `upload_paper_pdf` | Yes | **Async** | Manual PDF upload (35MB cap) + PyMuPDF parse |
| P2 | `GET` | `/api/papers/{paper_id}/document-status` | `document_routes.py` | `get_document_status` | No | Sync | Latest `FulltextDocument` parse status |
| P2 | `POST` | `/api/papers/{paper_id}/extract-evidence` | `evidence_routes.py` | `extract_evidence` | Yes | **Async** | Single-paper LLM-or-rule structured extraction |
| P2 | `GET` | `/api/papers/{paper_id}/evidence` | `evidence_routes.py` | `get_paper_evidence` | No | Sync | Latest `EvidenceRecord` + passages |
| P2 | `GET` | `/api/papers/{paper_id}/evidence-passages` | `evidence_routes.py` | `get_evidence_passages` | No | Sync | Paper's persisted `EvidencePassage`s |
| P2 | `PUT` | `/api/evidence/passages/{passage_id}` | `evidence_routes.py` | `update_evidence_passage` | Yes | Sync | HITL verify/flag/edit passage |
| P3 | `POST` | `/api/research-requests/{request_id}/evidence-graph/build` | `graph_routes.py` | `build_evidence_graph` | Yes | Sync | Full graph upsert + validation |
| P3 | `POST` | `/api/research-requests/{request_id}/evidence-graph/synchronize` | `graph_routes.py` | `synchronize_evidence_graph` | Yes | Sync | Incremental sync + validation |
| P3 | `GET` | `/api/research-requests/{request_id}/evidence-graph` | `graph_routes.py` | `get_evidence_graph` | No | Sync | Filtered nodes & edges |
| P3 | `GET` | `/api/research-requests/{request_id}/evidence-graph/statistics` | `graph_routes.py` | `get_graph_statistics` | No | Sync | Node/edge type breakdown counts |
| P3 | `GET` | `/api/research-requests/{request_id}/evidence-graph/validation` | `graph_routes.py` | `get_graph_validation` | **Yes** *(inserts validation row)* | Sync | Computes & persists `GraphValidationRecord` |
| P3 | `GET` | `/api/research-requests/{request_id}/evidence-graph/build-history` | `graph_routes.py` | `get_graph_build_history` | No | Sync | Historical `GraphBuildRun`s |
| P3 | `GET` | `/api/evidence-graph/nodes/{node_id}` | `graph_routes.py` | `get_graph_node` | No | Sync | Single node details |
| P3 | `GET` | `/api/evidence-graph/claims/{claim_id}/provenance` | `graph_routes.py` | `get_claim_provenance` | No | Sync | Claim -> Passage -> Paper trace |
| P3 | `GET` | `/api/research-requests/{request_id}/evidence-graph/query` | `graph_routes.py` | `execute_graph_query` | No | Sync | 9 typed graph query templates |
| P3 | `POST` | `/api/evidence-graph/entity-resolution` | `graph_routes.py` | `resolve_entity_alias` | Yes | Sync | Manual canonical alias mapping |
| P4 | `POST` | `/api/research-requests/{request_id}/synthesis/runs` | `synthesis_routes.py` | `create_synthesis_run` | Yes | Sync | Execute full Phase 4 `SynthesisOrchestrator` |
| P4 | `GET` | `/api/research-requests/{request_id}/synthesis/runs` | `synthesis_routes.py` | `list_synthesis_runs` | No | Sync | Historical `SynthesisRun`s |
| P4 | `GET` | `/api/research-requests/{request_id}/synthesis/runs/{run_id}` | `synthesis_routes.py` | `get_synthesis_run` | No | Sync | Run detail + narrative sections |
| P4 | `GET` | `/api/research-requests/{request_id}/synthesis/overview` | `synthesis_routes.py` | `get_synthesis_overview` | No | Sync | Aggregate KPI counts |
| P4 | `GET` | `/api/research-requests/{request_id}/synthesis/comparison` | `synthesis_routes.py` | `get_paper_comparison` | No | Sync | Comparison matrix (JSON/CSV/MD) |
| P4 | `GET` | `/api/research-requests/{request_id}/synthesis/runs/{run_id}/themes` | `synthesis_routes.py` | `get_run_themes` | No | Sync | Run's `LiteratureTheme`s |
| P4 | `GET` | `/api/research-requests/{request_id}/synthesis/runs/{run_id}/patterns` | `synthesis_routes.py` | `get_run_patterns` | No | Sync | Run's `LiteraturePattern`s |
| P4 | `GET` | `/api/research-requests/{request_id}/synthesis/runs/{run_id}/candidate-gaps` | `synthesis_routes.py` | `get_candidate_gaps` | No | Sync | Filtered candidate research gaps |
| P4 | `GET` | `/api/research-requests/{request_id}/synthesis/candidate-gaps/{gap_id}` | `synthesis_routes.py` | `get_candidate_gap_details` | No | Sync | Gap + links + review history |
| P4 | `POST` | `/api/research-requests/{request_id}/synthesis/candidate-gaps/{gap_id}/review` | `synthesis_routes.py` | `review_candidate_gap` | Yes | Sync | HITL accept/reject/edit candidate gap |
| P4 | `GET` | `/api/research-requests/{request_id}/synthesis/history` | `synthesis_routes.py` | `compare_runs_history` | No | Sync | Diff two synthesis runs |
| P5 | `POST` | `/api/research-requests/{request_id}/gaps/{gap_id}/counterevidence/search` *(+ `/counterevidence/gaps/{gap_id}/search`)* | `counterevidence_routes.py` | `search_counterevidence_for_gap*` | Yes | **Async** | Decompose claims, generate queries, search DBs & assess gap |
| P5 | `POST` | `/api/research-requests/{request_id}/counterevidence/search-all` & `/counterevidence/runs/batch` | `counterevidence_routes.py` | `search_counterevidence_for_all_gaps` / `run_batch_*` | Yes | **Async** | Sequential batch CE search across gaps |
| P5 | `GET` | `/api/research-requests/{request_id}/counterevidence/runs`, `/counterevidence/runs`, `/counterevidence/runs/{run_id}` | `counterevidence_routes.py` | `get_counterevidence_run*` | No | Sync | CE run history & status |
| P5 | `GET` | `/api/gaps/{gap_id}/counterevidence/{claims,queries,publications,assessments,evidence,profile}` *(+ 6 `/counterevidence/gaps/{gap_id}/*` aliases = 12 routes)* | `counterevidence_routes.py` | `get_gap_counterevidence_*` | No | Sync | Read gap CE artifacts (shorthand aliases duplicated) |
| P5 | `PUT`/`POST` | `/api/counterevidence/assessments/{assessment_id}` & `.../review` | `counterevidence_routes.py` | `review_counterevidence_assessment*` | Yes | Sync | HITL CE relevance override + profile rebuild |
| P5 | `POST` | `/api/gaps/{gap_id}/counterevidence/rebuild-profile` & `/counterevidence/gaps/{gap_id}/profile/rebuild` | `counterevidence_routes.py` | `rebuild_gap_counterevidence_profile` | Yes | Sync | Re-aggregate resilience profile |
| P6 | `POST` | `/api/research-requests/{request_id}/gaps/{gap_id}/claims/generate` | `claim_verification_routes.py` | `generate_atomic_claims_for_gap` | Yes | Sync | Decompose gap into `ResearchClaim`s |
| P6 | `POST` | `/api/research-requests/{request_id}/claim-verification/start` & `/gaps/{gap_id}/claim-verification/start` | `claim_verification_routes.py` | `start_*_claim_verification` | Yes | Sync | Full Phase 6 `ClaimVerificationOrchestrator` |
| P6 | `GET` | `/api/gaps/{gap_id}/claims`, `/claims/{claim_id}`, `/claims/{claim_id}/{evidence,evidence-graph,contradictions,verification}`, `/claim-verification/runs*`, `/claim-verification/report` (10 routes) | `claim_verification_routes.py` | `get_*` / `list_*` | No | Sync | Read claims, evidence subgraph, contradictions, verdicts, runs, reports |
| P6 | `POST` | `/api/claims/{claim_id}/verification/reassess` | `claim_verification_routes.py` | `reassess_claim` | Yes | Sync | Re-verify single revised claim |
| P6 | `PUT` | `/api/claim-verification/assessments/{assessment_id}/review` & `.../relationships/{relationship_id}/review` | `claim_verification_routes.py` | `review_claim_*` | Yes | Sync | HITL outcome override / reject mismatched evidence |
| P7 | `POST` | `/api/research-requests/{request_id}/coverage-assessment/start` & `/gaps/{gap_id}/coverage-assessment/start` | `gap_assessment_routes.py` | `start_*_coverage_assessment` | Yes | Sync | 8-dim coverage scoring |
| P7 | `POST` | `/api/research-requests/{request_id}/gap-assessment/start`, `/gaps/{gap_id}/gap-assessment/start`, `/gaps/{gap_id}/assessment/reassess` | `gap_assessment_routes.py` | `start_*` / `reassess_gap` | Yes | Sync | 7-dim scoring, classification gates, residual & ranking |
| P7 | `POST`/`GET` | `/api/research-requests/{request_id}/gap-ranking*`, `/gaps/{gap_id}/research-direction*`, `/gaps/{gap_id}/residual-gap`, `/research-requests/{id}/phase7-results`, `GET` assessments (12 routes) | `gap_assessment_routes.py` | `get_*` / `generate_*` | Mixed (`GET` checks staleness & `gap-ranking?sort_by` writes) | Sync | Retrieve & rank assessments; pull-based staleness marking |
| P7 | `PUT` | `/api/gap-assessments/{assessment_id}/review` | `gap_assessment_routes.py` | `review_gap_assessment` | Yes | Sync | HITL reclassify / edit residual / mark stale |
| P8 | `GET` | `/api/research-requests/{request_id}/report-prerequisites`, `/report-snapshot`, `/reports`, `/reports/{report_id}`, `.../claims`, `.../exports`, `/report-exports/{id}/download` (7 routes) | `report_routes.py` | `get_*` / `list_*` / `download_export` | Mixed (`list_reports`/`get_report` mark stale) | Sync | Check readiness, canonical snapshot, sections, exports |
| P8 | `POST`/`PUT` | `/research-requests/{id}/reports`, `/reports/{id}/{outline/generate,outline,generate,cancel,sections/.../regenerate,sections/{sid},citation-style,validate,finalize,export}` (11 routes) | `report_routes.py` | `create_*`, `generate_*`, `cancel_report`, `finalize_report`, `export_report`, etc. | Yes | Sync | Create report+snapshot, generate AST/sections, strict finalize (422 if unready), export |
| P9 | `GET`/`POST` | `/api/evaluation/datasets*`, `metrics/{registry,definitions*}`, `llm-status`, `llm/test-connection`, `experiments*` (`create`, `estimate`, `run`, `resume`, `cancel`, `cases`, `export`, `metrics/*`), `mcp-benchmark`, `robustness-stress`, `human-evaluations*` (26 routes) | `evaluation_routes.py` | Various | Mixed | Sync (`llm/test-connection` is **Async**) | Multi-domain benchmarks, Live LLM opt-in runner/resume/cancel, metric detail API, MCP/robustness/human eval |
