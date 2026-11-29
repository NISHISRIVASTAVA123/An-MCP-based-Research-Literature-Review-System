# Phase 9 MCP Tools Reference (`18` New Tools / `96` System Total)

Registered on `mcp_server` (`backend/app/services/mcp/server.py`), implemented in `backend/app/services/mcp/tools.py`, and exposed via `/api/mcp/tools` (`backend/app/api/routes/mcp_routes.py`).

| # | Tool Name | Purpose |
|---|---|---|
| 79 | `create_benchmark_dataset` | Registers a frozen benchmark dataset for Phase 9 evaluation |
| 80 | `validate_benchmark_dataset` | Validates dataset schema, freeze status & annotations |
| 81 | `create_experiment` | Creates a reproducible experiment specification |
| 82 | `run_benchmark_experiment` | Executes baselines, ablations, statistics & calibration |
| 83 | `run_baseline_evaluation` | Runs `full_framework` vs Baselines B, C, D comparison |
| 84 | `run_ablation_study` | Runs controlled ablations (`no_counterevidence`, `no_claim_verification`, `no_coverage_gates`, `no_evidence_graph`) |
| 85 | `evaluate_literature_discovery` | Evaluates Phase 1 discovery coverage & citation metrics |
| 86 | `evaluate_evidence_extraction` | Evaluates Phase 2 extraction & passage grounding |
| 87 | `evaluate_evidence_graph` | Evaluates Phase 3 graph connectivity & provenance grounding |
| 88 | `evaluate_counterevidence_retrieval` | Evaluates Phase 5 counterevidence precision/recall & safety |
| 89 | `evaluate_claim_verification` | Evaluates Phase 6 atomic claim verification accuracy |
| 90 | `evaluate_research_gap_assessment` | Evaluates Phase 7 gap accuracy, Macro-F1, False Gap Rate, nDCG & ECE |
| 91 | `evaluate_research_report` | Evaluates Phase 8 report grounding, citation precision & unsupported claim rate |
| 92 | `compare_experiments` | Compares stored `EvaluationResult` rows across experiment IDs |
| 93 | `perform_statistical_analysis` | Executes NumPy bootstrap CIs, Cohen's `d` & paired permutation test |
| 94 | `benchmark_mcp_orchestration` | Measures `mcp_server` catalog discovery, wrapper overhead & error recovery |
| 95 | `get_experiment_status` | Returns experiment execution status, stage, runs count & known limitations |
| 96 | `get_experiment_results` | Returns full metrics, statistics, calibration bins & comparison reports |
