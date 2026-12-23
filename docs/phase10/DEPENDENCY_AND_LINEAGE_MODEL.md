# Phase 10 Dependency Graph & Artifact Lineage Model

Implemented in [dependency_manager.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/workflow/dependency_manager.py) and [artifact_lineage.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/workflow/artifact_lineage.py).

## 1. Directed Pipeline DAG (12 Canonical Stages)
`plan_strategy` -> `retrieve_literature` -> `screen_literature` -> `retrieve_documents` -> `extract_evidence` -> `build_evidence_graph` -> `synthesize_literature` -> `retrieve_counterevidence` -> `verify_claims` -> `assess_gaps` -> `generate_report` -> `final_approval_gate`.

## 2. Selective Recomputation Matrix
| Intervention Type | Invalidated Root Stage | Preserved Upstream Stages |
|---|---|---|
| `adjust_scope_or_criteria` | `plan_strategy` | None |
| `edit_strategy_queries` | `retrieve_literature` | `plan_strategy` |
| `add_user_paper` | `screen_literature` | Phases 1 (`plan_strategy`, `retrieve_literature`) |
| `screening_override` | `retrieve_documents` | Planning, retrieval, screening |
| `upload_paper_pdf` | `extract_evidence` | Upstream docs/screening |
| `edit_extracted_evidence` | `build_evidence_graph` | Phases 1–2 |
| `edit_candidate_gap` | `retrieve_counterevidence` | Phases 1–4 |
| `override_counterevidence` | `verify_claims` | Phases 1–5 |
| `override_claim_verification` | `assess_gaps` | Phases 1–6 |
| `reclassify_gap_assessment` | `generate_report` | Phases 1–7 |
| `edit_report_section` | `final_approval_gate` | All prior scientific phases |

## 3. Immutable Version Lineage
Every completed stage records `ArtifactLineageRecord` entries (`version`, `is_current`, `parent_artifact_ids`, `input_hash`, `superseded_by_id`). Recomputation increments `version`, marks older records `is_current=False`, and preserves historical artifacts.
