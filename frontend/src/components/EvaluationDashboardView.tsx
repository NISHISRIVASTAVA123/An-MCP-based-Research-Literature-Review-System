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
} from '../types/evaluation';
import {
  listEvaluationDatasets,
  snapshotRequestToDataset,
  listExperiments,
  createExperiment,
  runExperiment,
  getExperimentDetail,
  runMcpBenchmark,
  runRobustnessStress,
  submitHumanEvaluation,
  getHumanEvaluationSummary,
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
  const [activeTab, setActiveTab] = useState<'overview' | 'datasets' | 'stats' | 'mcp_stress' | 'human'>('overview');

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
      const [dss, exps, hum] = await Promise.all([
        listEvaluationDatasets(),
        listExperiments(),
        getHumanEvaluationSummary(expId),
      ]);
      setDatasets(dss);
      setExperiments(exps);
      setHumanSummary(hum);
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

  const handleRunNewExperiment = async () => {
    setIsLoading(true);
    setErrorMsg(null);
    setStatusMsg('Executing real multi-domain benchmarks, baselines & ablations...');
    try {
      const created = await createExperiment({
        name: expName.trim() || 'Phase 9 Benchmark Run',
        experiment_type: expType,
        dataset_id: selectedDatasetId || null,
        repetitions,
        random_seed: seed,
      });
      const done = await runExperiment(created.id);
      setSelectedExp(done);
      setStatusMsg(`Completed '${done.name}' (${done.runs.length} runs, ${done.results.length} logged metrics).`);
      const exps = await listExperiments();
      setExperiments(exps);
      setActiveTab('overview');
    } catch (e: any) {
      setErrorMsg(e.message || 'Experiment execution failed');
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
            <button onClick={handleRunMcpAndStress} disabled={isLoading} style={{ background: 'rgba(168,85,247,0.2)', color: '#d8b4fe', border: '1px solid rgba(168,85,247,0.45)', borderRadius: '0.45rem', padding: '0.45rem 0.85rem', fontSize: '0.78rem', fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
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
          <button onClick={handleRunNewExperiment} disabled={isLoading} style={{ background: 'linear-gradient(135deg, #6366f1, #38bdf8)', color: '#fff', border: 'none', borderRadius: '0.45rem', padding: '0.5rem 1rem', fontSize: '0.78rem', fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.35rem', height: 34 }}>
            <Play size={14} /> Run Experiment
          </button>
        </div>

        {experiments.length > 0 && (
          <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap', marginTop: '0.8rem', alignItems: 'center' }}>
            <span style={{ fontSize: '0.72rem', color: '#94a3b8' }}>Saved Runs:</span>
            {experiments.slice(0, 6).map((ex) => (
              <button key={ex.id} onClick={() => loadAll(ex.id)} style={{
                padding: '0.26rem 0.6rem', borderRadius: '0.35rem', fontSize: '0.72rem', cursor: 'pointer',
                border: selectedExp?.id === ex.id ? '1px solid #38bdf8' : '1px solid rgba(255,255,255,0.12)',
                background: selectedExp?.id === ex.id ? 'rgba(56,189,248,0.2)' : '#1e293b', color: '#e2e8f0',
              }}>
                {ex.name.slice(0, 28)} ({ex.status})
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Workspace Tabs */}
      <div style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', overflow: 'hidden' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.7rem 1rem', background: 'rgba(30,41,59,0.75)', borderBottom: '1px solid rgba(255,255,255,0.08)', flexWrap: 'wrap', gap: '0.5rem' }}>
          <div style={{ display: 'flex', gap: '0.4rem' }}>
            {[
              { id: 'overview', label: 'Charts & Ablations', icon: BarChart2 },
              { id: 'stats', label: 'Statistical & Calibration', icon: ShieldAlert },
              { id: 'datasets', label: `Datasets (${datasets.length})`, icon: Database },
              { id: 'mcp_stress', label: 'MCP & Stress Suite', icon: Cpu },
              { id: 'human', label: 'Human Evaluation', icon: Users },
            ].map((t) => {
              const Icon = t.icon;
              const active = activeTab === t.id;
              return (
                <button key={t.id} onClick={() => setActiveTab(t.id as any)} style={{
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
                <svg viewBox="0 0 840 240" style={{ width: '100%', background: '#1e293b', borderRadius: '0.6rem', marginBottom: '1rem' }}>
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
                          {cfg.replace('ablation_', '-').replace('baseline_', 'base_').slice(0, 14)}
                        </text>
                      </g>
                    );
                  })}
                  <rect x={24} y={214} width={10} height={10} fill="#10b981" /><text x={38} y={223} fill="#cbd5e1" fontSize="10">Gap Classification Accuracy (Higher = Better)</text>
                  <rect x={290} y={214} width={10} height={10} fill="#f43f5e" /><text x={304} y={223} fill="#cbd5e1" fontSize="10">False Research-Gap Rate (Lower = Better)</text>
                </svg>

                <div style={{ overflowX: 'auto' }}>
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.76rem' }}>
                    <thead>
                      <tr style={{ background: '#1e293b', textAlign: 'left', color: '#94a3b8' }}>
                        {['Configuration', 'Gap Acc', 'Macro-F1', 'False Gap', 'CE Recall', 'Grounding', 'Citation', 'Runtime (ms)', 'Mem Δ MB'].map((h) => (
                          <th key={h} style={{ padding: '0.5rem', borderBottom: '1px solid rgba(255,255,255,0.08)' }}>{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {cfgEntries.map(([cfg, st]) => (
                        <tr key={cfg} style={{ borderBottom: '1px solid rgba(255,255,255,0.05)' }}>
                          <td style={{ padding: '0.5rem', fontWeight: 700, color: cfg === 'full_framework' ? '#38bdf8' : '#e2e8f0' }}>{cfg}</td>
                          <td style={{ padding: '0.5rem' }}>{(st.gap_accuracy || {}).mean ?? 'n/a'}</td>
                          <td style={{ padding: '0.5rem' }}>{(st.gap_macro_f1 || {}).mean ?? 'n/a'}</td>
                          <td style={{ padding: '0.5rem', color: '#fda4af' }}>{(st.false_gap_rate || {}).mean ?? 'n/a'}</td>
                          <td style={{ padding: '0.5rem' }}>{(st.counterevidence_recall || {}).mean ?? 'n/a'}</td>
                          <td style={{ padding: '0.5rem' }}>{(st.evidence_grounding_rate || {}).mean ?? 'n/a'}</td>
                          <td style={{ padding: '0.5rem' }}>{(st.citation_precision || {}).mean ?? 'n/a'}</td>
                          <td style={{ padding: '0.5rem' }}>{(st.runtime_stats || {}).mean ?? 'n/a'} ms</td>
                          <td style={{ padding: '0.5rem' }}>{st.mean_memory_mb} MB</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            ) : (
              <div style={{ color: '#94a3b8', fontSize: '0.84rem' }}>Click "Run Experiment" above to execute all 4-domain comparative benchmarks and controlled ablations.</div>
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
              <button onClick={handleSnapshotCurrent} style={{ marginBottom: '0.8rem', background: 'rgba(56,189,248,0.18)', color: '#38bdf8', border: '1px solid rgba(56,189,248,0.4)', borderRadius: '0.4rem', padding: '0.45rem 0.85rem', fontSize: '0.75rem', fontWeight: 700, cursor: 'pointer' }}>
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
              <button onClick={handleSubmitHuman} disabled={isLoading} style={{ marginTop: '0.6rem', background: '#10b981', color: '#022c22', border: 'none', borderRadius: '0.4rem', padding: '0.45rem 0.9rem', fontWeight: 800, fontSize: '0.76rem', cursor: 'pointer' }}>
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
