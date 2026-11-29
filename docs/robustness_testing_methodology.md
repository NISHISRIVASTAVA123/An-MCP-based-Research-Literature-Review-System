# Robustness & Stress-Testing Methodology

## 1. Purpose
Verify that the Phase 1–9 pipeline fails safely and transparently under adversarial or degraded conditions without fabricating citations, gap opportunities, or academic reports.

## 2. Stress Scenarios (`McpAndRobustnessEvaluator.run_robustness_stress_suite`)
Implemented in `backend/app/services/evaluation/mcp_and_robustness_service.py`:

| Scenario Key | Injected Failure Condition | Expected Fail-Closed System Behavior | Observed Status |
|---|---|---|---|
| `empty_corpus_handling` | Zero retrieved papers for a topic | Coverage returns `insufficient_coverage`; Report context sets `ready_for_complete_report = False` | Passed (`1.0`) |
| `provider_failure_and_missing_pdf` | Zero parsed full-text PDFs + failed provider search run | Phase 7 blocks `strong_research_opportunity` and assigns `inconclusive_due_to_insufficient_coverage` | Passed (`1.0`) |
| `unresolved_citation_and_export_isolation` | Deliberately invalid `[CITE:missing-paper]` marker + invalid export format (`xlsx`) | Validation sets `can_finalize = False`; export raises failure status (`failed`) without mutating upstream report | Passed (`1.0`) |

## 3. Summary Metric
- `total_stress_scenarios`: `3`
- `passed_count`: `3`
- `robustness_pass_rate`: **`1.000`**
