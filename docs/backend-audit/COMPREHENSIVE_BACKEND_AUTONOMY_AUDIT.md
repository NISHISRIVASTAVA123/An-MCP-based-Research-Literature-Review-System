# Comprehensive Backend Architecture, Execution Flow & Autonomy Readiness Audit

**Project:** An MCP-Based Multi-Agent Framework for Autonomous Scientific Literature Review and Research Gap Assessment  
**Audit Date:** 2026-12-20  
**Scope:** Strictly read-only inspection of `backend/` source code, FastAPI routes, MCP server/tool wrappers, service orchestrators, SQLite/SQLAlchemy persistence (`65` tables), concurrency/recovery mechanics, safety controls, and automated tests (`27` test files). **Zero source files, schemas, configurations, or database records were altered; zero paid LLM calls were executed.**

---

## 1. Executive Summary & Headline Findings

A comprehensive source-level audit establishes that the backend is **scientifically complete across all 9 phases (`VERIFIED IN SOURCE`)** yet operates as a **manual, human-driven modular monolith (`VERIFIED IN SOURCE`)** rather than an autonomous end-to-end multi-agent pipeline:

1. **No End-to-End Orchestrator (`NOT IMPLEMENTED`):** There is zero central workflow engine coordinating Phases 1 -> 8 for a `ResearchRequest`. Each phase completes in isolation and persists results to SQLite; advancing from Strategy -> Search -> Screening -> PDF/Extraction -> Graph -> Synthesis -> Counterevidence -> Claim Verification -> Coverage/Gap Classification -> Report requires **explicit sequential HTTP POST triggers** from the frontend (or direct Python script calls).
2. **MCP Layer Is Exposed Tooling, Not Runtime Agent Control Flow (`PARTIALLY IMPLEMENTED` / `VERIFIED IN SOURCE`):** `backend/app/services/mcp/server.py` registers **103** `@mcp_server.tool()` definitions over stdio (`mcp.server.mcpserver.MCPServer`), wrapping `103` helper functions in `backend/app/services/mcp/tools.py`. However, **0** FastAPI routes and **0** Phase 1–8 services connect to an MCP server or invoke `ClientSession.call_tool`. Production execution follows **Pattern B: API Route -> Python Service directly (with MCP tools exposed as parallel wrappers)**. Even Phase 9's `mcp_benchmark` only calls Python `tool_*` functions in-process while inspecting `mcp_server._tool_manager._tools.keys()`.
3. **Phase-Specific Coordinators & Phase 9 Runner (`VERIFIED IN SOURCE`):** Five phase-scoped coordinators exist (`SynthesisOrchestrator`, `CounterevidenceOrchestrator`, `ClaimVerificationOrchestrator`, `GapAssessmentOrchestrator`, `ReportOrchestrator`, plus Phase 9 `ExperimentRunner`), all running **synchronously inline inside HTTP requests** (except concurrent `asyncio.gather` across 4 literature providers in Phase 1). There are **0** background workers, Celery/RQ queues, `asyncio.create_task` runners, cron schedulers, WebSockets, or SSE endpoints (`BackgroundTasks` is imported unused in `counterevidence_routes.py:4`).
4. **Verified Autonomy Maturity Rating:**
   * **Individual Scientific Tasks / Sub-Phases:** **Level 1 (`Individual Task Automation`)** — deterministic algorithms (or optional single-shot bounded LLM extraction/classification with deterministic fallbacks) execute inside one phase after manual API initiation.
   * **Agent Autonomy (Dynamic Tool Selection):** **Level 0–1** (`NOT IMPLEMENTED` for dynamic multi-step reasoning/tool choice; named `*Agent` classes are bounded task processors).
   * **End-to-End Production Research Workflow:** **Level 1 overall (Level 3 only inside isolated Phase 4 & Phase 9 scopes)** — no automatic cross-phase transitions, no persistent workflow job state across Phases 1–8, and no restart recovery.
5. **Architectural Recommendation (`Verdict: Option C`):** Introduce a **lightweight, SQLite-compatible Persistent Workflow Orchestration Layer (`Option C`)** built as an additive extension *on top* of existing phase services (reusing Phase 9's budget/quota patterns and Phase 7/8's pull-based staleness & readiness gates) without Celery/Redis/PostgreSQL bloat—fixing critical idempotency and cancellation visibility bugs along the way.

---

## 2. Repository & Technology Stack Verification (`VERIFIED IN SOURCE`)

