# Evaluation Lab, Metric Explorer, MCP Explorer & Settings

## 1. Phase 9 Evaluation Lab & Metric Explorer ([EvaluationLabPage.tsx](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/pages/EvaluationLabPage.tsx), [MetricExplorerPage.tsx](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/pages/MetricExplorerPage.tsx))
- Lazy-loaded (`React.lazy` + `Suspense`) under `/evaluation`, `/evaluation/:experimentId`, `/evaluation/:experimentId/metrics/:metricSlug`, and `/evaluation/:experimentId/runs/:runId/metrics/:metricSlug`.
- Preserves `config`, `run_id`, `domain`, and `tab` query parameters across navigation and browser page reloads (`verified via Chrome E2E on /evaluation/.../metrics/gap-classification-accuracy?config=ablation_no_evidence_graph&tab=overview`).
- Preserves all 41 metric definitions, KaTeX mathematical formulas, ablation comparisons, Live LLM authorization gates, and statistical tests unchanged.

## 2. Live MCP Tool Explorer ([McpExplorerPage.tsx](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/pages/McpExplorerPage.tsx))
- Lazy-loaded at `/mcp`.
- Queries `GET /api/mcp/tools` dynamically, verified returning `115` cataloged tools / `115` live FastMCP registered tools over protocol `2024-11-05` with category and keyword search.

## 3. Settings & Methodology Guide ([SettingsPage.tsx](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/pages/SettingsPage.tsx), [HelpPage.tsx](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/pages/HelpPage.tsx))
- `SettingsPage` manages local browser UI defaults (`localStorage` key `rm.ui.preferences.v1`) and displays read-only server-side LLM configuration status without exposing or accepting raw provider secrets in browser storage.
- `HelpPage` explains the 3/5-level evidence hierarchy, non-compensatory gap gates, workflow `HTTP 409` ownership locks, and report snapshot immutability.
