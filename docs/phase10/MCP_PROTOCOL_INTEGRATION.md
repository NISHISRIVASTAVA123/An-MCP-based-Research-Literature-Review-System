# Phase 10 Genuine MCP Protocol Integration

Implemented in [client.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/mcp/client.py), [execution_adapter.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/mcp/execution_adapter.py), and [tool_contracts.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/mcp/tool_contracts.py).

## 1. Real MCP Protocol Transport (`mcp 2.3.0`)
* **Out-of-process Stdio (`transport="stdio"`):** Uses `mcp.client.stdio.stdio_client` + `ClientSession` spawning `python -m backend.app.services.mcp.server` with explicit `DATABASE_URL` and `MCP_STDIO_MODE=1`. Logger streams switch to `sys.stderr` (`switch_logging_to_stderr()`) to protect JSON-RPC frames on `stdout`.
* **In-process JSON-RPC Streams (`transport="memory"`):** Uses `mcp.shared.memory.create_client_server_memory_streams` connected directly to `mcp_server._lowlevel_server`, running full JSON-RPC serialization and contract checks cleanly inside mocked unit tests.
* **Nested AnyIO Exception Unwrapping:** `_unwrap_single_exception()` unwraps nested AnyIO `TaskGroup` `BaseExceptionGroup`s so callers receive exact root errors (`ValueError`, `McpInvocationTimeoutError`, `RuntimeError`).

## 2. Server Tool Parity & Live Discovery (`115` Registered Tools)
* Added `execute_workflow_stage` and 11 stage tools (`workflow_plan_strategy` .. `workflow_generate_report`) to [server.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/mcp/server.py).
* `/api/mcp/tools` now performs live discovery against `mcp_server._tool_manager.list_tools()`, enriching all curated entries with `registered_live` and JSON `inputSchema` while surfacing newly registered server tools.

## 3. Invocation Traceability & Lost-Response Reconciliation
Every MCP tool invocation writes a `McpInvocationTrace` row (`tool_name`, `transport`, `session_id`, `correlation_id`, SHA-256 redacted `arguments_digest`, `status`, `latency_ms`) and emits a `mcp_tool_invoked` `WorkflowEvent`. On `McpInvocationTimeoutError`, `McpToolExecutionAdapter` consults `RecoveryManager.reconcile_stage_if_already_persisted()` to detect committed domain artifacts and mark the trace `reconciled`.
