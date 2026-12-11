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
} from 'lucide-react';
import {
  BenchmarkDataset,
  ExperimentSummary,
  ExperimentDetail,
  HumanEvaluationSummary,
  LiveLLMStatus,
  LiveLLMBudgetEstimate,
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
} from '../services/api';

interface EvaluationDashboardViewProps {
  currentRequestId?: string | null;
  currentRequestTopic?: string | null;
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

export const EvaluationDashboardView: React.FC<EvaluationDashboardViewProps> = ({ currentRequestId, currentRequestTopic }) => {
  const [datasets, setDatasets] = useState<BenchmarkDataset[]>([]);
  const [experiments, setExperiments] = useState<ExperimentSummary[]>([]);
  const [selectedExp, setSelectedExp] = useState<ExperimentDetail | null>(null);
  const [humanSummary, setHumanSummary] = useState<HumanEvaluationSummary | null>(null);
  const [mcpRes, setMcpRes] = useState<Record<string, any> | null>(null);
  const [robRes, setRobRes] = useState<Record<string, any> | null>(null);
  const [activeTab, setActiveTab] = useState<'overview' | 'cases' | 'stats' | 'datasets' | 'mcp_stress' | 'human'>('overview');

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
      const [dss, exps, hum, lstat] = await Promise.all([
        listEvaluationDatasets(),
        listExperiments(),
        getHumanEvaluationSummary(expId),
        getLiveLlmStatus().catch(() => null),
      ]);
      setDatasets(dss);
      setExperiments(exps);
      setHumanSummary(hum);
      if (lstat) {
        setLlmStatus(lstat);
        if (lstat.configured_provider) setLlmProvider(lstat.configured_provider);
        if (lstat.configured_model) setLlmModel(lstat.configured_model);
      }
      const targetId = expId || (exps.length > 0 ? exps[0].id : undefined);
      if (targetId) {
        const det = await getExperimentDetail(targetId);
        setSelectedExp(det);
      }
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to load evaluation data');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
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

  const summaryData = selectedExp?.comparison_reports?.[0]?.statistical_summary || null;
  const cfgMap: Record<string, any> = summaryData?.configurations || {};
  const cfgEntries = Object.entries(cfgMap);
  const calBins: any[] = summaryData?.calibration_bins_full || [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', color: '#e2e8f0' }}>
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
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1.2fr 1.2fr 0.6fr 0.6fr auto', gap: '0.6rem', alignItems: 'end' }}>
          <div>
            <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Experiment Name</label>
            <input value={expName} onChange={(e) => setExpName(e.target.value)} style={{ width: '100%', padding: '0.45rem 0.65rem', background: '#1e293b', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.45rem', color: '#fff', fontSize: '0.8rem' }} />
          </div>
          <div>
            <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Study Type</label>
            <select value={expType} onChange={(e) => setExpType(e.target.value)} style={{ width: '100%', padding: '0.45rem', background: '#1e293b', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.45rem', color: '#fff', fontSize: '0.78rem' }}>
              <option value="comparative_benchmark">Full Baselines + Ablations</option>
              <option value="ablation_study">Ablation Study Only</option>
              <option value="mcp_benchmark">MCP Overhead Comparison</option>
              <option value="robustness_stress">Robustness Stress Suite</option>
            </select>
          </div>
          <div>
            <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Benchmark Dataset</label>
            <select value={selectedDatasetId} onChange={(e) => setSelectedDatasetId(e.target.value)} style={{ width: '100%', padding: '0.45rem', background: '#1e293b', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.45rem', color: '#fff', fontSize: '0.78rem' }}>
              <option value="">All 4 Frozen Domains (Default)</option>
              {datasets.map((d) => <option key={d.id} value={d.id}>{d.domain}: {d.name.slice(0, 32)}</option>)}
            </select>
          </div>
          <div>
            <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Reps</label>
            <input type="number" min={1} max={10} value={repetitions} onChange={(e) => setRepetitions(Number(e.target.value))} style={{ width: '100%', padding: '0.45rem', background: '#1e293b', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.45rem', color: '#fff', fontSize: '0.8rem' }} />
          </div>
          <div>
            <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Seed</label>
            <input type="number" value={seed} onChange={(e) => setSeed(Number(e.target.value))} style={{ width: '100%', padding: '0.45rem', background: '#1e293b', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.45rem', color: '#fff', fontSize: '0.8rem' }} />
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
          <div style={{ display: 'flex', gap: '0.4rem' }}>
            {[
              { id: 'overview', label: 'Charts & Ablations', icon: BarChart2 },
              { id: 'cases', label: 'Case-by-Case Inspection', icon: FlaskConical },
              { id: 'stats', label: 'Statistical & Calibration', icon: ShieldAlert },
              { id: 'datasets', label: `Datasets (${datasets.length})`, icon: Database },
              { id: 'mcp_stress', label: 'MCP & Stress Suite', icon: Cpu },
              { id: 'human', label: 'Human Evaluation', icon: Users },
            ].map((t) => {
              const Icon = t.icon;
              const active = activeTab === t.id;
              return (
                <button title="Switch to this tab view" key={t.id} onClick={() => setActiveTab(t.id as any)} style={{
                  display: 'flex', alignItems: 'center', gap: '0.35rem', padding: '0.4rem 0.75rem', borderRadius: '0.45rem',
                  fontSize: '0.76rem', fontWeight: 700, cursor: 'pointer',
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

        {/* Tab 1: SVG Bar Comparison Charts + Raw Matrix */}
        {activeTab === 'overview' && (
          <div style={{ padding: '1rem' }}>
            {cfgEntries.length > 0 ? (
              <>
                <div style={{ fontSize: '0.82rem', fontWeight: 700, marginBottom: '0.5rem', color: '#f8fafc' }}>
                  Gap Classification Accuracy vs False Research-Gap Rate (N={summaryData?.total_gap_instances ?? 0} gap instances, Seed={selectedExp?.random_seed})
                </div>
                <svg viewBox={`0 0 ${Math.max(840, cfgEntries.length * 105 + 40)} 240`} style={{ width: '100%', background: '#1e293b', borderRadius: '0.6rem', marginBottom: '1rem' }}>
                  {cfgEntries.map(([cfg, st], idx) => {
                    const acc = Number((st.gap_accuracy || {}).mean || 0);
                    const fgr = Number((st.false_gap_rate || {}).mean || 0);
                    const xBase = 24 + idx * 102;
                    return (
                      <g key={cfg}>
                        <rect x={xBase} y={175 - acc * 140} width={28} height={Math.max(2, acc * 140)} rx={3} fill="#10b981" />
                        <text x={xBase + 14} y={170 - acc * 140} fill="#a7f3d0" fontSize="10" textAnchor="middle">{(acc * 100).toFixed(0)}%</text>
                        <rect x={xBase + 32} y={175 - fgr * 140} width={28} height={Math.max(2, fgr * 140)} rx={3} fill="#f43f5e" />
                        <text x={xBase + 46} y={170 - fgr * 140} fill="#fecdd3" fontSize="10" textAnchor="middle">{(fgr * 100).toFixed(0)}%</text>
                        <text x={xBase + 30} y={196} fill="#cbd5e1" fontSize="9.5" textAnchor="middle">
                          {cfg.replace('ablation_', '-').replace('baseline_', 'base_').replace('live_llm_', 'llm_').slice(0, 14)}
                        </text>
                      </g>
                    );
                  })}
                  <rect x={24} y={214} width={10} height={10} fill="#10b981" /><text x={38} y={223} fill="#cbd5e1" fontSize="10">Gap Classification Accuracy (Higher = Better)</text>
                  <rect x={290} y={214} width={10} height={10} fill="#f43f5e" /><text x={304} y={223} fill="#cbd5e1" fontSize="10">False Research-Gap Rate (Lower = Better)</text>
                </svg>

                <div style={{ overflowX: 'auto' }}>
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.75rem' }}>
                    <thead>
                      <tr style={{ background: '#1e293b', textAlign: 'left', color: '#94a3b8' }}>
                        {['Configuration', 'Type', 'Gap Acc', 'Macro-F1', 'False Gap', 'Genuine Rec', 'CE Rec', 'Cit Val', 'Pass Val', 'Runtime', 'Tokens', 'Cost'].map((h) => (
                          <th key={h} style={{ padding: '0.45rem', borderBottom: '1px solid rgba(255,255,255,0.08)' }}>{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {cfgEntries.map(([cfg, st]) => {
                        const cfgType = cfg === 'full_framework' ? 'Framework' : st.is_live_llm ? 'Live LLM' : cfg.startsWith('ablation') ? 'Ablation' : 'Deterministic';
                        return (
                          <tr key={cfg} style={{ borderBottom: '1px solid rgba(255,255,255,0.05)' }}>
                            <td style={{ padding: '0.45rem', fontWeight: 700, color: cfg === 'full_framework' ? '#38bdf8' : st.is_live_llm ? '#fbbf24' : '#e2e8f0' }}>{cfg}</td>
                            <td style={{ padding: '0.45rem', fontSize: '0.68rem', color: '#94a3b8' }}>{cfgType}</td>
                            <td style={{ padding: '0.45rem' }}>{(st.gap_accuracy || {}).mean ?? 'n/a'}</td>
                            <td style={{ padding: '0.45rem' }}>{(st.gap_macro_f1 || {}).mean ?? 'n/a'}</td>
                            <td style={{ padding: '0.45rem', color: '#fda4af' }}>{(st.false_gap_rate || {}).mean ?? 'n/a'}</td>
                            <td style={{ padding: '0.45rem' }}>{(st.genuine_gap_recall || {}).mean ?? 'n/a'}</td>
                            <td style={{ padding: '0.45rem' }}>{(st.counterevidence_recall || {}).mean ?? 'n/a'}</td>
                            <td style={{ padding: '0.45rem' }}>{(st.citation_validity || {}).mean ?? 'n/a'}</td>
                            <td style={{ padding: '0.45rem' }}>{(st.passage_validity || {}).mean ?? 'n/a'}</td>
                            <td style={{ padding: '0.45rem' }}>{(st.runtime_stats || {}).mean ?? 'n/a'} ms</td>
                            <td style={{ padding: '0.45rem' }}>{st.total_llm_tokens ?? 'n/a'}</td>
                            <td style={{ padding: '0.45rem', fontSize: '0.7rem', color: '#94a3b8' }}>{st.cost_note || 'n/a'}</td>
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

        {/* Tab 1B: Case-by-Case Inspection */}
        {activeTab === 'cases' && (
          <div style={{ padding: '1rem' }}>
            {summaryData?.case_comparisons?.length ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.7rem' }}>
                <div style={{ fontSize: '0.76rem', color: '#94a3b8' }}>
                  Ground-truth reference labels are shown post-evaluation only and were strictly withheld from all model inputs.
                </div>
                {summaryData.case_comparisons.map((cc: any) => (
                  <div key={`${cc.dataset_id}:${cc.candidate_gap_id}`} style={{ background: '#1e293b', borderRadius: '0.55rem', padding: '0.75rem', border: '1px solid rgba(255,255,255,0.08)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.4rem', marginBottom: '0.45rem' }}>
                      <strong style={{ color: '#fff', fontSize: '0.8rem' }}>{cc.gap_title || cc.candidate_gap_id}</strong>
                      <span style={{ fontSize: '0.72rem', color: '#38bdf8' }}>
                        {cc.dataset_id} · Reference: <strong>{cc.reference_classification ?? 'n/a'}</strong>
                      </span>
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(230px, 1fr))', gap: '0.5rem' }}>
                      {Object.entries(cc.verdicts || {}).map(([cfg, vd]: [string, any]) => {
                        const pred = vd.predicted_classification ?? vd.predicted;
                        const match = pred && cc.reference_classification && pred === cc.reference_classification;
                        return (
                          <div key={cfg} style={{ background: '#0f172a', padding: '0.5rem', borderRadius: '0.4rem', fontSize: '0.72rem', border: `1px solid ${match ? 'rgba(16,185,129,0.4)' : 'rgba(255,255,255,0.07)'}` }}>
                            <div style={{ fontWeight: 700, color: cfg.startsWith('live_llm') ? '#fbbf24' : '#38bdf8' }}>{cfg}</div>
                            <div>Verdict: <strong>{pred ?? vd.status ?? 'n/a'}</strong> {vd.confidence !== undefined && vd.confidence !== null ? `(conf ${vd.confidence})` : ''}</div>
                            {vd.validation && (
                              <div style={{ color: '#94a3b8', marginTop: 2 }}>
                                Cit Val: {vd.validation.citation_validity ?? 'n/a'} · Pass Val: {vd.validation.passage_validity ?? 'n/a'}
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
            {summaryData ? (
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                <div style={{ background: '#1e293b', borderRadius: '0.6rem', padding: '0.9rem' }}>
                  <h4 style={{ margin: '0 0 0.6rem', fontSize: '0.86rem', color: '#fff' }}>Paired Comparisons vs Full Framework</h4>
                  {Object.entries(summaryData.paired_comparisons_vs_full || {}).map(([cfg, cmp]: [string, any]) => (
                    <div key={cfg} style={{ padding: '0.45rem 0', borderBottom: '1px solid rgba(255,255,255,0.06)', fontSize: '0.74rem' }}>
                      <strong style={{ color: '#38bdf8' }}>{cfg}</strong>: McNemar p={cmp.mcnemar?.p_value ?? 'n/a'} (Bonferroni={cmp.mcnemar?.p_value_bonferroni ?? 'n/a'}) · Perm Δacc={cmp.paired_permutation?.mean_diff ?? 'n/a'} (p={cmp.paired_permutation?.p_value ?? 'n/a'}) · Cohen's d={cmp.cohens_d_gap_accuracy ?? 'n/a'}
                      {cmp.mcnemar?.low_power_warning && <span style={{ color: '#fbbf24', marginLeft: 6 }}>[Small N disclosure]</span>}
                    </div>
                  ))}
                </div>
                <div style={{ background: '#1e293b', borderRadius: '0.6rem', padding: '0.9rem' }}>
                  <h4 style={{ margin: '0 0 0.6rem', fontSize: '0.86rem', color: '#fff' }}>
                    Confidence Calibration (Brier={(cfgMap.full_framework?.brier_score || {}).mean ?? 'n/a'}, ECE={(cfgMap.full_framework?.ece || {}).mean ?? 'n/a'})
                  </h4>
                  {calBins.map((b) => (
                    <div key={b.bin} style={{ fontSize: '0.74rem', padding: '0.3rem 0', color: '#cbd5e1' }}>
                      Bin <strong>{b.bin}</strong>: count={b.count}, avg_conf={b.avg_conf ?? 'empty'}, actual_acc={b.accuracy ?? 'empty'}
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
          <div style={{ padding: '1rem', display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
            <div style={{ background: '#1e293b', borderRadius: '0.6rem', padding: '0.9rem' }}>
              <h4 style={{ margin: '0 0 0.5rem', color: '#fff' }}>MCP Tool Orchestration Audit</h4>
              {(mcpRes || summaryData?.mcp_evaluation) ? (
                <pre style={{ fontSize: '0.74rem', color: '#cbd5e1', whiteSpace: 'pre-wrap' }}>
                  {JSON.stringify(mcpRes || summaryData?.mcp_evaluation, null, 2)}
                </pre>
              ) : (
                <div style={{ fontSize: '0.78rem', color: '#94a3b8' }}>Click "Run MCP & Stress Audit" in header above.</div>
              )}
            </div>
            <div style={{ background: '#1e293b', borderRadius: '0.6rem', padding: '0.9rem' }}>
              <h4 style={{ margin: '0 0 0.5rem', color: '#fff' }}>Robustness & Fail-Closed Stress Results</h4>
              {(robRes || summaryData?.robustness_evaluation) ? (
                <pre style={{ fontSize: '0.74rem', color: '#cbd5e1', whiteSpace: 'pre-wrap' }}>
                  {JSON.stringify(robRes || summaryData?.robustness_evaluation, null, 2)}
                </pre>
              ) : (
                <div style={{ fontSize: '0.78rem', color: '#94a3b8' }}>Click "Run MCP & Stress Audit" in header above.</div>
              )}
            </div>
          </div>
        )}

        {/* Tab 5: Blinded Human Evaluation */}
        {activeTab === 'human' && (
          <div style={{ padding: '1rem', display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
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
                <div style={{ fontSize: '0.78rem', color: '#cbd5e1', lineHeight: 1.6 }}>
                  <div>Status: <strong>{humanSummary.summary.status}</strong></div>
                  <div>Submissions: <strong>{humanSummary.summary.submissions_count}</strong></div>
                  <div>Cohen's kappa (2 raters): <strong>{humanSummary.summary.cohens_kappa ?? 'Requires >= 2 independent reviewers'}</strong></div>
                  <div>Fleiss' kappa: <strong>{humanSummary.summary.fleiss_kappa ?? 'Requires >= 2 raters scoring identical blinded label'}</strong></div>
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
