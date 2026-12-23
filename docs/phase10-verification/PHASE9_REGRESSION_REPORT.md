# Phase 9 Evaluation Regression & Live LLM Comparison Report

**Test Cases Covered:** `EVAL-01`, `EVAL-02`, `EVAL-03`, `EVAL-04`  
**Isolation Verified:** Dedicated temporary SQLite DBs + isolated `RequestQuotaManager` files (`production literature_review.db` and `llm_quota_state.json` untouched).

---

## 1. Benchmark Isolation & Regression (`EVAL-01`, `EVAL-03`)

- **`EVAL-01` Offline Regression:** All existing Phase 9 & Live LLM unit/integration suites (`test_phase9_evaluation.py`, `test_phase9_metric_explorer.py`, `test_live_llm_fairness_metrics_e2e.py`, `test_live_llm_providers_and_client.py`, `test_live_llm_quota_and_cache.py`) pass with 0 failures inside the full backend test suite.
- **`EVAL-03` Production Isolation:** `test_hitl09_eval03_mcp05_mcp06_and_provenance_chain` confirmed frozen `BenchmarkDataset` IDs, gap counts, and `Experiment` rows remain 100% invariant before and after autonomous workflows and HITL interventions.
- **Full 4-Domain Deterministic Benchmark (`run_remaining_live_checks.py` — 8 frozen gaps across CS/AI, Healthcare, Climate, SE x 8 configs, Experiment `659f6184-d2a0-421a-ad12-13a85da8e6e9`):**
  - `full_framework`: Accuracy **`0.7917`**, Macro-F1 **`0.7917`**, False Research-Gap Rate (FGR) **`0.0000`**, Counterevidence Recall **`1.0000`**, Citation Validity **`1.0000`**, Passage Validity **`1.0000`**, Brier **`0.1752`**.
  - `baseline_d_summary` / `baseline_c_sequential` / `baseline_b_single_pass`: Accuracy **`0.2083`**, FGR **`1.0000`**.
  - Also reproduced cleanly live via Chrome Browser UI (`Track E`, Experiment `8c56815c-27bd-4f8f-a579-0a4cf4aa0b8a`, `8` runs, `176` logged metrics, `41` clickable Metric Explorer entries + Metric Detail page).

---

## 2. Live LLM Baseline Comparison (`EVAL-02` — Smoke & Multi-Gap Healthcare)

1. **1-Gap Connectivity Smoke (`track_cd_live_verification.json`, Experiment `fe06a945-ca35-4ac3-9f5d-b79bbb2c01c1`):** `connectivity_test` comparing `full_framework` vs `live_llm_single_pass` (`groq / openai/gpt-oss-120b`, `1` live call, `36` result rows, `status="completed"`).
2. **Multi-Gap Live Comparison (`phase9_and_crossdomain_live_results.json`, Healthcare 2-Gap Dataset, `economical_pilot` profile, `4` live Groq `openai/gpt-oss-120b` calls):**

| Configuration | Type | Accuracy | Macro-F1 | False Research-Gap Rate (Lower Better) | Counterevidence Recall | Citation Validity | Passage Validity | Tokens | Runtime (ms) |
|---|---|---|---|---|---|---|---|---|---|
| `full_framework` | Proposed System | **1.0000** | **1.0000** | **0.0000** | **1.0000** | **1.0000** | **1.0000** | n/a | `915.79` |
| `ablation_no_counterevidence` | Ablation | `0.5000` | `0.5000` | `1.0000` | `0.0000` | `1.0000` | `1.0000` | n/a | `538.06` |
| `baseline_d_summary` | Deterministic | `0.0000` | `0.0000` | `1.0000` | `0.0000` | `0.6500` | `0.2500` | n/a | `34.91` |
| `live_llm_single_pass` | **Live Groq LLM** | `0.0000` | `0.0000` | **`1.0000`** | `0.3333` | `1.0000` | `1.0000` | `4,727` | `3,323.22` |
| `live_llm_structured` | **Live Groq LLM** | `0.0000` | `0.0000` | **`1.0000`** | `0.0000` | `1.0000` | `1.0000` | `5,056` | `3,949.36` |

**Interpretation Note:** On the 2-gap Healthcare subset, real `openai/gpt-oss-120b` achieved `100%` valid JSON schema compliance and `1.0` citation/passage validity, yet missed resolved/challenged gap constraints (`FGR=1.0`), directly illustrating why explicit counterevidence retrieval and non-compensatory verification gates reduce false gap acceptance. (This 2-gap run establishes live comparative feasibility, not standalone statistical power across all domains.)
