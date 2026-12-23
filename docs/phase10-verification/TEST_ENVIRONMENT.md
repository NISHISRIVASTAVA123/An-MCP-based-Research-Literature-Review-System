# Phase 10 Verification Environment & Schema Inventory

---

## 1. Runtime & Package Inventory (Verified Measured)

| Component | Measured Version |
|---|---|
| Operating System | Windows |
| Python Runtime | `3.14.5` (`backend\env\Scripts\python.exe`) |
| SQLite Engine | `3.50.4` |
| FastAPI | `0.163.1` |
| SQLAlchemy | `2.1.8` |
| Pydantic | `2.14.3` |
| Model Context Protocol SDK (`mcp`) | `2.3.0` |
| PyMuPDF (`pymupdf`) | `2.1` |
| pytest | `9.2.0` |
| httpx | `0.28.1` |
| Frontend Runtime | React + TypeScript + Vite `6.4.6` (`http://localhost:5173`) |

---

## 2. Database, Schema, MCP & API Footprint (Measured Post-Phase 10)

- **Relational Tables (`Base.metadata.tables`):** **`74`** tables (up from ~65 pre-Phase 10 tables; 6+ Phase 10 workflow & budget governance tables added additively).
- **MCP Registered / Discovered Tools:** **`115`** live `stdio` tools / **`115`** REST `/api/mcp/tools` catalog entries (`0` delta).
- **FastAPI OpenAPI Endpoints:** **`153`** unique paths / **`166`** HTTP operations (excluding SPA fallback).

---

## 3. SQLite PRAGMA Verification & Migration Repeatability

Measured in `test_sqlite_pragmas_and_pre_phase10_migration_preservation` ([track_ab_comprehensive_summary.json](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/test-artifacts/phase10/test-results/track_ab_comprehensive_summary.json)):

| Check | Measured Value |
|---|---|
| `PRAGMA integrity_check` | `ok` |
| `PRAGMA foreign_key_check` | `[]` (`0` violations) |
| `PRAGMA journal_mode` | `wal` |
| `PRAGMA foreign_keys` | `1` (enabled in isolated test session) |
| `PRAGMA busy_timeout` | `5000` (ms) |
| Pre-Phase 10 Simulated DB Upgrade | Preserved legacy `ResearchRequest` & `Paper` records cleanly; applied additive columns & workflow tables idempotently |

---

## 4. Test Isolation Controls

- Every automated pytest suite executed against isolated temporary SQLite databases in `tempfile.TemporaryDirectory()` or dedicated test DBs.
- Track C, Track D, and Phase 9 live checks wrote strictly into temporary SQLite DBs & isolated `RequestQuotaManager` files (`production literature_review.db` and `llm_quota_state.json` remained unmodified).
- Track E Browser UI acceptance ran Uvicorn (`:8000`) pointed at `DATABASE_URL=sqlite:///.../test-artifacts/phase10/ui_verify.db` and `LLM_QUOTA_STATE_PATH=.../ui_verify_quota.json`.
