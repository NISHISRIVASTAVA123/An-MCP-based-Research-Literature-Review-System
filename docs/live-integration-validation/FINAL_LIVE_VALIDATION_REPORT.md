# ResearchMind — Final controlled live validation report

**Campaign:** `live-val-20261225-ea0a7b0`  
**Historical Campaign Baseline:** `main` at `ea0a7b0652001d695fea88b0e540175f2c223a53` / CI source `20d3973eec3805172c118f06a98e218d6a7008bd`  
**Committed Live Validation Revision:** `9c5690549c32abbe408f114ce1c49328b8ff3aa6` (`fix: close controlled live integration validation findings`), CI Run [`51837401113`](https://github.com/NISHISRIVASTAVA123/An-MCP-based-Research-Literature-Review-System/actions/runs/51837401113) (`218` backend, `41` frontend, `5` Playwright passed)  
**Documentation Reconciliation Note (`REV-L07`):** Live campaign narrative below is preserved verbatim as historical evidence from `live-val-20261225-ea0a7b0`. Follow-up engineering closure (`REV-L01`–`REV-L07`) is tracked under [`docs/phase12-closure/`](../phase12-closure/FINAL_PHASE12_ACCEPTANCE_REPORT.md).

| Acceptance area | Result |
|---|---|
| Offline engineering | **Passed.** 218 backend tests, 41 frontend tests, 5 Chromium end-to-end tests, and the production build passed. Post-fix cache/report replay passed. |
| Live operations | **Passed with findings.** Real academic providers, document parsing, MCP `stdio`, all three workflow modes, intervention/recomputation, and four sampled hosted Groq callers were verified. |
| Scientific hypothesis | **Not tested.** The evidence covers operational integration and scientific guard behavior on a small corpus. The Phase 9 benchmark suite was inspected read-only. |

## Live track outcomes

| Track | Outcome |
|---|---|
| L0 — Isolation and baseline | Separate SQLite database, paths and ledgers. Production database still contains 23 research requests; its file hash stayed constant during the continuation. |
| L1 — Academic providers | OpenAlex, Crossref and arXiv responded. Unauthenticated Semantic Scholar returned 19 HTTP 429s across 20 attempts; failures were handled and disclosed. |
| L2 — PDF and provenance | Four open-access PDFs downloaded and parsed across the campaign; one publisher HTTP 403 was respected. Abstract-only evidence stayed distinct from full-text evidence. |
| L3 — Hosted inference | Four HTTP 200 attempts for `groq/openai/gpt-oss-120b`: extraction, claim verification, gap direction and prose polish. Cache replay and unauthorized fallback used no wire attempts. See the [L3 report](LIVE_LLM_EXECUTION_AND_USAGE_REPORT.md) for the provenance finding and per-call telemetry. |
| L4 — MCP | The real `stdio` handshake discovered 115 tools. Run #1 and its recomputation persisted 19 MCP traces; workflow UI displayed backend progress. |
| L5 — Autonomous | Live Chromium run reached final approval with the drawer initially closed, 11 automatic stages, and no console, page or HTTP 5xx errors. |
| L6 — Collaborative and Guided | Collaborative approved all four gates; Guided stepped through 11 checkpoints, blocked out-of-band edits with HTTP 409 and handled discard with HTTP 200. Both finalized with disclosed warnings. |
| L7 — Intervention and recomputation | Scoped screening override preview, stale-token rejection (409), recomputation (65 recorded lineage rows), exact approval and post-finalization mutation rejection (404) were observed. |
| L8 — Scientific/report integrity | Two current gaps, neither promoted to Strong Research Opportunity. Finalized v2 disclosed request coverage `74.0/100` (moderate), eight claims with zero fully supported, and `0/3` included full texts. Offline replay corrected residual benchmark/RQ presentation and retained a repetition score of `100.0/100`. |
| L9 — Cost/reliability | Academic wire logs and hosted ledger reconciled. `LIVE-DEF-07` remains a difference between logical workflow query batches and HTTP attempts. |
| L10 — Benchmark readiness | Four frozen benchmark suites and `false_gap_rate` methodology reviewed read-only. |

## Scientific integrity and defect closure

| Defect | Closure evidence |
|---|---|
| `LIVE-DEF-01` | Finance survey was no longer classified as included in the D0 recheck; the final scoped corpus and v2 excluded the Finance gap. The screening regression retains inclusion for a genuinely aligned clinical paper. |
| `LIVE-DEF-02` | Placeholders stopped producing named themes, gaps and directions. A continuation audit found a leftover placeholder benchmark in finalized v2 prose. The correction excludes sentinel labels from new pattern aggregates and uses the stored structured frequencies when rendering prior patterns in a newly generated report. |
| `LIVE-DEF-03` | The original malformed-title case is covered; v2 repetition improved from `40` to `100`, and PDF size fell from `9,051,137` to `270,716` bytes. A follow-up correction prevents lexical overlap from being labeled a verified RQ answer. |
| `LIVE-DEF-04` | Coverage aggregation caps overly optimistic results when included evidence depth, corpus size or counterevidence retrieval is limited. The current request-level database row and finalized v2 confirm `74.0 / moderate_coverage` versus `79.8 / high_coverage` in v1. The raw Stage D summary's `82.1` was a historical **gap-level** row selected by an unscoped audit query. |
| `LIVE-DEF-08`, `LIVE-DEF-09` | Active-stage budget accounting allowed the paused workflow to resume. The hosted provenance fix retained six matched abstract quotes on cache replay and discarded model-supplied page numbers (six before, zero after). |

The [post-fix replay](../../test-artifacts/live-validation/scientific-samples/post_fix_replay.json) generated and validated a fresh report from an in-memory copy of the persisted campaign data, with successful Markdown and PDF exports (14 PDF pages, 270,150 bytes). RQ1 and RQ3 reported insufficient evidence, while RQ2 surfaced potentially relevant evidence. The finalized v2 exports retained their original hashes. The outcome classifications, exact-approval contract, and original campaign evidence remained available for audit. See [four-defect closure](LIVE_DEFECT_CONSOLIDATED_REPORT.md) and the [defect register](LIVE_DEFECT_REGISTER.md).

## External usage and cost

| Resource | Used | Remaining |
|---|---:|---:|
| Academic HTTP attempts | Stage B `16`, C `23`, D `18`; **`57 / 120`** | 41 in B+C, 22 in D |
| PDF download attempts | `5 / 5` (4 successes, 1 HTTP 403) | 0 |
| Counterevidence queries | `20 / 20` | 0 |
| Groq completion attempts | `4 / 5` (4 successful, 0 retries); historical GET `/models` accounted separately | 1 unused |
| Groq tokens | `2,162` input + `3,052` output = **`5,214 / 25,000`** | 19,786 |
| Groq rolling request rate | Peak `3 / 3` per minute | Within limit |
| Stage D runtime | `362.51 / 600s` conservatively charged (`300s` prior window + `62.51s` L3) | 237.49 s |
| Paid spend | **USD 0.00**, based on Free Plan attestation and paid usage disabled | USD 0.00 |

Groq responses establish usage and model identity; they do not include independent account billing data. The Collaborative and Guided SQLite corpus counts were 12 and 9 with request `max_papers` settings of 6 and 5; these settings did not act as a global deduplicated corpus cap. The campaign guard cap was 15. See the [academic wire logs](../../test-artifacts/live-validation/provider-results/) and [hosted usage ledgers](../../test-artifacts/live-validation/usage-ledgers/).

## Regression evidence

| Check | Final result | Evidence |
|---|---|---|
| Isolated backend regression | 218 passed (232.85s; zero failed or skipped) | [Backend log](../../test-artifacts/live-validation/execution-logs/backend-offline-final.log) |
| Targeted live-defect and synthesis tests | 10 passed, 208 deselected (1.60s) | `backend/tests/test_live_defects_regression.py` and pattern/gap generation tests |
| Vitest | 41 passed across 9 files (9.38s) | [Frontend log](../../test-artifacts/live-validation/execution-logs/frontend-unit-final.log) |
| TypeScript/Vite production build | Passed (3.12s; main JS 485.33 kB, gzip 137.89 kB) | [Build log](../../test-artifacts/live-validation/execution-logs/frontend-build-final.log) |
| Chromium E2E using the final backend | 5 passed (46.3s) | [Playwright log](../../test-artifacts/live-validation/execution-logs/playwright-offline-final.log) |

## Working-tree inventory and remaining limitations

- **Application:** `backend/app/services/assessment/{coverage_service,ranking_and_direction_service}.py`, `extraction/llm_extractor.py`, `graph/normalization_service.py`, `reporting/{export_service,snapshot_and_readiness_service,writing_agent}.py`, `screening/criteria_evaluator.py`, `synthesis/{gap_generator,pattern_analysis_service,theme_service}.py`, and `workflow/budget_manager.py`.
- **Tests, evidence and documentation:** `backend/tests/test_live_defects_regression.py`, `.gitignore`, `docs/live-integration-validation/`, and `test-artifacts/live-validation/` (harness, sanitized ledgers, regression logs, reports and browser evidence).
- **Phase 10 history:** Restored `multigap_recompute_evidence.json` after verifying the diff changed only generated IDs. Preserved changes in `closure_bench_and_mcp_overhead.json` (measured benchmark timings) and `track_ab_comprehensive_summary.json` (performance metrics and three changed fixture gap counts).
- **Git (at campaign commit `9c5690549c32abbe408f114ce1c49328b8ff3aa6`):** Committed 82 files across application fixes, regression suite (`test_live_defects_regression.py`), validation docs, and campaign artifacts, passing GitHub Actions Run `51837401113` (`218` backend, `41` frontend, `5` Playwright). Subsequent Phase 12 closure edits (`REV-L01`–`REV-L07`) are tracked under `docs/phase12-closure/`.
- **Limits:** The sample cannot establish screening recall, semantic correctness of arbitrary LLM edits, broad provider reliability, PostgreSQL behavior or scientific hypothesis validity. Semantic Scholar rate limits, publisher restrictions, and the batch-versus-wire telemetry discrepancy remain documented.
