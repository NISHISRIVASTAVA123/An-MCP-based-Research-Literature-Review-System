# MCP Architecture Evaluation (RQ6)

## 1. Objective
Evaluate the practical engineering and scientific impact of orchestrating Phases 1–9 through the Model Context Protocol (`FastMCP` `mcp_server`) compared with direct Python service invocations over SQLAlchemy.

## 2. Benchmark Protocol
Implemented in `McpAndRobustnessEvaluator.benchmark_mcp_architecture()` (`backend/app/services/evaluation/mcp_and_robustness_service.py`):
1. **Catalog Discovery**: Enumerates all registered `mcp_server` tools (`96` total across Phases 1–9) and verifies `/api/mcp/tools` discovery.
2. **Paired Micro-Benchmark (10 iterations)**: Measures wall-clock latency (`time.perf_counter()`) comparing `LiteratureCoverageService.assess_coverage()` directly vs `tool_assess_literature_coverage()` MCP wrapper dispatch.
3. **Structured Error Recovery**: Invokes MCP tools (`tool_get_gap_assessment_report`, `tool_validate_report_prerequisites`) on missing IDs to verify deterministic JSON error payloads rather than uncaught server exceptions.
4. **End-to-End Workflow Pairing**: Compares `full_framework` vs `ablation_no_mcp_orchestration` across the 4-domain frozen benchmark corpus in isolated StaticPool SQLite instances.

## 3. Observed Results (`reports/phase9_observed_results.json`)
- **Registered Tools Count**: `96` (`catalog_discovery_ok = True`)
- **Tool Invocation Success Rate**: `1.000`
- **Structured Error Recovery**: `True`
- **Direct Service Micro-Call (`10` iters)**: Mean `3.524 ms` (`P95 = 7.979 ms`)
- **MCP Tool Wrapper (`10` iters)**: Mean `5.157 ms` (`P95 = 7.712 ms`)
- **Mean MCP Serialization Overhead**: **`1.633 ms`** per invocation
- **Paired End-to-End Workflow (`n=1`, 4 domains)**:
  - `full_framework` (MCP): `1669.28 ms`, `3.611 MB` RSS delta, `3889` DB queries, `0.7917` gap accuracy
  - `ablation_no_mcp_orchestration` (Direct): `1205.47 ms`, `0.923 MB` RSS delta, `3966` DB queries, `0.7917` gap accuracy

## 4. Interpretation
MCP introduces modest wrapper and schema serialization overhead (`~1.63 ms` per isolated tool call; `~464 ms` across full end-to-end orchestration) without degrading research classification accuracy (`0.7917` identical). In return, it delivers typed schema inspection, client-agnostic tool discovery (`96` tools), and safe structured failure payloads.
