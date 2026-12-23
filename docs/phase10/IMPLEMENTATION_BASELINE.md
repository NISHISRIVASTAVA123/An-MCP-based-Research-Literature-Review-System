# Phase 10 Implementation Baseline (`VERIFIED IN SOURCE & DATABASE`)

**Date:** 2026-12-21  
**Audit Method:** Direct inspection of source files, FastAPI `app.openapi()`, Python environment (`importlib.metadata`), `literature_review.db` PRAGMAs/FKs, and quiet `pytest` execution inside offline sandbox.

---

## 1. Verified Current Architecture & Package Versions
* **Architecture:** Layered modular monolith (`FastAPI` -> 16 Routers -> Phase 1–9 Services/Coordinators -> 11 SQLAlchemy Repositories -> SQLite `literature_review.db`). Zero persistent production workflow engine (`NOT IMPLEMENTED`), zero background worker queue, zero runtime MCP protocol client (`mcp_server` exposes 103 `@mcp_server.tool()` stdio wrappers; FastAPI REST endpoints invoke Python services directly).
* **Actual Installed Versions (`backend/env`):**
  * Python `3.14.5`, SQLite `3.50.4`
  * `fastapi 0.163.1`, `uvicorn 0.54.0`, `pydantic 2.14.3`, `pydantic-settings 2.16.3`
  * `sqlalchemy 2.1.8`, `alembic 1.20.1` *(installed, unconfigured — schema initialized via `Base.metadata.create_all` + `database.py:_apply_additive_migrations`)*
  * `httpx 0.28.1`, `mcp 2.3.0` (`MCPServer` / `ClientSession` stdio client), `pymupdf 2.1`, `numpy 2.5.5`, `psutil 7.2.2`, `pytest 9.2.0`, `pytest-asyncio 1.5.0`, `python-dotenv 1.2.4`
* **API Surface (`app.openapi()`):** `137` unique API paths / `148` operations (`147` router ops + `/api/health`; plus hidden `spa_fallback`).

## 2. Database Integrity & Table Baseline (`literature_review.db`)
* **Tables:** **65** SQLAlchemy ORM models matching **65** SQLite tables (`ORM-SQL=[]`, `SQL-ORM=[]`).
* **Pre-Migration SQLite PRAGMAs:**
  * `PRAGMA integrity_check` = `[('ok',)]`
  * `PRAGMA foreign_key_check` = **`0` violations** (safe to enable `PRAGMA foreign_keys = ON` after additive WAL migration!)
  * `PRAGMA journal_mode` = `('delete',)` *(to upgrade to `WAL` + `synchronous=NORMAL` + `busy_timeout=5000`)*
  * `PRAGMA foreign_keys` = `(0,)`
  * `PRAGMA busy_timeout` = `(5000,)`
* **Existing Production Data Counts:** `research_requests: 23`, `papers: 317`, `evidence_records: 23`, `evidence_passages: 146`, `graph_nodes: 559`, `candidate_research_gaps: 8`, `research_reports: 7`, `experiments: 10`. Preserved 100% untouched.

