# Phase 12 — Final Engineering Freeze Manifest (Track 12I)

**Repository:** `An-MCP-based-Research-Literature-Review-System`  
**Branch:** `main`  
**Base HEAD Commit:** `9c5690549c32abbe408f114ce1c49328b8ff3aa6` -> **Committed Phase 12 HEAD:** `5ec6dcc018e037acc48310f8f53f3c89ce78d915` (CI Run `51960397564`)  
**Target State:** Committed Phase 12 Baseline (Reconciled; Extended by Phase 12R Pre-Freeze Closure)

## 1. Frozen Component & Methodology Versions
- **Execution Engine & MCP Protocol:** Phase 10 Persistent Autonomous Worker + `mcp` `stdio`/memory JSON-RPC protocol (`115` registered MCP tools; additive DB migrations in [`database.py`](../../backend/app/services/persistence/database.py)).
- **Resource & Budget Governance:**
  - Active cumulative runtime tracking (`committed_active_runtime_seconds`, `cumulative_duration_ms`, cooperative stage timeout, retry-backoff guard, bounded crash recovery).
  - Dual-layer provider telemetry (`used_provider_queries` logical batches vs `used_provider_http_attempts` + `used_pdf_http_attempts` wire attempts, sanitized per-provider breakdown, `stdio` propagation).
  - Deterministic initial canonical corpus cap (`request.max_papers` for `initial_search`, exempting `counterevidence` & `manual`).
- **Scientific Methodology Versions (Unweakened Defaults):**
  - **Coverage Engine:** `cov-v1.0` ([`COVERAGE_METHODOLOGY_VERSION`](../../backend/app/services/assessment/coverage_service.py))
  - **Gap Assessment Engine:** `p7-v1.0` / `deterministic-phase7-v1.0` / `v1.0-gap-assess` ([`gap_assessment_engine.py`](../../backend/app/services/assessment/gap_assessment_engine.py))
  - **Phase 9 Frozen Corpora:** `v1.0-frozen` (`ds-cs-ai-graphs`, `ds-health-clinical-nlp`, `ds-climate-remote-sensing`, `ds-se-program-repair`)
  - **Experiment Runner Reproducibility:** `reproducibility_manifest` snapshot (`random_seed`, `methodology_versions`, `dataset_versions`, `python_version`) + deterministic RNG seeding.
- **Evidence Provenance Rules:** Strict verbatim quote verification & page/section validation in both `abstract_only` (`page_number=None`) and `full_text` (PDF page reconciliation / invalid-page stripping) scopes ([`llm_extractor.py`](../../backend/app/services/extraction/llm_extractor.py)).

## 2. Modified & Added Files Inventory (Committed in `5ec6dcc018e037acc48310f8f53f3c89ce78d915`)
- **Modified Backend Source (`24` files):**
  - `backend/app/api/routes/search.py`
  - `backend/app/models/workflow.py`, `workflow_budget.py`
  - `backend/app/schemas/research.py`, `search.py`, `workflow.py`
  - `backend/app/services/assessment/coverage_service.py`
  - `backend/app/services/counterevidence/counterevidence_orchestrator.py`, `retrieval_service.py`
  - `backend/app/services/document/downloader.py`
  - `backend/app/services/evaluation/experiment_runner.py`
  - `backend/app/services/extraction/llm_extractor.py`
  - `backend/app/services/literature/search_service.py`
  - `backend/app/services/persistence/database.py`, `workflow_repository.py`
  - `backend/app/services/providers/arxiv_provider.py`, `base_provider.py`, `crossref_provider.py`, `openalex_provider.py`, `semantic_scholar_provider.py`
  - `backend/app/services/workflow/adapters/scientific_pipeline_adapter.py`
  - `backend/app/services/workflow/budget_manager.py`, `recovery_manager.py`, `workflow_worker.py`
- **Reconciled Live-Validation Docs (`2` files, `REV-L07`):**
  - `docs/live-integration-validation/FINAL_LIVE_VALIDATION_REPORT.md`
  - `docs/live-integration-validation/LIVE_VALIDATION_PROGRESS.md`
- **Preserved Pre-Existing Working-Tree Diffs (`2` files):**
  - `test-artifacts/phase10/test-results/closure_bench_and_mcp_overhead.json`
  - `test-artifacts/phase10/test-results/track_ab_comprehensive_summary.json`
- **New Phase 12 Test Suites (`6` files):**
  - `backend/tests/test_phase12_runtime_budget.py`
  - `backend/tests/test_phase12_provider_http_accounting.py`
  - `backend/tests/test_phase12_corpus_control.py`
  - `backend/tests/test_phase12_coverage_boundaries.py`
  - `backend/tests/test_phase12_screening_and_provenance.py`
  - `backend/tests/test_phase12_experimental_controls.py`
- **New Phase 12 Closure Documentation (`docs/phase12-closure/`, `14` reports).**

## 3. Freeze Rules Going Forward
1. No feature additions, UI redesigns, provider swaps, or threshold relaxations without creating a distinct methodology version branch.
2. Live LLM comparative experiments require explicit API authorization, budget approval, and quota confirmation (`LLM_ALLOW_PAID_USAGE=false` unless explicitly authorized).
3. All offline CI checks must continue executing via isolated temp storage (`backend/tests/run_offline.py` and `frontend/e2e/run_e2e.py`).
