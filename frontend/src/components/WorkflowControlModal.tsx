import React, { useEffect, useState } from 'react';
import {
  Activity,
  CheckCircle2,
  Cpu,
  Pause,
  Play,
  RefreshCw,
  ShieldAlert,
  Square,
  X,
  Zap,
} from 'lucide-react';
import {
  McpInvocationTrace,
  WorkflowApprovalPolicy,
  WorkflowEvent,
  WorkflowExecutionMode,
  WorkflowRun,
} from '../types/workflow';
import {
  applyWorkflowIntervention,
  approveWorkflowCheckpoint,
  cancelWorkflowRun,
  getWorkflowRun,
  listRequestWorkflows,
  listWorkflowEvents,
  listWorkflowMcpTraces,
  pauseWorkflowRun,
  previewWorkflowIntervention,
  rejectWorkflowCheckpoint,
  resumeWorkflowRun,
  startAutonomousWorkflow,
} from '../services/api';

interface WorkflowControlModalProps {
  isOpen: boolean;
  requestId: string | null;
  requestTopic?: string;
  onClose: () => void;
}

export const WorkflowControlModal: React.FC<WorkflowControlModalProps> = ({
  isOpen,
  requestId,
  requestTopic,
  onClose,
}) => {
  const [mode, setMode] = useState<WorkflowExecutionMode>('autonomous');
  const [policy, setPolicy] = useState<WorkflowApprovalPolicy>('auto_draft');
  const [authorizeLlm, setAuthorizeLlm] = useState(false);
  const [activeRun, setActiveRun] = useState<WorkflowRun | null>(null);
  const [events, setEvents] = useState<WorkflowEvent[]>([]);
  const [traces, setTraces] = useState<McpInvocationTrace[]>([]);
  const [instruction, setInstruction] = useState('');
  const [previewMsg, setPreviewMsg] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'stages' | 'events' | 'traces'>('stages');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const refreshRun = async (runId?: string) => {
    const idToLoad = runId || activeRun?.id;
    if (!idToLoad) return;
    try {
      const [runData, evData, trData] = await Promise.all([
        getWorkflowRun(idToLoad),
        listWorkflowEvents(idToLoad),
        listWorkflowMcpTraces(idToLoad),
      ]);
      setActiveRun(runData);
      setEvents(evData);
      setTraces(trData);
    } catch (e: any) {
      setErr(e.message || 'Failed to refresh workflow state.');
    }
  };

  useEffect(() => {
    if (!isOpen || !requestId) return;
    setErr(null);
    listRequestWorkflows(requestId)
      .then((runs) => {
        if (runs.length > 0) {
          setActiveRun(runs[0]);
          refreshRun(runs[0].id);
        } else {
          setActiveRun(null);
          setEvents([]);
          setTraces([]);
        }
      })
      .catch((e) => setErr(e.message));
  }, [isOpen, requestId]);

  useEffect(() => {
    if (!isOpen || !activeRun) return;
    if (!['queued', 'running', 'cancelling'].includes(activeRun.status)) return;
    const timer = setInterval(() => {
      refreshRun(activeRun.id);
    }, 2000);
    return () => clearInterval(timer);
  }, [isOpen, activeRun?.id, activeRun?.status]);

  if (!isOpen) return null;

  const handleLaunch = async () => {
    if (!requestId) return;
    setBusy(true);
    setErr(null);
    try {
      const run = await startAutonomousWorkflow(requestId, {
        execution_mode: mode,
        approval_policy: policy,
        budget: {
          authorize_llm: authorizeLlm,
          max_llm_calls: authorizeLlm ? 20 : 0,
          max_provider_queries: 200,
        },
      });
      setActiveRun(run);
      await refreshRun(run.id);
    } catch (e: any) {
      setErr(e.message || 'Failed to launch autonomous workflow.');
    } finally {
      setBusy(false);
    }
  };

  const handlePreview = async () => {
    if (!activeRun || !instruction.trim()) return;
    setErr(null);
    try {
      const res = await previewWorkflowIntervention(activeRun.id, instruction);
      if (!res.is_valid) {
        setPreviewMsg(`Rejected: ${res.validation_errors.join('; ')}`);
      } else {
        const aff = (res.impact_analysis.affected_stages || []).join(', ') || 'none';
        setPreviewMsg(`Valid intervention -> will recompute stages: ${aff}`);
      }
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const handleApplyIntervention = async () => {
    if (!activeRun || !instruction.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await applyWorkflowIntervention(activeRun.id, instruction, true);
      setInstruction('');
      setPreviewMsg('Applied intervention and triggered selective recomputation.');
      await refreshRun(activeRun.id);
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  };

  const pendingCheckpoints = (activeRun?.checkpoints || []).filter((c) => c.status === 'pending_approval');
  const completedCount = (activeRun?.stages || []).filter((s) =>
    ['completed', 'completed_with_warnings', 'skipped'].includes(s.status)
  ).length;
  const totalCount = (activeRun?.stages || []).length || 12;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div
        className="modal-panel"
        style={{ maxWidth: 880, width: '95%', maxHeight: '90vh', display: 'flex', flexDirection: 'column', overflow: 'hidden' }}
        onClick={(e) => e.stopPropagation()}
      >
        <div style={{
          padding: '1.1rem 1.5rem',
          background: 'linear-gradient(135deg, #0f172a 0%, #312e81 100%)',
          color: '#fff',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <Zap size={20} color="#a5b4fc" />
            <div>
              <h2 style={{ fontFamily: 'Sora, sans-serif', fontSize: '1.05rem', fontWeight: 700, margin: 0 }}>
                Autonomous MCP Workflow Orchestrator (Phase 10)
              </h2>
              <div style={{ fontSize: '0.72rem', color: 'rgba(255,255,255,0.65)' }}>
                {requestTopic ? `Topic: ${requestTopic}` : 'Create or open a research request to run autonomously.'}
              </div>
            </div>
          </div>
          <button onClick={onClose} className="btn btn-ghost" title="Close workflow monitor" style={{ color: '#fff' }}>
            <X size={18} />
          </button>
        </div>

        <div style={{ padding: '1.25rem 1.5rem', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {err && (
            <div style={{ padding: '0.65rem 0.9rem', borderRadius: '0.5rem', background: '#fef2f2', border: '1px solid #fecaca', color: '#991b1b', fontSize: '0.8rem' }}>
              {err}
            </div>
          )}

          {!requestId && (
            <div style={{ padding: '1rem', borderRadius: '0.5rem', background: '#f8fafc', border: '1px solid #e2e8f0', fontSize: '0.85rem', color: '#475569' }}>
              Please create or open a Research Request first to launch or monitor a persistent MCP workflow.
            </div>
          )}

          {requestId && (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem', alignItems: 'center', justifyContent: 'space-between', padding: '0.85rem', borderRadius: '0.6rem', background: '#f8fafc', border: '1px solid #e2e8f0' }}>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.65rem', alignItems: 'center' }}>
                <select
                  value={mode}
                  onChange={(e) => {
                    const m = e.target.value as WorkflowExecutionMode;
                    setMode(m);
                    setPolicy(m === 'autonomous' ? 'auto_draft' : m === 'guided' ? 'guided' : 'collaborative');
                  }}
                  style={{ padding: '0.4rem 0.6rem', borderRadius: '0.4rem', border: '1px solid #cbd5e1', fontSize: '0.8rem' }}
                  title="Select execution mode"
                >
                  <option value="autonomous">Mode A: Autonomous</option>
                  <option value="collaborative">Mode B: Collaborative Checkpoints</option>
                  <option value="guided">Mode C: Guided Step-by-Step</option>
                </select>

                <select
                  value={policy}
                  onChange={(e) => setPolicy(e.target.value as WorkflowApprovalPolicy)}
                  style={{ padding: '0.4rem 0.6rem', borderRadius: '0.4rem', border: '1px solid #cbd5e1', fontSize: '0.8rem' }}
                  title="Select approval gate policy"
                >
                  <option value="auto_draft">auto_draft</option>
                  <option value="review_strategy">review_strategy</option>
                  <option value="collaborative">collaborative</option>
                  <option value="strict_checkpoints">strict_checkpoints</option>
                  <option value="guided">guided</option>
                </select>

                <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.76rem', color: '#475569' }}>
                  <input type="checkbox" checked={authorizeLlm} onChange={(e) => setAuthorizeLlm(e.target.checked)} />
                  Authorize LLM
                </label>
              </div>

              <div style={{ display: 'flex', gap: '0.45rem', alignItems: 'center' }}>
                <button
                  onClick={handleLaunch}
                  disabled={busy}
                  className="btn btn-sm btn-primary"
                  title="Start a new persistent MCP workflow run"
                >
                  <Play size={13} />
                  <span>Start Autonomous Run</span>
                </button>
                {activeRun && (
                  <>
                    <button onClick={() => refreshRun()} className="btn btn-sm" title="Refresh status">
                      <RefreshCw size={13} />
                    </button>
                    {activeRun.status === 'running' && (
                      <button
                        onClick={() => pauseWorkflowRun(activeRun.id).then(() => refreshRun())}
                        className="btn btn-sm"
                        title="Pause run at stage boundary"
                      >
                        <Pause size={13} />
                      </button>
                    )}
                    {['paused', 'paused_budget_limit', 'failed', 'interrupted_by_restart'].includes(activeRun.status) && (
                      <button
                        onClick={() => resumeWorkflowRun(activeRun.id).then(() => refreshRun())}
                        className="btn btn-sm"
                        title="Resume run from last checkpoint"
                      >
                        <Play size={13} />
                        <span>Resume</span>
                      </button>
                    )}
                    {!['completed', 'cancelled', 'completed_insufficient_evidence'].includes(activeRun.status) && (
                      <button
                        onClick={() => cancelWorkflowRun(activeRun.id).then(() => refreshRun())}
                        className="btn btn-sm"
                        style={{ color: '#b91c1c' }}
                        title="Cancel workflow run"
                      >
                        <Square size={13} />
                      </button>
                    )}
                  </>
                )}
              </div>
            </div>
          )}

          {activeRun && (
            <>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '0.6rem' }}>
                <div style={{ padding: '0.65rem 0.85rem', borderRadius: '0.5rem', background: '#fff', border: '1px solid #e2e8f0' }}>
                  <div style={{ fontSize: '0.68rem', color: '#64748b' }}>Run #{activeRun.run_number} Status</div>
                  <div style={{ fontWeight: 700, fontSize: '0.88rem', color: '#1e1b4b', marginTop: 2 }}>{activeRun.status}</div>
                </div>
                <div style={{ padding: '0.65rem 0.85rem', borderRadius: '0.5rem', background: '#fff', border: '1px solid #e2e8f0' }}>
                  <div style={{ fontSize: '0.68rem', color: '#64748b' }}>Stage Progress</div>
                  <div style={{ fontWeight: 700, fontSize: '0.88rem', color: '#1e1b4b', marginTop: 2 }}>
                    {completedCount} / {totalCount} ({activeRun.current_stage_key || 'idle'})
                  </div>
                </div>
                {activeRun.budget && (
                  <div style={{ padding: '0.65rem 0.85rem', borderRadius: '0.5rem', background: '#fff', border: '1px solid #e2e8f0' }}>
                    <div style={{ fontSize: '0.68rem', color: '#64748b' }}>Budget Usage</div>
                    <div style={{ fontWeight: 700, fontSize: '0.82rem', color: '#1e1b4b', marginTop: 2 }}>
                      Queries {activeRun.budget.used_provider_queries}/{activeRun.budget.max_provider_queries} · LLM {activeRun.budget.used_llm_calls}/{activeRun.budget.max_llm_calls}
                    </div>
                  </div>
                )}
              </div>

              {pendingCheckpoints.map((cp) => (
                <div
                  key={cp.id}
                  style={{
                    padding: '0.85rem 1rem',
                    borderRadius: '0.6rem',
                    background: '#fffbeb',
                    border: '1px solid #fde68a',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: '0.75rem',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem', fontSize: '0.82rem', color: '#92400e' }}>
                    <ShieldAlert size={16} />
                    <span>
                      Checkpoint awaiting approval: <strong>{cp.stage_key}</strong> ({cp.checkpoint_type})
                    </span>
                  </div>
                  <div style={{ display: 'flex', gap: '0.45rem' }}>
                    <button
                      onClick={() => approveWorkflowCheckpoint(activeRun.id, cp.id).then(() => refreshRun())}
                      className="btn btn-sm btn-primary"
                    >
                      Approve & Continue
                    </button>
                    <button
                      onClick={() => rejectWorkflowCheckpoint(activeRun.id, cp.id, 'Paused for edits').then(() => refreshRun())}
                      className="btn btn-sm"
                    >
                      Reject / Hold
                    </button>
                  </div>
                </div>
              ))}

              <div style={{ padding: '0.85rem', borderRadius: '0.6rem', background: '#f8fafc', border: '1px solid #e2e8f0' }}>
                <div style={{ fontSize: '0.76rem', fontWeight: 700, color: '#334155', marginBottom: '0.45rem' }}>
                  Human Intervention & Dependency-Aware Recomputation
                </div>
                <div style={{ display: 'flex', gap: '0.5rem' }}>
                  <input
                    value={instruction}
                    onChange={(e) => setInstruction(e.target.value)}
                    placeholder="e.g., set year range 2021-2026 | add keyword explainable triage | exclude paper <id>"
                    style={{ flex: 1, padding: '0.45rem 0.65rem', borderRadius: '0.4rem', border: '1px solid #cbd5e1', fontSize: '0.8rem' }}
                  />
                  <button onClick={handlePreview} className="btn btn-sm" title="Preview affected downstream stages">
                    Preview Impact
                  </button>
                  <button onClick={handleApplyIntervention} disabled={busy} className="btn btn-sm btn-primary">
                    Apply & Recompute
                  </button>
                </div>
                {previewMsg && <div style={{ marginTop: '0.4rem', fontSize: '0.75rem', color: '#334155' }}>{previewMsg}</div>}
              </div>

              <div style={{ display: 'flex', gap: '0.4rem', borderBottom: '1px solid #e2e8f0', paddingBottom: '0.4rem' }}>
                <button onClick={() => setActiveTab('stages')} className={`btn btn-sm ${activeTab === 'stages' ? 'btn-primary' : ''}`}>
                  Stages ({activeRun.stages.length})
                </button>
                <button onClick={() => setActiveTab('events')} className={`btn btn-sm ${activeTab === 'events' ? 'btn-primary' : ''}`}>
                  <Activity size={13} />
                  <span>Events ({events.length})</span>
                </button>
                <button onClick={() => setActiveTab('traces')} className={`btn btn-sm ${activeTab === 'traces' ? 'btn-primary' : ''}`}>
                  <Cpu size={13} />
                  <span>MCP Traces ({traces.length})</span>
                </button>
              </div>

              {activeTab === 'stages' && (
                <div style={{ display: 'grid', gap: '0.4rem' }}>
                  {activeRun.stages.map((st) => (
                    <div key={st.id} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.5rem 0.75rem', borderRadius: '0.4rem', border: '1px solid #e2e8f0', fontSize: '0.78rem' }}>
                      <div>
                        <span style={{ fontWeight: 700 }}>{st.execution_order}. {st.display_name}</span>
                        <span style={{ marginLeft: '0.5rem', color: '#64748b', fontFamily: 'JetBrains Mono, monospace', fontSize: '0.7rem' }}>
                          {st.stage_key}
                        </span>
                      </div>
                      <span style={{ fontWeight: 700, color: st.status === 'completed' ? '#059669' : st.status === 'failed' ? '#dc2626' : '#4338ca' }}>
                        {st.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              {activeTab === 'events' && (
                <div style={{ display: 'grid', gap: '0.35rem', maxHeight: 220, overflowY: 'auto' }}>
                  {events.map((ev) => (
                    <div key={ev.id} style={{ padding: '0.45rem 0.65rem', borderRadius: '0.35rem', background: '#f8fafc', fontSize: '0.75rem' }}>
                      <strong style={{ marginRight: '0.4rem' }}>#{ev.sequence_number} [{ev.event_type}]</strong>
                      <span>{ev.message}</span>
                    </div>
                  ))}
                </div>
              )}

              {activeTab === 'traces' && (
                <div style={{ display: 'grid', gap: '0.35rem', maxHeight: 220, overflowY: 'auto' }}>
                  {traces.map((tr) => (
                    <div key={tr.id} style={{ display: 'flex', justifyContent: 'space-between', padding: '0.45rem 0.65rem', borderRadius: '0.35rem', background: '#f8fafc', fontSize: '0.74rem' }}>
                      <span>
                        <CheckCircle2 size={12} style={{ display: 'inline', marginRight: 4 }} />
                        <strong>{tr.tool_name}</strong> ({tr.transport})
                      </span>
                      <span style={{ fontFamily: 'JetBrains Mono, monospace' }}>
                        {tr.status} · {tr.latency_ms.toFixed(1)}ms
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};