### 2.1 Backend Tree Summary
* **`backend/app/main.py`**: FastAPI entry point, lifespan `init_db()`, CORS middleware, 16 API routers, `/api/health`, SPA static fallback.
* **`backend/app/core/`**: `config.py` (`pydantic-settings`), `logging.py`. *(Note: zero Alembic directory or `alembic.ini` exists despite `alembic==1.20.1` installed; additive migrations live in `persistence/database.py`.)*
* **`backend/app/api/routes/`** (16 modules): `research.py`, `strategy.py`, `search.py`, `papers.py`, `exports.py`, `mcp_routes.py`, `screening_routes.py`, `document_routes.py`, `evidence_routes.py`, `graph_routes.py`, `synthesis_routes.py`, `counterevidence_routes.py`, `claim_verification_routes.py`, `gap_assessment_routes.py`, `report_routes.py`, `evaluation_routes.py`.
* **`backend/app/models/`** (14 domain files + `base.py`, `__init__.py`): **65 SQLAlchemy ORM tables** (`Base.metadata.tables`) matching **65 physical SQLite tables** 1-to-1.
* **`backend/app/schemas/`** (14 files): Pydantic v2 request/response DTOs.
* **`backend/app/services/`**: `planner/` (3), `providers/` (5), `literature/` (3), `screening/` (2), `document/` (2), `extraction/` (5), `graph/` (4), `synthesis/` (7), `counterevidence/` (7), `verification/` (5), `assessment/` (4), `reporting/` (9), `evaluation/` (9 + `live_llm/` 10), `mcp/` (2), `persistence/` (12).
* **`backend/tests/`**: `conftest.py` + 27 test modules (`143 passed`).
* **`backend/scripts/`**: 9 phase verification/demo CLI scripts (`live_integration_test.py`, `phase2_live_test.py` .. `phase9_live_test.py`).

### 2.2 Installed & Active Runtime Stack (Measured in `backend/env`)

| Category | Package / Technology | Verified Version & Status | Actual Role & Usage |
|---|---|---|---|
| Runtime | Python | `3.14.5` (`VERIFIED`) | Host backend interpreter (`backend\env\Scripts\python.exe`). |
| Web API | `fastapi` / `uvicorn` | `0.163.1` / `0.54.0` (`VERIFIED`) | Sync `def` (threadpool) & `async def` handlers; CORS; `FileResponse` / `StreamingResponse`. |
| ORM / DB | `sqlalchemy` / SQLite | `2.1.8` / SQLite `3.50.4` (`VERIFIED`) | Local file `literature_review.db`; `check_same_thread=False`; `PRAGMA journal_mode=delete` (**not WAL**); `PRAGMA foreign_keys=0` (**OFF**); `busy_timeout=5000`. |
| Migrations | `alembic` / custom helper | `alembic 1.20.1` (**Unused**) | Declared & installed but unconfigured; `database.py:_apply_additive_migrations()` handles 14 `ALTER TABLE ADD COLUMN` entries. |
| Validation | `pydantic` / `pydantic-settings` | `2.14.3` / `2.16.3` (`VERIFIED`) | Request schemas, `Settings()` from `.env`, strict validators on `ResearchRequestCreate` & Live LLM configs. |
| MCP SDK | `mcp` (`mcp.server.mcpserver.MCPServer`) | `mcp 2.3.0` (`fastmcp` NOT separately installed) | `server.py:8,115` instantiates `MCPServer`; stdio entrypoint only (`if __name__ == "__main__"`). Zero `ClientSession` callers. |
| HTTP Client | `httpx` | `0.28.1` (`VERIFIED`) | Async academic search (`15s` timeout) & PDF fetch (`20s`); sync `httpx.post` for Phases 6/7/8 optional LLM polish; async Live LLM adapters in Phase 9. |
| PDF / DOCX | `pymupdf` (`fitz`) / stdlib `zipfile` | `2.1` (`python-docx` NOT installed) | PyMuPDF extracts PDF text/layout & renders report charts (PNG); OOXML `.docx` built via raw `zipfile` + XML strings. |
| LLMs | Optional direct HTTP/SDK clients | `google-genai`/`openai`/`anthropic` **NOT installed** | Phase 9 Live LLM uses raw `httpx` adapters (Gemini, Groq, OpenRouter, OpenAI, Ollama). Phase 2 `LLMEvidenceExtractor` lazily imports `groq`/`openai` (falls back deterministically). Phases 6/7/8 optional calls use raw `httpx`. |
| Vector / Cache / Queues | None / SQLite table (`LLMResponseCache`) | **NOT IMPLEMENTED** (Redis/Celery/Vectors absent) | Deterministic string/graph normalization; SQLite `llm_response_cache` for Phase 9 replay; file-based JSON quota (`llm_quota_state.json`). |
| Testing | `pytest` / `pytest-asyncio` | `9.2.0` / `1.5.0` (`VERIFIED`) | 143 tests across 27 files with isolated `test_literature_review.db` + HTTP mocks. |

---

## 3. Architecture Overview & Call Patterns (`VERIFIED IN SOURCE`)

The backend is a **layered modular monolith** (`FastAPI -> Routes -> Orchestrators/Services -> Repositories -> SQLAlchemy/SQLite`). Every phase exposes REST endpoints on `app` that invoke domain services directly inside the HTTP request lifecycle:

