# Phase 10 Live LLM Verification Report

**Authorized Provider / Model Exercised:** `groq` / `openai/gpt-oss-120b` (via `settings.LLM_API_KEY` and `ScientificLLMGateway`)  
**Monetary Cost Authorized / Incurred:** `$0.00` (Free-tier configured model; `allow_paid_usage=False`, pricing reported conservatively as unverified where provider billing is tier-dependent)  
**Isolation:** Dedicated temporary file-backed SQLite DBs & isolated `RequestQuotaManager` JSON files (`test-artifacts/phase10/run_live_tracks_cd.py` and `run_remaining_live_checks.py`). Production quota file `llm_quota_state.json` and `literature_review.db` were not mutated.

---

## 1. Provider Capability & Credential Inventory

| Provider | Configured / Supported Model(s) | Credentials Present | Execution Type | Tier / Billing Safeguard | Budget Integration |
|---|---|---|---|---|---|
| **Groq** (`groq`) | `openai/gpt-oss-120b` (active via `settings`), `llama-3.3-70b-versatile` fallback | Yes (`settings.LLM_API_KEY` configured; raw key masked `[REDACTED]`) | Hosted REST (`api.groq.com/openai/v1/chat/completions`) | Free-tier opt-in gating (`allow_paid_usage=False`) | `ScientificLLMGateway` (`BudgetManager`) + Phase 9 `RequestQuotaManager` |
| **OpenAI** (`openai`) | `gpt-4o-mini` | Not set (`OPENAI_API_KEY` absent) | Hosted | Paid-tier block enforced unless `allow_paid_usage=True` | Same |
| **Google Gemini** (`gemini`) | `gemini-2.5-flash` (supported in Phase 9 adapter) | Not active | Hosted | Free-tier / opt-in | Phase 9 `RequestQuotaManager` |
| **Ollama / OpenRouter** | Local / OpenRouter adapter | Not active | Local / Hosted | `LLM_BASE_URL` unset | Unavailable (marked unconfigured) |

---

## 2. Live & Mocked Test Matrix (`LLM-01` through `LLM-14`)

| Test Case ID | Phase | Provider / Model | Mode / Execution Type | Calls | Cache Hit | Input / Output / Total Tokens | Duration / Status | Grounding & Outcome Verdict |
|---|---|---|---|---|---|---|---|---|
| **LLM-01** | Connectivity | `groq` / `openai/gpt-oss-120b` | **Actual Live Response** | `1` | No | `126` in / `101` out / `227` total | `606.5 ms` / HTTP 200 | **PASS** — Valid JSON connectivity verified (`succeeded=True`). |
| **LLM-02** | Phase 2 Extraction | `groq` / `openai/gpt-oss-120b` | **Actual Live Response** | `1` | No | `879` in / `1,543` out / `2,422` total | `2,342.8 ms` / HTTP 200 | **PASS** — Paper `doi_82dfda0ad6e8ed873a6efe5a` extracted via `llm_groq_or_rule_fallback` (`7` passages, `1` dataset, `1` finding) after `DEF-10-07` null coercion fix. |
| **LLM-03** | Phase 6 Claim Verif. | `groq` / `openai/gpt-oss-120b` | **Actual Live + Budget Cap** | `2` | No | Call 1: `654`, Call 2: `694` | `809.3 ms`, `1,129.9 ms` | **PASS** — Executed 2 grounded claim verifications cleanly; 3rd call blocked deterministically via `BudgetExceededError (3.0 > 2.0)`. |
| **LLM-04** | Phase 7 Direction | `groq` / `openai/gpt-oss-120b` | **Actual Live Response** | `1` | No | `362` in / `410` out / `772` total | `1,298.1 ms` / HTTP 200 | **PASS** — Generated `2` domain-coherent federated healthcare direction suggestions (`eligibility_status="eligible"`). |
| **LLM-05** | Phase 8 Polish | `groq` / `openai/gpt-oss-120b` | **Actual Live Response** | `1` | No | `375` in / `934` out / `1,309` total | `1,706.9 ms` / HTTP 200 | **PASS** — Polished `1. Introduction` (`139` words, `4` `[CITE:...]` tokens preserved verbatim) after `DEF-10-08` token headroom fix. |
| **LLM-06** | Bounded Auto Workflow | `groq` / `openai/gpt-oss-120b` | **Actual Live Bounded E2E (`max_llm_calls=2`)** | `2` | No | Call 7: `1,199`, Call 8: `1,276` (`2,475` total) | `15,183.57 ms` / `waiting_for_approval` | **PASS** — Reached `final_approval_gate` automatically with `budget_used_llm_calls=2`, `budget_used_llm_tokens=2475`. |
| **LLM-07..13** | Security, Cache & Failures | `ScientificLLMGateway` (`groq` mock) | **Mocked Response / Failure Injection** | `0` real HTTP | Verified Replay | Mocked (`50+25=75`) | Sub-second unit tests | **PASS** — Verified `authorize_llm=False` (`0` HTTP calls), malformed JSON fallback, prompt injection rejection, DB cache hit (`cached=True`), and `BudgetExceededError` pause. |
| **LLM-14** | Det. vs Live Comparison | Deterministic vs `groq` (`openai/gpt-oss-120b`) | **Actual Live Comparison (`L1`)** | `8` gateway + `1` Eval smoke | No | `8,553` gateway tokens (`$0`) | `136.09s` det vs `15.18s` bounded subset | **PASS** — Deterministic workflow (`15` papers, `9` full-text PDFs) and live-assisted workflow maintained identical non-compensatory gates & citation checks. |
| **EVAL-02 (Smoke + Multi-Gap)** | Phase 9 Live Baselines | `groq` / `openai/gpt-oss-120b` | **Actual Live Phase 9 Benchmark** | `1` smoke + `4` multi-gap | No | Healthcare 2-gap: `4,727` (`single_pass`), `5,056` (`structured`) | Completed (`valid_response_rate=1.0`, `100%` completion) | **PASS** — Observed live `single_pass` & `structured` FGR = `1.0` vs `full_framework` FGR = `0.0` (`citation_validity=1.0`). |

---

## 3. Verification Verdict for Live LLM Capabilities

- All live tests (`LLM-01`..`LLM-06`, `LLM-14`, `EVAL-02`) executed real HTTPS POST calls against `api.groq.com` (`openai/gpt-oss-120b`), with every request metered via `BudgetManager` or `RequestQuotaManager` and zero secret leakage in artifacts (`test-artifacts/phase10/test-results/track_cd_live_verification.json`, `phase9_and_crossdomain_live_results.json`).
