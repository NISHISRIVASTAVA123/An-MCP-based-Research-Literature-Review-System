import React, { useEffect, useState } from 'react';
import {
  ResearchRequest,
  ResearchRequestCreate,
  SearchStrategy,
  StrategyQuery,
  Paper,
  SearchExecutionSummary,
  EvidenceRecord,
} from './types';
import {
  createResearchRequest,
  generateSearchStrategy,
  getResearchRequest,
  getSearchStrategy,
  updateSearchStrategy,
  executeSearch,
  getSearchHistory,
} from './services/api';
import { Header } from './components/Header';
import { PhaseRoadmap } from './components/PhaseRoadmap';
import { ResearchForm } from './components/ResearchForm';
import { StrategyEditor } from './components/StrategyEditor';
import { SearchDashboard } from './components/SearchDashboard';
import { ScreeningView } from './components/ScreeningView';
import { EvidenceGraphView } from './components/EvidenceGraphView';
import { LiteratureSynthesisView } from './components/LiteratureSynthesisView';
import { CounterevidenceView } from './components/CounterevidenceView';
import { ClaimVerificationView } from './components/ClaimVerificationView';
import { GapAssessmentView } from './components/GapAssessmentView';
import { ReportGenerationView } from './components/ReportGenerationView';
import { EvaluationDashboardView } from './components/EvaluationDashboardView';
import { MetricDetailView } from './components/MetricDetailView';
import { EvidenceViewModal } from './components/EvidenceViewModal';
import { PaperModal } from './components/PaperModal';
import { HistoryModal } from './components/HistoryModal';
import { McpModal } from './components/McpModal';
import { WorkflowControlModal } from './components/WorkflowControlModal';
import { AlertCircle, FlaskConical } from 'lucide-react';

interface ParsedEvalRoute {
  isEvaluation: boolean;
  experimentId?: string;
  runId?: string;
  metricSlug?: string;
  config?: string | null;
  domain?: string | null;
  tab?: string | null;
}

function parseEvaluationLocation(pathname: string, search: string): ParsedEvalRoute {
  const params = new URLSearchParams(search || '');
  const config = params.get('config');
  const domain = params.get('domain');
  const tab = params.get('tab');

  // /evaluation/:experimentId/runs/:runId/metrics/:metricSlug
  let m = pathname.match(/^\/evaluation\/([^/]+)\/runs\/([^/]+)\/metrics\/([^/]+)\/?$/);
  if (m) {
    return {
      isEvaluation: true,
      experimentId: decodeURIComponent(m[1]),
      runId: decodeURIComponent(m[2]),
      metricSlug: decodeURIComponent(m[3]),
      config,
      domain,
      tab,
    };
  }
  // /evaluation/:experimentId/metrics/:metricSlug
  m = pathname.match(/^\/evaluation\/([^/]+)\/metrics\/([^/]+)\/?$/);
  if (m) {
    return {
      isEvaluation: true,
      experimentId: decodeURIComponent(m[1]),
      metricSlug: decodeURIComponent(m[2]),
      config,
      domain,
      tab,
    };
  }
  // /evaluation/:experimentId
  m = pathname.match(/^\/evaluation\/([^/]+)\/?$/);
  if (m) {
    return {
      isEvaluation: true,
      experimentId: decodeURIComponent(m[1]),
      config,
      domain,
      tab,
    };
  }
  if (pathname === '/evaluation' || pathname === '/evaluation/') {
    return { isEvaluation: true, tab, config, domain };
  }
  return { isEvaluation: false };
}

