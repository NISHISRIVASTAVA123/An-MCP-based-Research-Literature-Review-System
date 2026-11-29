# Phase 9 REST API Documentation

All endpoints are mounted under `/api/evaluation` in `backend/app/api/routes/evaluation_routes.py`.

## 1. Benchmark Datasets & Annotations
- `GET /api/evaluation/datasets` — List benchmark datasets (auto-initializes the 4-domain frozen suite on first call).
- `POST /api/evaluation/datasets` — Register a custom frozen `BenchmarkDataset`.
- `POST /api/evaluation/datasets/snapshot/{request_id}` — Create a leakage-isolated frozen dataset snapshot from an existing `ResearchRequest`.
- `GET /api/evaluation/datasets/{dataset_id}/validate` — Validate dataset schema, freeze flag, and minimum annotations.
- `POST /api/evaluation/datasets/{dataset_id}/annotations` — Add ground-truth `BenchmarkAnnotation`.
- `GET /api/evaluation/datasets/{dataset_id}/annotations` — List reference annotations for a dataset.

## 2. Metric Registry & Experiments
- `GET /api/evaluation/metrics/registry` — Return `METRIC_REGISTRY` mathematical definitions and `HUMAN_EVAL_DIMENSIONS`.
- `POST /api/evaluation/experiments` — Create a reproducible `Experiment`.
- `POST /api/evaluation/experiments/{experiment_id}/run` — Execute `full_framework`, configured baselines (`B`, `C`, `D`), controlled ablations, calibration bins, and statistics.
- `POST /api/evaluation/experiments/{experiment_id}/cancel` — Cancel an experiment safely while preserving completed runs.
- `GET /api/evaluation/experiments` — List stored experiments (`limit`, `offset`).
- `GET /api/evaluation/experiments/{experiment_id}` — Retrieve full experiment runs, `EvaluationResult` records, and `Phase9ComparisonReport` entries.
- `GET /api/evaluation/experiments/{experiment_id}/export?format=json|csv|markdown|pdf` — Download formatted evaluation bundle with proper MIME type and `Content-Disposition`.

## 3. MCP Architecture, Robustness & Human Evaluation
- `POST /api/evaluation/mcp-benchmark` — Benchmark registered `FastMCP` tool catalog discovery, 10-iteration wrapper overhead (`ms`), and structured error recovery.
- `POST /api/evaluation/robustness-stress` — Execute fail-closed stress scenarios (empty corpus, provider/PDF failure, invalid citations/exports).
- `POST /api/evaluation/human-evaluations` — Submit blinded 1–5 human rubric scores across 10 dimensions.
- `GET /api/evaluation/human-evaluations/summary` — Compute Cohen's/Fleiss' Kappa inter-rater reliability (or report `pending_human_annotation` when unpopulated).
