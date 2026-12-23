# Database Migrations & Phase 10 Schema Additions

## 1. Non-Destructive Schema Evolution (`74` Total ORM Tables)
Phase 10 preserves all 65 baseline tables and production rows, adding 9 new ORM tables cleanly via `Base.metadata.create_all` in [workflow.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/models/workflow.py) and [workflow_budget.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/models/workflow_budget.py):
1. `research_workflow_runs`
2. `workflow_stage_executions`
3. `workflow_checkpoints`
4. `workflow_events`
5. `human_interventions`
6. `artifact_lineage_records`
7. `mcp_invocation_traces`
8. `workflow_budget_policies`
9. `workflow_budget_reservations`

## 2. Additive Column Migrations ([database.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/persistence/database.py))
* `evidence_records.is_current` (`BOOLEAN NOT NULL DEFAULT 1`)
* `counterevidence_claims.search_run_id` (`VARCHAR(36)`)
* `counterevidence_claims.normalized_claim` (`VARCHAR(512)`)
* `counterevidence_evidence_items.content_hash` (`VARCHAR(64)`)

## 3. SQLite Connection Configuration
Every SQLite connection configures `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=NORMAL`, and `PRAGMA busy_timeout=5000`. Phase 10 isolated workflow sessions (`create_isolated_session(enforce_foreign_keys=True)`) additionally enable `PRAGMA foreign_keys=ON`.
