# Research Opportunity Ranking & Actionable Recommendations (Phase 7)

Implemented in [`backend/app/services/assessment/ranking_and_direction_service.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/assessment/ranking_and_direction_service.py).

## 1. Prioritized Opportunity Scoring Formula
Rankings intentionally combine the 7-dimension composite indicator with non-compensatory **Classification Gate Adjustments (`CLASSIFICATION_BONUS`)** so high novelty or fluency never ranks an already-addressed or inconclusive gap above validated opportunities:

| Final Classification | Gate Adjustment | Rationale |
|---|---|---|
| `strong_research_opportunity` | `+15.0` | Validated across high/qualified coverage, strong support, and CE resilience. |
| `promising_requires_further_investigation` | `+8.0` | Credible signal bounded by remaining verification items or moderate coverage. |
| `partially_addressed_research_gap` | `+4.0` | Narrowed residual core remains actionable despite partial existing solutions. |
| `inconclusive_due_to_insufficient_coverage` | `-10.0` | Must not mislead researchers until missing databases/evidence are recovered. |
| `insufficiently_supported_research_gap` | `-15.0` | Adequate search found inadequate empirical backing. |
| `already_addressed_or_substantially_resolved` | `-25.0` | Refuted by direct counterevidence or contradicted claims. |

```text
ranking_score = clamp(0.0, 100.0, composite_decision_indicator + CLASSIFICATION_BONUS[final_classification])
```
When human reviewers override `final_classification` via `PUT /api/gap-assessments/{assessment_id}/review` (`reclassify` or `reject_unsupported`), rankings automatically recompute using the reviewer-verified classification while `original_automated_classification` remains preserved intact.

---

## 2. Dynamic Multi-Dimension Sorting (`sort_by`)
Both `GET /api/research-requests/{request_id}/gap-ranking?sort_by=<dim>` and `tool_rank_research_opportunities(..., sort_by=<dim>)` dynamically support sorting by any individual dimension:
- `evidence_support`
- `counterevidence_resistance`
- `literature_coverage`
- `novelty_potential`
- `claim_consistency`
- `research_significance`
- `research_feasibility`

When `sort_by` is provided, `ranking_score` reflects that dimension's raw `0–100` score and records the active sort rule inside `ranking_explanation`.

---

## 3. Actionable Research Direction Recommendations
`GapAssessmentOrchestrator.generate_research_direction()` persists a structured `ResearchDirectionRecommendation` containing:
- **Residual Context**: `research_problem`, `accomplished_in_existing_work`, `remaining_unresolved`, `why_it_matters`.
- **Execution Blueprint**: `proposed_methodology`, `potential_techniques`, `evaluation_strategy`, `potential_datasets`, `expected_contribution`, `feasibility_notes`.
- **Epistemic Separation**: Explicitly segregates retrieved **`evidence_supported_points`** from speculative **`model_generated_suggestions`**, **`validation_needed_points`**, **`further_literature_to_investigate`**, and **`limitations`**.
- **Prompt Isolation**: Optional LLM enrichment wraps all paper/gap excerpts in `<paper_content>...</paper_content>` tags and cleanly falls back to deterministic grounded synthesis if API keys are absent or provider calls fail.
