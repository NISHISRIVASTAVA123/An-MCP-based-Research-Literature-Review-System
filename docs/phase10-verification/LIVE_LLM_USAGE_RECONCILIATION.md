# Live LLM Usage, Execution Provenance & Academic Corpus Reconciliation

## 1. Explicit Execution-Source Provenance Telemetry (Closure Section 1)

Previously, authorized Phase 2 runs saved the ambiguous identifier `llm_groq_or_rule_fallback` before invoking `LLMEvidenceExtractor`, masking whether persisted outputs originated from a live HTTP response, normalized LLM JSON, persistent cache replay, or deterministic fallback.

Implemented explicit execution-source tracking across Phases 2, 6, 7, and 8:
- **Phase 2 (`llm_extractor.py`, `extraction_service.py`):** `LLMEvidenceExtractor.last_execution_meta` captures `execution_source`, `provider`, `model`, `cached`, and `normalized`, and `ExtractionRun.extractor_backend` now persists exact resolved labels:
  - `llm_live:<provider>` — validated live response without coercion
  - `llm_live_norm:<provider>` — live response requiring Pydantic null/list normalization (`DEF-10-07`)
  - `llm_cached:<provider>` — replayed from `PersistentResponseCache` (`0` external HTTP requests)
  - `rule_fallback_unconfigured` — authorized call downgraded when no provider credentials exist
  - `rule_fallback_on_error` — authorized call downgraded after HTTP/validation failure
  - `rule_based` / `mock` — unauthorized deterministic or test mock execution
- **Phase 6 (`evidence_classifier.py`):** `ClaimEvidenceRelationship.strength_explanation` persists `[source=llm_live]`, `[source=llm_cached]`, `[source=deterministic_fallback]`, or `[source=rule_based]`.
- **Phase 7 (`ranking_and_direction_service.py`):** `ResearchDirectionRecommendation.feasibility_notes` appends `[source=llm_live]`, `[source=llm_cached]`, `[source=deterministic_fallback]`, or `[source=rule_based]`.
- **Phase 8 (`writing_agent.py`):** `ReportSection.evidence_summary["llm_execution_source"]` records `"llm_live"`, `"llm_cached"`, `"deterministic_fallback"`, `"deterministic_unrequested"`, or guard/partial variants.
- Verified deterministically in `test_llm_execution_source_telemetry_distinguishes_live_normalized_cached_and_fallbacks` and live on Groq in `run_closure_live_intervention.py`.

---

## 2. Live LLM Usage Reconciliation Across All Runs

All live LLM tests used **Groq** (`openai/gpt-oss-120b`) on an authorized free-tier configuration (`allow_paid_usage=False`). Reasoning tokens are included inside Groq's reported `completion_tokens` (`output_tokens`); provider billing remains **`pricing_status = "unverified"`** (`$0.00` configured tier, not independently verified against a provider billing API).

### Track A — Original Phase 10 Gateway Verification (`test-artifacts/phase10/run_live_tracks_cd.py`)
Logged in isolated `track_cd_live_verification.json` (`8` hosted HTTPS requests, `0` retries, `0` failed attempts, `0` cache hits):

| Call # | Scope | Input Tokens | Output Tokens | Total Tokens | Latency (ms) | Persisted Outcome |
|---|---|---|---|---|---|---|
| 1 | `LLM-01` Connectivity | 126 | 101 | 227 | 606.5 | HTTP 200 valid JSON |
| 2 | `LLM-02` Phase 2 Extraction | 879 | 1,543 | 2,422 | 2,342.8 | HTTP 200 normalized (`7` passages) |
| 3 | `LLM-03` Phase 6 Verify (Claim 1) | 302 | 352 | 654 | 809.3 | HTTP 200; 3rd call blocked by cap (`3.0 > 2.0`) |
| 4 | `LLM-03` Phase 6 Verify (Claim 2) | 290 | 404 | 694 | 1,129.9 | HTTP 200 |
| 5 | `LLM-04` Phase 7 Direction | 362 | 410 | 772 | 1,298.1 | HTTP 200 (`2` suggestions) |
| 6 | `LLM-05` Phase 8 Section Polish | 375 | 934 | 1,309 | 1,706.9 | HTTP 200 (`1. Introduction`, `4` cites intact) |
| 7 | `LLM-06` Bounded Workflow Call 1 | 335 | 864 | 1,199 | 1,472.7 | HTTP 200; `BudgetManager` committed (`max=2`) |
| 8 | `LLM-06` Bounded Workflow Call 2 | 286 | 990 | 1,276 | 1,950.3 | HTTP 200; `used_llm_tokens = 2,475` |
| **Subtotal** | **8 Gateway Requests** | **2,955** | **5,598** | **8,553** | — | `$0.00` configured (`unverified`) |

