# Phase 10 Architecture & Design

**Project:** An MCP-Based Multi-Agent Framework for Autonomous Scientific Literature Review and Research Gap Assessment (`ResearchMind`)

## 1. Target Orchestration Architecture

Phase 10 introduces a persistent, dependency-aware hybrid MCP control plane while keeping Phases 1–8 scientific calculation services and Phase 9 benchmark evaluation completely intact and isolated:

```text
React/TypeScript Workspace (WorkflowControlModal + Phase 1-9 Views)
        |
        v
FastAPI Workflow REST Control Plane (17 Phase 10 operations)
        |
        v
WorkflowOrchestrator & Controlled Single-Worker Asyncio Executor
   |-- State Machine & Approval Policies (autonomous / collaborative / guided)
   |-- DependencyManager & ArtifactLineageService
   |-- BudgetManager (Atomic Reservations & Runtime Caps)
   |-- InterventionManager (Validation & Safe NL Parser)
   '-- RecoveryManager (Startup Reconciliation)
        |
        v
McpToolExecutionAdapter (McpInvocationTrace Logging)
        |
        v
McpProtocolClient (mcp 2.3.0 ClientSession: stdio subprocess OR memory JSON-RPC)
        |
        v
MCPServer (115 Registered Tools) -> Phases 1-8 Scientific Services -> SQLite (WAL)
```

## 2. Core Architectural Guarantees
* **Single Shared Orchestration Engine:** `autonomous`, `collaborative`, and `guided` execution modes share one `WorkflowWorker` + `WorkflowOrchestrator` controlled via `APPROVAL_POLICIES`.
* **Session Isolation:** Each stage executes inside an independent short-lived SQLAlchemy `Session` via `create_isolated_session(bind_engine=..., enforce_foreign_keys=True)`.
* **Single-Active-Run Lock:** `WorkflowRepository.get_active_run_for_request()` rejects creating a second concurrent active run (`queued`/`running`/`cancelling`) on the same `ResearchRequest` (`HTTP 409`).
* **Worker Lease Safety:** `worker_owner` + `worker_lease_expires_at` columns prevent duplicate in-flight workers and enable deterministic restart recovery.
