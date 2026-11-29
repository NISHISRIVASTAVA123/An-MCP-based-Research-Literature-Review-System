# Experiment Execution Guide (Phase 9)

## 1. Automated Live Benchmark Suite
Run the standalone end-to-end benchmark harness without touching `backend/literature_review.db`:
```powershell
backend/env/Scripts/python.exe backend/scripts/phase9_live_test.py
```
Outputs verified structured telemetry to `reports/phase9_observed_results.json` and tests a cloned temporary copy of `backend/literature_review.db` for schema migration integrity (`62` tables total).

## 2. REST API Workflow
1. Ensure backend server is running (`uvicorn backend.app.main:app`).
2. Seed/inspect frozen benchmarks: `GET /api/evaluation/datasets`.
3. Create reproducible experiment: `POST /api/evaluation/experiments` (`repetitions=3`, `random_seed=42`).
4. Execute comparative baselines + ablations: `POST /api/evaluation/experiments/{id}/run`.
5. Run MCP & stress audits: `POST /api/evaluation/mcp-benchmark` and `POST /api/evaluation/robustness-stress`.
6. Export publication bundles: `GET /api/evaluation/experiments/{id}/export?format=json|csv|markdown|pdf`.

## 3. Automated Test Suite (Quiet Mode)
```powershell
backend/env/Scripts/pytest.exe backend/tests/test_phase9_evaluation.py -q --tb=line
backend/env/Scripts/pytest.exe backend/tests/ -q --tb=line
```