### Track B — Phase 9 Live LLM Benchmark Runs (`RequestQuotaManager`, Separate Isolated Quotas)
- **`EVAL-02` Smoke (`run_live_tracks_cd.py`):** Separate isolated `RequestQuotaManager` state recorded `1` live request (`full_framework` vs `live_llm_single_pass`, `36` metrics stored).
- **`EVAL-02` Multi-Gap Healthcare 2-Gap (`run_remaining_live_checks.py`):** Separate isolated `RequestQuotaManager` state (`configured_daily_cap=50`, `max_requests_per_experiment=8`) recorded `4` attempted / `4` succeeded / `0` failed / `0` retries (`6,482` input + `3,301` output = `9,783` total tokens: `4,727` for `live_llm_single_pass`, `5,056` for `live_llm_structured`). Kept strictly isolated from the gateway ledger and production `llm_quota_state.json`.

### Track C — Closure Live Human-Intervention Execution (`run_closure_live_intervention.py`)
- **Initial Unbounded Attempt Finding:** Running with `max_llm_calls=14` across Stages 1–10 triggered repeated Groq HTTP `429 Too Many Requests` inside Stage 9 `verify_claims` (per-claim/per-passage loop) followed by clean `BudgetExceededError (15.0 > 14.0)` termination (documented transparently rather than hidden).
- **Bounded Representative Run (`gate_after_stages=["extract_evidence"]`, `max_llm_calls=4`):**
  1. Initial authorized run extracted paper `doi_570a257bb05c3af7e419cc57` (`full_text`) -> **Call #1** (`801` in / `1,138` out = `1,939` total tokens, `2,068.38 ms`, `"llm_live_norm:groq"`), paused at `waiting_for_approval`.
  2. Previewed `add_user_paper` intervention -> validated `affected_stages` (`screen_literature` .. `final_approval_gate`) -> applied cleanly -> resumed workflow.
  3. On resume, paper 1 reused its idempotent record (`0` HTTP requests), while newly inserted paper `user-paper-903c1cc9-a00` executed **Call #2** (`763` in / `1,199` out = `1,962` total tokens, `2,096.67 ms`, `"llm_live:groq"`).
  4. Verified distinct input hashes (`8daed9e9...` vs `87d0b123...`), `stale_cache_reused = false`, updated `EvidenceRecord` persisted, and `WorkflowBudgetStatus` reconciled cleanly (`used_llm_calls: 1 -> 2`, `used_llm_tokens: 1,939 -> 3,901`).

---

## 3. Live Academic Corpus Count Reconciliation (`15` Initial -> `70` Cumulative Rows)

Verified directly in `test-artifacts/phase10/report-exports/90b95c13-aec6-4773-81cd-f230cf0c3b0a/Autonomous_Literature_Review_Research_v1_APA.audit.json` and `.md`:

| Population Metric | Count | Definition & Phase Attribution |
|---|---|---|
| `initial_raw_retrieved` | **15** | Phase 1 search (`arxiv: 7`, `openalex: 4`, `crossref: 4`, `semantic_scholar: 0` due to HTTP 429) |
| `initial_duplicates_removed` | **0** | Phase 1 DOI/normalized-title deduplication |
| `initial_unique_papers` | **15** | Canonical initial corpus baseline (`in_timeframe_initial_papers = 15`) |
| `screened_initial_papers` | **15** | `10` included, `0` excluded, `5` needs review, `0` unscreened |
| `initial_evidence` | **15** | `9` `fulltext_parsed` (`8/10` included papers), `2` `abstract_only`, `4` `metadata_only`, `107` unique passages |
| `counterevidence_only_papers` | **55** | Retrieved solely during Phase 5 `retrieve_counterevidence` (`10/27` queries succeeded across `3` gaps; `openalex` / `semantic_scholar` additions) |
| `total_db_paper_rows` | **70** | Cumulative `Paper` rows (`15 + 55 = 70`: `openalex: 44`, `semantic_scholar: 15`, `arxiv: 7`, `crossref: 4`) |

**Report Segregation Verification:** Both `.audit.json` (`population_counts`) and the Markdown manuscript (`Abstract`, `Section 1.1`, `Section 2`, `Section 4`, `Section 13`) keep the **`15` initial unique corpus (`10` explicitly included)** strictly separated from the **`55` isolated Phase 5 counterevidence publications** rather than conflating retrieved rows with analyzed studies.
