# Full System Regression Testing Report (Phases 1–7 Baseline)

## 1. Execution Command (Quiet Mode)
```powershell
backend/env/Scripts/pytest.exe backend/tests/ -q --tb=line
```

## 2. Verified Suite Results
- **Total Tests**: **91 passed, 0 failed** in `23.47s`
- **Warnings**: `12` pre-existing Pydantic v2 class-based `Config` / `.from_orm` deprecation warnings strictly inside Phase 5 files (`backend/app/schemas/counterevidence.py` and `backend/app/api/routes/counterevidence_routes.py`). Zero warnings originating from Phase 7 code.
- **Database Isolation**: Executed against transient `test_literature_review.db` via `conftest.py` fixtures; production `literature_review.db` remained unmodified.

---

## 3. Per-Phase Test Count Breakdown

| Phase | Test Modules | Tests Count | Status |
|---|---|---|---|
| **Phase 1** (Input, Strategy, Providers, Deduplication, Core APIs) | `test_research_input.py`, `test_strategy_generation.py`, `test_providers.py`, `test_normalization_and_deduplication.py`, `test_api_endpoints.py` | **24** | Passing (`100%`) |
| **Phase 2** (Screening & Structured Evidence Extraction) | `test_screening.py`, `test_evidence_extraction.py` + screening/extraction API coverage | **18** | Passing (`100%`) |
| **Phase 3** (Entity Normalization, Evidence Graph & Queries) | `test_entity_normalization.py`, `test_graph_construction.py`, `test_graph_queries.py`, `test_graph_api.py` | **11** | Passing (`100%`) |
| **Phase 4** (Comparison Matrix, Themes, Trends, Candidate Gaps) | `test_synthesis_data_and_retrieval.py`, `test_comparison_matrix_and_themes.py`, `test_pattern_analysis.py`, `test_gap_generation_and_review.py`, `test_synthesis_api_and_mcp.py` | **9** | Passing (`100%`) |
| **Phase 5** (Counterevidence Retrieval & Traceability) | `test_counterevidence.py` | **5** | Passing (`100%`) |
| **Phase 6** (Evidence-Graph Claim Verification & Contradictions) | `test_claim_verification.py` | **7** | Passing (`100%`) |
| **Phase 7** (Coverage-Aware Assessment, Residual Gaps & Ranking) | `test_gap_assessment.py` | **17** | Passing (`100%`) |
| **TOTAL** | **All Test Modules** | **91** | **91 / 91 Passing** |

---

## 4. Non-Destructive Verification Notes
1. Pre-Phase 7 baseline (`74 passed`) remained 100% green after all Phase 7 backend, schema, API, and MCP additions.
2. Live database `literature_review.db` retained all pre-existing Phase 1–3 records undisturbed.
