# Phase 9 Extension: Live LLM Baseline Comparison Implementation

## 1. Architecture Overview
This extension adds optional, opt-in live Large Language Model (LLM) baseline comparisons (`Baseline E` and `Baseline F`) to Phase 9 without modifying the behavior of Phases 1–8 or offline deterministic benchmarks. When `LLM_ENABLED=false` (default), zero external LLM calls occur and all offline evaluations remain fully operational.

## 2. Provider Abstraction (`backend/app/services/evaluation/live_llm/`)
* `base.py`: `BaseLLMProvider` interface + `ProviderCapabilities` metadata.
* `gemini_provider.py`: Official Google Gemini REST (`generateContent`) adapter over `httpx.AsyncClient` with JSON mode and `usageMetadata` extraction.
* `openai_compatible_provider.py`: Shared REST adapter for **Groq**, **OpenRouter**, and **OpenAI** (with graceful fallback when a model rejects `response_format`).
* `ollama_provider.py`: Optional local Ollama `/api/chat` and `/api/tags` adapter (no API key required).
* `provider_registry.py`: Endpoint factory enforcing strict SSRF protection (`APPROVED_HOSTED_ENDPOINTS`, loopback-only restriction for Ollama).
* `exceptions.py`: Normalizes failures into `14` explicit categories (`authentication_error`, `invalid_configuration`, `model_unavailable`, `provider_rate_limited`, `quota_exhausted`, `timeout`, `connection_error`, `context_limit_exceeded`, `malformed_response`, `schema_validation_failed`, `safety_blocked`, `provider_unavailable`, `cancelled`, `unknown_provider_error`) and masks secrets.

## 3. Configuration & Free-Tier Safeguards
* `backend/app/core/config.py` + `.env.example`: Optional `LLM_*` settings (`LLM_ENABLED=false`, `LLM_ALLOW_PAID_USAGE=false`, conservative defaults for RPM, daily, per-experiment, and token budgets).
* `quota_manager.py`: `RequestQuotaManager` tracks attempts, retries, failures, RPM window, persistent daily counts (`llm_quota_state.json`, zero secrets), per-experiment counts, paid-only model blocking, and explicit billing disclaimers.
* `token_estimator.py`: Pre-execution request & token estimation (`estimate_experiment_budget`).
* `response_cache.py`: Persistent SQLite `llm_response_cache` for development replay (`execution_mode="replay"`), strictly bypassed in fresh experimental mode (`execution_mode="fresh"`).

## 4. Database, API, MCP & Frontend Changes
* **Database (`backend/app/models/evaluation.py`):** Added two additive SQLite tables (`live_llm_predictions` and `llm_response_cache`)—zero destructive edits to existing tables.
* **REST API (`backend/app/api/routes/evaluation_routes.py`):** Added `GET /api/evaluation/llm-status`, `POST /api/evaluation/llm/test-connection`, `POST /api/evaluation/experiments/estimate`, `POST /api/evaluation/experiments/{id}/resume`, `GET /api/evaluation/experiments/{id}/cases`, and extended `POST /api/evaluation/experiments` & `/run` (transient in-memory `api_key` only).
* **MCP Tools (`backend/app/services/mcp/server.py`, `tools.py`):** Added `6` typed MCP tools (`get_live_llm_status`, `estimate_live_llm_experiment`, `validate_live_llm_configuration`, `run_live_llm_benchmark`, `get_live_llm_experiment_results`, `resume_live_llm_experiment`) bringing total registered MCP tools from `96` to `102`.
* **Frontend (`frontend/src/components/EvaluationDashboardView.tsx`):** Added collapsible `Live LLM Baseline Comparison` panel, pre-execution budget preview, explicit billing/data-sharing confirmations, pause/resume/cancel controls, extended metrics columns, and a `Case-by-Case Inspection` tab.

## 5. Security & Limitations
* Raw API keys are **never** stored in SQLite, `localStorage`, `sessionStorage`, logs, error messages, or exports.
* Application-level request budgets cannot guarantee zero billing; cost is reported as unknown/unverified unless verifiable.
* Optional hybrid LLM replacement of Phases 1–8 is intentionally excluded and documented as future work.