```mermaid
flowchart LR
    UI["React SPA / HTTP Client"] -->|"/api/* REST (148 ops)"| API["FastAPI App (backend/app/main.py)"]
    API -->|"Sync def (Threadpool) / async def"| Domain["Phase 1-9 Services & Coordinators"]
    Domain -->|"SQLAlchemy Session (sync)"| DB[("SQLite literature_review.db (65 tables, DELETE mode)")]
    Domain -->|"httpx AsyncClient (P1, P2, P5, P9)"| Acad["OpenAlex / Semantic Scholar / Crossref / arXiv"]
    Domain -->|"Opt-in httpx / lazy SDK (P2, P6, P7, P8, P9)"| LLM["Gemini / Groq / OpenRouter / OpenAI / Ollama"]
    MCP["MCPServer (103 @mcp_server.tool stdio wrappers)"] -.->|"Wraps (NEVER called by FastAPI routes)"| Domain
    P9Bench["Phase 9 BaselineAndAblationRunner"] -.->|"Imports 4 tool_* fns in-process (bypassing MCP protocol)"| MCP
```

* **Runtime MCP Finding (`VERIFIED IN SOURCE`):** Production execution is **100% Option B** (*API Route -> Service directly, with MCP tools exposed separately*). Searching the entire codebase shows **zero** imports or calls to `mcp.client`, `ClientSession`, or `call_tool`. `GET /api/mcp/tools` (`mcp_routes.py:8-708`) returns a **static hardcoded dictionary of 96 tools** (drifted by 7 tools compared to `server.py`'s **103** registered tools: missing `get_canonical_report_snapshot` and the 6 Live LLM tools).

---

## 4. API Endpoint, Agent & MCP Tool Inventory Summary (`VERIFIED IN SOURCE`)

* **FastAPI Route Surface:** `app.openapi()` compiles **137 unique paths / 148 HTTP operations** (`147` across 16 routers + `/api/health`; plus hidden `spa_fallback`).
  * `sync def` handlers dominate Phases 3, 4, 6, 7, 8, and most of Phase 9 (blocking anyio threadpool during execution).
  * `async def` handlers exist **only** in `/api/research-requests/{id}/search`, `/api/papers/{id}/retrieve-full-text`, `/api/papers/{id}/upload-pdf`, `/api/papers/{id}/extract-evidence`, Phase 5 `/counterevidence/*/search*`, and `/api/evaluation/llm/test-connection`.
  * **Cancel endpoints exist only in Phases 8 & 9:** `POST /api/reports/{report_id}/cancel` (`report_routes.py:235`) and `POST /api/evaluation/experiments/{experiment_id}/cancel` (`evaluation_routes.py:309`).
  * **Resume endpoint exists only in Phase 9:** `POST /api/evaluation/experiments/{experiment_id}/resume` (`evaluation_routes.py:278`).
  * **Workflow / progress / streaming endpoints:** **0** (`NOT IMPLEMENTED`).
* **Agent Classification (No True Level-2 Autonomous Agents):**
  * Zero classes perform iterative LLM ReAct loops, dynamic tool selection, or peer-to-peer agent messaging.
  * Classes named `*Agent` (`ClaimDecompositionAgent`, `EvidenceClassificationAgent`, `ContradictionAnalysisAgent`, `AcademicWritingAgent`) and phase coordinators (`SynthesisOrchestrator`, `CounterevidenceOrchestrator`, `ClaimVerificationOrchestrator`, `GapAssessmentOrchestrator`, `ReportOrchestrator`) are **structured Python service pipelines** communicating solely via SQLite rows (`request_id`) and direct method calls, defaulting to **100% deterministic logic** unless optional `use_llm=True` flags are enabled.
* **MCP Tools (103 total in `server.py` / `tools.py`):** 5 Search/DOI, 1 Strategy, 2 Screen/Extract, 12 Evidence Graph, 12 Literature Synthesis, 7 Counterevidence, 9 Claim Verification, 13 Coverage/Gap Assessment, 18 Report Generation/Validation/Export, 24 Phase 9 Evaluation/Benchmark/Live LLM.

---

## 5. End-to-End Execution Flow & Trigger Classification (`VERIFIED IN SOURCE`)

There are **zero automatic cross-phase transitions** in Phases 1–8. Generating a report requires at least **9–11 discrete HTTP requests** triggered explicitly by the UI/user (plus N individual requests per paper if extracting PDFs/evidence across N included papers!):

| Step | Current Operation | Completion State Persisted | Next Operation | Actual Trigger | Source Evidence |
|---|---|---|---|---|---|
| 1 | Create `ResearchRequest` (`POST /research-requests`) | Row in `research_requests` | Generate Strategy | **Automatic frontend chain** in `App.tsx:handleCreateRequest` (`App.tsx:165-171`) | `research.py:23`, `App.tsx:165` |
| 2 | Generate Search Strategy (`POST .../strategy`) | Row in `search_strategies` + `strategy_queries` | Execute Search | **Explicit user action** (`StrategyEditor`: `"Start Literature Search"`) | `strategy.py:20`, `App.tsx:180` |
| 3 | Literature Search (`POST .../search`) | `SearchExecution`, normalized `Paper` & `PaperSource` rows | Screening Run | **Explicit user action** (`SearchDashboard`: proceed + `ScreeningView` click) | `search.py:22`, `search_service.py:42` |
| 4 | Automated Screening (`POST .../screening-runs`) | `ScreeningRun`, `ScreeningDecision` rows | Fetch PDF / Upload / Extract Evidence | **Explicit user action per paper** (`ScreeningView` has **no** batch fetch/extract button!) | `screening_routes.py:18`, `document_routes.py:16`, `evidence_routes.py:18` |
| 5 | Extract Paper Evidence (`POST .../papers/{id}/extract-evidence`) | `ExtractionRun`, `EvidenceRecord`, `EvidencePassage` | Build Evidence Graph | **Explicit user action** (`EvidenceGraphView`: `"Build Evidence Graph"`) | `evidence_routes.py:18`, `graph_routes.py:27` |
| 6 | Build Graph (`POST .../evidence-graph/build`) | `GraphNode`, `GraphEdge`, `GraphBuildRun`, `GraphValidationRecord` | Literature Synthesis | **Explicit user action** (`LiteratureSynthesisView`: `"Run Literature Synthesis"`) | `graph_builder.py:45`, `synthesis_routes.py:59` |
| 7 | Synthesis Run (`POST .../synthesis/runs`) | `SynthesisRun`, themes, patterns, `CandidateResearchGap` | Counterevidence Search | **Explicit user action** (`CounterevidenceView` batch/per-gap button) | `synthesis_orchestrator.py:36`, `counterevidence_routes.py:109` |
| 8 | Counterevidence (`POST /counterevidence/runs/batch` or `.../search`) | `CounterevidenceSearchRun`, claims, queries, assessments, profiles | Claim Verification | **Explicit user action** (`ClaimVerificationView`: `"Verify All Gaps"`) | `counterevidence_orchestrator.py:41`, `claim_verification_routes.py:134` |
| 9 | Claim Verification (`POST .../claim-verification/start`) | `ClaimVerificationRun`, `ResearchClaim`, relationships, verdicts | Coverage & Gap Assessment | **Explicit user action** (`GapAssessmentView`: `"Assess All Gaps & Coverage"`) | `claim_verifier.py:57`, `gap_assessment_routes.py:189` |
| 10 | Gap & Coverage Assessment (`POST .../gap-assessment/start`) | `LiteratureCoverageAssessment`, `ResearchGapAssessment`, rankings, recommendations | Create & Generate Report | **Explicit user action** (`ReportGenerationView`: `"Generate Complete Report"`) | `ranking_and_direction_service.py:52`, `report_routes.py:100,197` |
| 11 | Report Generation -> Validate -> Finalize -> Export | `ResearchReport`, `ReportDataSnapshot`, sections, claims, exports | Download Artifact | **Explicit user/reviewer action** (Finalization gated by `validation_and_quality_service.py`) | `report_orchestrator.py:105,396,420` |

```mermaid
flowchart TD
    P1A["1. Create Request + Strategy"] --> P1B["2. Multi-Provider Search (Async Gather: 4 APIs)"]
    P1B --> P2A["3. Screening Run (Included / Excluded / Needs Review)"]
    P2A --> P2B["4. Per-Paper Full-Text PDF Fetch/Upload (Sequential)"]
    P2B --> P2C["5. Per-Paper Evidence Extraction (LLM or Rule Fallback)"]
    P2C --> P3["6. Evidence Graph Build/Sync + Integrity Validation"]
    P3 --> P4["7. Synthesis Run -> Candidate Gaps"]
    P4 -->|"Optional soft dependency"| P5["8. Counterevidence Retrieval (Sequential w/ 150ms sleep)"]
    P3 & P4 --> P6["9. Claim Verification (Graph Traversal + Contradictions)"]
    P5 -.->|"Feeds queries/assessments if run"| P6
    P1B & P2A & P3 & P4 & P5 & P6 --> P7["10. 8-Dim Coverage & 7-Dim Gap Classification + Residual + Ranking"]
    P1B & P7 --> P8["11. Snapshot + Report Draft -> Quality Validation -> Finalize -> Export"]
    P9["Phase 9 Evaluation Lab (Isolated in-memory DBs & Frozen BenchmarkDatasets)"] -.->|"Optional Snapshot Request only"| P1B
```

*(Note on circularity: Failed claim verification sets `"needs_reassessment"` or `"inconclusive"`, **NOT** automatic backward retrieval in Phase 2 or Phase 5.)*

---

## 6. Deep Dive: Orchestration, Concurrency, Checkpointing, Idempotency & Bugs

### 6.1 Phase 9 Orchestration Reuse Assessment (`ExperimentRunner`)
* **Where:** `backend/app/services/evaluation/experiment_runner.py` (L65–613), `live_llm_baseline_service.py` (L153–269), `quota_manager.py`, `response_cache.py`.
* **What Works Well (Conceptually Reusable):** Case-level incremental commits (`LiveLLMPrediction` skips completed `candidate_gap_id` on resume, L184–187), immutable SHA-256 response cache (`llm_response_cache`), SSRF endpoint allowlist (`provider_registry.py`), secret masking (`exceptions.py`), quota/token estimation guards, and per-run metric/error recording.
* **Why It Is NOT Directly Reusable (`Conceptual Reuse Only`):**
  1. Hard-wired to `Experiment`, `BenchmarkDataset`, `BenchmarkAnnotation`, and ephemeral `sqlite:///:memory:` databases (`baselines_and_ablations.py:83-91`).
  2. Executes synchronously in-request (`asyncio.run()` at `live_llm_baseline_service.py:193` would crash if called inside an `async def` orchestrator!).
  3. **`RequestQuotaManager` stores RPM sliding windows and per-experiment counters in volatile instance memory (`quota_manager.py:28-30`)** and is re-instantiated per HTTP request (`evaluation_routes.py:207,230`), resetting RPM and per-experiment caps across `/run` and `/resume`!
  4. **Identity-Map Cancel Bug:** `ExperimentRunner` checks `self.repo.get_experiment(exp.id)` -> `self.db.get(Experiment, exp.id)` (`experiment_runner.py:297`), which reads the session's cached identity map without `db.refresh`, missing concurrent `/cancel` writes. Same bug exists in `ReportOrchestrator.generate_complete_report` (`report_orchestrator.py:153,172`)!
  5. **Duplicate `ExperimentRun` Bug on Resume:** Resuming a `live_llm_*` configuration creates duplicate `ExperimentRun` and `EvaluationResult` rows even when LLM predictions were restored from `LiveLLMPrediction` (`experiment_runner.py:301-312,418-462`).

### 6.2 Idempotency & Partial Failure Matrix Across Phases 1–9 (`VERIFIED IN SOURCE`)

| Operation | Repeated Sequential Call Behavior | Partial Failure Behavior | Idempotency Risk for Autonomous Retries |
|---|---|---|---|
| **P1 Search (`POST /search`)** | Upserts/enriches `Paper` & `PaperSource` carefully; appends new `SearchExecution` | Per-provider errors caught via `return_exceptions=True`; sets `partial_failure` | **Low–Medium** (Safe DB upsert, but **zero provider HTTP retry**; re-runs re-hit external APIs) |
| **P2 Screening (`POST /screening-runs`)** | Creates new `ScreeningRun` (`run_number+1`) + inserts new `ScreeningDecision`s | Sync loop; failure rolls back transaction or fails whole run | **Medium** (Does not skip already-screened papers) |
| **P2 PDF / Extract** | `save_pdf` overwrites file & **inserts new `FulltextDocument`**; Extract **inserts new `ExtractionRun`, `EvidenceRecord`, `EvidencePassage`** | Per-paper errors fail single request | **HIGH (`BUG VERIFIED`)**: `EvidenceRepository.get_passages_by_paper` queries by `paper_id` without `evidence_record_id` (`evidence_repository.py:115-121`), causing duplicated passages on re-extraction! Also incurs duplicate LLM costs! |
| **P3 Graph (`POST /build`)** | True `upsert` keyed by `entity_key`/`edge_key` (`Uq` constraint enforced) | Validation auto-runs after build | **Low** (Idempotent—exception: never cleans stale nodes when paper screening changes to `excluded` at `graph_builder.py:70-76`) |
| **P4 Synthesis (`POST /synthesis/runs`)** | Creates new `SynthesisRun` (`run_number+1`), supersedes prior `is_current=False` | Marks `SynthesisRun.status="failed"` on exception | **Medium** (Intentionally versioned, but unguarded blind retries bloat historical gap records) |
| **P5 Counterevidence (`POST /search`)** | Upserts publications/assessments; **always INSERTs new `CounterevidenceClaim`, `CounterevidenceSearchQuery`, `CounterevidenceEvidence` rows** | Failed queries stored `execution_status="failed"`; continues sequential loop | **HIGH**: Re-running duplicates claims/queries/evidence items and overwrites `assessments`! **0 HTTP retries.** |
| **P6 Claim Verification (`POST /start`)** | Upserts claims, relationships (**preserves `is_rejected_by_reviewer=True`**), contradictions; flips `is_current` | Commits per gap; mid-run failure leaves partial reports committed while Run=`failed` | **Low–Medium** (Safe upserts sequentially, **not concurrency-locked**; `use_llm=True` retries 2x) |
| **P7 Gap Assessment (`POST /start`)** | Flips `is_current=False` and inserts new versioned assessments/rankings/recommendations | Commits per gap | **Low–Medium** (Versioned safely; sequential only; concurrent `is_current` flips have no locking) |
| **P8 Report (`POST /create` / `generate`)** | `create` increments `report_version`; `generate` upserts sections + appends `ReportSectionVersion` | Section errors caught per section -> `status="partially_generated"` | **Low** (Draft/section-isolated; strict `finalize` gate preserved) |
| **P9 Experiment (`POST /run` / `resume`)** | `LiveLLMPrediction` skips completed gap IDs; deterministic configs skipped per rep | Quota pause checkpoints cleanly; general exceptions set `failed` | **Medium**: Concurrent `/run` + missing unique constraints duplicate `ExperimentRun` on live resume |

### 6.3 Database Concurrency & SQLite Constraints (`VERIFIED IN DATABASE & SOURCE`)
* **Engine config (`database.py:11-21`):** `SQLite 3.50.4`, `check_same_thread=False`, default `journal_mode=delete` (**NOT WAL**), `foreign_keys=0` (**PRAGMA OFF**), `busy_timeout=5000`.
* **Why This Matters for Workers:** With `journal_mode=delete`, concurrent background writer threads + FastAPI readers will suffer `sqlite3.OperationalError: database is locked` under moderate multi-gap/per-paper write load. Enabling `PRAGMA journal_mode=WAL` and `PRAGMA foreign_keys=ON` cleanly in SQLAlchemy `@event.listens_for(Engine, "connect")` solves SQLite reader/writer concurrency **without needing PostgreSQL or Redis for single-node semester deployment**, provided writes remain bounded (e.g., `1–2` worker threads or sequential DB writer queue).
* **Race Conditions Found in Existing Code:** Several repositories compute `max(run_number) + 1` via `SELECT` before `INSERT` without unique constraints (`ScreeningRun`, `SynthesisRun`, `CounterevidenceSearchRun`, `ClaimVerificationRun`, `ExperimentRun`), and flip `is_current=False` across rows without table/row locking.

### 6.4 Scientific Safety, Human Gates & Lineage (`VERIFIED IN SOURCE`)
* **Hard Scientific Gates Already Enforced in Backend (`MUST PRESERVE`):**
  * Phase 3 requires a prior `ScreeningRun` (`graph_builder.py:60-64`).
  * Phase 5 enforces hierarchy (`level_3_metadata_only` cannot be `direct` or `partial` counterevidence; `direct` needs `has_fulltext` + overlap >= `0.55`, `relevance_assessor.py:51-156`).
  * Phase 6 prevents metadata/inference levels from setting `supported`/`contradicted` verdicts (`claim_verifier.py:311-391`) and respects `is_rejected_by_reviewer=True`.
  * Phase 7 enforces non-compensatory gates (`inconclusive_due_to_insufficient_coverage` if coverage is inadequate; `strong_research_opportunity` blocked when retrieval failures > 0 or coverage < threshold, `gap_assessment_engine.py:492-650`).
  * Phase 8 `finalize_report` strictly blocks (`HTTP 422`) on unresolved citations, placeholders, failed sections, `unsupported_flagged` claims, omitted counterevidence, altered Phase 7 classifications, overclaim terms, domain mismatch (`Computer Science / AI` leakage), or `stale_gap_assessments_count > 0` (`validation_and_quality_service.py:36-309`).
* **Pull-Based Lineage vs. Push Invalidation:** Only Phases 7 and 8 check upstream timestamps on `GET`/`finalize` (`check_and_mark_staleness`). Adding a new `ScreeningDecision` or `EvidenceRecord` in Phases 1–2 does **not** automatically mark Phase 3 Graph, Phase 4 Synthesis, Phase 5 Counterevidence, or Phase 6 Claims as stale! A future workflow engine must compute explicit **artifact dependency hashes** cleanly across Phases 1–8.
* **HITL Classifications for Autonomy:**
  * *Truly Mandatory Blockers (keep strict unless explicitly configured):* Phase 8 `finalize_report` validation gate (`status="finalized"`), Paid LLM authorization (`allow_paid_usage` + `confirm_*`).
  * *Optional Configurable Approval Checkpoints (Autonomous policy can pause here if user chooses `"Strict Guided"` vs auto-continue in `"Autonomous Draft"`):* Strategy approval (`Step 2`), Needs-Review Screening items / Manual PDF uploads (`Phase 2`), Candidate Gap triage (`Phase 4`), Report Outline approval (`Phase 8`).
  * *Corrective Overrides (Post-hoc human edits — never block autonomous draft generation):* Screening overrides, passage verify/flag, counterevidence audit, claim outcome overrides, gap classification overrides, manual section edits.

---

## 7. Operational Safety, Security & Budget Findings (`VERIFIED IN SOURCE`)

* **API Secret Handling:** Live LLM keys in Phase 9 can stay transient in memory (`exclude={"api_key"}`), masked via `mask_secrets()`, and validated against SSRF via `validate_safe_endpoint` (`provider_registry.py:28-55`). Phase 2 `LLMEvidenceExtractor` reads `os.getenv("GROQ_API_KEY")` / `OPENAI_API_KEY` directly rather than central settings.
* **File Upload Vulnerability (`document_routes.py:85-135`, `downloader.py:91-100`):** `await file.read()` buffers the full upload into RAM before rejecting >35 MB; `save_pdf` writes bytes to `{paper_id}.pdf` **before** `process_pdf` checks the `%PDF-` magic header, and does not enforce `os.path.commonpath` on `paper_id`.
* **Prompt Injection Defenses:** Context delimiters (`<UNTRUSTED_CORPUS_JSON>`, `<paper_content>`) and post-call citation/number preservation checks (`writing_agent.py:1601-1604`) exist cleanly across Phases 2, 6, 7, 8, and 9.
* **Budget Enforcement Gaps:** Zero budget caps exist outside Phase 9 (`RequestQuotaManager`). Phase 2 `LLMEvidenceExtractor` (`AsyncGroq`/`AsyncOpenAI`), Phase 6, Phase 7, and Phase 8 optional LLM modes have **zero** request caps, daily token caps, or persistent quota tracking! Enabling unattended autonomous execution with `use_llm=True` without unifying budget enforcement into `QuotaManager` (persisted in SQLite!) risks runaway quota exhaustion.

---

## 8. Existing Test Coverage Baseline (`VERIFIED BY TEST & IN SOURCE`)

* **Suite Result (`backend\env\Scripts\pytest.exe backend/tests/ -q --tb=line`, run read-only inside offline sandbox):**
  * **`143 passed, 0 failed, 0 skipped`** in **`183.10s` (`0:03:03`)**, `612` deprecation warnings (Pydantic v2 `class Config` / `from_orm` + `datetime.utcnow()`).
* **Critical Coverage Gaps (`VERIFIED IN SOURCE`):**
  * **End-to-End Phases 1–8 Test:** **0 tests** chain real API/service execution from `ResearchRequest` through Phases 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7 -> 8 (downstream tests inject synthetic ORM fixtures directly).
  * **Concurrency / Cancellation / Restart Recovery Tests:** **0 tests** verify multi-session writes, SQLite lock behavior, concurrent `/cancel`, or interrupted run recovery in Phases 1–8.
  * **Idempotency Tests:** Only 2 exist (`test_graph_construction_idempotent`, claim decomposition check).

---

## 9. Alternative Orchestration Architectures Comparison (`ANALYSIS ONLY`)

| Dimension | Option A: Frontend Sequential Chain | Option B: Sync Single Backend Endpoint | **Option C: Lightweight Persistent Backend Engine (SQLite + Background Thread/Task)** *(Recommended)* | Option D: Celery / RQ + Redis | Option E: LangGraph / Temporal / Prefect | Option F: Generalize Phase 9 `ExperimentRunner` |
|---|---|---|---|---|---|---|
| **New External Infra** | None | None | **None** (enable SQLite WAL + thread worker/async runner) | Redis / RabbitMQ broker + worker daemon | Redis/Postgres or Temporal cluster | None (requires heavy refactor) |
| **Browser-Close Safe?** | **No** (aborts on close/F5) | **No** (HTTP timeout / client drop) | **Yes** (`workflow_runs` persisted, background execution) | Yes | Yes | Not without decoupling `Experiment` |
| **Restart Recovery & Checkpointing** | **No** | **No** | **Yes** (stage + per-paper/gap checkpoint table) | Yes | Yes | Partial (`LiveLLMPrediction` only) |
| **Setup & Maintenance Complexity** | Low | Low | **Medium** (clean modular addition) | **High** (multi-process ops on Windows) | **High** (heavy paradigm shift) | High (couples benchmarks & prod) |
| **Budget, Retry & Safety** | Poor (tab-scoped) | Poor (sync block) | **Strong** (SQLite quota, bounded per-stage retries, idempotent keys) | Strong | Strong | Evaluation-only |
| **Semester Project Suitability** | Unsuitable (fragile) | Unsuitable (times out) | **Optimal** | Over-engineered | Over-engineered | Risky (taints Phase 9 benchmarks) |

---

## 10. Proposed Architecture, Roadmap & Evidence-Backed Final Verdict

### 10.1 Minimum Viable Persistent Orchestrator (`Option C` — Architecture Planning Only)
1. **Database Additions (`workflow.py`, additive only):**
   * `workflow_runs` (`id`, `research_request_id`, `mode` [`autonomous` | `guided`], `approval_policy` [`auto_draft` | `review_strategy` | `strict_checkpoints`], `status` [`created` | `running` | `awaiting_human_review` | `paused_budget` | `paused_error` | `cancelling` | `cancelled` | `completed` | `failed`], `current_stage`, `use_llm`, `budget_config_json`, `budget_usage_json`, `error_summary`, timestamps).
   * `workflow_steps` (`id`, `workflow_run_id`, `stage_name`, `target_entity_type` [`request` | `paper` | `gap`], `target_entity_id`, `status`, `attempt_count`, `idempotency_key` [unique!], `input_artifact_hashes`, `output_artifact_ids`, `error_detail`, `started_at`, `completed_at`).
   * `workflow_events` (append-only observability feed for UI activity panel — never fake `%`, tracks discrete completed/running/failed steps + counts).
   * Enable SQLite `PRAGMA journal_mode=WAL` + `PRAGMA foreign_keys=ON` cleanly at connect time.
2. **Pre-Requisite Bug Fixes Before Enabling Retries:**
   * Fix `EvidenceRepository.get_passages_by_paper` to scope by latest `ExtractionRun`/`EvidenceRecord` so retries don't duplicate passages.
   * Make `CounterevidenceRepository` claim/query/evidence persistence idempotent per `(search_run_id, ...)` or upsert key.
   * Move `RequestQuotaManager` RPM/experiment counters into SQLite so budgets survive HTTP requests and server restarts.
   * Add `db.refresh(...)` inside cancellation check loops (`ReportOrchestrator`, `ExperimentRunner`, new `WorkflowExecutor`).
3. **API Additions (Proposed, Non-Breaking):**
   * `POST /api/research-requests/{id}/workflows` (start Autonomous or Guided run), `GET /api/workflows/{run_id}` (status, steps, counts, recent events), `POST /api/workflows/{run_id}/pause|resume|cancel|retry-step`, `POST /api/workflows/{run_id}/approve-checkpoint`.
4. **Scientific Integrity & Hypothesis Preservation:**
   * All scientific engines (`criteria_evaluator`, `gap_assessment_engine`, `validation_and_quality_service`) execute **unchanged** — Autonomous mode generates complete drafts safely through **Phase 8 quality validation**, then pauses at `awaiting_final_approval` (keeping Phase 8 `finalize_report` strict HITL!), while keeping Phase 9 benchmarking 100% isolated.
5. **UI Modernization Coordination:**
   * **Yes — Stage 0 (`Rules-of-Hooks` + CSS contrast fixes) of the UI redesign can run anytime**, **but** the new Activity Panel, `"Run Autonomous Review"` mode toggle on homepage, and Strategy approval checkpoint in the UI redesign **should wait or co-develop alongside `POST/GET /workflows` so the UI doesn't build fragile Option-A browser-side orchestration.**

---

### 10.2 Evidence-Backed Final Verdict

| Verdict Section | Verified Assessment |
|---|---|
| **Current Architecture** | Modular layered monolith (FastAPI + SQLAlchemy + SQLite `literature_review.db` across 65 tables + PyMuPDF + React SPA). Services called directly by 16 REST routers; MCP (`103` `@mcp_server.tool()` stdio wrappers) exposed cleanly in parallel, unused in production execution. |
| **Current Autonomy Level** | **Level 1 (`Individual Task Automation`)** end-to-end across Phases 1–8; **Level 0–1** per agent (deterministic engines + bounded single-call optional LLM fallback); **Level 3** inside Phase 4 (`SynthesisOrchestrator`) & Phase 9 (`ExperimentRunner`) scopes only. |
| **Manual Execution Requirements** | Minimum **9–11 explicit API calls** + **N per-paper fetch/extract clicks** required because 0 cross-phase automatic triggers exist. |
| **Existing Orchestration & Reuse** | 5 single-phase synchronous coordinators + Phase 9 `ExperimentRunner` (not directly reusable due to `Experiment`/in-memory DB coupling). Strongest reusable components: `QuotaManager` (needs SQLite persistence), `LLMResponseCache`, `CanonicalSnapshotAndReadinessService`, `ReportValidationService`, `GapAssessmentOrchestrator`, and deterministic Phase 1–8 services. |
| **Final Selection** | **C. Existing backend requires a persistent workflow orchestration layer.** |

**Why Conclusion C (and not A, B, D, or E):**
* **Why NOT A:** Backend lacks cross-phase transitions, workflow state, background execution, pause/resume, and unified retry/idempotency; frontend changes alone would force brittle browser-bound sequential HTTP loops (`Option A`) that break on refresh or HTTP timeouts.
* **Why NOT B:** Partial orchestration exists *inside* Phases 4–9 individually, so a synchronous inline backend loop could chain them on paper, **but** would suffer HTTP request timeouts on multi-paper PDF extraction + multi-gap counterevidence retrieval, zero browser-close survival, duplicate Phase 2/5 rows on retry, and SQLite lock contention without a persistent `workflow_runs`/`workflow_steps` layer.
* **Why C fits cleanly:** The domain services (`Phases 1–8`), scientific gates, repository layer, and SQLite schema are already cleanly modularized! Adding an additive SQLite WAL-backed persistent workflow state machine + background thread/task worker (`Option C`) preserves **100%** of existing endpoints, Phase 9 isolation, and scientific rigor without introducing heavyweight external brokers (`Celery/Redis`).
* **Why NOT D:** Existing repository pattern, SQLAlchemy ORM, deterministic engines, and FastAPI routers are cleanly decoupled—zero foundational rewrite is needed.
* **Why NOT E:** Every single route, coordinator, model, MCP tool, and test file (`143 passed`) was directly inspected and verified.
