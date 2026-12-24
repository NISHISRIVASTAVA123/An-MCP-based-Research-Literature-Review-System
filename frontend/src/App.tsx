import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { ToastProvider, LoadingState } from './components/ui';
import { ErrorBoundary } from './components/feedback/ErrorBoundary';
import { WorkspaceProvider } from './context/WorkspaceContext';
import { PreferencesProvider } from './context/PreferencesContext';
import { AppShell } from './components/shell/AppShell';
import { ProjectWorkspaceLayout } from './components/workspace/ProjectWorkspaceLayout';
import { NewResearchPage } from './pages/NewResearchPage';
import { MyResearchPage } from './pages/MyResearchPage';
import { ProjectOverviewPage } from './pages/ProjectOverviewPage';
import { LiteratureWorkspacePage } from './pages/LiteratureWorkspacePage';
import { PaperDetailPage } from './pages/PaperDetailPage';
import { ResearchGapsWorkspacePage } from './pages/ResearchGapsWorkspacePage';
import { GapDetailPage } from './pages/GapDetailPage';
import { SettingsPage } from './pages/SettingsPage';
import { HelpPage } from './pages/HelpPage';
import { NotFoundPage } from './pages/NotFoundPage';

const EvaluationLabPage = lazy(() => import('./pages/EvaluationLabPage'));
const MetricExplorerPage = lazy(() => import('./pages/MetricExplorerPage'));
const McpExplorerPage = lazy(() => import('./pages/McpExplorerPage'));
const EvidenceWorkspacePage = lazy(() =>
  import('./pages/EvidenceWorkspacePage').then(({ EvidenceWorkspacePage }) => ({ default: EvidenceWorkspacePage })),
);
const ReportWorkspacePage = lazy(() =>
  import('./pages/ReportWorkspacePage').then(({ ReportWorkspacePage }) => ({ default: ReportWorkspacePage })),
);

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<NewResearchPage />} />
        <Route path="/research/new" element={<NewResearchPage />} />
        <Route path="/projects" element={<MyResearchPage />} />

        <Route path="/projects/:projectId" element={<ProjectWorkspaceLayout />}>
          <Route index element={<ProjectOverviewPage />} />
          <Route path="literature" element={<LiteratureWorkspacePage />} />
          <Route path="literature/:paperId" element={<PaperDetailPage />} />
          <Route path="evidence" element={
            <Suspense fallback={<LoadingState label="Loading Evidence..." />}>
              <EvidenceWorkspacePage />
            </Suspense>
          } />
          <Route path="gaps" element={<ResearchGapsWorkspacePage />} />
          <Route path="gaps/:gapId" element={<GapDetailPage />} />
          <Route path="report" element={
            <Suspense fallback={<LoadingState label="Loading Report..." />}>
              <ReportWorkspacePage />
            </Suspense>
          } />
        </Route>

        <Route
          path="/evaluation"
          element={
            <Suspense fallback={<LoadingState label="Loading Evaluation Lab..." />}>
              <EvaluationLabPage />
            </Suspense>
          }
        />
        <Route
          path="/evaluation/:experimentId"
          element={
            <Suspense fallback={<LoadingState label="Loading Experiment Benchmark..." />}>
              <EvaluationLabPage />
            </Suspense>
          }
        />
        <Route
          path="/evaluation/:experimentId/metrics/:metricSlug"
          element={
            <Suspense fallback={<LoadingState label="Loading Metric Explorer..." />}>
              <MetricExplorerPage />
            </Suspense>
          }
        />
        <Route
          path="/evaluation/:experimentId/runs/:runId/metrics/:metricSlug"
          element={
            <Suspense fallback={<LoadingState label="Loading Metric Explorer..." />}>
              <MetricExplorerPage />
            </Suspense>
          }
        />
        <Route
          path="/mcp"
          element={
            <Suspense fallback={<LoadingState label="Loading MCP Explorer..." />}>
              <McpExplorerPage />
            </Suspense>
          }
        />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/help" element={<HelpPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}

export function App() {
  return (
    <ErrorBoundary title="ResearchMind Workspace Error">
      <ToastProvider>
        <PreferencesProvider>
          <WorkspaceProvider>
            <BrowserRouter>
              <AppRoutes />
            </BrowserRouter>
          </WorkspaceProvider>
        </PreferencesProvider>
      </ToastProvider>
    </ErrorBoundary>
  );
}

export default App;