export function App() {
  const initialRoute = typeof window !== 'undefined'
    ? parseEvaluationLocation(window.location.pathname, window.location.search)
    : { isEvaluation: false };

  const [activeStep, setActiveStep] = useState<'form' | 'strategy' | 'dashboard' | 'screening' | 'graph' | 'synthesis' | 'counterevidence' | 'verification' | 'assessment' | 'report' | 'evaluation'>(
    initialRoute.isEvaluation ? 'evaluation' : 'form'
  );
  const [evalRoute, setEvalRoute] = useState<ParsedEvalRoute>(initialRoute);
  const [lastDashboardTab, setLastDashboardTab] = useState<string>(initialRoute.tab || 'overview');
  const [lastDashboardExpId, setLastDashboardExpId] = useState<string | null>(initialRoute.experimentId || null);

  const [currentRequest, setCurrentRequest] = useState<ResearchRequest | null>(null);
  const [currentStrategy, setCurrentStrategy] = useState<SearchStrategy | null>(null);
  const [lastExecution, setLastExecution] = useState<SearchExecutionSummary | undefined>(undefined);

  const [selectedPaper, setSelectedPaper] = useState<Paper | null>(null);
  const [selectedEvidence, setSelectedEvidence] = useState<EvidenceRecord | null>(null);
  const [inspectPaperTitle, setInspectPaperTitle] = useState('');
  const [isHistoryOpen, setIsHistoryOpen] = useState(false);
  const [isMcpOpen, setIsMcpOpen] = useState(false);
  const [isWorkflowOpen, setIsWorkflowOpen] = useState(false);

  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    const onPopState = () => {
      const parsed = parseEvaluationLocation(window.location.pathname, window.location.search);
      setEvalRoute(parsed);
      if (parsed.isEvaluation) {
        setActiveStep('evaluation');
        if (parsed.experimentId) setLastDashboardExpId(parsed.experimentId);
        if (parsed.tab) setLastDashboardTab(parsed.tab);
      }
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  const navigateStep = (step: typeof activeStep) => {
    setActiveStep(step);
    if (step === 'evaluation') {
      const targetUrl = lastDashboardExpId ? `/evaluation/${encodeURIComponent(lastDashboardExpId)}?tab=${encodeURIComponent(lastDashboardTab)}` : '/evaluation';
      window.history.pushState({}, '', targetUrl);
      setEvalRoute(parseEvaluationLocation(targetUrl.split('?')[0], targetUrl.includes('?') ? `?${targetUrl.split('?')[1]}` : ''));
    } else if (window.location.pathname !== '/') {
      window.history.pushState({}, '', '/');
      setEvalRoute({ isEvaluation: false });
    }
  };

  const navigateEvaluationUrl = (url: string) => {
    window.history.pushState({}, '', url);
    const [p, s] = url.split('?');
    const parsed = parseEvaluationLocation(p, s ? `?${s}` : '');
    setEvalRoute(parsed);
    setActiveStep('evaluation');
    if (parsed.experimentId) setLastDashboardExpId(parsed.experimentId);
    if (parsed.tab) setLastDashboardTab(parsed.tab);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleCreateRequest = async (payload: ResearchRequestCreate) => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      // 1. Create request in SQLite
      const req = await createResearchRequest(payload);
      setCurrentRequest(req);

      // 2. Generate search strategy
      const strat = await generateSearchStrategy(req.id);
      setCurrentStrategy(strat);

      setActiveStep('strategy');
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to initialize research request.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleExecuteSearch = async (queries?: StrategyQuery[]) => {
    if (!currentRequest) return;
    setIsLoading(true);
    setErrorMsg(null);
    try {
      // 1. If queries were updated, save them
      if (queries && currentStrategy) {
        const updated = await updateSearchStrategy(currentRequest.id, { queries });
        setCurrentStrategy(updated);
      }

      // 2. Execute retrieval pipeline concurrently across providers
      await executeSearch(currentRequest.id);

      // 3. Reload execution history
      const history = await getSearchHistory(currentRequest.id);
      if (history.length > 0) {
        setLastExecution(history[0]);
      }

      // 4. Reload updated request with paper counts
      const reloadedReq = await getResearchRequest(currentRequest.id);
      setCurrentRequest(reloadedReq);

      setActiveStep('dashboard');
    } catch (err: any) {
      setErrorMsg(err.message || 'Search execution failed across academic providers.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleSaveStrategy = async (updatedQueries: StrategyQuery[]) => {
    if (!currentRequest) return;
    try {
      const updated = await updateSearchStrategy(currentRequest.id, { queries: updatedQueries });
      setCurrentStrategy(updated);
    } catch (err) {
      console.error('Failed to save strategy:', err);
    }
  };

  const handleSelectSavedRequest = async (requestId: string) => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const req = await getResearchRequest(requestId);
      setCurrentRequest(req);

      const strat = await getSearchStrategy(requestId);
      setCurrentStrategy(strat);

      const history = await getSearchHistory(requestId);
      if (history.length > 0) {
        setLastExecution(history[0]);
      }

      if (req.total_papers_count > 0) {
        setActiveStep('dashboard');
      } else if (strat) {
        setActiveStep('strategy');
      } else {
        setActiveStep('form');
      }
    } catch (err: any) {
      setErrorMsg('Failed to reopen saved review.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleNewReview = () => {
    setCurrentRequest(null);
    setCurrentStrategy(null);
    setLastExecution(undefined);
    setErrorMsg(null);
    setActiveStep('form');
  };

  return (
    <div className="app-shell">
      {/* Top Navigation Bar with Step Indicator */}
      <Header
        onNewReview={handleNewReview}
        onOpenHistory={() => setIsHistoryOpen(true)}
        onOpenMcp={() => setIsMcpOpen(true)}
        onOpenWorkflow={() => setIsWorkflowOpen(true)}
        activeStep={activeStep}
        onSelectStep={navigateStep}
      />

      {/* Global Error Banner */}
      {errorMsg && (
        <div style={{ background: '#fef2f2', borderBottom: '1px solid #fecaca', padding: '0.75rem 1.5rem' }}>
          <div className="app-container" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.82rem', color: '#991b1b' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <AlertCircle size={16} color="#ef4444" style={{ flexShrink: 0 }} />
              <span>{errorMsg}</span>
            </div>
            <button title="Dismiss this error notification banner"
              onClick={() => setErrorMsg(null)}
              style={{ background: 'none', border: 'none', color: '#b91c1c', fontWeight: 700, cursor: 'pointer', fontSize: '0.78rem' }}
            >
              Dismiss
            </button>
          </div>
        </div>
      )}

      {/* Main Two-Column Layout (Sidebar + Work Area) */}
      <div className="two-col-layout">
        {/* Left Sidebar: 9-Phase Research Roadmap */}
        <PhaseRoadmap currentActiveStep={activeStep} onSelectStep={navigateStep} />

        {/* Right Work Area */}
        <main className="work-main">
          {activeStep === 'form' && (
            <ResearchForm
              onSubmit={handleCreateRequest}
              isLoading={isLoading}
            />
          )}

          {activeStep === 'strategy' && currentRequest && currentStrategy && (
            <StrategyEditor
              request={currentRequest}
              strategy={currentStrategy}
              onExecuteSearch={handleExecuteSearch}
              onSaveStrategy={handleSaveStrategy}
              isExecuting={isLoading}
              onBack={() => setActiveStep('form')}
            />
          )}

          {activeStep === 'dashboard' && currentRequest && (
            <SearchDashboard
              request={currentRequest}
              onModifyStrategy={() => setActiveStep('strategy')}
              onSelectPaper={(p) => setSelectedPaper(p)}
              lastExecution={lastExecution}
              onProceedToScreening={() => setActiveStep('screening')}
            />
          )}

          {activeStep === 'screening' && currentRequest && (
            <ScreeningView
              request={currentRequest}
              onBackToCorpus={() => setActiveStep('dashboard')}
              onProceedToGraph={() => setActiveStep('graph')}
              onInspectEvidence={(ev, title) => {
                setSelectedEvidence(ev);
                setInspectPaperTitle(title);
              }}
            />
          )}

          {activeStep === 'graph' && currentRequest && (
            <EvidenceGraphView
              request={currentRequest}
              onBackToScreening={() => setActiveStep('screening')}
              onProceedToSynthesis={() => setActiveStep('synthesis')}
            />
          )}

          {activeStep === 'synthesis' && currentRequest && (
            <LiteratureSynthesisView
              requestId={currentRequest.id}
            />
          )}

          {activeStep === 'counterevidence' && currentRequest && (
            <CounterevidenceView
              requestId={currentRequest.id}
            />
          )}

          {activeStep === 'verification' && currentRequest && (
            <ClaimVerificationView
              requestId={currentRequest.id}
            />
          )}

          {activeStep === 'assessment' && currentRequest && (
            <GapAssessmentView
              requestId={currentRequest.id}
            />
          )}

          {activeStep === 'report' && currentRequest && (
            <ReportGenerationView
              requestId={currentRequest.id}
            />
          )}

          {activeStep === 'evaluation' && evalRoute.experimentId && evalRoute.metricSlug ? (
            <MetricDetailView
              experimentId={evalRoute.experimentId}
              metricSlug={evalRoute.metricSlug}
              initialConfig={evalRoute.config}
              initialRunId={evalRoute.runId}
              initialDomain={evalRoute.domain}
              onNavigateMetric={navigateEvaluationUrl}
              onBackToEvaluation={() =>
                navigateEvaluationUrl(
                  `/evaluation/${encodeURIComponent(evalRoute.experimentId!)}?tab=${encodeURIComponent(lastDashboardTab || 'overview')}`
                )
              }
            />
          ) : activeStep === 'evaluation' && (
            <EvaluationDashboardView
              currentRequestId={currentRequest?.id}
              currentRequestTopic={currentRequest?.topic}
              initialExperimentId={lastDashboardExpId}
              initialTab={lastDashboardTab}
              onNavigateMetric={navigateEvaluationUrl}
              onSelectExperiment={(eid) => setLastDashboardExpId(eid)}
              onTabChange={(t) => setLastDashboardTab(t)}
            />
          )}

        </main>
      </div>

      {/* Modals */}
      <PaperModal
        paper={selectedPaper}
        onClose={() => setSelectedPaper(null)}
      />

      <EvidenceViewModal
        evidence={selectedEvidence}
        paperTitle={inspectPaperTitle}
        onClose={() => setSelectedEvidence(null)}
      />

      <HistoryModal
        isOpen={isHistoryOpen}
        onClose={() => setIsHistoryOpen(false)}
        onSelectRequest={handleSelectSavedRequest}
      />

      <McpModal
        isOpen={isMcpOpen}
        onClose={() => setIsMcpOpen(false)}
      />

      <WorkflowControlModal
        isOpen={isWorkflowOpen}
        requestId={currentRequest?.id || null}
        requestTopic={currentRequest?.topic}
        onClose={() => setIsWorkflowOpen(false)}
      />

      {/* Academic Footer */}
      <footer style={{ borderTop: '1px solid #e2e8f0', background: '#fff', padding: '0.85rem 1.5rem' }}>
        <div className="app-container" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem', fontSize: '0.74rem', color: '#64748b' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <FlaskConical size={14} color="#6366f1" />
            <span>MCP Multi-Agent Autonomous Literature Review Framework</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', fontFamily: 'JetBrains Mono, monospace', fontSize: '0.7rem' }}>
            <span>OpenAlex</span>
            <span>•</span>
            <span>Semantic Scholar</span>
            <span>•</span>
            <span>Crossref</span>
            <span>•</span>
            <span>arXiv</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
