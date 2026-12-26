# Phase 12R Stage F — Experimental Reproducibility Manifest & Seed=0 Integrity (`P12-R06`, `P12-R07`)

**Status:** `FIXED_AND_VERIFIED`  
**Verification Run:** `pytest -c pytest.ini backend/tests/test_phase12r_experimental_reproducibility.py backend/tests/test_phase12_experimental_controls.py backend/tests/test_phase9_evaluation.py backend/tests/test_phase9_metric_explorer.py -q --tb=short -r s` -> **15 passed in 148.29s** (`LLM_ENABLED=false`, offline proxy blackhole).

---

## 1. Confirmed Defects

1. **`P12-R07` — Falsy Coercion of `random_seed=0`:**
   - `ExperimentRunner.run_experiment()` (`backend/app/services/evaluation/experiment_runner.py`) previously evaluated `seed_val = int(exp.random_seed or 42)`, silently turning valid `random_seed=0` into `42` while storing `0` in metadata.
2. **`P12-R06` — Incomplete Manifest & Silent Incompatible Resumption:**
   - The pre-Phase-12R `reproducibility_manifest` lacked canonical content SHA-256 checksums for frozen dataset payloads, separate ground-truth annotation digests, methodology/prompt versions, sanitized model configuration digests, Git commit / dirty-tree / backend service source tree digests, resource budgets vs observed usage, and resume tamper validation. Running or resuming an experiment whose dataset, reference annotations, seed, methodology version, config, or backend code had changed previously proceeded without failing or flagging the incompatibility.

---

## 2. Implemented Architecture (`backend/app/services/evaluation/reproducibility.py`, `experiment_runner.py`, `statistics_service.py`)

- **Seed `0` Preservation & Honest RNG Isolation:**
  - Replaced truthiness coercion with explicit `None` checks (`42 if exp.random_seed is None else int(exp.random_seed)`) across `ExperimentRunner.create_experiment()`, `run_experiment()`, summary outputs, Markdown reports, and `StatisticalAnalysisService` (`np.random.default_rng(norm_seed)`).
  - Documented exact `rng_isolation_note` boundaries: sequential single-threaded RNG seeding plus per-test isolated NumPy generators guarantees offline deterministic behavior, without overclaiming bitwise reproducibility across concurrent runs or hosted external LLM inference.
- **Canonical Determinism & Ground-Truth Isolation:**
  - `canonical_sha256()`, `compute_dataset_corpus_sha256()`, and `compute_annotations_reference_sha256()` serialize deterministic JSON keys while excluding volatile `created_at` timestamps and generated annotation UUIDs.
  - Reference annotation digests are computed independently and never pass into `BenchmarkInputBuilder` (verified via regression check that `expected_label` / `expected_metadata` never enter prompt/model inputs).
- **Source & Git Dirty-Tree Integrity:**
  - `capture_code_identity()` records `git_commit`, `git_branch`, `git_is_dirty`, and `source_tree_sha256` across `backend/app/services/**/*.py`, so modified uncommitted service code alters `source_tree_sha256` explicitly even when `git_commit` points to the base commit.
- **Immutable Spec vs Execution Observations & Exports:**
  - Initial `config_digest` covers immutable specification fields only (never overwritten by execution); `observed_usage` starts as `"pending_execution"` and records execution duration, offline `"not_applicable_offline"` / live token counts, API request/retry counts, and `"0.00_offline"` / `"unknown_unverified"` cost cleanly upon completion or quota pause.
  - `reproducibility_manifest`, `random_seed`, and `enforce_global_canonical_cap` surface cleanly in `statistical_summary`, JSON exports, and Markdown reports without leaking API keys.
- **Fail-Closed Resume Validation (with Legacy Compatibility):**
  - `validate_resume_compatibility()` validates `random_seed`, `enforce_global_canonical_cap`, `evaluation_mode`, `execution_profile`, `selected_configurations`, `repetitions`, `model_configuration_digest`, `dataset_versions`, `dataset_corpus_sha256`, `annotation_reference_sha256`, `methodology_versions`, and `source_tree_sha256`, raising `ValueError` on any mismatch while preserving backward compatibility via `"legacy_manifest_without_checksums"` for pre-Phase-12R DB rows.
