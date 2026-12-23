# Orchestration Architecture Options Comparison (`ANALYSIS ONLY`)

Compares architectural alternatives A–F across all evaluation criteria required in Section 31 against the actual FastAPI + SQLAlchemy + SQLite codebase.

| Dimension | **Option A: Frontend Sequential Loop** | **Option B: Sync Single Backend Endpoint** | **Option C: Lightweight Persistent Backend Engine (SQLite WAL + Background Worker)** *(RECOMMENDED)* | **Option D: External Broker + Celery / RQ / Dramatiq** | **Option E: LangGraph / Temporal / Prefect** | **Option F: Generalize Phase 9 `ExperimentRunner`** |
|---|---|---|---|---|---|---|
| **New Dependencies** | None | None | **None** (`asyncio`/`concurrent.futures` + existing SQLAlchemy) | `celery`/`rq`/`dramatiq` + `redis` | `langgraph` / `temporalio` / `prefect` | Heavy internal refactor |
| **External Infra Required** | None | None | **None** (runs inside single FastAPI process w/ WAL enabled) | Redis / RabbitMQ server + separate worker process | Temporal cluster or Postgres server | None |
| **Development Complexity** | Low (in `App.tsx`) | Low | **Medium** (clean 3 tables + executor + adapter hooks) | High (serialization, broker health, Windows Celery quirks) | Very High (paradigm rewrite of state/nodes) | High (decoupling `Experiment` & `:memory:` DBs) |
| **Maintenance Complexity** | Medium (fragile timers) | Low | **Low–Medium** (pure Python + SQLite ORM like rest of repo) | High (2+ runtimes to start/monitor on Windows) | High | High |
| **Runtime Infra Cost** | $0 | $0 | **$0** | Extra broker memory/host | Extra server/DB host | $0 |
| **Browser-Close / Refresh Survival** | **Fails** (aborts immediately) | **Fails** (HTTP timeout / TCP drop aborts or orphans) | **Full Survival** (`workflow_runs` persisted; poll `/workflows/{id}`) | Full Survival | Full Survival | Partial (`LiveLLMPrediction` only) |
| **Failure Recovery & Resume** | None | Poor (monolithic rollback/partial) | **Strong** (`workflow_steps` checkpointing + bounded retries) | Strong | Strong (built-in replay) | Benchmark-specific only |
| **Human Review Checkpoints** | Easy UI pauses only | **Impossible mid-HTTP call** | **Native** (`status = "awaiting_human_review"` pause & `/approve`) | Native | Native (interrupts) | Quota pause only |
| **Scientific Traceability** | Unchanged | Unchanged | **Enhanced** (links `workflow_step_id` -> `Run` IDs + lineage hashes) | Same via SQLite IDs | Extra abstraction indirection | Taints benchmark vs production boundary |
| **Compatibility w/ Existing Services** | Direct REST calls | Direct Python calls | **100% Native** (calls existing `Synthesis*`, `Counterevidence*`, `ClaimVerification*`, `GapAssessment*`, `ReportOrchestrator` w/ injected `db`) | Needs Celery task serialization wrappers | Requires wrapping 65-table ORM into external state schemas | Low (`BenchmarkDataset` assumptions) |
| **SQLite Compatibility** | Safe (sequential) | Safe (sequential) | **Safe with WAL** (`PRAGMA journal_mode=WAL` + bounded 1–2 writer threads) | **Poor** (multi-process Celery writers lock SQLite easily) | External DB typically expected | Uses ephemeral `:memory:` DBs |
| **Deployment Complexity (Windows / Local)** | 1 command | 1 command | **1 command (`uvicorn`)** | Complex (Redis + Celery Windows `--pool=solo` + Uvicorn) | Complex (multi-service orchestration) | 1 command |
| **Suitability for Semester Research Project** | **Unsuitable** | **Unsuitable** | **Optimal** | Over-engineered | Over-engineered | Unsuitable (risks benchmark validity) |
