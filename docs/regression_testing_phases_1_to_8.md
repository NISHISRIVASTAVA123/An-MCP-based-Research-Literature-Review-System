# Full Phases 1–9 Regression Testing Report

## 1. Quiet Mode Suite Execution
- **Command**: `backend/env/Scripts/pytest.exe backend/tests/ -q --tb=line`
- **Final Result**: **`114 passed, 0 failed, 0 skipped`** in `91.38s (0:01:31)`.
- **Warnings**: `12` pre-existing PydanticDeprecatedSince20 warnings (`7` in `backend/app/schemas/counterevidence.py`, `5` `.from_orm()` calls in `backend/app/api/routes/counterevidence_routes.py`). Zero new warnings introduced by Phase 9.

## 2. Suite Breakdown Across Phases 1–9
- **Phases 1–4**: `62` tests passing (`test_api_endpoints.py`, `test_research_input.py`, `test_strategy_generation.py`, `test_normalization_and_deduplication.py`, `test_providers.py`, `test_screening.py`, `test_pdf_processing.py`, `test_phase2_api_endpoints.py`, `test_evidence_extraction.py`, `test_entity_normalization.py`, `test_graph_construction.py`, `test_graph_queries.py`, `test_graph_api.py`, `test_comparison_matrix_and_themes.py`, `test_pattern_analysis_and_gap_generation.py`, `test_synthesis_data_and_retrieval.py`, `test_synthesis_api_and_mcp.py`)
- **Phase 5 (`test_counterevidence.py`)**: `5` tests passing
- **Phase 6 (`test_claim_verification.py`)**: `7` tests passing
- **Phase 7 (`test_gap_assessment.py`)**: `17` tests passing
- **Phase 8 (`test_report_generation.py`)**: `16` tests passing
- **Phase 9 (`test_phase9_evaluation.py`)**: `7` tests passing

## 3. Compatibility & Non-Destructive Preservation Verification
- Updated `test_report_generation.py` tool catalog assertion (`>= 78`) alongside `test_phase9_evaluation.py` (`>= 96`) so downstream phase additions remain cleanly backward-compatible.
- Live database preservation check on root `literature_review.db`: `18` tables, `16` `ResearchRequest` rows, and `40` `Paper` rows confirmed completely unaltered.