## 3. Verified Defects Targeted in Milestone 10A
1. **SQLite Concurrency & FK Enforcement (`persistence/database.py`):** Engine connects in `delete` journal mode with `foreign_keys=0` — unsafe for background workflow worker + concurrent readers.
2. **Phase 1 & Phase 5 Provider Reliability (`providers/*.py`, `counterevidence/retrieval_service.py`):** `settings.MAX_RETRIES=2` unused; 0 transient retries, 0 `Retry-After` backoff on 429, 0 rate limiting.
3. **Phase 2 Evidence Extraction Idempotency (`evidence_repository.py:115-121`, `extraction_service.py`):** `get_passages_by_paper` queries `EvidencePassage.paper_id` across ALL prior `ExtractionRun`/`EvidenceRecord` versions, duplicating passages on re-extraction.
4. **PDF Upload & Download Security (`document_routes.py:85-135`, `downloader.py:72-100`):** Full upload buffered in RAM before 35 MB check; `save_pdf` writes disk file *before* `%PDF-` magic header validation; no atomic temp write; no SSRF/URL validation or download byte cap on remote PDF URLs; no `os.path.commonpath` check on `paper_id`.
5. **Phase 3 Graph Synchronization & Polling (`graph_builder.py:70-172`, `graph_routes.py:214-244`):** `build_graph` never deactivates `PAPER`/entity nodes when a paper is later excluded or an extraction superseded; uses `paper.documents[0]` instead of latest `FulltextDocument`; `GET /evidence-graph/validation` always inserts a new `GraphValidationRecord` on read!
6. **Phase 5 Counterevidence Idempotency (`counterevidence_repository.py:119-179,374-406`):** `save_claim`, `save_query`, `save_evidence_item` blindly `INSERT` duplicate rows on repeated/retried searches, while `save_assessment` overwrites fields without checking human-corrected lock state carefully.
7. **Phase 8 & 9 Cancellation Identity-Map Stale Reads (`report_orchestrator.py:172`, `experiment_runner.py:297,354`):** Loop checks `rep.status` / `self.repo.get_experiment(exp.id)` (returns cached SQLAlchemy identity-map instance without `db.refresh` / fresh session query), missing concurrent `/cancel` commits!
8. **Phase 9 Live LLM Resume Duplicate Runs (`experiment_runner.py:301-312,418-462`):** Re-running already-completed `live_llm_*` reps inserts duplicate `ExperimentRun` and `EvaluationResult` rows despite reusing `LiveLLMPrediction`s.
9. **Implicit LLM Authorization in Phase 2 (`extraction/llm_extractor.py:44-45`, `config.py`):** `LLMEvidenceExtractor` checks `os.getenv("GROQ_API_KEY")`/`OPENAI_API_KEY` automatically — an env key alone silently triggers external LLM calls without explicit authorization (`authorize_llm=False` default required for deterministic autonomous workflows).
10. **MCP Static Catalog Drift (`mcp_routes.py`):** Returns 96 hardcoded tools while `mcp/server.py` registers 103 tools.

## 4. Test Baseline (`VERIFIED BY TEST`)
* Command: `backend\env\Scripts\pytest.exe backend/tests/ -q --tb=line` (offline sandbox, `conftest.py` isolated onto `test_literature_review.db`)
* Baseline: **`143 passed, 0 failed, 0 skipped`** in `183.10s`, `612` deprecation warnings.
* Confirmed gaps: 0 true end-to-end Phases 1–8 tests, 0 MCP stdio client-server protocol tests, 0 persistence/restart recovery tests, 0 concurrency/cancel tests.

## 5. Planned Phase 10 Files to Create / Modify
* **10A Modified:** `persistence/database.py`, `providers/*.py` (+ shared retry/rate-limit helper), `evidence_repository.py` + `models/evidence.py` (additive `is_current` if needed), `document_routes.py` + `document/downloader.py`, `graph/graph_builder.py` + `graph_routes.py`, `persistence/counterevidence_repository.py`, `reporting/report_orchestrator.py`, `evaluation/experiment_runner.py`, `extraction/llm_extractor.py` + `extraction_service.py`.
* **10B–10G Created:** `models/workflow.py` (`WorkflowRun`, `WorkflowStep`, `WorkflowEvent`, `WorkflowBudgetLedger`, `HumanIntervention`, `ArtifactDependency`, `McpInvocationTrace`), `schemas/workflow.py`, `persistence/workflow_repository.py`, `services/workflow/*` (`workflow_orchestrator.py`, `workflow_executor.py`, `workflow_worker.py`, `workflow_state_machine.py`, `dependency_manager.py`, `checkpoint_manager.py`, `recovery_manager.py`, `retry_policy.py`, `artifact_lineage.py`, `approval_manager.py`, `budget_manager.py`, `event_service.py`, `adapters/*`), `services/mcp/client.py`, `services/mcp/execution_adapter.py`, `services/mcp/tool_contracts.py`, `api/routes/workflow_routes.py`, plus minimal frontend workflow status/control integration & `docs/phase10/*.md`.
