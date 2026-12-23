# Phase 10 REST API Contracts

Implemented in [workflow_routes.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/api/routes/workflow_routes.py) and validated via [workflow.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/schemas/workflow.py).

## Workflow Lifecycle & Control Plane Endpoints (`17` Operations across `15` Paths)

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/research-requests/{request_id}/workflows` | Create & optionally start persistent workflow run (`409` on active run lock) |
| `GET` | `/api/research-requests/{request_id}/workflows` | List workflow runs for request |
| `GET` | `/api/workflows/{run_id}` | Full workflow status, stages, checkpoints & budget telemetry |
| `POST` | `/api/workflows/{run_id}/start` | Start/queue workflow run |
| `POST` | `/api/workflows/{run_id}/pause` | Cooperative pause at stage boundary |
| `POST` | `/api/workflows/{run_id}/resume` | Resume paused, budget-paused, waiting, failed or interrupted run |
| `POST` | `/api/workflows/{run_id}/cancel` | Cooperative cancellation |
| `POST` | `/api/workflows/{run_id}/checkpoints/{checkpoint_id}/approve` | Approve checkpoint & optionally auto-resume |
| `POST` | `/api/workflows/{run_id}/checkpoints/{checkpoint_id}/reject` | Reject checkpoint & pause for intervention |
| `GET` | `/api/workflows/{run_id}/events` | Ordered `WorkflowEvent` audit stream (`after_seq`, `limit`) |
| `GET` | `/api/workflows/{run_id}/budget` | Persistent `WorkflowBudgetPolicy` usage & reservation count |
| `GET` | `/api/workflows/{run_id}/mcp-traces` | Persistent `McpInvocationTrace` execution log |
| `GET` | `/api/workflows/{run_id}/lineage` | `ArtifactLineageRecord` provenance chain |
| `POST` | `/api/workflows/{run_id}/interventions/preview` | Dry-run validation + downstream dependency impact analysis |
| `POST` | `/api/workflows/{run_id}/interventions` | Validate, apply edit, invalidate downstream stages & resume |
| `GET` | `/api/workflows/{run_id}/interventions` | List `HumanIntervention` history |
| `POST` | `/api/workflows/{run_id}/reports/{report_id}/finalize` | Explicit human final approval executing Phase 8 finalization gates |

*All Phase 1–9 endpoints remain preserved (`152` total OpenAPI paths / `165` operations).*
