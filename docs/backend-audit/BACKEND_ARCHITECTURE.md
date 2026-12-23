# Backend Architecture & Technology Stack

## 1. Architectural Pattern (`VERIFIED IN SOURCE`)
The backend is a **Layered Modular Monolith** structured as `FastAPI App -> Domain Routers (16) -> Domain Services / Phase Coordinators -> SQLAlchemy Repositories (12) -> SQLite (65 tables)`.
- **No external workers, message brokers, event buses, or microservices** exist.
- **MCP Integration Model:** `MCPServer("academic-literature-review-mcp")` (`backend/app/services/mcp/server.py`) wraps Python services as 103 standalone stdio tools, completely bypassed by FastAPI REST routes (**Architecture B**).

```mermaid
flowchart TB
    Client["React SPA / HTTP Client"] -->|"REST JSON / Streams (:8000)"| App["FastAPI (`backend/app/main.py`)\nCORS + lifespan(init_db) + SPA Fallback"]
    App -->|"Direct Python calls across 16 routers"| Coords["Phase Services & Single-Phase Coordinators\n(Search, Screening, GraphBuilder, Synthesis, Counterevidence, Verification, GapAssessment, Report, ExperimentRunner)"]
    Coords -->|"asyncio.gather (Phase 1 search only)"| Acad["Academic Providers (httpx AsyncClient 15s)\nOpenAlex | Semantic Scholar | Crossref | arXiv"]
    Coords -->|"Opt-in use_llm=True / Live LLM Config"| LLM["LLM Providers (httpx / lazy SDK)\nGemini | Groq | OpenRouter | OpenAI | Ollama"]
    Coords -->|"PyMuPDF (fitz) + zipfile OOXML"| Docs["Storage (backend/storage/pdfs, data/report_exports)"]
    Coords -->|"Sync SQLAlchemy 2.1.8 Session"| SQLite[("SQLite 3.50.4 (`literature_review.db`)\n65 tables, DELETE journal, FK OFF, 5s busy_timeout")]
    MCP["MCPServer (`server.py` stdio, 103 tools)"] -.->|"Calls `tools.py` Python wrappers\n(NEVER invoked by App)"| Coords
```

## 2. Backend Directory Tree
```text
backend/
├── .env.example
├── requirements.txt
├── scripts/
│   ├── live_integration_test.py
│   └── phase2_live_test.py .. phase9_live_test.py
├── tests/
│   ├── conftest.py                     # TestClient + isolated `test_literature_review.db`
│   └── 27 test modules (`143 passed`)
└── app/
    ├── main.py                         # FastAPI init, lifespan, CORS, 16 routers, SPA fallback
    ├── core/
    │   ├── config.py                   # Pydantic Settings (env-backed DB, timeouts, LLM budgets)
    │   └── logging.py                  # StreamHandler stdout logger (`academic_lit_review`)
    ├── api/routes/                     # 16 APIRouter modules (147 ops + /api/health)
    ├── models/                         # 14 domain model files + base.py (65 SQLite tables)
    ├── schemas/                        # 14 Pydantic v2 request/response DTO modules
    └── services/
        ├── planner/                    # strategy_generator.py, keyword_expander.py, query_builder.py
        ├── providers/                  # base, openalex, semantic_scholar, crossref, arxiv
        ├── literature/                 # search_service, normalization_service, deduplication_service
        ├── screening/                  # screening_service, criteria_evaluator
        ├── document/                   # downloader, pdf_processor
        ├── extraction/                 # extraction_service, base/llm/rule/mock extractors
        ├── graph/                      # graph_builder, normalization, query, validation
        ├── synthesis/                  # synthesis_orchestrator, matrix, themes, patterns, gap_generator, review
        ├── counterevidence/            # counterevidence_orchestrator, decomposer, query, retrieval, relevance, linker, profile
        ├── verification/               # claim_verifier, decomposer, traversal, classifier, contradiction_analyzer
        ├── assessment/                 # coverage_service, gap_assessment_engine, residual_gap_service, ranking_and_direction_service
        ├── reporting/                  # report_orchestrator, snapshot_and_readiness, context, outline, writing_agent, citation, chart, validation, export
        ├── evaluation/                 # experiment_runner, baselines_and_ablations, live_llm/*, metric_registry, metric_detail, mcp_and_robustness
        ├── mcp/                        # server.py, tools.py
        └── persistence/                # database.py + 11 repositories
```

## 3. Verified Technology Stack Matrix

| Category | Package / Engine | Installed Version & Status | Notes |
|---|---|---|---|
| Language / API | Python / FastAPI / Uvicorn | `3.14.5` / `0.163.1` / `0.54.0` (`VERIFIED`) | ASGI server; sync `def` handlers run via AnyIO worker threads. |
| Database / ORM | SQLite / SQLAlchemy | `3.50.4` / `2.1.8` (`VERIFIED`) | `literature_review.db`; `DELETE` journal mode; `foreign_keys=0`; `busy_timeout=5000`. |
| Migrations | Custom SQLite helper / `alembic` | `alembic 1.20.1` (**Unused**) | No `alembic.ini`; `_apply_additive_migrations()` in `database.py:41-55` handles 14 columns. |
| Validation | Pydantic / Settings | `2.14.3` / `2.16.3` (`VERIFIED`) | Request validation + `.env` binding (`config.py`). |
| MCP SDK | `mcp` (`MCPServer`) | `2.3.0` (`fastmcp` NOT installed) | `from mcp.server.mcpserver import MCPServer` (`server.py:8`). |
| HTTP / PDF / Compute | `httpx` / `pymupdf` / `numpy` / `psutil` | `0.28.1` / `2.1` / `2.5.5` / `7.2.2` (`VERIFIED`) | Async/sync HTTP, PDF parsing, chart PNG export, statistical/memory tracking. |
| DOCX / LLM SDKs | `python-docx`, `google-genai`, `openai`, `anthropic` | **NOT INSTALLED** | DOCX uses stdlib `zipfile` XML; Phase 9 LLMs use `httpx`; Phase 2 `LLMEvidenceExtractor` lazily imports `groq`/`openai` with rule fallback. |
| Background / Queues / Vectors / Cache | Celery, Redis, Vector DB, Event Stream | **NOT IMPLEMENTED** | Only `LLMResponseCache` SQLite table (`llm_response_cache`) and `llm_quota_state.json` exist. |
| Testing | `pytest` / `pytest-asyncio` | `9.2.0` / `1.5.0` (`VERIFIED`) | `pytest.ini` + `conftest.py` (`test_literature_review.db` isolation). |

## 4. Startup & Lifecycle (`backend/app/main.py:37-125`)
1. `settings = Settings()` loads `.env` (`config.py:70`).
2. `app = FastAPI(..., lifespan=lifespan)` attaches `CORSMiddleware` (localhost Vite ports `5173`/`3000`).
3. `lifespan` runs `init_db()` synchronously (`database.py:57-62`), executing `Base.metadata.create_all(engine)` and `_apply_additive_migrations()`.
4. All 16 routers mount cleanly; if `frontend/dist/` exists, `/assets` mounts and `GET /{full_path:path}` serves SPA `index.html` while preserving JSON `404` on `api/*`. **No background loops, schedulers, MCP daemons, or connection warmups run on startup/shutdown.**
