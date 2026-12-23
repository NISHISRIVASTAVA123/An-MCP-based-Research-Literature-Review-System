# Backend Test Coverage Audit & Quiet-Mode Execution Report

## 1. Quiet-Mode Execution Baseline (`VERIFIED BY TEST`)
* **Command:** `backend\env\Scripts\pytest.exe backend/tests/ -q --tb=line` (executed safely inside offline network-isolated sandbox using `test_literature_review.db`).
* **Result:** **`143 passed, 0 failed, 0 skipped`** in **`183.10s` (`0:03:03`)**.
* **Warnings:** `612` deprecation warnings (`counterevidence.py` Pydantic v2 class `Config`, `counterevidence_routes.py` `from_orm`, `snapshot_and_readiness_service.py` `datetime.utcnow()`).
* **Isolation Proof (`conftest.py`):** Patches `backend.app.main.init_db = lambda: None`, overrides `get_db` to `test_literature_review.db` (`session` fixture tears down file), and mocks all external network/LLM calls (`httpx.AsyncClient.get/post`, `sys.modules["groq"]`). Zero paid API calls occur.

## 2. Inventory Across All 27 Backend Test Modules

| Phase / Area | Test Files (`backend/tests/`) | Tested Scope | Mocks & Isolation |
|---|---|---|---|
| **P1 (`24 tests`)** | `test_research_input.py`, `test_strategy_generation.py`, `test_providers.py`, `test_normalization_and_deduplication.py`, `test_api_endpoints.py` | Validation, strategy planner, mocked 4 DB providers, dedup/DOI merge, REST + `/api/mcp/tools` | Mocks `httpx.AsyncClient.get`; `TestClient` + `test_literature_review.db` |
| **P2 (`18 tests`)** | `test_screening.py`, `test_pdf_processing.py`, `test_evidence_extraction.py`, `test_phase2_api_endpoints.py` | 7-dim rule evaluator, overrides, PyMuPDF synthetic PDF bytes, rule/mock/fallback extractors, 35MB/upload/extract APIs | In-memory synthetic PDF bytes + fallback without API keys |
| **P3 (`11 tests`)** | `test_entity_normalization.py`, `test_graph_construction.py`, `test_graph_queries.py`, `test_graph_api.py` | Alias dicts, graph upserts (**incl. `test_graph_construction_idempotent`**), 9 graph query templates, REST APIs | Synthetic seeded Paper + Evidence ORM rows |
| **P4 (`9 tests`)** | `test_synthesis_data_and_retrieval.py`, `test_comparison_matrix_and_themes.py`, `test_pattern_analysis_and_gap_generation.py`, `test_synthesis_api_and_mcp.py` | Eligible paper matrix/CSV/MD, themes, patterns, candidate gaps, gap review & history | Synthetic seeded Graph + Evidence ORM rows |
| **P5 (`6 tests`)** | `test_counterevidence.py` | Gap claims, queries, mocked counterevidence DB results, hierarchy caps, profile rebuild & human review | Mocked async provider retrieval |
| **P6 (`7 tests`)** | `test_claim_verification.py` | Atomic claims (**incl. idempotency check L115**), subgraph traversal, contradiction pairs, mocked Groq fallback (L442), HITL review | Mocks `sys.modules["groq"]` failure fallback |
| **P7 (`17 tests`)** | `test_gap_assessment.py` | 8-dim coverage, 7-dim scoring, non-compensatory gates, residual gap, ranking, staleness, HITL review | Seeded synthetic Phase 1–6 ORM state |
| **P8 (`25 tests`)** | `test_report_generation.py`, `test_phase8_enhancement.py` | Readiness/Snapshot/SHA-256, 17 sections, APA/IEEE/Harvard/Vancouver cites, strict finalize blockers (`422`), PDF/DOCX/MD/HTML exports | Isolated SQLite / in-memory `StaticPool` |
| **P9 (`23 tests`)** | `test_phase9_evaluation.py`, `test_phase9_metric_explorer.py`, `test_live_llm_providers_and_client.py`, `test_live_llm_quota_and_cache.py`, `test_live_llm_fairness_metrics_e2e.py` | 4-domain baselines/ablations, MCP overhead, metric registry & explorer APIs, paid-model refusal, mocked 429 retry/replay cache/resume (`live_llm_*`) | Ephemeral `:memory:` DBs + mocked `httpx.AsyncClient.post` |

## 3. Critical Verification Gaps for Autonomous Execution (`NOT IMPLEMENTED`)
1. **End-to-End Phases 1–8 Chain Test:** **0 tests** execute real Phase 1 -> 2 -> ... -> 8 API/service calls from a single `ResearchRequest` without injecting synthetic mid-pipeline DB fixtures.
2. **Concurrency & Locking Tests:** **0 tests** verify multi-session concurrent DB writes, SQLite lock tolerance, or concurrent `/cancel` calls.
3. **Resilience / Crash / Resume (Phases 1–8):** **0 tests** verify Phase 1/5 HTTP transient retries, Phase 2/5 idempotency under repeated failed retries, or server-restart stalled-run recovery.
