# Phase 10 State Machine & Execution Modes

Implemented in [workflow_state_machine.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/workflow/workflow_state_machine.py).

## 1. Workflow Run States & Transitions
* **Active States:** `queued`, `running`, `cancelling`
* **Resumable States:** `created`, `paused`, `paused_budget_limit`, `waiting_for_approval`, `waiting_for_human_input`, `failed`, `interrupted_by_restart`
* **Terminal / Approved-Completion States:** `cancelled`, `completed`, `completed_with_warnings`, `completed_insufficient_evidence`

All transitions pass `validate_run_transition(current_status, target_status)`. Invalid transitions raise `ValueError` deterministically.

## 2. Shared Engine Execution Modes & Approval Policies

| Policy Key | Mode | Pause Checkpoints |
|---|---|---|
| `auto_draft` | `autonomous` | Mandatory `final_approval_gate` after draft report generation |
| `review_strategy` | `collaborative` | `plan_strategy` + mandatory `final_approval_gate` |
| `collaborative` | `collaborative` | `plan_strategy`, `screen_literature`, `assess_gaps` + mandatory `final_approval_gate` |
| `strict_checkpoints` | `collaborative` | `plan_strategy`, `screen_literature`, `synthesize_literature`, `retrieve_counterevidence`, `verify_claims`, `assess_gaps` + `final_approval_gate` |
| `guided` | `guided` | Every stage boundary sequentially |

`generate_report` hands off cleanly to `final_approval_gate` so users always approve finalization through one authoritative human gate before Phase 8 `finalize_report`.
