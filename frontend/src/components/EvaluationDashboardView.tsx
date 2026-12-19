import React, { useEffect, useState } from 'react';
import {
  FlaskConical,
  Play,
  BarChart2,
  Database,
  ShieldAlert,
  Cpu,
  Users,
  Download,
  CheckCircle2,
  AlertCircle,
  Compass,
  Search,
  ArrowUpRight,
} from 'lucide-react';
import {
  BenchmarkDataset,
  ExperimentSummary,
  ExperimentDetail,
  HumanEvaluationSummary,
  LiveLLMStatus,
  LiveLLMBudgetEstimate,
  MetricDefinition,
} from '../types/evaluation';
import {
  listEvaluationDatasets,
  snapshotRequestToDataset,
  listExperiments,
  createExperiment,
  runExperiment,
  resumeExperiment,
  cancelExperiment,
  getExperimentDetail,
  runMcpBenchmark,
  runRobustnessStress,
  submitHumanEvaluation,
  getHumanEvaluationSummary,
  getLiveLlmStatus,
  testLiveLlmConnection,
  estimateLiveLlmExperiment,
  getMetricDefinitions,
} from '../services/api';
import {
  formatConfigurationName,
  formatGapClassLabel,
  formatMetricValue,
  formatPValue,
} from '../utils/metricFormatters';
import {
  STATIC_METRIC_CATALOG,
  buildMetricDetailUrl,
  resolveClientMetricMeta,
} from '../utils/metricRegistry';

interface EvaluationDashboardViewProps {
  currentRequestId?: string | null;
  currentRequestTopic?: string | null;
  initialExperimentId?: string | null;
  initialTab?: string | null;
  onNavigateMetric?: (url: string) => void;
  onSelectExperiment?: (expId: string) => void;
  onTabChange?: (tab: string) => void;
}

const HUMAN_RUBRIC_KEYS = [
  'literature_relevance',
  'thematic_synthesis',
  'study_comparison',
  'evidence_interpretation',
  'counterevidence_handling',
  'claim_verification',
  'gap_defensibility',
  'future_recommendations',
  'citation_correctness',
  'overall_usefulness',
];

