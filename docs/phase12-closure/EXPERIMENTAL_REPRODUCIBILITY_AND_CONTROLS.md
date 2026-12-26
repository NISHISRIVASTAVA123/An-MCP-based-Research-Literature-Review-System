# Phase 12 — Experimental Reproducibility & Controls Report (Track 12H)

**Primary Modules:**
- [`experiment_runner.py`](../../backend/app/services/evaluation/experiment_runner.py)
- [`baselines_and_ablations.py`](../../backend/app/services/evaluation/baselines_and_ablations.py)
- [`dataset_service.py`](../../backend/app/services/evaluation/dataset_service.py)
- [`metrics_service.py`](../../backend/app/services/evaluation/metrics_service.py)
- [`test_phase12_experimental_controls.py`](../../backend/tests/test_phase12_experimental_controls.py)

## 1. Benchmark Isolation & Label Leakage Audit
- `BenchmarkDatasetService.ensure_default_benchmarks()` seeds four domain-diverse frozen benchmark suites (`ds-cs-ai-graphs`, `ds-health-clinical-nlp`, `ds-climate-remote-sensing`, `ds-se-program-repair`), all explicitly tagged `version="v1.0-frozen"` and `dataset_source="curated_evaluation_corpus"`.
- `BaselineAndAblationRunner.execute_configuration()` executes every baseline, ablation, and full-framework configuration inside an ephemeral `sqlite:///:memory:` `StaticPool` database, ensuring benchmark evaluation never reads from or writes to user `research_requests`.
- `_materialize_corpus()` seeds only corpus papers, candidate gaps, and upstream structures while strictly separating `BenchmarkAnnotation` ground-truth expectations (`y_true`, `expected_is_gap`, `expected_rank`) from materialized inputs.

## 2. Reproducibility Controls Added in Phase 12
1. **`reproducibility_manifest` Snapshot (`experiment_runner.py:create_experiment`):**
   - Automatically records `random_seed`, frozen `dataset_versions`, `methodology_versions` (`coverage: cov-v1.0`, `gap_assessment: p7-v1.0`), and `python_version` inside `Experiment.system_configuration["reproducibility_manifest"]`.
2. **Deterministic Seed Application (`experiment_runner.py:run_experiment`):**
   - Seeds Python `random.seed(seed_val)` and `numpy.random.seed(seed_val)` at the start of `run_experiment` so statistical resampling/ordering stays bitwise reproducible for identical `random_seed` and frozen datasets.
3. **`false_gap_rate` vs False Discovery Proportion (FDP) Clarification (`metrics_service.py`):**
   - `MetricsService.false_gap_rate` strictly computes **False Positive Rate among True Non-Gaps** (`FP / (FP + TN)`): denominator = `[i for i, flag in enumerate(expected_is_gap) if not flag]`, numerator = predictions in `{"strong_research_opportunity", "promising_requires_further_investigation"}`. Preserved without redefinition.

## 3. Fair Comparison Controls & Explicit Limitations
- Comparative deterministic baselines (`baseline_d_summary`, `baseline_b_single_pass`, `baseline_c_sequential`) and controlled component ablations (`ablation_no_counterevidence`, `ablation_no_claim_verification`, `ablation_no_coverage_gates`, `ablation_no_evidence_graph`, etc.) run against identical frozen corpora.
- **Explicit Limitation:** `full_framework` evaluation on frozen curated datasets tests controlled gap classification and evidence grounding mechanics, not open-world live literature discovery. Live external LLM baselines are isolated behind explicit authorization & quota controls (`ConfirmFreeTier` + `ConfirmDataSharing` + `RequestQuotaManager`).
