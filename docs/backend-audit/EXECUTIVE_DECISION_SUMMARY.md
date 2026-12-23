# Executive Decision Summary & Proposed Implementation Roadmap

## 1. Direct Answers to All 18 Readiness Questions (`Section 42`)

1. **Genuine autonomous agent at individual level?** **No (`Level 0–1`).** `*Agent` classes execute deterministic code or single-shot optional LLM calls with rule fallbacks—zero iterative tool selection or agent reasoning loops.
2. **Autonomous at complete workflow level?** **No (`Level 1`).** Zero cross-phase transitions exist across Phases 1–8.
3. **Does a central orchestrator already exist?** **No (`NOT IMPLEMENTED`).**
4. **Does partial orchestration exist?** **Yes (`VERIFIED IN SOURCE`).** `SynthesisOrchestrator` (P4), `CounterevidenceOrchestrator` (P5), `ClaimVerificationOrchestrator` (P6), `GapAssessmentOrchestrator` (P7), `ReportOrchestrator` (P8), and Phase 9 `ExperimentRunner` coordinate operations strictly *within* single phases.
5. **Does the frontend unnecessarily require manual clicks?** **Partly UI, mainly Backend.** Only Step 1->2 (`create -> strategy`) auto-chains in `App.tsx`; Steps 3–11 require explicit user clicks because the backend has no end-to-end workflow endpoint—and only ~3 human checkpoints (`Initial Input`, optional `Strategy/Need-Review`, and mandatory `Report Finalization`) are scientifically warranted.
6. **Can existing backend services be chained safely?** **Mostly yes, after 3 targeted fixes:** fix Phase 2 `get_passages_by_paper` missing `evidence_record_id` filter, make Phase 5 claim/query/evidence inserts idempotent, and enable SQLite WAL + unified quota accounting.
7. **Can research continue after the browser closes?** **No.** All Phases 1–8 execute synchronously inside HTTP request handlers (`asyncio.gather` / sync threadpool).
8. **Can research recover after a backend restart?** **No** (except Phase 9's benchmark-specific `LiveLLMPrediction` table + manual `/resume`). Crashed Phases 1–8 runs stay stuck in `"running"` / `"identifying_themes"` indefinitely.
9. **Can failed operations resume without duplicate work?** **Phases 3, 6, 7, 8: largely yes (sequentially); Phases 2 & 5: No** — both duplicate rows on retry today (`VERIFIED IN SOURCE`).
10. **Are existing HITL gates compatible with autonomous execution?** **Yes (`VERIFIED IN SOURCE`).** Overrides are non-destructive; autonomous draft mode can generate validated drafts up to strict `POST /reports/{id}/finalize` human sign-off.
11. **Is Phase 9 orchestration reusable?** **Conceptually only.** `ExperimentRunner` is tightly bound to `BenchmarkDataset`/`Experiment`/ephemeral `:memory:` DBs (and has volatile RAM RPM counters + duplicate `ExperimentRun` on live resume).
12. **Are database changes necessary?** **Yes — minimal additive changes:** add `workflow_runs`, `workflow_steps`, `workflow_events`, persistent SQLite quota table, and enable `PRAGMA journal_mode=WAL` + `foreign_keys=ON`.
13. **Are external workers or brokers (`Celery`/`Redis`) necessary?** **No.** An in-process FastAPI background worker / `ThreadPoolExecutor` + SQLite WAL suffices safely for single-node local/academic usage without Windows deployment complexity.
14. **Is SQLite sufficient?** **Yes**, once `PRAGMA journal_mode=WAL` replaces default `DELETE` mode and concurrent background writes are serialized/bounded (`1–2` worker threads).
15. **Achievable without paid infrastructure?** **Yes.** Deterministic Phases 1–8 + open academic APIs + SQLite + Python worker cost `$0` infrastructure.
16. **Should orchestration precede UI redesign?** **Recommended coordination:** Stage 0 UI bugfixes (`Rules-of-Hooks`, CSS contrast, tokens) can start immediately, while Homepage mode toggles and Activity Panel UI should wait for or co-design around the `WorkflowRun` REST contract (`Section 37`).
17. **Minimum viable architectural improvement?** **Option C:** 3 additive SQLite workflow tables + WAL mode + in-process background `WorkflowExecutor` + fix Phase 2/5 idempotency + `/workflows` status/control APIs.
18. **Recommended implementation approach?** Incremental 6-milestone rollout strictly preserving Phases 1–9 scientific engines & Phase 9 benchmark isolation.

---

## 2. Proposed Implementation Roadmap *(Planning Only — Complexity & Risks)*

| Milestone | Scope | Relative Complexity | Key Dependencies & Risks |
|---|---|---|---|
| **M1 — Execution Foundations** | Enable SQLite WAL/FKs; fix P2 passage leak, P5 duplicate inserts, `db.refresh` cancel bugs, upload stream check; move `QuotaManager` counters to SQLite | **Medium** | Low regression risk if tested against existing 143 tests |
| **M2 — Workflow Engine (`Option C`)** | Add `workflow_runs`, `workflow_steps`, `workflow_events` tables; implement background `WorkflowExecutor` adapter chaining P1 -> P8; enforce single active run per request | **Medium–High** | SQLite write contention if parallel steps aren't serialized cleanly via session scope |
| **M3 — Resilience & Recovery** | Add bounded provider retries (`settings.MAX_RETRIES`), unique step `idempotency_key` checkpoints, cooperative pause/cancel, boot-time crash recovery | **Medium** | Preventing duplicate LLM calls on mid-step retries |
| **M4 — Scientific Oversight & Budget** | `approval_policy` (`auto_draft`, `review_strategy`, `strict_checkpoints`), strict P8 `finalize` human sign-off preservation, unified token/call caps across optional P2/P6/P7/P8 LLMs | **Low–Med** | Keeping scientific non-compensatory gates untouched |
| **M5 — Observability & APIs** | Expose `POST /requests/{id}/workflows`, `GET /workflows/{id}`, `/pause|resume|cancel|retry-step|approve-checkpoint`, discrete event feed | **Low** | Zero fabricated percentage bars! |
| **M6 — Autonomous Verification** | Real E2E Phases 1–8 workflow test (offline deterministic), failure-injection retry tests, restart/resume tests, concurrency/cancel tests | **Medium** | Maintaining zero external API reliance in `pytest` |

---

## 3. Evidence-Backed Final Recommendation

**Final Verdict: `C. Existing backend requires a persistent workflow orchestration layer.`**

Frontend-only orchestration (`A`) breaks on browser close/refresh and HTTP timeouts; a single synchronous backend endpoint (`B`) fails long-running PDF/Counterevidence latency budgets and offers zero pause/resume or restart survival; external Celery/Redis/Temporal stacks (`D/E`) add unnecessary operational bloat for SQLite academic deployments; and generalizing Phase 9 (`F`) couples production research to benchmark fixtures. **Option C** reuses nearly 100% of verified Phases 1–8 scientific engines while closing every persistence, recovery, budget, and idempotency gap cleanly.