export const EvaluationDashboardView: React.FC<EvaluationDashboardViewProps> = ({
  currentRequestId,
  currentRequestTopic,
  initialExperimentId,
  initialTab,
  onNavigateMetric,
  onSelectExperiment,
  onTabChange,
}) => {
  const [datasets, setDatasets] = useState<BenchmarkDataset[]>([]);
  const [experiments, setExperiments] = useState<ExperimentSummary[]>([]);
  const [selectedExp, setSelectedExp] = useState<ExperimentDetail | null>(null);
  const [humanSummary, setHumanSummary] = useState<HumanEvaluationSummary | null>(null);
  const [mcpRes, setMcpRes] = useState<Record<string, any> | null>(null);
  const [robRes, setRobRes] = useState<Record<string, any> | null>(null);
  const validInitTab = (initialTab && ['overview', 'explorer', 'cases', 'stats', 'datasets', 'mcp_stress', 'human'].includes(initialTab))
    ? (initialTab as 'overview' | 'explorer' | 'cases' | 'stats' | 'datasets' | 'mcp_stress' | 'human')
    : 'overview';
  const [activeTab, setActiveTabState] = useState<'overview' | 'explorer' | 'cases' | 'stats' | 'datasets' | 'mcp_stress' | 'human'>(validInitTab);
  const [cardConfig, setCardConfig] = useState<string>('full_framework');
  const [metricCatalog, setMetricCatalog] = useState<Record<string, MetricDefinition> | null>(null);
  const [explorerQuery, setExplorerQuery] = useState<string>('');
  const [explorerCategory, setExplorerCategory] = useState<string>('All');

  const setActiveTab = (tab: 'overview' | 'explorer' | 'cases' | 'stats' | 'datasets' | 'mcp_stress' | 'human') => {
    setActiveTabState(tab);
    onTabChange?.(tab);
  };

  // Live LLM Baseline Comparison state (disabled by default; temporary key NEVER persisted in storage)
  const [livePanelOpen, setLivePanelOpen] = useState<boolean>(false);
  const [includeLiveLlm, setIncludeLiveLlm] = useState<boolean>(false);
  const [llmStatus, setLlmStatus] = useState<LiveLLMStatus | null>(null);
  const [llmProvider, setLlmProvider] = useState<string>('gemini');
  const [llmModel, setLlmModel] = useState<string>('gemini-2.5-flash');
  const [tempApiKey, setTempApiKey] = useState<string>('');
  const [enableBaselineE, setEnableBaselineE] = useState<boolean>(true);
  const [enableBaselineF, setEnableBaselineF] = useState<boolean>(true);
  const [execProfile, setExecProfile] = useState<'connectivity_test' | 'economical_pilot' | 'research_evaluation' | 'custom'>('economical_pilot');
  const [execMode, setExecMode] = useState<'fresh' | 'replay'>('fresh');
  const [maxExpReqs, setMaxExpReqs] = useState<number>(50);
  const [confirmFreeTier, setConfirmFreeTier] = useState<boolean>(false);
  const [confirmDataSharing, setConfirmDataSharing] = useState<boolean>(false);
  const [connStatusMsg, setConnStatusMsg] = useState<string | null>(null);
  const [budgetEstimate, setBudgetEstimate] = useState<LiveLLMBudgetEstimate | null>(null);

  // Experiment creator inputs
  const [expName, setExpName] = useState<string>('4-Domain Comparative Benchmark & Ablations');
  const [expType, setExpType] = useState<string>('comparative_benchmark');
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>('');
  const [repetitions, setRepetitions] = useState<number>(1);
  const [seed, setSeed] = useState<number>(42);

  // Human eval inputs
  const [revId, setRevId] = useState<string>('reviewer_1');
  const [cfgLabel, setCfgLabel] = useState<string>('System_Alpha');
  const [scores, setScores] = useState<Record<string, number>>(() => {
    const init: Record<string, number> = {};
    HUMAN_RUBRIC_KEYS.forEach((k) => { init[k] = 4; });
    return init;
  });
  const [revComment, setRevComment] = useState<string>('');

  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadAll = async (expId?: string) => {
    setIsLoading(true);
    try {
      const [dss, exps, hum, lstat, mcat] = await Promise.all([
        listEvaluationDatasets(),
        listExperiments(),
        getHumanEvaluationSummary(expId),
        getLiveLlmStatus().catch(() => null),
        getMetricDefinitions().catch(() => null),
      ]);
      setDatasets(dss);
      setExperiments(exps);
      setHumanSummary(hum);
      if (mcat?.by_id) setMetricCatalog(mcat.by_id);
      if (lstat) {
        setLlmStatus(lstat);
        if (lstat.configured_provider) setLlmProvider(lstat.configured_provider);
        if (lstat.configured_model) setLlmModel(lstat.configured_model);
      }
      const targetId = expId || initialExperimentId || (exps.length > 0 ? exps[0].id : undefined);
      if (targetId) {
        const det = await getExperimentDetail(targetId);
        setSelectedExp(det);
        onSelectExperiment?.(det.id);
      }
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to load evaluation data');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadAll(initialExperimentId || undefined);
  }, []);

  const _buildSelectedLiveConfigs = () => {
    const out: string[] = [];
    if (enableBaselineE) out.push('live_llm_single_pass');
    if (enableBaselineF) out.push('live_llm_structured');
    return out;
  };

  const handleTestLiveConnection = async () => {
    setIsLoading(true);
    setErrorMsg(null);
    setConnStatusMsg(null);
    try {
      const res = await testLiveLlmConnection({
        provider: llmProvider,
        model: llmModel.trim(),
        api_key: tempApiKey.trim() || undefined,
      });
      setConnStatusMsg(`Connected to ${res.provider} (${res.provider_reported_model || res.requested_model}) in ${res.latency_ms} ms [${res.pricing_status}].`);
      const lstat = await getLiveLlmStatus().catch(() => null);
      if (lstat) setLlmStatus(lstat);
    } catch (e: any) {
      setErrorMsg(e.message || 'Live LLM connection check failed');
    } finally {
      setIsLoading(false);
    }
  };

  const handleEstimateBudget = async () => {
    setErrorMsg(null);
    try {
      const cfgs = ['full_framework', ..._buildSelectedLiveConfigs()];
      const est = await estimateLiveLlmExperiment({
        dataset_id: selectedDatasetId || null,
        selected_configurations: cfgs,
        repetitions,
        execution_profile: execProfile,
        max_requests_per_experiment: maxExpReqs,
      });
      setBudgetEstimate(est);
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to estimate Live LLM budget');
    }
  };

  const handleRunNewExperiment = async () => {
    if (includeLiveLlm) {
      const liveCfgs = _buildSelectedLiveConfigs();
      if (liveCfgs.length === 0) {
        setErrorMsg('Select at least Baseline E or Baseline F for Live LLM comparison.');
        return;
      }
      if (!confirmFreeTier || !confirmDataSharing) {
        setErrorMsg('Explicitly confirm free-tier eligibility / billing notice AND external data sharing before executing Live LLM requests.');
        return;
      }
    }
    setIsLoading(true);
    setErrorMsg(null);
    setStatusMsg(includeLiveLlm ? 'Executing benchmark + authorized Live LLM baseline requests...' : 'Executing real multi-domain benchmarks, baselines & ablations...');
    try {
      const payload: Record<string, any> = {
        name: expName.trim() || 'Phase 9 Benchmark Run',
        experiment_type: expType,
        dataset_id: selectedDatasetId || null,
        repetitions,
        random_seed: seed,
      };
      if (includeLiveLlm) {
        payload.include_live_llm = true;
        payload.execution_profile = execProfile;
        payload.evaluation_mode = 'fixed_corpus';
        payload.llm_config = {
          provider: llmProvider,
          model: llmModel.trim(),
          temperature: 0.0,
          max_output_tokens: 2048,
          max_requests_per_experiment: maxExpReqs,
          confirm_free_tier_or_authorized: confirmFreeTier,
          confirm_data_sharing: confirmDataSharing,
          use_cache: execMode === 'replay',
          execution_mode: execMode,
          execution_profile: execProfile,
        };
      }
      const created = await createExperiment(payload);
      const done = await runExperiment(created.id, includeLiveLlm ? (tempApiKey.trim() || undefined) : undefined);
      setSelectedExp(done);
      setStatusMsg(`Finished '${done.name}' with status '${done.status}' (${done.runs.length} runs, ${done.results.length} logged metrics).`);
      const exps = await listExperiments();
      setExperiments(exps);
      const lstat = await getLiveLlmStatus().catch(() => null);
      if (lstat) setLlmStatus(lstat);
      setActiveTab('overview');
    } catch (e: any) {
      setErrorMsg(e.message || 'Experiment execution failed');
    } finally {
      setIsLoading(false);
    }
  };

  const handleResumeSelected = async () => {
    if (!selectedExp) return;
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const done = await resumeExperiment(selectedExp.id, tempApiKey.trim() || undefined);
      setSelectedExp(done);
      setStatusMsg(`Resumed '${done.name}' -> status '${done.status}'.`);
      setExperiments(await listExperiments());
    } catch (e: any) {
      setErrorMsg(e.message || 'Resume failed');
    } finally {
      setIsLoading(false);
    }
  };

  const handleCancelSelected = async () => {
    if (!selectedExp) return;
    setIsLoading(true);
    try {
      await cancelExperiment(selectedExp.id);
      await loadAll(selectedExp.id);
      setStatusMsg('Cancelled experiment safely.');
    } catch (e: any) {
      setErrorMsg(e.message || 'Cancel failed');
    } finally {
      setIsLoading(false);
    }
  };

  const handleSnapshotCurrent = async () => {
    if (!currentRequestId) return;
    setIsLoading(true);
    try {
      await snapshotRequestToDataset(currentRequestId);
      setStatusMsg('Captured leakage-isolated snapshot from active research request.');
      await loadAll(selectedExp?.id);
    } catch (e: any) {
      setErrorMsg(e.message || 'Snapshot failed');
    } finally {
      setIsLoading(false);
    }
  };

  const handleRunMcpAndStress = async () => {
    setIsLoading(true);
    try {
      const [m, r] = await Promise.all([runMcpBenchmark(), runRobustnessStress()]);
      setMcpRes(m);
      setRobRes(r);
      setActiveTab('mcp_stress');
    } catch (e: any) {
      setErrorMsg(e.message || 'Diagnostic suite failed');
    } finally {
      setIsLoading(false);
    }
  };

  const handleSubmitHuman = async () => {
    setIsLoading(true);
    try {
      await submitHumanEvaluation({
        experiment_id: selectedExp?.id || null,
        configuration_label: cfgLabel,
        reviewer_id: revId.trim() || 'reviewer_1',
        is_blinded: true,
        scores,
        reviewer_comments: revComment.trim() || null,
      });
      setStatusMsg(`Recorded genuine human evaluation from '${revId}' cleanly.`);
      const hum = await getHumanEvaluationSummary(selectedExp?.id);
      setHumanSummary(hum);
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to save human evaluation');
    } finally {
      setIsLoading(false);
    }
  };

  const summaryData = selectedExp?.comparison_reports?.length
    ? selectedExp.comparison_reports[selectedExp.comparison_reports.length - 1]?.statistical_summary
    : null;
  const cfgMap: Record<string, any> = summaryData?.configurations || {};
  const cfgEntries = Object.entries(cfgMap);
  const calBins: any[] = summaryData?.calibration_bins_full || [];
  const effectiveCardCfg = cfgMap[cardConfig] ? cardConfig : (cfgMap.full_framework ? 'full_framework' : (cfgEntries[0]?.[0] || 'full_framework'));
  const cardCfgStats = cfgMap[effectiveCardCfg] || {};

  const openMetricPage = (
    e: React.MouseEvent,
    metricIdOrSlug: string,
    opts?: { config?: string | null; tab?: string | null }
  ) => {
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) return;
    if (!selectedExp || !onNavigateMetric) return;
    e.preventDefault();
    onSelectExperiment?.(selectedExp.id);
    onNavigateMetric(
      buildMetricDetailUrl(selectedExp.id, metricIdOrSlug, {
        config: opts?.config ?? effectiveCardCfg,
        tab: opts?.tab ?? activeTab,
      })
    );
  };

  const getObservedForConfig = (metricId: string, cfgId: string): { value: number | null; available: boolean } => {
    const st = cfgMap[cfgId];
    if (!st) {
      if (metricId === 'mcp_overhead') {
        const mv = (mcpRes || summaryData?.mcp_evaluation)?.mcp_serialization_overhead_ms;
        return { value: mv ?? null, available: mv !== null && mv !== undefined };
      }
      if (metricId === 'robustness_pass_rate') {
        const rv = (robRes || summaryData?.robustness_evaluation)?.robustness_pass_rate;
        return { value: rv ?? null, available: rv !== null && rv !== undefined };
      }
      return { value: null, available: false };
    }
    const statBlock = st[metricId];
    if (statBlock && typeof statBlock === 'object' && 'mean' in statBlock) {
      return { value: statBlock.mean ?? null, available: statBlock.mean !== null && statBlock.mean !== undefined };
    }
    if (metricId === 'execution_duration_ms') {
      const v = st.runtime_stats?.mean ?? null;
      return { value: v, available: v !== null && v !== undefined };
    }
    if (metricId === 'memory_mb_delta') return { value: st.mean_memory_mb ?? null, available: st.mean_memory_mb !== null && st.mean_memory_mb !== undefined };
    if (metricId === 'db_query_count') return { value: st.mean_db_queries ?? null, available: st.mean_db_queries !== null && st.mean_db_queries !== undefined };
    if (metricId === 'payload_token_estimate') return { value: st.mean_payload_tokens ?? null, available: st.mean_payload_tokens !== null && st.mean_payload_tokens !== undefined };
    if (metricId === 'llm_tokens_used') return { value: st.total_llm_tokens ?? null, available: st.total_llm_tokens !== null && st.total_llm_tokens !== undefined };
    if (metricId === 'hosted_llm_cost_usd') return { value: st.cost_usd ?? null, available: st.cost_usd !== null && st.cost_usd !== undefined };
    if (metricId === 'classification_consistency') return { value: st.classification_consistency ?? null, available: st.classification_consistency !== null && st.classification_consistency !== undefined };
    if (metricId === 'mcp_overhead') {
      const mv = (mcpRes || summaryData?.mcp_evaluation)?.mcp_serialization_overhead_ms;
      return { value: mv ?? null, available: mv !== null && mv !== undefined };
    }
    if (metricId === 'robustness_pass_rate') {
      const rv = (robRes || summaryData?.robustness_evaluation)?.robustness_pass_rate;
      return { value: rv ?? null, available: rv !== null && rv !== undefined };
    }
    if (metricId === 'cohens_kappa') return { value: humanSummary?.summary?.cohens_kappa ?? null, available: humanSummary?.summary?.cohens_kappa !== null && humanSummary?.summary?.cohens_kappa !== undefined };
    if (metricId === 'fleiss_kappa') return { value: humanSummary?.summary?.fleiss_kappa ?? null, available: humanSummary?.summary?.fleiss_kappa !== null && humanSummary?.summary?.fleiss_kappa !== undefined };
    if (metricId === 'human_rubric_score') {
      const scoresMap = humanSummary?.summary?.mean_scores_by_config;
      const vals = scoresMap ? Object.values(scoresMap) : [];
      if (!vals.length) return { value: null, available: false };
      return { value: Number((vals.reduce((a, b) => a + b, 0) / vals.length).toFixed(3)), available: true };
    }
    const paired = summaryData?.paired_comparisons_vs_full || {};
    const targetCmpKey = cfgId !== 'full_framework' ? cfgId : Object.keys(paired)[0];
    if (targetCmpKey && paired[targetCmpKey]) {
      const cmp = paired[targetCmpKey];
      if (metricId === 'p_value') return { value: cmp.mcnemar?.p_value ?? null, available: cmp.mcnemar?.p_value !== null && cmp.mcnemar?.p_value !== undefined };
      if (metricId === 'adjusted_p_value') return { value: cmp.mcnemar?.p_value_bonferroni ?? null, available: cmp.mcnemar?.p_value_bonferroni !== null && cmp.mcnemar?.p_value_bonferroni !== undefined };
      if (metricId === 'cohens_d') return { value: cmp.cohens_d_gap_accuracy ?? null, available: cmp.cohens_d_gap_accuracy !== null && cmp.cohens_d_gap_accuracy !== undefined };
    }
    if (metricId === 'bootstrap_ci') {
      return { value: st.gap_accuracy?.mean ?? null, available: st.gap_accuracy?.ci95_low !== undefined };
    }
    return { value: null, available: false };
  };

  const SUMMARY_CARD_IDS = [
    'false_gap_rate',
    'gap_accuracy',
    'gap_macro_f1',
    'genuine_gap_recall',
    'counterevidence_recall',
    'evidence_grounding_rate',
    'citation_precision',
    'ece',
    'execution_duration_ms',
  ];

  const ALL_CATEGORIES = ['All', ...Array.from(new Set(STATIC_METRIC_CATALOG.map((m) => m.category)))];
  const filteredExplorerMetrics = STATIC_METRIC_CATALOG.filter((m) => {
    const catOk = explorerCategory === 'All' || m.category === explorerCategory;
    if (!catOk) return false;
    const q = explorerQuery.trim().toLowerCase();
    if (!q) return true;
    return (
      m.displayName.toLowerCase().includes(q) ||
      m.abbreviation.toLowerCase().includes(q) ||
      m.id.toLowerCase().includes(q) ||
      m.category.toLowerCase().includes(q) ||
      m.summary.toLowerCase().includes(q)
    );
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', color: '#e2e8f0' }}>
      <style>{`
        .metric-card-link {
          display: flex;
          flex-direction: column;
          justify-content: space-between;
          background: #1e293b;
          border: 1px solid rgba(148, 163, 184, 0.2);
          border-radius: 0.65rem;
          padding: 0.85rem 0.95rem;
          text-decoration: none;
          color: #f8fafc;
          cursor: pointer;
          transition: border-color 140ms ease, background-color 140ms ease, transform 140ms ease;
        }
        .metric-card-link:hover {
          border-color: #38bdf8;
          background: #233249;
          transform: translateY(-1px);
        }
        .metric-card-link:focus-visible, .metric-inline-link:focus-visible {
          outline: 2px solid #38bdf8;
          outline-offset: 2px;
        }
        .metric-inline-link {
          color: inherit;
          text-decoration: underline;
          text-decoration-color: rgba(56, 189, 248, 0.45);
          text-underline-offset: 3px;
          cursor: pointer;
        }
        .metric-inline-link:hover {
          color: #38bdf8;
          text-decoration-color: #38bdf8;
        }
      `}</style>
      {/* Header Banner */}
      <div style={{
        background: 'linear-gradient(135deg, #0f172a 0%, #1e1b4b 55%, #0c2d48 100%)',
        border: '1px solid rgba(56,189,248,0.3)',
        borderRadius: '0.85rem',
        padding: '1.25rem 1.5rem',
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.3rem' }}>
              <FlaskConical size={20} color="#38bdf8" />
              <h2 style={{ margin: 0, fontSize: '1.2rem', fontWeight: 800, color: '#fff' }}>
                Phase 9: Experimental Evaluation, Benchmarking & Ablation Dashboard
              </h2>
            </div>
            <p style={{ margin: 0, fontSize: '0.82rem', color: '#94a3b8' }}>
              Multi-domain benchmarking across CS/AI, Healthcare, Climate & Software Engineering with ablation isolation, calibration ECE, MCP overhead telemetry & blinded human rubric validation.
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            <button title="Run MCP & Stress Audit" onClick={handleRunMcpAndStress} disabled={isLoading} style={{ background: 'rgba(168,85,247,0.2)', color: '#d8b4fe', border: '1px solid rgba(168,85,247,0.45)', borderRadius: '0.45rem', padding: '0.45rem 0.85rem', fontSize: '0.78rem', fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
              <Cpu size={14} /> Run MCP & Stress Audit
            </button>
          </div>
        </div>

        {/* KPI Strip */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.6rem', marginTop: '1rem' }}>
          {[
            { label: 'Frozen Datasets', val: `${datasets.length}` },
            { label: 'Total Experiments', val: `${experiments.length}` },
            { label: 'Completed', val: `${experiments.filter((e) => e.status === 'completed').length}` },
            { label: 'Failed', val: `${experiments.filter((e) => e.status === 'failed').length}` },
            { label: 'Human Submissions', val: `${humanSummary?.summary.submissions_count || 0}` },
          ].map((k) => (
            <div key={k.label} style={{ background: 'rgba(15,23,42,0.65)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: '0.5rem', padding: '0.5rem 0.7rem' }}>
              <div style={{ fontSize: '0.65rem', color: '#94a3b8', textTransform: 'uppercase' }}>{k.label}</div>
              <div style={{ fontSize: '0.95rem', fontWeight: 800, color: '#fff' }}>{k.val}</div>
            </div>
          ))}
        </div>
      </div>

      {statusMsg && (
        <div style={{ background: 'rgba(16,185,129,0.15)', border: '1px solid rgba(16,185,129,0.4)', borderRadius: '0.5rem', padding: '0.6rem 0.9rem', fontSize: '0.8rem', color: '#6ee7b7', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <CheckCircle2 size={16} /> {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div style={{ background: 'rgba(244,63,94,0.15)', border: '1px solid rgba(244,63,94,0.4)', borderRadius: '0.5rem', padding: '0.6rem 0.9rem', fontSize: '0.8rem', color: '#fda4af', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <AlertCircle size={16} /> {errorMsg}
        </div>
      )}

      {/* Experiment Runner Bar */}
      <div style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.75rem', padding: '1rem' }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 155px), 1fr))', gap: '0.6rem', alignItems: 'end' }}>
          <div>
            <label htmlFor="runner-exp-name" style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Experiment Name</label>
            <input id="runner-exp-name" value={expName} onChange={(e) => setExpName(e.target.value)} style={{ width: '100%', padding: '0.45rem 0.65rem', background: '#1e293b', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.45rem', color: '#fff', fontSize: '0.8rem' }} />
          </div>
          <div>
            <label htmlFor="runner-exp-type" style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Study Type</label>
            <select id="runner-exp-type" value={expType} onChange={(e) => setExpType(e.target.value)} style={{ width: '100%', padding: '0.45rem', background: '#1e293b', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.45rem', color: '#fff', fontSize: '0.78rem' }}>
              <option value="comparative_benchmark">Full Baselines + Ablations</option>
              <option value="ablation_study">Ablation Study Only</option>
              <option value="mcp_benchmark">MCP Overhead Comparison</option>
              <option value="robustness_stress">Robustness Stress Suite</option>
            </select>
          </div>
          <div>
            <label htmlFor="runner-dataset-id" style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Benchmark Dataset</label>
            <select id="runner-dataset-id" value={selectedDatasetId} onChange={(e) => setSelectedDatasetId(e.target.value)} style={{ width: '100%', padding: '0.45rem', background: '#1e293b', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.45rem', color: '#fff', fontSize: '0.78rem' }}>
              <option value="">All 4 Frozen Domains (Default)</option>
              {datasets.map((d) => <option key={d.id} value={d.id}>{d.domain}: {d.name.slice(0, 32)}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="runner-reps" style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Reps</label>
            <input id="runner-reps" type="number" min={1} max={10} value={repetitions} onChange={(e) => setRepetitions(Number(e.target.value))} style={{ width: '100%', padding: '0.45rem', background: '#1e293b', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.45rem', color: '#fff', fontSize: '0.8rem' }} />
          </div>
          <div>
            <label htmlFor="runner-seed" style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Seed</label>
            <input id="runner-seed" type="number" value={seed} onChange={(e) => setSeed(Number(e.target.value))} style={{ width: '100%', padding: '0.45rem', background: '#1e293b', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.45rem', color: '#fff', fontSize: '0.8rem' }} />
          </div>
          <button title="Run Experiment" onClick={handleRunNewExperiment} disabled={isLoading} style={{ background: 'linear-gradient(135deg, #6366f1, #38bdf8)', color: '#fff', border: 'none', borderRadius: '0.45rem', padding: '0.5rem 1rem', fontSize: '0.78rem', fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.35rem', height: 34 }}>
            <Play size={14} /> Run Experiment
          </button>
        </div>

        {experiments.length > 0 && (
          <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap', marginTop: '0.8rem', alignItems: 'center' }}>
            <span style={{ fontSize: '0.72rem', color: '#94a3b8' }}>Saved Runs:</span>
            {experiments.slice(0, 6).map((ex) => (
              <button title="Load this saved evaluation experiment into the dashboard" key={ex.id} onClick={() => loadAll(ex.id)} style={{
                padding: '0.26rem 0.6rem', borderRadius: '0.35rem', fontSize: '0.72rem', cursor: 'pointer',
                border: selectedExp?.id === ex.id ? '1px solid #38bdf8' : '1px solid rgba(255,255,255,0.12)',
                background: selectedExp?.id === ex.id ? 'rgba(56,189,248,0.2)' : '#1e293b', color: '#e2e8f0',
              }}>
                {ex.name.slice(0, 28)} ({ex.status})
              </button>
            ))}
            {selectedExp && (selectedExp.status === 'paused_quota_limit' || selectedExp.status === 'partially_completed') && (
              <button title="Resume a paused live LLM evaluation run" onClick={handleResumeSelected} disabled={isLoading} style={{ padding: '0.26rem 0.7rem', borderRadius: '0.35rem', fontSize: '0.72rem', fontWeight: 700, cursor: 'pointer', background: '#10b981', color: '#022c22', border: 'none' }}>
                Resume Paused Run
              </button>
            )}
            {selectedExp && selectedExp.status === 'running' && (
              <button title="Cancel the active evaluation run" onClick={handleCancelSelected} disabled={isLoading} style={{ padding: '0.26rem 0.7rem', borderRadius: '0.35rem', fontSize: '0.72rem', fontWeight: 700, cursor: 'pointer', background: '#f43f5e', color: '#fff', border: 'none' }}>
                Cancel
              </button>
            )}
          </div>
        )}

        {/* Collapsible Live LLM Baseline Comparison Panel */}
        <div style={{ marginTop: '0.85rem', borderTop: '1px solid rgba(255,255,255,0.08)', paddingTop: '0.75rem' }}>
          <button title="Show or hide Live LLM Baseline Comparison configuration and budget controls"
            type="button"
            onClick={() => setLivePanelOpen(!livePanelOpen)}
            style={{ background: 'rgba(56,189,248,0.12)', color: '#7dd3fc', border: '1px solid rgba(56,189,248,0.35)', borderRadius: '0.45rem', padding: '0.4rem 0.8rem', fontSize: '0.76rem', fontWeight: 700, cursor: 'pointer' }}
          >
            {livePanelOpen ? '▼' : '▶'} Live LLM Baseline Comparison {includeLiveLlm ? '(Enabled)' : '(Opt-In / Disabled by Default)'}
          </button>

          {livePanelOpen && (
            <div style={{ marginTop: '0.75rem', background: '#1e293b', borderRadius: '0.6rem', padding: '0.9rem', border: '1px solid rgba(56,189,248,0.22)', display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
                <label style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontSize: '0.8rem', fontWeight: 700, color: '#fff', cursor: 'pointer' }}>
                  <input type="checkbox" checked={includeLiveLlm} onChange={(e) => setIncludeLiveLlm(e.target.checked)} />
                  Enable Live LLM Baseline Comparison (Baselines E / F)
                </label>
                {llmStatus && (
                  <span style={{ fontSize: '0.72rem', color: '#94a3b8' }}>
                    Daily App Budget: <strong style={{ color: '#38bdf8' }}>{llmStatus.quota_usage?.requests_today ?? 0} / {llmStatus.quota_limits?.max_requests_per_day ?? 50}</strong> · Env Key: <strong>{llmStatus.default_credentials_configured ? 'Configured' : 'Not set'}</strong>
                  </span>
                )}
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: '0.6rem' }}>
                <div>
                  <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Provider</label>
                  <select value={llmProvider} onChange={(e) => setLlmProvider(e.target.value)} style={{ width: '100%', padding: '0.4rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.4rem', fontSize: '0.76rem' }}>
                    <option value="gemini">Google Gemini (Free-Tier Candidate)</option>
                    <option value="groq">Groq (Free-Tier Candidate)</option>
                    <option value="openrouter">OpenRouter (:free models)</option>
                    <option value="ollama">Ollama (Local Inference)</option>
                    <option value="openai">OpenAI (Paid/Authorized)</option>
                  </select>
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Model Identifier</label>
                  <input value={llmModel} onChange={(e) => setLlmModel(e.target.value)} placeholder="e.g. gemini-2.5-flash" style={{ width: '100%', padding: '0.4rem 0.55rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.4rem', fontSize: '0.76rem' }} />
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Temporary API Key (Memory Only)</label>
                  <input type="password" value={tempApiKey} onChange={(e) => setTempApiKey(e.target.value)} placeholder="Optional if .env or Ollama" autoComplete="off" style={{ width: '100%', padding: '0.4rem 0.55rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.4rem', fontSize: '0.76rem' }} />
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Execution Profile</label>
                  <select value={execProfile} onChange={(e) => setExecProfile(e.target.value as any)} style={{ width: '100%', padding: '0.4rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.4rem', fontSize: '0.76rem' }}>
                    <option value="connectivity_test">Profile A: Connectivity Test (1 gap)</option>
                    <option value="economical_pilot">Profile B: Economical Pilot (8 gaps)</option>
                    <option value="research_evaluation">Profile C: Research Evaluation</option>
                    <option value="custom">Custom</option>
                  </select>
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Cache / Mode</label>
                  <select value={execMode} onChange={(e) => setExecMode(e.target.value as any)} style={{ width: '100%', padding: '0.4rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.4rem', fontSize: '0.76rem' }}>
                    <option value="fresh">Fresh Experimental Trial</option>
                    <option value="replay">Development Replay (Cached)</option>
                  </select>
                </div>
                <div>
                  <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Max Requests / Exp</label>
                  <input type="number" min={1} max={500} value={maxExpReqs} onChange={(e) => setMaxExpReqs(Number(e.target.value))} style={{ width: '100%', padding: '0.4rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.4rem', fontSize: '0.76rem' }} />
                </div>
              </div>

              <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', alignItems: 'center', fontSize: '0.76rem' }}>
                <label style={{ display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
                  <input type="checkbox" checked={enableBaselineE} onChange={(e) => setEnableBaselineE(e.target.checked)} />
                  Baseline E (`live_llm_single_pass`)
                </label>
                <label style={{ display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
                  <input type="checkbox" checked={enableBaselineF} onChange={(e) => setEnableBaselineF(e.target.checked)} />
                  Baseline F (`live_llm_structured`)
                </label>
                <button title="Test Connection (1 req)" type="button" onClick={handleTestLiveConnection} disabled={isLoading} style={{ background: 'rgba(16,185,129,0.18)', color: '#6ee7b7', border: '1px solid rgba(16,185,129,0.4)', borderRadius: '0.35rem', padding: '0.32rem 0.65rem', fontSize: '0.73rem', fontWeight: 700, cursor: 'pointer' }}>
                  Test Connection (1 req)
                </button>
                <button title="Preview Request & Token Budget" type="button" onClick={handleEstimateBudget} disabled={isLoading} style={{ background: 'rgba(251,191,36,0.16)', color: '#fde68a', border: '1px solid rgba(251,191,36,0.4)', borderRadius: '0.35rem', padding: '0.32rem 0.65rem', fontSize: '0.73rem', fontWeight: 700, cursor: 'pointer' }}>
                  Preview Request & Token Budget
                </button>
              </div>

              {connStatusMsg && (
                <div style={{ fontSize: '0.74rem', color: '#6ee7b7' }}>{connStatusMsg}</div>
              )}

              {budgetEstimate && (
                <div style={{ background: '#0f172a', padding: '0.6rem 0.75rem', borderRadius: '0.45rem', fontSize: '0.73rem', color: '#cbd5e1', border: '1px solid rgba(255,255,255,0.08)' }}>
                  <div>
                    <strong>Pre-Execution Estimate:</strong> {budgetEstimate.num_gaps} gap(s) × {budgetEstimate.num_live_baselines} live baseline(s) × {budgetEstimate.repetitions} rep(s) = <strong>{budgetEstimate.nominal_requests}</strong> nominal API request(s) (max {budgetEstimate.worst_case_requests_with_retries} with retries), ~<strong>{budgetEstimate.estimated_max_total_tokens.toLocaleString()}</strong> max total tokens.
                  </div>
                  <div style={{ color: budgetEstimate.within_application_budget ? '#6ee7b7' : '#fda4af', marginTop: 4 }}>
                    {budgetEstimate.within_application_budget ? 'Within configured application budget.' : budgetEstimate.budget_warnings.join(' ')}
                  </div>
                </div>
              )}

              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem', fontSize: '0.72rem', color: '#fbbf24' }}>
                <div>Notice: Application request limits cannot guarantee zero provider billing, and corpus text will be sent to the selected provider endpoint.</div>
                <label style={{ display: 'flex', alignItems: 'center', gap: 6, color: '#e2e8f0', cursor: 'pointer' }}>
                  <input type="checkbox" checked={confirmFreeTier} onChange={(e) => setConfirmFreeTier(e.target.checked)} />
                  I confirm the selected provider/model is free-tier eligible or explicitly authorized for this evaluation.
                </label>
                <label style={{ display: 'flex', alignItems: 'center', gap: 6, color: '#e2e8f0', cursor: 'pointer' }}>
                  <input type="checkbox" checked={confirmDataSharing} onChange={(e) => setConfirmDataSharing(e.target.checked)} />
                  I authorize sending non-confidential benchmark corpus text to the selected provider.
                </label>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Workspace Tabs */}
      <div style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', overflow: 'hidden' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.7rem 1rem', background: 'rgba(30,41,59,0.75)', borderBottom: '1px solid rgba(255,255,255,0.08)', flexWrap: 'wrap', gap: '0.5rem' }}>
          <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
            {[
              { id: 'overview', label: 'Charts & Ablations', icon: BarChart2 },
              { id: 'explorer', label: `Metric Explorer (${STATIC_METRIC_CATALOG.length})`, icon: Compass },
              { id: 'cases', label: 'Case-by-Case Inspection', icon: FlaskConical },
              { id: 'stats', label: 'Statistical & Calibration', icon: ShieldAlert },
              { id: 'datasets', label: `Datasets (${datasets.length})`, icon: Database },
              { id: 'mcp_stress', label: 'MCP & Stress Suite', icon: Cpu },
              { id: 'human', label: 'Human Evaluation', icon: Users },
            ].map((t) => {
              const Icon = t.icon;
              const active = activeTab === t.id;
              return (
                <button title={`Switch to ${t.label}`} key={t.id} onClick={() => setActiveTab(t.id as any)} style={{
                  display: 'flex', alignItems: 'center', gap: '0.35rem', padding: '0.4rem 0.72rem', borderRadius: '0.45rem',
                  fontSize: '0.75rem', fontWeight: 700, cursor: 'pointer',
                  border: active ? '1px solid #6366f1' : '1px solid transparent',
                  background: active ? 'rgba(99,102,241,0.25)' : 'transparent', color: active ? '#fff' : '#94a3b8',
                }}>
                  <Icon size={14} /> {t.label}
                </button>
              );
            })}
          </div>
          {selectedExp && (
            <div style={{ display: 'flex', gap: '0.35rem' }}>
              {(['json', 'csv', 'markdown', 'pdf'] as const).map((fmt) => (
                <a key={fmt} href={`/api/evaluation/experiments/${selectedExp.id}/export?format=${fmt}`} style={{
                  background: 'rgba(56,189,248,0.16)', color: '#38bdf8', textDecoration: 'none', borderRadius: '0.35rem',
                  padding: '0.28rem 0.6rem', fontSize: '0.7rem', fontWeight: 700, textTransform: 'uppercase', display: 'flex', alignItems: 'center', gap: 4,
                }}>
                  <Download size={11} /> {fmt}
                </a>
              ))}
            </div>
          )}
        </div>

        {/* Tab 1: Clickable Final Evaluation Metric Cards + SVG Chart + Interactive Comparison Matrix */}
        {activeTab === 'overview' && (
          <div style={{ padding: '1rem', display: 'flex', flexDirection: 'column', gap: '1.15rem' }}>
            {cfgEntries.length > 0 && selectedExp ? (
              <>
                {/* Interactive Clickable Metric Cards */}
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.6rem', marginBottom: '0.65rem' }}>
                    <div>
                      <div style={{ fontSize: '0.9rem', fontWeight: 800, color: '#f8fafc' }}>
                        Final Evaluation Metrics — {formatConfigurationName(effectiveCardCfg)}
                      </div>
                      <div style={{ fontSize: '0.74rem', color: '#94a3b8' }}>
                        Click any metric card below to open its dedicated formula, observed breakdown, baseline/ablation delta, and limitations page.
                      </div>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                      <label htmlFor="overview-config-select" style={{ fontSize: '0.72rem', color: '#94a3b8' }}>Inspect Configuration:</label>
                      <select
                        id="overview-config-select"
                        value={effectiveCardCfg}
                        onChange={(e) => setCardConfig(e.target.value)}
                        style={{ padding: '0.34rem 0.6rem', background: '#1e293b', color: '#fff', border: '1px solid rgba(56,189,248,0.35)', borderRadius: '0.4rem', fontSize: '0.74rem' }}
                      >
                        {cfgEntries.map(([c]) => (
                          <option key={c} value={c}>{formatConfigurationName(c)}</option>
                        ))}
                      </select>
                    </div>
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 230px), 1fr))', gap: '0.7rem' }}>
                    {SUMMARY_CARD_IDS.map((mid) => {
                      const meta = resolveClientMetricMeta(mid, metricCatalog);
                      const obs = getObservedForConfig(mid, effectiveCardCfg);
                      const href = buildMetricDetailUrl(selectedExp.id, meta.slug, { config: effectiveCardCfg, tab: 'overview' });
                      const dirTxt = meta.preferredDirection === 'lower' ? 'Lower is better' : (meta.preferredDirection === 'higher' ? 'Higher is better' : 'Context-dependent');
                      const valFormatted = formatMetricValue(obs.value, meta.valueType, {
                        precision: 'summary',
                        missingLabel: 'Not available',
                      });
                      const isPrimary = mid === 'false_gap_rate';
                      return (
                        <a
                          key={mid}
                          href={href}
                          onClick={(e) => openMetricPage(e, meta.slug, { config: effectiveCardCfg, tab: 'overview' })}
                          className="metric-card-link"
                          aria-label={`Explore ${meta.displayName}: ${valFormatted}. ${dirTxt}.`}
                          style={isPrimary ? { borderColor: 'rgba(56,189,248,0.45)' } : undefined}
                        >
                          <div>
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '0.4rem' }}>
                              <span style={{ fontSize: '0.67rem', fontWeight: 700, color: '#7dd3fc', textTransform: 'uppercase' }}>
                                {meta.abbreviation} · {meta.category}
                              </span>
                              <ArrowUpRight size={14} color="#7dd3fc" style={{ flexShrink: 0 }} />
                            </div>
                            <div style={{ fontSize: '0.84rem', fontWeight: 700, color: '#f8fafc', marginTop: '0.2rem' }}>
                              {meta.displayName}
                            </div>
                            <div style={{ fontSize: '1.38rem', fontWeight: 800, color: obs.available ? (mid === 'false_gap_rate' && (obs.value ?? 0) === 0 ? '#34d399' : '#38bdf8') : '#94a3b8', margin: '0.3rem 0 0.2rem' }}>
                              {valFormatted}
                            </div>
                            <div style={{ fontSize: '0.7rem', color: '#94a3b8', marginBottom: '0.35rem' }}>
                              Unit: {meta.unit} · {dirTxt}
                            </div>
                            <div style={{ fontSize: '0.72rem', color: '#cbd5e1', lineHeight: 1.4 }}>
                              {meta.summary.length > 92 ? `${meta.summary.slice(0, 90)}…` : meta.summary}
                            </div>
                          </div>
                          <div style={{ marginTop: '0.55rem', paddingTop: '0.4rem', borderTop: '1px solid rgba(255,255,255,0.07)', fontSize: '0.71rem', fontWeight: 700, color: '#38bdf8', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <span>Explore Metric Details</span>
                            <span>→</span>
                          </div>
                        </a>
                      );
                    })}
                  </div>
                </div>

                {/* Comparison Bar Chart + Explicit Metric Navigation */}
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.45rem' }}>
                    <div style={{ fontSize: '0.84rem', fontWeight: 700, color: '#f8fafc' }}>
                      Research-Gap Classification Accuracy vs. False Research-Gap Rate (FGR) (N={summaryData?.total_gap_instances ?? 0} gap instances, Seed={selectedExp.random_seed})
                    </div>
                    <div style={{ display: 'flex', gap: '0.65rem', fontSize: '0.73rem' }}>
                      <a
                        href={buildMetricDetailUrl(selectedExp.id, 'gap-classification-accuracy', { config: effectiveCardCfg, tab: 'overview' })}
                        onClick={(e) => openMetricPage(e, 'gap_accuracy', { config: effectiveCardCfg })}
                        className="metric-inline-link"
                        style={{ color: '#6ee7b7', fontWeight: 700 }}
                      >
                        View Accuracy Details →
                      </a>
                      <a
                        href={buildMetricDetailUrl(selectedExp.id, 'false-research-gap-rate', { config: effectiveCardCfg, tab: 'overview' })}
                        onClick={(e) => openMetricPage(e, 'false_gap_rate', { config: effectiveCardCfg })}
                        className="metric-inline-link"
                        style={{ color: '#fda4af', fontWeight: 700 }}
                      >
                        View FGR Details →
                      </a>
                    </div>
                  </div>
                  <svg role="img" aria-label="Bar chart comparing Research-Gap Classification Accuracy and False Research-Gap Rate across evaluated configurations" viewBox={`0 0 ${Math.max(840, cfgEntries.length * 105 + 40)} 245`} style={{ width: '100%', background: '#1e293b', borderRadius: '0.6rem' }}>
                    {cfgEntries.map(([cfg, st], idx) => {
                      const acc = Number((st.gap_accuracy || {}).mean || 0);
                      const fgr = Number((st.false_gap_rate || {}).mean || 0);
                      const xBase = 24 + idx * 102;
                      const shortLbl = formatConfigurationName(cfg)
                        .replace('Baseline ', 'B.')
                        .replace(' — ', ' ')
                        .replace('Without ', 'No ')
                        .replace(' Approach', '')
                        .replace(' Prompt', '');
                      return (
                        <g key={cfg}>
                          <rect x={xBase} y={175 - acc * 140} width={28} height={Math.max(2, acc * 140)} rx={3} fill="#10b981" />
                          <text x={xBase + 14} y={170 - acc * 140} fill="#a7f3d0" fontSize="10" textAnchor="middle">{(acc * 100).toFixed(0)}%</text>
                          <rect x={xBase + 32} y={175 - fgr * 140} width={28} height={Math.max(2, fgr * 140)} rx={3} fill="#f43f5e" />
                          <text x={xBase + 46} y={170 - fgr * 140} fill="#fecdd3" fontSize="10" textAnchor="middle">{(fgr * 100).toFixed(0)}%</text>
                          <text x={xBase + 30} y={196} fill="#cbd5e1" fontSize="9.2" textAnchor="middle">
                            {shortLbl.slice(0, 15)}
                          </text>
                        </g>
                      );
                    })}
                    <rect x={24} y={216} width={10} height={10} fill="#10b981" /><text x={38} y={225} fill="#cbd5e1" fontSize="10">Research-Gap Classification Accuracy (Higher = Better)</text>
                    <rect x={340} y={216} width={10} height={10} fill="#f43f5e" /><text x={354} y={225} fill="#cbd5e1" fontSize="10">False Research-Gap Rate (Lower = Better)</text>
                  </svg>
                </div>

                {/* Clickable Configuration Comparison Table */}
                <div style={{ overflowX: 'auto' }}>
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.74rem' }}>
                    <thead>
                      <tr style={{ background: '#1e293b', textAlign: 'left', color: '#94a3b8' }}>
                        <th style={{ padding: '0.5rem', borderBottom: '1px solid rgba(255,255,255,0.08)' }}>Configuration</th>
                        <th style={{ padding: '0.5rem', borderBottom: '1px solid rgba(255,255,255,0.08)' }}>Type</th>
                        {[
                          { id: 'gap_accuracy', col: 'Classification Accuracy' },
                          { id: 'gap_macro_f1', col: 'Macro-F1' },
                          { id: 'false_gap_rate', col: 'False Gap Rate (FGR)' },
                          { id: 'genuine_gap_recall', col: 'Genuine Opp. Recall' },
                          { id: 'counterevidence_recall', col: 'Counterevidence Recall' },
                          { id: 'citation_validity', col: 'Citation Validity' },
                          { id: 'passage_validity', col: 'Passage Validity' },
                          { id: 'execution_duration_ms', col: 'Execution Time' },
                          { id: 'llm_tokens_used', col: 'LLM Tokens' },
                          { id: 'hosted_llm_cost_usd', col: 'LLM API Cost' },
                        ].map((colDef) => (
                          <th key={colDef.id} style={{ padding: '0.5rem', borderBottom: '1px solid rgba(255,255,255,0.08)' }}>
                            <a
                              href={buildMetricDetailUrl(selectedExp.id, colDef.id, { config: effectiveCardCfg, tab: 'overview' })}
                              onClick={(e) => openMetricPage(e, colDef.id, { config: effectiveCardCfg })}
                              className="metric-inline-link"
                              title={`Inspect ${resolveClientMetricMeta(colDef.id, metricCatalog).displayName}`}
                            >
                              {colDef.col}
                            </a>
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {cfgEntries.map(([cfg, st]) => {
                        const cfgType = cfg === 'full_framework' ? 'Proposed System' : st.is_live_llm ? 'Live LLM Baseline' : cfg.startsWith('ablation') ? 'Controlled Ablation' : 'Deterministic Baseline';
                        const cellMetricIds = [
                          'gap_accuracy',
                          'gap_macro_f1',
                          'false_gap_rate',
                          'genuine_gap_recall',
                          'counterevidence_recall',
                          'citation_validity',
                          'passage_validity',
                          'execution_duration_ms',
                          'llm_tokens_used',
                          'hosted_llm_cost_usd',
                        ];
                        return (
                          <tr key={cfg} style={{ borderBottom: '1px solid rgba(255,255,255,0.05)' }}>
                            <td style={{ padding: '0.48rem', fontWeight: 700, color: cfg === 'full_framework' ? '#38bdf8' : st.is_live_llm ? '#fbbf24' : '#e2e8f0' }}>
                              {formatConfigurationName(cfg)}
                            </td>
                            <td style={{ padding: '0.48rem', fontSize: '0.68rem', color: '#94a3b8' }}>{cfgType}</td>
                            {cellMetricIds.map((mid) => {
                              const meta = resolveClientMetricMeta(mid, metricCatalog);
                              const obs = getObservedForConfig(mid, cfg);
                              const cellUrl = buildMetricDetailUrl(selectedExp.id, meta.slug, { config: cfg, tab: 'overview' });
                              let txt = formatMetricValue(obs.value, meta.valueType, { precision: 'summary' });
                              if (mid === 'llm_tokens_used' && !obs.available) {
                                txt = st.is_live_llm ? 'Not recorded' : 'Offline (N/A)';
                              } else if (mid === 'hosted_llm_cost_usd' && !obs.available) {
                                txt = st.is_live_llm ? 'Unverified' : 'N/A (Offline)';
                              }
                              return (
                                <td key={mid} style={{ padding: '0.48rem' }}>
                                  <a
                                    href={cellUrl}
                                    onClick={(e) => openMetricPage(e, mid, { config: cfg })}
                                    className="metric-inline-link"
                                    style={mid === 'false_gap_rate' ? { color: (obs.value ?? 0) > 0 ? '#fda4af' : '#6ee7b7', fontWeight: 700 } : undefined}
                                    title={`Inspect ${meta.displayName} for ${formatConfigurationName(cfg)}`}
                                  >
                                    {txt}
                                  </a>
                                </td>
                              );
                            })}
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </>
            ) : (
              <div style={{ color: '#94a3b8', fontSize: '0.84rem' }}>Click "Run Experiment" above to execute all 4-domain comparative benchmarks and controlled ablations.</div>
            )}
          </div>
        )}

        {/* Tab 1A: Searchable Categorized Metric Explorer */}
        {activeTab === 'explorer' && (
          <div style={{ padding: '1rem', display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.6rem' }}>
              <div style={{ position: 'relative', flex: '1 1 280px', maxWidth: 420 }}>
                <Search size={14} color="#94a3b8" style={{ position: 'absolute', left: 10, top: 10 }} />
                <input
                  value={explorerQuery}
                  onChange={(e) => setExplorerQuery(e.target.value)}
                  placeholder="Search metrics by name, abbreviation, category, or ID..."
                  aria-label="Search Phase 9 metrics"
                  style={{ width: '100%', padding: '0.45rem 0.7rem 0.45rem 2rem', background: '#1e293b', color: '#fff', border: '1px solid rgba(255,255,255,0.14)', borderRadius: '0.45rem', fontSize: '0.78rem' }}
                />
              </div>
              <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                {ALL_CATEGORIES.map((cat) => (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => setExplorerCategory(cat)}
                    style={{
                      padding: '0.32rem 0.65rem', borderRadius: '999px', fontSize: '0.71rem', fontWeight: 700, cursor: 'pointer',
                      background: explorerCategory === cat ? 'rgba(56,189,248,0.2)' : '#1e293b',
                      color: explorerCategory === cat ? '#7dd3fc' : '#cbd5e1',
                      border: explorerCategory === cat ? '1px solid #38bdf8' : '1px solid rgba(255,255,255,0.08)',
                    }}
                  >
                    {cat}
                  </button>
                ))}
              </div>
            </div>

            {selectedExp ? (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: '0.7rem' }}>
                {filteredExplorerMetrics.map((m) => {
                  const obs = getObservedForConfig(m.id, effectiveCardCfg);
                  const valStr = obs.available
                    ? formatMetricValue(obs.value, m.valueType, { precision: 'detail' })
                    : 'Not measured / Unavailable';
                  const href = buildMetricDetailUrl(selectedExp.id, m.slug, { config: effectiveCardCfg, tab: 'explorer' });
                  return (
                    <a
                      key={m.id}
                      href={href}
                      onClick={(e) => openMetricPage(e, m.slug, { config: effectiveCardCfg, tab: 'explorer' })}
                      className="metric-card-link"
                    >
                      <div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.68rem', color: '#7dd3fc', fontWeight: 700 }}>
                          <span>{m.category}</span>
                          <span>{m.abbreviation}</span>
                        </div>
                        <div style={{ fontSize: '0.86rem', fontWeight: 800, color: '#fff', marginTop: 4 }}>{m.displayName}</div>
                        <div style={{ fontSize: '1.05rem', fontWeight: 700, color: obs.available ? '#38bdf8' : '#94a3b8', marginTop: 4 }}>
                          {valStr}
                        </div>
                        <p style={{ margin: '0.35rem 0 0', fontSize: '0.73rem', color: '#cbd5e1', lineHeight: 1.4 }}>{m.summary}</p>
                      </div>
                      <div style={{ marginTop: '0.5rem', fontSize: '0.71rem', color: '#7dd3fc', fontWeight: 700 }}>
                        Open Mathematical Guide & Comparisons →
                      </div>
                    </a>
                  );
                })}
              </div>
            ) : (
              <div style={{ color: '#94a3b8', fontSize: '0.82rem' }}>Select or run an experiment above to inspect observed values across all {STATIC_METRIC_CATALOG.length} registered metrics.</div>
            )}
          </div>
        )}

        {/* Tab 1B: Case-by-Case Inspection */}
        {activeTab === 'cases' && (
          <div style={{ padding: '1rem' }}>
            {summaryData?.case_comparisons?.length ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.7rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem', fontSize: '0.76rem', color: '#94a3b8' }}>
                  <span>Ground-truth reference labels are shown post-evaluation only and were strictly withheld from all model inputs.</span>
                  {selectedExp && (
                    <span style={{ display: 'flex', gap: '0.6rem' }}>
                      <a href={buildMetricDetailUrl(selectedExp.id, 'citation-validity-rate', { tab: 'cases' })} onClick={(e) => openMetricPage(e, 'citation_validity', { tab: 'cases' })} className="metric-inline-link">Citation Validity Rate</a>
                      <a href={buildMetricDetailUrl(selectedExp.id, 'passage-grounding-validity', { tab: 'cases' })} onClick={(e) => openMetricPage(e, 'passage_validity', { tab: 'cases' })} className="metric-inline-link">Passage Grounding Validity</a>
                    </span>
                  )}
                </div>
                {summaryData.case_comparisons.map((cc: any) => (
                  <div key={`${cc.dataset_id}:${cc.candidate_gap_id}`} style={{ background: '#1e293b', borderRadius: '0.55rem', padding: '0.75rem', border: '1px solid rgba(255,255,255,0.08)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.4rem', marginBottom: '0.45rem' }}>
                      <strong style={{ color: '#fff', fontSize: '0.8rem' }}>{cc.gap_title || cc.candidate_gap_id}</strong>
                      <span style={{ fontSize: '0.72rem', color: '#38bdf8' }}>
                        {cc.dataset_id} · Reference: <strong>{formatGapClassLabel(cc.reference_classification)}</strong>
                      </span>
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(230px, 1fr))', gap: '0.5rem' }}>
                      {Object.entries(cc.verdicts || {}).map(([cfg, vd]: [string, any]) => {
                        const pred = vd.predicted_classification ?? vd.predicted;
                        const match = pred && cc.reference_classification && pred === cc.reference_classification;
                        return (
                          <div key={cfg} style={{ background: '#0f172a', padding: '0.55rem', borderRadius: '0.4rem', fontSize: '0.72rem', border: `1px solid ${match ? 'rgba(16,185,129,0.4)' : 'rgba(255,255,255,0.07)'}` }}>
                            <div style={{ fontWeight: 700, color: cfg.startsWith('live_llm') ? '#fbbf24' : '#38bdf8' }}>{formatConfigurationName(cfg)}</div>
                            <div>Verdict: <strong>{pred ? formatGapClassLabel(pred) : (vd.status ?? 'Not available')}</strong> {vd.confidence !== undefined && vd.confidence !== null ? `(confidence ${vd.confidence})` : ''}</div>
                            {vd.validation && selectedExp && (
                              <div style={{ color: '#94a3b8', marginTop: 2 }}>
                                <a href={buildMetricDetailUrl(selectedExp.id, 'citation-validity-rate', { config: cfg, tab: 'cases' })} onClick={(e) => openMetricPage(e, 'citation_validity', { config: cfg, tab: 'cases' })} className="metric-inline-link">Citation Validity</a>: {vd.validation.citation_validity ?? 'Not available'} · <a href={buildMetricDetailUrl(selectedExp.id, 'passage-grounding-validity', { config: cfg, tab: 'cases' })} onClick={(e) => openMetricPage(e, 'passage_validity', { config: cfg, tab: 'cases' })} className="metric-inline-link">Passage Validity</a>: {vd.validation.passage_validity ?? 'Not available'}
                              </div>
                            )}
                            {vd.error_message && <div style={{ color: '#fda4af', marginTop: 2 }}>Error: {vd.error_message}</div>}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div style={{ color: '#94a3b8', fontSize: '0.82rem' }}>Run an experiment to inspect per-gap verdicts, citations, and passage validation.</div>
            )}
          </div>
        )}

        {/* Tab 2: Statistical Comparisons & Calibration */}
        {activeTab === 'stats' && (
          <div style={{ padding: '1rem' }}>
            {summaryData && selectedExp ? (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1rem' }}>
                <div style={{ background: '#1e293b', borderRadius: '0.6rem', padding: '0.9rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.4rem', marginBottom: '0.6rem' }}>
                    <h4 style={{ margin: 0, fontSize: '0.86rem', color: '#fff' }}>Paired Statistical Comparisons vs. Full Proposed Framework</h4>
                    <div style={{ display: 'flex', gap: '0.5rem', fontSize: '0.72rem' }}>
                      <a href={buildMetricDetailUrl(selectedExp.id, 'statistical-significance-p-value', { tab: 'stats' })} onClick={(e) => openMetricPage(e, 'p_value', { tab: 'stats' })} className="metric-inline-link" style={{ color: '#7dd3fc' }}>p-value Guide</a>
                      <a href={buildMetricDetailUrl(selectedExp.id, 'adjusted-p-value', { tab: 'stats' })} onClick={(e) => openMetricPage(e, 'adjusted_p_value', { tab: 'stats' })} className="metric-inline-link" style={{ color: '#7dd3fc' }}>Adjusted p-value</a>
                      <a href={buildMetricDetailUrl(selectedExp.id, 'cohens-d-effect-size', { tab: 'stats' })} onClick={(e) => openMetricPage(e, 'cohens_d', { tab: 'stats' })} className="metric-inline-link" style={{ color: '#7dd3fc' }}>Cohen's d</a>
                    </div>
                  </div>
                  {Object.entries(summaryData.paired_comparisons_vs_full || {}).map(([cfg, cmp]: [string, any]) => (
                    <div key={cfg} style={{ padding: '0.5rem 0', borderBottom: '1px solid rgba(255,255,255,0.06)', fontSize: '0.74rem', lineHeight: 1.55 }}>
                      <strong style={{ color: '#38bdf8' }}>{formatConfigurationName(cfg)}</strong>:{' '}
                      <a href={buildMetricDetailUrl(selectedExp.id, 'statistical-significance-p-value', { config: cfg, tab: 'stats' })} onClick={(e) => openMetricPage(e, 'p_value', { config: cfg, tab: 'stats' })} className="metric-inline-link">McNemar p={formatPValue(cmp.mcnemar?.p_value)}</a>{' '}
                      (<a href={buildMetricDetailUrl(selectedExp.id, 'adjusted-p-value', { config: cfg, tab: 'stats' })} onClick={(e) => openMetricPage(e, 'adjusted_p_value', { config: cfg, tab: 'stats' })} className="metric-inline-link">Bonferroni p_adj={formatPValue(cmp.mcnemar?.p_value_bonferroni)}</a>) ·{' '}
                      Permutation Δacc={cmp.paired_permutation?.mean_diff ?? 'Not available'} (p={formatPValue(cmp.paired_permutation?.p_value)}) ·{' '}
                      <a href={buildMetricDetailUrl(selectedExp.id, 'cohens-d-effect-size', { config: cfg, tab: 'stats' })} onClick={(e) => openMetricPage(e, 'cohens_d', { config: cfg, tab: 'stats' })} className="metric-inline-link">Cohen's d={cmp.cohens_d_gap_accuracy ?? 'Not available'}</a>
                      {cmp.mcnemar?.low_power_warning && <span style={{ color: '#fbbf24', marginLeft: 6 }}>[Small N disclosure]</span>}
                    </div>
                  ))}
                </div>
                <div style={{ background: '#1e293b', borderRadius: '0.6rem', padding: '0.9rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.4rem', marginBottom: '0.6rem' }}>
                    <h4 style={{ margin: 0, fontSize: '0.86rem', color: '#fff' }}>Confidence Calibration</h4>
                    <div style={{ display: 'flex', gap: '0.55rem', fontSize: '0.74rem' }}>
                      <a href={buildMetricDetailUrl(selectedExp.id, 'brier-score', { config: 'full_framework', tab: 'stats' })} onClick={(e) => openMetricPage(e, 'brier_score', { config: 'full_framework', tab: 'stats' })} className="metric-inline-link" style={{ color: '#7dd3fc' }}>
                        Brier Score: {(cfgMap.full_framework?.brier_score || {}).mean ?? 'Not available'}
                      </a>
                      <a href={buildMetricDetailUrl(selectedExp.id, 'expected-calibration-error', { config: 'full_framework', tab: 'stats' })} onClick={(e) => openMetricPage(e, 'ece', { config: 'full_framework', tab: 'stats' })} className="metric-inline-link" style={{ color: '#7dd3fc' }}>
                        ECE: {(cfgMap.full_framework?.ece || {}).mean ?? 'Not available'}
                      </a>
                      <a href={buildMetricDetailUrl(selectedExp.id, 'bootstrap-confidence-interval', { config: 'full_framework', tab: 'stats' })} onClick={(e) => openMetricPage(e, 'bootstrap_ci', { config: 'full_framework', tab: 'stats' })} className="metric-inline-link" style={{ color: '#7dd3fc' }}>
                        95% Bootstrap CI
                      </a>
                    </div>
                  </div>
                  {calBins.map((b) => (
                    <div key={b.bin} style={{ fontSize: '0.74rem', padding: '0.32rem 0', color: '#cbd5e1', borderBottom: '1px solid rgba(255,255,255,0.04)' }}>
                      Bin <strong>{b.bin}</strong>: count={b.count}, mean confidence={b.avg_conf ?? 'Empty bin'}, empirical accuracy={b.accuracy !== null && b.accuracy !== undefined ? `${(b.accuracy * 100).toFixed(1)}%` : 'Empty bin'}
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div style={{ color: '#94a3b8', fontSize: '0.82rem' }}>Run an experiment to inspect bootstrap CIs, McNemar tests, and calibration reliability bins.</div>
            )}
          </div>
        )}

        {/* Tab 3: Benchmark Datasets */}
        {activeTab === 'datasets' && (
          <div style={{ padding: '1rem' }}>
            {currentRequestId && (
              <button title="Capture a live benchmark dataset snapshot from the current review request" onClick={handleSnapshotCurrent} style={{ marginBottom: '0.8rem', background: 'rgba(56,189,248,0.18)', color: '#38bdf8', border: '1px solid rgba(56,189,248,0.4)', borderRadius: '0.4rem', padding: '0.45rem 0.85rem', fontSize: '0.75rem', fontWeight: 700, cursor: 'pointer' }}>
                Snapshot {currentRequestTopic ? `"${currentRequestTopic.length > 48 ? `${currentRequestTopic.slice(0, 48)}…` : currentRequestTopic}"` : 'Active Project'} ({currentRequestId.slice(0, 8)}) as Frozen Dataset
              </button>
            )}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: '0.7rem' }}>
              {datasets.map((d) => (
                <div key={d.id} style={{ background: '#1e293b', borderRadius: '0.55rem', padding: '0.8rem', border: '1px solid rgba(255,255,255,0.07)' }}>
                  <div style={{ fontSize: '0.8rem', fontWeight: 700, color: '#fff', marginBottom: 4 }}>{d.name}</div>
                  <div style={{ fontSize: '0.7rem', color: '#38bdf8', marginBottom: 4 }}>{d.domain} · {d.version} · {d.dataset_source}</div>
                  <div style={{ fontSize: '0.72rem', color: '#94a3b8' }}>Papers: {d.papers_count} · Reference Annotations: {d.annotations_count}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Tab 4: MCP & Robustness Suite */}
        {activeTab === 'mcp_stress' && (
          <div style={{ padding: '1rem', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1rem' }}>
            {(() => {
              const mcpData = mcpRes || summaryData?.mcp_evaluation;
              const robData = robRes || summaryData?.robustness_evaluation;
              return (
                <>
                  <div style={{ background: '#1e293b', borderRadius: '0.6rem', padding: '0.9rem' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.6rem' }}>
                      <h4 style={{ margin: 0, color: '#fff' }}>MCP Tool Orchestration Audit</h4>
                      {selectedExp && (
                        <a href={buildMetricDetailUrl(selectedExp.id, 'mcp-orchestration-overhead', { tab: 'mcp_stress' })} onClick={(e) => openMetricPage(e, 'mcp_overhead', { tab: 'mcp_stress' })} className="metric-inline-link" style={{ fontSize: '0.74rem', color: '#7dd3fc', fontWeight: 700 }}>
                          Explore Overhead Metric →
                        </a>
                      )}
                    </div>
                    {mcpData ? (
                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem', fontSize: '0.75rem' }}>
                        <div style={{ background: '#0f172a', padding: '0.55rem', borderRadius: '0.4rem' }}>Registered Tools: <strong>{mcpData.registered_tools_count}</strong></div>
                        <div style={{ background: '#0f172a', padding: '0.55rem', borderRadius: '0.4rem' }}>MCP Overhead: <strong>{mcpData.mcp_serialization_overhead_ms} ms</strong></div>
                        <div style={{ background: '#0f172a', padding: '0.55rem', borderRadius: '0.4rem' }}>Direct Mean / P95: <strong>{mcpData.direct_mean_ms} / {mcpData.direct_p95_ms} ms</strong></div>
                        <div style={{ background: '#0f172a', padding: '0.55rem', borderRadius: '0.4rem' }}>MCP Mean / P95: <strong>{mcpData.mcp_mean_ms} / {mcpData.mcp_p95_ms} ms</strong></div>
                        <div style={{ background: '#0f172a', padding: '0.55rem', borderRadius: '0.4rem', gridColumn: '1 / -1' }}>
                          Error Recovery: <strong>{mcpData.structured_error_recovery_ok ? 'Structured JSON (Passed)' : 'Failed'}</strong> · Tool Success Rate: <strong>{(mcpData.tool_invocation_success_rate * 100).toFixed(0)}%</strong>
                        </div>
                      </div>
                    ) : (
                      <div style={{ fontSize: '0.78rem', color: '#94a3b8' }}>Click "Run MCP & Stress Audit" in header above.</div>
                    )}
                  </div>

                  <div style={{ background: '#1e293b', borderRadius: '0.6rem', padding: '0.9rem' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.6rem' }}>
                      <h4 style={{ margin: 0, color: '#fff' }}>Robustness & Fail-Closed Stress Results</h4>
                      {selectedExp && (
                        <a href={buildMetricDetailUrl(selectedExp.id, 'robustness-test-pass-rate', { tab: 'mcp_stress' })} onClick={(e) => openMetricPage(e, 'robustness_pass_rate', { tab: 'mcp_stress' })} className="metric-inline-link" style={{ fontSize: '0.74rem', color: '#7dd3fc', fontWeight: 700 }}>
                          Explore Robustness Metric →
                        </a>
                      )}
                    </div>
                    {robData ? (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem', fontSize: '0.75rem' }}>
                        <div>
                          Pass Rate: <strong style={{ color: '#6ee7b7' }}>{(robData.robustness_pass_rate * 100).toFixed(0)}%</strong> ({robData.passed_count}/{robData.total_stress_scenarios} scenarios)
                        </div>
                        {(robData.scenarios || []).map((sc: any) => (
                          <div key={sc.name} style={{ display: 'flex', justifyContent: 'space-between', background: '#0f172a', padding: '0.5rem 0.65rem', borderRadius: '0.4rem' }}>
                            <span>{formatConfigurationName(sc.name)}</span>
                            <strong style={{ color: sc.passed ? '#6ee7b7' : '#fda4af' }}>{sc.passed ? 'Passed' : 'Failed'}</strong>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div style={{ fontSize: '0.78rem', color: '#94a3b8' }}>Click "Run MCP & Stress Audit" in header above.</div>
                    )}
                  </div>
                </>
              );
            })()}
          </div>
        )}

        {/* Tab 5: Blinded Human Evaluation */}
        {activeTab === 'human' && (
          <div style={{ padding: '1rem', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1rem' }}>
            <div style={{ background: '#1e293b', borderRadius: '0.6rem', padding: '0.9rem' }}>
              <h4 style={{ margin: '0 0 0.6rem', color: '#fff' }}>Submit Genuine Reviewer Scores (1 = Very Poor .. 5 = Excellent)</h4>
              <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.75rem' }}>
                <input value={revId} onChange={(e) => setRevId(e.target.value)} placeholder="Reviewer ID" style={{ flex: 1, padding: '0.4rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.4rem', fontSize: '0.76rem' }} />
                <select value={cfgLabel} onChange={(e) => setCfgLabel(e.target.value)} style={{ flex: 1, padding: '0.4rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.4rem', fontSize: '0.76rem' }}>
                  <option value="System_Alpha">Blinded Option Alpha</option>
                  <option value="System_Beta">Blinded Option Beta</option>
                </select>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.45rem' }}>
                {HUMAN_RUBRIC_KEYS.map((k) => (
                  <label key={k} style={{ fontSize: '0.72rem', color: '#cbd5e1', display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: '#0f172a', padding: '0.35rem 0.5rem', borderRadius: '0.35rem' }}>
                    <span style={{ textTransform: 'capitalize' }}>{k.replace(/_/g, ' ')}</span>
                    <input type="number" min={1} max={5} value={scores[k]} onChange={(e) => setScores({ ...scores, [k]: Number(e.target.value) })} style={{ width: 44, background: '#1e293b', color: '#fff', border: '1px solid rgba(255,255,255,0.15)', borderRadius: 4, textAlign: 'center' }} />
                  </label>
                ))}
              </div>
              <textarea value={revComment} onChange={(e) => setRevComment(e.target.value)} placeholder="Reviewer justification..." rows={2} style={{ width: '100%', marginTop: '0.6rem', padding: '0.45rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.4rem', fontSize: '0.76rem' }} />
              <button title="Save Reviewer Rating" onClick={handleSubmitHuman} disabled={isLoading} style={{ marginTop: '0.6rem', background: '#10b981', color: '#022c22', border: 'none', borderRadius: '0.4rem', padding: '0.45rem 0.9rem', fontWeight: 800, fontSize: '0.76rem', cursor: 'pointer' }}>
                Save Reviewer Rating
              </button>
            </div>

            <div style={{ background: '#1e293b', borderRadius: '0.6rem', padding: '0.9rem' }}>
              <h4 style={{ margin: '0 0 0.5rem', color: '#fff' }}>Inter-Rater Agreement & Mean Scores</h4>
              {humanSummary && (
                <div style={{ fontSize: '0.78rem', color: '#cbd5e1', lineHeight: 1.7 }}>
                  <div>Status: <strong>{formatConfigurationName(humanSummary.summary.status)}</strong></div>
                  <div>Submissions: <strong>{humanSummary.summary.submissions_count}</strong></div>
                  <div>
                    {selectedExp ? (
                      <a href={buildMetricDetailUrl(selectedExp.id, 'cohens-kappa-inter-rater-agreement', { tab: 'human' })} onClick={(e) => openMetricPage(e, 'cohens_kappa', { tab: 'human' })} className="metric-inline-link">Cohen's Kappa (Inter-Rater Agreement)</a>
                    ) : "Cohen's Kappa"}: <strong>{humanSummary.summary.cohens_kappa ?? 'Requires >= 2 independent reviewers'}</strong>
                  </div>
                  <div>
                    {selectedExp ? (
                      <a href={buildMetricDetailUrl(selectedExp.id, 'fleiss-kappa-multi-rater-agreement', { tab: 'human' })} onClick={(e) => openMetricPage(e, 'fleiss_kappa', { tab: 'human' })} className="metric-inline-link">Fleiss' Kappa (Multi-Rater Agreement)</a>
                    ) : "Fleiss' Kappa"}: <strong>{humanSummary.summary.fleiss_kappa ?? 'Requires >= 2 raters scoring identical blinded label'}</strong>
                  </div>
                  <div>
                    {selectedExp ? (
                      <a href={buildMetricDetailUrl(selectedExp.id, 'human-evaluation-rubric-score', { tab: 'human' })} onClick={(e) => openMetricPage(e, 'human_rubric_score', { tab: 'human' })} className="metric-inline-link">Blinded Human Evaluation Score</a>
                    ) : 'Blinded Human Evaluation Score'} Details
                  </div>
                  {humanSummary.summary.note && <div style={{ color: '#fbbf24', marginTop: 6 }}>{humanSummary.summary.note}</div>}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
