# Navigation & Information Architecture

## 1. Replaced Legacy Navigation
The legacy nine-phase sidebar timeline (`PhaseRoadmap.tsx`) and horizontally clipped 11-step top bar (`Header.tsx`) have been retired from runtime code and removed cleanly. Researchers navigate by scientific object rather than internal backend phase numbers.

## 2. Shell & Persistent URL Routes (`frontend/src/App.tsx`)
Configured via `react-router-dom` `<BrowserRouter>` and `<AppShell>` ([AppShell.tsx](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/shell/AppShell.tsx)):

- **Global Routes:**
  - `/` and `/research/new` -> `NewResearchPage`
  - `/projects` -> `MyResearchPage`
  - `/evaluation` and `/evaluation/:experimentId` -> Lazy `EvaluationLabPage`
  - `/evaluation/:experimentId/metrics/:metricSlug` and `/evaluation/:experimentId/runs/:runId/metrics/:metricSlug` -> Lazy `MetricExplorerPage`
  - `/mcp` -> Lazy `McpExplorerPage`
  - `/settings` -> `SettingsPage`
  - `/help` -> `HelpPage`
  - `*` -> `NotFoundPage`

- **Project-Scoped Routes (`ProjectWorkspaceLayout`):**
  - `/projects/:projectId` -> `ProjectOverviewPage`
  - `/projects/:projectId/literature` -> `LiteratureWorkspacePage`
  - `/projects/:projectId/literature/:paperId` -> `PaperDetailPage`
  - `/projects/:projectId/evidence` -> `EvidenceWorkspacePage`
  - `/projects/:projectId/gaps` -> `ResearchGapsWorkspacePage`
  - `/projects/:projectId/gaps/:gapId` -> `GapDetailPage`
  - `/projects/:projectId/report` -> `ReportWorkspacePage`

## 3. Preserved Deep Links & Compatibility
All Phase 9 Metric Explorer URL parameters (`config`, `run_id`, `domain`, `tab`) remain intact in `EvaluationLabPage` and `MetricExplorerPage`, verified across full browser reloads.
