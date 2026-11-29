# Phase 9 Testing Report

## 1. Execution Summary
- **Command**: `backend/env/Scripts/pytest.exe backend/tests/test_phase9_evaluation.py -q --tb=line`
- **Outcome**: **`7 passed, 0 failed, 0 skipped`** (`7 warnings` from pre-existing Pydantic v2 class-config deprecations in `backend/app/schemas/counterevidence.py`) in `38.25s`.
- **Frontend Production Build**: `cd frontend; cmd /c "npm run build"` -> **`✓ 1609 modules transformed.`, `✓ built in 3.73s`**, zero TypeScript or Vite bundling errors.
- **Live End-to-End Harness**: `backend/env/Scripts/python.exe backend/scripts/phase9_live_test.py` -> exited `0`, generating verified outputs in [`reports/phase9_observed_results.json`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/reports/phase9_observed_results.json) and validating additive migration of a cloned live DB (`62` tables total; `16` requests, `40` papers preserved).

## 2. Phase 9 Automated Test Coverage (`backend/tests/test_phase9_evaluation.py`)
1. `test_metrics_calibration_and_statistical_suite`: Verifies Precision@K, Recall@K, MRR, nDCG@K, classification Accuracy/Macro-F1, False Gap Rate, Brier Score/ECE calibration, Cohen's kappa, Fleiss' kappa, bootstrap CI descriptive stats, and exact binomial McNemar's test (`low_power_warning` enforcement).
2. `test_four_domain_benchmarks_and_snapshot_isolation`: Verifies seeding and schema/freeze validation of all 4 curated domains (`CS/AI`, `Healthcare`, `Climate`, `Software Engineering`) and non-destructive live project snapshotting.
3. `test_comparative_baselines_and_controlled_ablations`: Verifies `full_framework` achieves `gap_accuracy >= 0.75`, strictly lower `false_gap_rate` (`0.0`) than `baseline_d_summary`, `ablation_no_counterevidence`, and `ablation_no_coverage_gates`, and `1.0` grounding/citation precision.
4. `test_mcp_orchestration_overhead_and_robustness_suite`: Verifies `>= 96` registered MCP tools, structured JSON error recovery, and `3/3` (`1.0`) pass rate across the stress-testing suite.
5. `test_human_evaluation_unfabricated_and_inter_rater_kappa`: Verifies empty human state returns `pending_human_annotation` (`cohens_kappa = null`) and computes exact agreement (`1.0`) after blinded reviewer submissions.
6. `test_rest_api_workflow_and_all_four_exports`: Verifies dataset listing, metric registry, experiment creation/execution, and `json`, `csv`, `markdown`, and validated `pymupdf` `pdf` exports.
7. `test_all_18_phase9_mcp_tools_and_96_catalog_count`: Verifies all 18 Phase 9 MCP tools (`create_benchmark_dataset` through `get_experiment_results`) are exposed in `/api/mcp/tools` (`>= 96` tools total).
