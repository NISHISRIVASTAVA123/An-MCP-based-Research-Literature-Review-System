# Human-in-the-Loop Interventions & Safe Instruction Parser

Implemented in [intervention_manager.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/workflow/intervention_manager.py) and [approval_manager.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/workflow/approval_manager.py).

## 1. Supported Intervention Types
`edit_strategy_queries`, `screening_override`, `add_user_paper`, `upload_paper_pdf`, `edit_extracted_evidence`, `edit_candidate_gap`, `override_counterevidence`, `override_claim_verification`, `reclassify_gap_assessment`, `edit_report_section`, `adjust_scope_or_criteria`, and `natural_language_instruction`.

## 2. Dry-Run Preview & Selective Recomputation
* `/api/workflows/{run_id}/interventions/preview` executes full validation and computes exact `affected_stages` + `preserved_upstream_stages` without modifying records.
* `/api/workflows/{run_id}/interventions` persists `HumanIntervention` audit records, applies non-destructive domain updates, marks invalidated downstream stages `stale`, supersedes downstream checkpoints, and optionally resumes execution (`auto_recompute=true`).

## 3. Safe Natural-Language Instruction Parser
Accepts structured deterministic intents (`include/exclude paper <id>`, `set year range YYYY-YYYY`, `add keyword/query <term>`, `recompute from <stage_key>`). Instructions attempting to bypass scientific integrity (`bypass`, `skip counterevidence/verification/validation`, `force novel`, `fabriate`, `ignore citations`, `finalize without`) are rejected with `validation_status="rejected"`.
