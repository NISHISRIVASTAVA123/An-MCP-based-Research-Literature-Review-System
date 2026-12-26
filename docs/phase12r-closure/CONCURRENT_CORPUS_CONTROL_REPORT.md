# Phase 12R Stage E — Concurrent Canonical Corpus Control & Enforcement Audit (`P12-R05`)

**Status:** `FIXED_AND_VERIFIED`  
**Verification Runs:**
- `pytest -c pytest.ini backend/tests/test_phase12r_concurrent_corpus.py backend/tests/test_phase12_corpus_control.py backend/tests/test_normalization_and_deduplication.py -q --tb=short -r s` -> **9 passed in 5.53s**
- `test_p12_r05_experiment_corpus_cap_enforcement_and_manifest_cross_db_determinism` in Stage F -> **passed**

---

## 1. Root Cause Confirmed (`P12-R05`)

1. **Non-Atomic Canonical Cap Check Under Concurrent Persistence:**
   - Previously, `LiteratureSearchService.execute_search()` (`backend/app/services/literature/search_service.py`) executed `SELECT` over `Paper`, computed `existing_initial_count` and `remaining_slots`, sliced `genuinely_new[:remaining_slots]`, called `PaperRepository.save_normalized_papers()`, and wrote `SearchExecution` without holding a serialized DB write lock across the read-check-insert window. Under concurrent sessions or OS worker processes racing on the last remaining `initial_search` slot, both sessions observed the pre-commit count and each inserted papers beyond `request.max_papers`.
   - Furthermore, closing any prior read-only SQLite WAL snapshot prior to acquiring a write lock is necessary so concurrent sessions wait cleanly on `PRAGMA busy_timeout=5000` instead of failing immediately with `SQLITE_BUSY_SNAPSHOT`.
2. **Auditability of `enforce_global_canonical_cap`:**
   - Standalone `execute_search()` previously omitted `enforce_global_canonical_cap` from persisted `SearchExecution` audit records and workflow stage summaries, and `ExperimentRunner` did not explicitly reject attempts to disable `enforce_global_canonical_cap` in `fixed_corpus` or corpus-limited experimental configurations.

---

## 2. Implemented Corrections

| Component | File & Location | Change |
|---|---|---|
| Additive SearchExecution Flag | `backend/app/models/search_execution.py`, `backend/app/services/persistence/database.py`, `backend/app/schemas/search.py`, `backend/app/services/persistence/repositories.py` | Added `SearchExecution.enforce_global_canonical_cap` (`Boolean`, default `True`, additive migration `_ADDITIVE_COLUMNS`) and propagated it to `SearchExecutionRepository.create()` and `SearchExecutionSummary` while preserving backward compatibility. |
| Atomic Corpus Serialization | `backend/app/services/literature/search_service.py` | Kept parallel provider retrieval + normalization + within-batch deduplication completely outside DB locks; cleanly dropped clean read-only WAL snapshots before entering `with project_mutation(db, request_id=req_id) as unit:` (`UPDATE research_requests ...` write-first SQLite `RESERVED` lock); re-queried `ResearchRequest` and `Paper` inside the write lock, computed `remaining_slots`, persisted via `PaperRepository(unit)` + `SearchExecutionRepository(unit)`, counted `canonical_initial_papers_count` directly in SQL, logged an explicit warning when `enforce_global_canonical_cap=False`, and surfaced `"enforce_global_canonical_cap"` in the result payload and `scientific_pipeline_adapter.py`. |
| Experiment-Level Cap Guard | `backend/app/services/evaluation/experiment_runner.py` | Explicitly recorded `"enforce_global_canonical_cap"` in `Experiment.system_configuration` and `reproducibility_manifest`; rejected creating or running controlled experiments with `enforce_global_canonical_cap=False` whenever `evaluation_mode == "fixed_corpus"` or `max_papers` / `global_initial_corpus_cap` is declared. |

---

## 3. Verified Scenarios

1. Two concurrent threads synchronized via `threading.Barrier` racing on the final `initial_search` slot (`max_papers=3`, 2 pre-seeded): serialize cleanly, save exactly `1` new paper, cap `3` surplus candidates across both calls, leave `manual` paper exempt (`4` total rows, `3` `initial_search`), and record `enforce_global_canonical_cap=True` on both `SearchExecution` rows.
2. Two real OS processes (`subprocess.Popen`) synchronized via filesystem barrier against the same SQLite DB racing on 1 remaining slot: serialize cleanly (`saved` sum `1`, `capped` sum `1`, final DB `initial_search` count `3`).
3. Standalone `execute_search(..., enforce_global_canonical_cap=False)` remains supported for backward compatibility, persists `enforce_global_canonical_cap=False` in `SearchExecution`, and logs an explicit warning.
4. Controlled experiments reject silently disabling `enforce_global_canonical_cap` both at `create_experiment()` and `run_experiment()` time.
