# Track L9 — Operational Performance, Resource Cost & Reliability Report

**Track ID:** `L9`  
**Status:** `PASSED_WITH_FINDINGS`  
**Source Revision:** `20d3973eec3805172c118f06a98e218d6a7008bd` (+ `budget_manager.py` `LIVE-DEF-08` fix)  
**Evidence Sources:**
- [`validation-summary.json`](../../test-artifacts/live-validation/validation-summary.json)
- [`stage_d_summary.json`](../../test-artifacts/live-validation/stage_d_summary.json)
- [`http_audit.jsonl`](../../test-artifacts/live-validation/provider-results/http_audit.jsonl)
- [`http_audit_stage_d.jsonl`](../../test-artifacts/live-validation/provider-results/http_audit_stage_d.jsonl)

---

## 1. Execution Timings Across All Validated Modes (`mcp_stdio` Transport)

| Run / Scenario | Mode | Runner Wall Time | Worker Active Time / Stages | Outcome |
|---|---|---:|---|---|
| **Stage C (`Run #1`)** | `autonomous` | `81.34s` | `67.52s` (`11/12` auto + gate) | `waiting_for_approval` |
| **Stage D Total (`D0` + `D1` + `D2` + `D3`)** | HITL + `collaborative` + `guided` | `95.17s` *(resume pass)* | `D1` recompute + `D2` (`4` gates) + `D3` (`11` gates) | All `3` runs `completed_with_warnings`, `3/3` reports `finalized` |

### Stage C (`Run #1`) Stage-Level Latency Breakdown (`mcp_stdio` Overhead Included)
- `plan_strategy`: `2,954.5 ms` | `retrieve_literature`: `10,877.2 ms` | `screen_literature`: `2,835.8 ms`
- `retrieve_documents`: `6,577.0 ms` | `extract_evidence`: `3,289.1 ms` | `build_evidence_graph`: `3,148.6 ms`
- `synthesize_literature`: `2,934.0 ms` | `retrieve_counterevidence`: `26,305.1 ms` (slowest due to live API calls & S2 retries)
- `verify_claims`: `5,337.8 ms` | `assess_gaps`: `3,141.4 ms` | `generate_report`: `4,072.9 ms`

---

## 2. Complete Multi-Stage Budget & Cost Reconciliation (Stages B + C + D)

This table records the checkpoint before hosted authorization. For cumulative results including L3, see the [hosted usage report](LIVE_LLM_EXECUTION_AND_USAGE_REPORT.md): four completions, 5,214 tokens and zero additional academic attempts.

| Budget Control | Stage B+C Cap / Used | Stage D Cap / Used | Combined Consumed | Paid Spend |
|---|---:|---:|---:|---:|
| Academic HTTP Wire Attempts | `80` / **`39`** | `40` / **`18`** | **`57`** (`63` unused) | `$0.00` |
| Open-Access PDF Downloads | `3` / **`3`** | `2` / **`2`** | **`5`** (`4` PDFs + `1` `403` blocked) | `$0.00` |
| Counterevidence Queries | `10` / **`10`** | `10` / **`10`** | **`20`** | `$0.00` |
| Hosted Groq Completions | `5` / **`0`** | `0` extra / **`0`** | **`0`** (`Paused` + `1` GET `/models`) | **`USD 0.00`** |
| Combined LLM Tokens | `25,000` / **`0`** | `0` extra / **`0`** | **`0`** | **`USD 0.00`** |

---

## 3. Reliability Findings (`LIVE-DEF-07` & `LIVE-DEF-08`)

1. **`LIVE-DEF-08` (Fixed & Verified):** Initial Stage D HITL resume (`task-7866`) triggered `paused_budget_limit` because `BudgetManager.check_runtime_within_budget` previously counted `18` minutes of human approval wait (`1133.97s > 600s`) toward active compute runtime. Updated `BudgetManager` to sum active stage durations (`duration_ms`), allowing `Run #1` to recover from `paused_budget_limit` and finish recomputation cleanly.
2. **`LIVE-DEF-07` (Open Observability Discrepancy):** `WorkflowBudgetPolicy.used_provider_queries` counts logical stage batch calls (`2`) rather than individual outbound wire HTTP attempts (`23` Stage C / `18` Stage D including retries and PDF fetches). Documented transparently without modifying Phase 10 contracts.
