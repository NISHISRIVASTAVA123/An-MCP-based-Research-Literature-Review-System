# Environment and Engineering Freeze Manifest

**Campaign Baseline ID:** `live-val-20261225-ea0a7b0`  
**Validation Date / Timezone:** `2026-12-25` (`IST / UTC+05:30`)

## 1. Repository & Verified Offline Baseline
- **Repository URL:** `https://github.com/NISHISRIVASTAVA123/An-MCP-based-Research-Literature-Review-System.git`
- **Branch:** `main`
- **HEAD Revision at Validation Start:** `ea0a7b0652001d695fea88b0e540175f2c223a53` (`docs(phase11r): reconcile final acceptance and CI reports with run 51808465187`)
- **Verified Application Source Revision:** `20d3973eec3805172c118f06a98e218d6a7008bd`
- **Verified Remote CI Run:** [GitHub Actions Run 51808465187](https://github.com/NISHISRIVASTAVA123/An-MCP-based-Research-Literature-Review-System/actions/runs/51808465187) (`211` backend tests in `216.11 s`, `41` frontend Vitest across `9` files, TypeScript & Vite build `2.24 s` / `485.33 kB`, `5` Playwright Chromium in `46.0 s`)
- **Offline Verdict:** `PASS — OFFLINE ENGINEERING ACCEPTANCE; LIVE SMOKE DEFERRED.`
- **Working Tree State at Stage A:** Clean before Stage A (`git status --short` empty); `.gitignore`, `test-artifacts/live-validation/`, and `docs/live-integration-validation/` initialized cleanly during Stage A. Remote CI execution status of docs-only commit `ea0a7b0` was not externally queried during offline Stage A.

## 2. Runtime & Dependency Versions
| Component | Version / Detail |
|---|---|
| Operating System | Windows |
| Python Interpreter | `3.14.5` (`backend\env\Scripts\python.exe`) |
| Node.js Runtime | `v22.12.0` |
| Database Engine | `SQLite 3.50.4` (WAL mode + `busy_timeout=5000`) |
| FastAPI | `0.163.1` |
| SQLAlchemy | `2.1.8` |
| Pydantic | `2.14.3` |
| PyMuPDF | `2.1` (`MuPDF 1.28.6`) |
| React / Vite / TS / Playwright | `19.0.0` / `6.2.0` / `5.7.0` / `1.66.1` |

## 3. Configured Providers, LLM & Scientific Architecture (Non-Secret)
- **Academic Providers Registered (`backend/app/services/literature/search_service.py`):** `openalex`, `semantic_scholar`, `crossref`, `arxiv`.
  - `PROVIDER_TIMEOUT_SECONDS = 15.0`, `MAX_RETRIES = 2`, `DEFAULT_MAX_PAPERS = 25`.
  - `SEMANTIC_SCHOLAR_API_KEY` configured: `false` (anonymous public rate-limited access).
  - Custom `POLITE_EMAIL` configured: `false` (uses default placeholder in `config.py`).
- **Hosted LLM Configuration (`backend/app/core/config.py` & `llm_gateway.py`):**
  - `LLM_ENABLED = true`, `LLM_PROVIDER = "groq"`, `LLM_MODEL = "openai/gpt-oss-120b"`, `LLM_API_KEY` present: `true` (secret never printed).
  - `LLM_ALLOW_PAID_USAGE = false`, `LLM_ENABLE_CACHE = true`, `LLM_TEMPERATURE = 0.0`.
  - Configured ceilings: `LLM_MAX_REQUESTS_PER_MINUTE = 3`, `LLM_MAX_REQUESTS_PER_EXPERIMENT = 50`, `LLM_MAX_REQUESTS_PER_DAY = 50`, `LLM_MAX_INPUT_TOKENS_PER_REQUEST = 8000`, `LLM_MAX_OUTPUT_TOKENS = 2048`, `LLM_MAX_TOTAL_TOKENS_PER_EXPERIMENT = 250000`.
  - **Callers via `ScientificLLMGateway`:** Phase 2 `llm_extractor.py`, Phase 6 `evidence_classifier.py`, Phase 7 `ranking_and_direction_service.py`, Phase 8 `writing_agent.py`.
  - **Attribution labels:** `llm_live`, `llm_live_norm`, `llm_cached`, `rule_fallback_unconfigured`, `rule_fallback_on_error`, `rule_based`.
- **MCP Protocol Transports (`backend/app/services/mcp/execution_adapter.py`):** `stdio` (process-separated `McpProtocolClient` via Python subprocess) and `memory` (in-memory JSON-RPC transport, default unless `configuration_snapshot.mcp_transport == "stdio"`).
- **Embeddings:** None required/active in core Phase 1–8 pipeline (keyword/lexicon + structured graph + optional LLM gateway).
- **Classification & Coverage Methodology (`gap_assessment_engine.py`, source `20d3973`):** 6 canonical gap classifications + 8 coverage dimensions (`database`, `query`, `temporal`, `publication_type`, `methodological`, `domain`, `evidence`, `claim`) with non-compensatory scientific gates.
- **Evaluation Benchmarks (`dataset_service.py`):** Frozen 4-domain suite (`ds-cs-ai-graphs` `v1.0-frozen`, `ds-health-clinical-nlp`, `ds-climate-remote-sensing`, `ds-se-program-repair`).

## 4. Isolated Validation Environment Paths
Production `literature_review.db`, `llm_quota_state.json`, `storage/`, `reports/`, `data/report_exports/`, and `test-artifacts/phase10/` are strictly preserved untouched. All live validation runs bind dedicated isolated paths:
- **SQLite Database (`DATABASE_URL`):** `sqlite:///test-artifacts/live-validation/live_validation.db`
- **Downloaded PDFs (`RESEARCHMIND_PDF_DIR`):** `test-artifacts/live-validation/pdfs`
- **Staged Uploads (`RESEARCHMIND_STAGING_DIR`):** `test-artifacts/live-validation/staging`
- **Generated Exports (`RESEARCHMIND_EXPORT_DIR`):** `test-artifacts/live-validation/report-exports`
- **Quota State (`LLM_QUOTA_STATE_PATH`):** `test-artifacts/live-validation/quota_state.json`
- **Sanitized Artifacts & Logs:** `test-artifacts/live-validation/{provider-results,workflow-events,mcp-traces,artifact-lineage,usage-ledgers,scientific-samples,screenshots,execution-logs}`

## 5. Stage A Proposed External Execution Budget (Pending Explicit Approval)
- **Academic providers:** `openalex`, `semantic_scholar`, `crossref`, `arxiv`
- **LLM provider / model:** `groq` / `openai/gpt-oss-120b` (`LLM_ALLOW_PAID_USAGE=false`)
- **Primary live topic:** `"Explainable AI for federated clinical prediction"`
- **Caps:** Initial corpus target `10–15` unique papers (`max_papers=15`), full-text retrieval `<= 3` open-access PDFs, counterevidence queries `<= 10`, hosted LLM calls `<= 5`, combined input+output LLM tokens `<= 25,000`, monetary cost cap `USD 0.00`, runtime ceiling `300 s`, mode `autonomous` (with `mcp_transport: "stdio"` prioritized where supported).
