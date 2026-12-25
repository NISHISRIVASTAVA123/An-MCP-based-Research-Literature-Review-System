# Track L4 — Live MCP Protocol Execution & Persisted Trace Report

**Track ID:** `L4`  
**Status:** `PASSED`  
**Source Revision:** `20d3973eec3805172c118f06a98e218d6a7008bd`  
**Evidence Sources:**
- [`stage_b_l4_stdio_discovery.json`](../../test-artifacts/live-validation/mcp-traces/stage_b_l4_stdio_discovery.json)
- [`stage_c_mcp_traces.json`](../../test-artifacts/live-validation/mcp-traces/stage_c_mcp_traces.json)
- [`07_mcp_stdio_traces_drawer.png`](../../test-artifacts/live-validation/screenshots/07_mcp_stdio_traces_drawer.png)

---

## 1. Stage B `stdio` Session Initialization & Tool Discovery

Executed `McpProtocolClient(transport="stdio", database_url="sqlite:///.../live_validation.db").open_session()` -> spawned an isolated Python child server (`python -m backend.app.services.mcp.server`) bound cleanly to `live_validation.db` and `harness_hooks/sitecustomize.py`:
- **Protocol Handshake:** `initialize` + `list_tools` succeeded over `stdio`.
- **Total Registered Tools Discovered Live:** **115 tools**, including all Phase 10 `workflow_*` orchestration tools.

---

## 2. Stage C Complete Autonomous Execution via Real `mcp_stdio` Transport

Every scientific pipeline stage in Stage C (`11/11` executed stages; stage 12 is the human `final_approval_gate`) invoked a genuine `mcp_stdio` child session via `McpToolExecutionAdapter` (`RESEARCHMIND_FORCE_MCP_STDIO=1`) and recorded persisted `McpInvocationTrace` rows:

| # | Stage Execution ID | Tool Name | Transport | Status | Latency (ms) | Correlation ID |
|---|---|---|---|---|---:|---|
| 1 | `0480ba9d-...` | `workflow_plan_strategy` | `mcp_stdio` | `succeeded` | 2,942.42 | `mcp-5de141cdf0` |
| 2 | `e1aabe17-...` | `workflow_retrieve_literature` | `mcp_stdio` | `succeeded` | 10,870.82 | `mcp-12ca913c36` |
| 3 | `686433c5-...` | `workflow_screen_literature` | `mcp_stdio` | `succeeded` | 2,828.82 | `mcp-a76f5316e2` |
| 4 | `c1bcac9e-...` | `workflow_retrieve_documents` | `mcp_stdio` | `succeeded` | 6,569.70 | `mcp-f4811d6791` |
| 5 | `3e1d8fd6-...` | `workflow_extract_evidence` | `mcp_stdio` | `succeeded` | 3,282.11 | `mcp-5b0858400c` |
| 6 | `d6b86885-...` | `workflow_build_evidence_graph` | `mcp_stdio` | `succeeded` | 3,141.24 | `mcp-2a3142664d` |
| 7 | `2f7b8aa5-...` | `workflow_synthesize_literature` | `mcp_stdio` | `succeeded` | 2,926.94 | `mcp-90655afc4f` |
| 8 | `e98c218d-...` | `workflow_retrieve_counterevidence` | `mcp_stdio` | `succeeded` | 26,298.41 | `mcp-1404a4e445` |
| 9 | `c235c17e-...` | `workflow_verify_claims` | `mcp_stdio` | `succeeded` | 5,328.61 | `mcp-cd3ee582a7` |
| 10 | `2d7e31a3-...` | `workflow_assess_gaps` | `mcp_stdio` | `succeeded` | 3,132.97 | `mcp-10cd9ae15f` |
| 11 | `c7f4b287-...` | `workflow_generate_report` | `mcp_stdio` | `succeeded` | 4,066.44 | `mcp-4419dab0cf` |

- **Total Persisted Traces:** `11 / 11` `mcp_stdio`, `0` fallback direct-function bypasses, `0` failed MCP RPC calls.
- **UI Trace Visibility:** Verified in Chromium UI (`07_mcp_stdio_traces_drawer.png`): opening `Live Run & Controls` -> `MCP Traces 11` rendered every tool name, `succeeded` badge, `Transport: mcp_stdio`, and millisecond latency cleanly.
