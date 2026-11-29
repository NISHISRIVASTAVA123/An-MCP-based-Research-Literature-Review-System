# Regression Testing Report — Phases 1 to 6

**Full Regression Command (Quiet Mode)**:
```powershell
backend/env/Scripts/pytest.exe backend/tests/ -q --tb=line
```
**Observed Output**:
```text
74 passed, 12 warnings in 10.27s
```

## Phase-by-Phase Test Breakdown

| Phase | Test Status | Passed | Failed | Skipped |
|---|---|---:|---:|---:|
| Phase 1 | Passed (`test_research_input.py`, `test_strategy_generation.py`, `test_normalization_and_deduplication.py`, `test_providers.py`, `test_api_endpoints.py`) | 24 | 0 | 0 |
| Phase 2 | Passed (`test_screening.py`, `test_pdf_processing.py`, `test_evidence_extraction.py`, `test_phase2_api_endpoints.py`) | 18 | 0 | 0 |
| Phase 3 | Passed (`test_entity_normalization.py`, `test_graph_construction.py`, `test_graph_queries.py`, `test_graph_api.py`) | 11 | 0 | 0 |
| Phase 4 | Passed (`test_synthesis_data_and_retrieval.py`, `test_comparison_matrix_and_themes.py`, `test_pattern_analysis_and_gap_generation.py`, `test_synthesis_api_and_mcp.py`) | 9 | 0 | 0 |
| Phase 5 | Passed (`test_counterevidence.py`) | 5 | 0 | 0 |
| Phase 6 | Passed (`test_claim_verification.py`) | 7 | 0 | 0 |
| **Total** | **19 Active Test Modules** | **74** | **0** | **0** |

## Frontend Type-Check & Build Verification

```powershell
cd frontend; cmd /c "npm run build"
```
- Result: Exit code `0`, `tsc && vite build` transformed 1,606 modules cleanly (`dist/assets/index-D8JveGrc.js` 485.21 kB in 3.37s).
