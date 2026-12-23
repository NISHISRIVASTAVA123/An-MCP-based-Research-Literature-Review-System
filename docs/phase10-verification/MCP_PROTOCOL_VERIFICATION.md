# Genuine MCP Protocol Verification Report

**Test Cases Covered:** `MCP-01` through `MCP-06`  
**MCP SDK:** `mcp 2.3.0` (`ClientSession` over real OS `stdio` subprocess and in-process JSON-RPC memory streams)

---

## 1. Protocol & Transport Verification (`MCP-01`, `MCP-02`, `MCP-03`)

- **Client/Server Handshake (`MCP-01`):** `test_real_stdio_mcp_subprocess_discovery_and_stage_execution` (`test_phase10e_mcp_protocol.py`) and `test_mcp_stdio_overhead_redaction_and_server_recovery` spawn an external Python subprocess running `python -m backend.app.services.mcp.server`, perform `session.initialize()`, invoke `list_tools()`, validate schemas via `validate_tool_call_contract`, execute `call_tool`, and record `McpInvocationTrace` rows in the shared test SQLite database.
- **Live L1 End-to-End `stdio` Coverage (`MCP-02`):** In `run_live_tracks_cd.py` (Track C), all **11** workflow execution stages (`workflow_plan_strategy` through `workflow_generate_report`) traversed `McpToolExecutionAdapter` -> `McpProtocolClient(transport="stdio")` -> live `mcp_server`, producing **`11` persisted `stdio` `McpInvocationTrace` rows** (`test-artifacts/phase10/mcp-traces/sample_mcp_traces.json`). Direct internal helper execution is limited to non-scientific control-plane bookkeeping (budget reservations, lease locking, checkpoint gates).
- **Scientific Parity (`MCP-03`):** Both direct adapter and MCP-mediated paths invoke identical underlying services (`STAGE_HANDLER_MAP`), preserving evidence levels, human review locks, and `BudgetExceededError` propagation (`DEF-10-09`, `DEF-10-10`).

---

## 2. Fault Recovery & Catalog Parity (`MCP-04`, `MCP-05`, `MCP-06`)

- **`MCP-04` (Lost Response Reconciliation):** `test_mcp_lost_response_timeout_reconciles_persisted_artifact` confirms that when an MCP tool persists its output right before a client timeout, `RecoveryManager` reconciles the persisted artifact (`status="reconciled"`) cleanly without duplicate tool execution.
- **`MCP-05` (Server Crash & Reconnection):** `test_hitl09_eval03_mcp05_mcp06_and_provenance_chain` confirms that simulated subprocess transport loss (`BrokenPipe`) records a `status="failed"` trace in `McpInvocationTrace` without falsely masquerading as direct fallback success, and subsequent reconnection executes cleanly.
- **`MCP-06` (Tool Catalog Consistency):** Compared live `McpProtocolClient(transport="stdio").discover_tools()` against `GET /api/mcp/tools` REST catalog:
  - Live `stdio` MCP tools discovered: **`115`**
  - REST `/api/mcp/tools` catalog count: **`115`**
  - Differences (`stdio_only` / `rest_only`): **`0` / `0`** (100% parity)

---

## 3. Protocol Timing Measurement (`EVAL-04`)

Measured in `test_mcp_stdio_overhead_redaction_and_server_recovery` (`track_ab_comprehensive_summary.json`):
- Direct `plan_strategy` stage call: **`13.25 ms`**
- Cold OS `stdio` subprocess `workflow_plan_strategy` call (including process spawn, DB init, JSON-RPC handshake): **`8,092.89 ms`**
- Warm in-process JSON-RPC (`mcp_memory`, observed across 22 UI traces in `ui_verify.db`): sub-second orchestration overhead while retaining full JSON-RPC contract validation.
