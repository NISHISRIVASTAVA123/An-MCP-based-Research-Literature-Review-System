# Track L3 — Hosted Groq inference and usage reconciliation

**Campaign:** `live-val-20261225-ea0a7b0`  
**Status:** `PASSED_WITH_FINDINGS` — the four sampled scientific callers completed genuine Groq inference. The Phase 2 provenance correction was verified by replaying the actual response from the isolated cache.

## Authorization and scope

The earlier [`GET /models` preflight](../../test-artifacts/live-validation/usage-ledgers/groq_preflight_check.json) returned HTTP 200 and established model availability only. `prompts/latest_prompt` subsequently confirmed that the configured organization was on the Free Plan with paid usage disabled. The continuation verified the effective provider and model (`groq` / `openai/gpt-oss-120b`), `LLM_ALLOW_PAID_USAGE=false`, and the official endpoint. No key is included in the evidence.

[`run_track_l3_groq.py`](../../test-artifacts/live-validation/run_track_l3_groq.py) exercised the four application callers through `ScientificLLMGateway` using records from the isolated campaign database. Existing ledgers were reconciled before dispatch. The shared workflow guard stayed paused; the runner authorized only its scoped completion requests. It reserved capacity before sending each request and enforced the rolling rate limit. Only cache rows were written to the isolated scientific database; the finalized reports and their inputs were preserved. No academic retrieval was repeated.

## Results

| Phase | HTTP | Input | Output | Total | Wire latency | Observed attribution and outcome |
|---|---:|---:|---:|---:|---:|---|
| 2 — evidence extraction | 200 | 1,060 | 1,794 | 2,854 | 2,852.58 ms | `llm_live`. The six supplied quotations matched the abstract; all six carried page numbers despite abstract-only input. `LIVE-DEF-09` corrected this before attribution/persistence. |
| 6 — claim verification | 200 | 426 | 305 | 731 | 1,036.50 ms | `llm_live`. The sampled claim/paper pair was classified as `insufficient`, with `insufficient` strength. |
| 7 — gap direction | 200 | 359 | 330 | 689 | 1,165.32 ms | `llm_live`. Two prospective methodological suggestions were returned. Suggested designs and benchmarks are proposals, not evidence of existing studies. |
| 8 — report prose polish | 200 | 317 | 623 | 940 | 1,452.96 ms | `llm_live`. The introduction sample passed the existing citation-marker and number-preservation checks. |
| **Total** | **4 successes / 4 attempts** | **2,162** | **3,052** | **5,214** | | All four returned the authorized model and `finish_reason=stop`. |

Repeating the Phase 2 task inside the live session returned `llm_cached`; invoking it without authorization returned `rule_based_unauthorized`. Neither control used the wire. After the fix, a read-only replay of the original hosted result retained all six matching quotations and emitted zero page numbers. There was no fifth request.

| Resource | Cumulative usage | Remaining |
|---|---:|---:|
| Completion attempts including failures/retries | `4 / 5`; zero failures and retries | 1 unused |
| Combined provider-reported input/output tokens | `5,214 / 25,000` | 19,786 |
| Peak requests in a rolling 60 seconds | `3 / 3` | Fourth call dispatched approximately 61 s after the first |
| Paid spend | `USD 0.00` under user-attested Free Plan | Paid usage disabled; response does not supply independent billing data |
| Stage D runtime charge including continuation | `300 + 62.51 = 362.51s / 600s` | 237.49 s |

The `300s` prior-runtime charge conservatively covers the elapsed window from the first recorded Stage D start through the last Guided finalization and runner shutdown. The historical `95.17s` figure covers only the final resume pass.

**Evidence:** [wire ledger](../../test-artifacts/live-validation/usage-ledgers/track_l3_http.jsonl) · [raw live results](../../test-artifacts/live-validation/usage-ledgers/track_l3_results.json) · [post-fix replay](../../test-artifacts/live-validation/scientific-samples/post_fix_replay.json) · [cumulative guard state](../../test-artifacts/live-validation/live_guard_state.json).
