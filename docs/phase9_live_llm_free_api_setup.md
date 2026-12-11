# Phase 9 Live LLM Free API Setup & Execution Guide

## 1. Choosing a Provider & Eligible Model
* **Google Gemini / Groq / OpenRouter (`:free` models):** Obtain an API key directly from the provider's official developer console and verify which models are eligible on their current free tier and what rate/daily limits apply. Set provider-side spending caps or disable paid billing where supported.
* **Ollama (Optional Local Inference):** Install Ollama separately on hardware capable of running the chosen model and ensure the local daemon is listening on `http://127.0.0.1:11434`. No API key is needed.

## 2. Environment Configuration
1. Copy `.env.example` to `.env` (`.env` should never be committed to Git).
2. Keep conservative defaults (`LLM_ALLOW_PAID_USAGE=false`, `LLM_MAX_REQUESTS_PER_MINUTE=5`, `LLM_MAX_REQUESTS_PER_EXPERIMENT=50`, `LLM_MAX_REQUESTS_PER_DAY=50`).
3. Alternatively, leave `LLM_API_KEY` empty in `.env` and supply a temporary per-session key inside the UI password input (stored in memory only).

## 3. Running Experiments Safely
1. Start backend (`uvicorn backend.app.main:app --reload`) and frontend (`cd frontend && npm run dev`).
2. Open **Phase 9 Evaluation Dashboard** and expand **Live LLM Baseline Comparison**.
3. Select Provider + Model, click **Test Connection (1 req)**, then click **Preview Request & Token Budget**.
4. Confirm both authorization checkboxes (free-tier/billing notice & external data-sharing authorization).
5. Run **Profile A (`connectivity_test`)** (1 gap) first, then **Profile B (`economical_pilot`)** (`8 gaps × 2 baselines = 16` nominal requests).
6. If a quota limit pauses execution (`paused_quota_limit`), click **Resume Paused Run** later once quota resets; completed cases are preserved automatically.
7. Rotate or remove keys from `.env` at any time and clear temporary UI input after evaluation.
