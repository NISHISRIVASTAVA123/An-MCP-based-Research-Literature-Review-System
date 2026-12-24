import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Play,
  Pause,
  Square,
  CheckCircle2,
  XCircle,
  Edit3,
  Cpu,
  Coins,
  Activity,
  RefreshCw,
  FileCheck2,
} from 'lucide-react';
import {
  approveWorkflowCheckpoint,
  cancelWorkflowRun,
  getWorkflowBudget,
  getWorkflowRun,
  listWorkflowEvents,
  listWorkflowInterventions,
  listWorkflowMcpTraces,
  pauseWorkflowRun,
  rejectWorkflowCheckpoint,
  resumeWorkflowRun,
  startAutonomousWorkflow,
  startWorkflowRun,
} from '../../services/api';
import { ResearchRequest } from '../../types';
import { isAbortError, toErrorMessage } from '../../types/state';
import {
  HumanInterventionRecord,
  McpInvocationTrace,
  WorkflowBudgetStatus,
  WorkflowEvent,
  WorkflowRun,
} from '../../types/workflow';
import { isCheckpointPendingStatus, isWorkflowActiveStatus } from '../../utils/workflowLocks';
import { getWorkflowCapabilities } from '../../utils/workflowCapabilities';
import {
  Alert,
  Badge,
  Button,
  ConfirmDialog,
  Drawer,
  Tabs,
  WorkflowStatusBadge,
  useToast,
} from '../ui';
import { HumanInterventionModal } from '../workflow/HumanInterventionModal';

export interface WorkflowActivityDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  project: ResearchRequest;
  workflow: WorkflowRun | null;
  onWorkflowUpdated: (workflow: WorkflowRun) => void;
  /** When true, ProjectWorkspaceLayout owns continuous polling and supplies live synced state. */
  managedExternally?: boolean;
  syncedEvents?: WorkflowEvent[];
  syncedBudget?: WorkflowBudgetStatus | null;
  syncedTraces?: McpInvocationTrace[];
  syncedInterventions?: HumanInterventionRecord[];
  syncedPollError?: string | null;
  syncedLastUpdatedAt?: string | null;
  syncedHasEarlierEvents?: boolean;
  onLoadEarlierEvents?: () => Promise<number>;
  onRequestSync?: () => Promise<WorkflowRun | null | void>;
  onOpenReport?: () => void;
}

export const WorkflowActivityDrawer: React.FC<WorkflowActivityDrawerProps> = ({
  isOpen,
  onClose,
  project,
  workflow,
  onWorkflowUpdated,
  managedExternally = false,
  syncedEvents,
  syncedBudget,
  syncedTraces,
  syncedInterventions,
  syncedPollError,
  syncedLastUpdatedAt,
  syncedHasEarlierEvents,
  onLoadEarlierEvents,
  onRequestSync,
  onOpenReport,
}) => {
  const { pushToast } = useToast();
  const [tab, setTab] = useState('stages');
  const [localEvents, setLocalEvents] = useState<WorkflowEvent[]>([]);
  const [eventSeverityFilter, setEventSeverityFilter] = useState('all');
  const [eventSearch, setEventSearch] = useState('');
  const [loadingOlderEvents, setLoadingOlderEvents] = useState(false);
  const [localBudget, setLocalBudget] = useState<WorkflowBudgetStatus | null>(workflow?.budget ?? null);
  const [localTraces, setLocalTraces] = useState<McpInvocationTrace[]>([]);
  const [localInterventions, setLocalInterventions] = useState<HumanInterventionRecord[]>([]);
  const [actionBusy, setActionBusy] = useState(false);
  const [cancelConfirmOpen, setCancelConfirmOpen] = useState(false);
  const [interventionOpen, setInterventionOpen] = useState(false);
  const [checkpointNote, setCheckpointNote] = useState('');
  const [localPollError, setLocalPollError] = useState<string | null>(null);
  const [localLastUpdatedAt, setLocalLastUpdatedAt] = useState<string | null>(null);

  const lastSeqRef = useRef(0);
  const backoffRef = useRef(2500);
  const onWorkflowUpdatedRef = useRef(onWorkflowUpdated);
  const onRequestSyncRef = useRef(onRequestSync);

  useEffect(() => {
    onWorkflowUpdatedRef.current = onWorkflowUpdated;
  }, [onWorkflowUpdated]);

  useEffect(() => {
    onRequestSyncRef.current = onRequestSync;
  }, [onRequestSync]);

  const events = managedExternally ? syncedEvents || [] : localEvents;
  const budget = managedExternally ? (syncedBudget ?? workflow?.budget ?? null) : localBudget;
  const traces = managedExternally ? syncedTraces || [] : localTraces;
  const interventions = managedExternally ? syncedInterventions || [] : localInterventions;
  const pollError = managedExternally ? syncedPollError ?? null : localPollError;
  const lastUpdatedAt = managedExternally ? syncedLastUpdatedAt ?? null : localLastUpdatedAt;

  const syncStandalone = useCallback(
    async (runId: string, signal?: AbortSignal): Promise<WorkflowRun> => {
      const [runRes, newEvents, budgetRes, traceRes, intRes] = await Promise.all([
        getWorkflowRun(runId, signal),
        listWorkflowEvents(runId, lastSeqRef.current, 100, signal),
        getWorkflowBudget(runId, signal).catch(() => null),
        listWorkflowMcpTraces(runId, 100, signal).catch(() => []),
        listWorkflowInterventions(runId, signal).catch(() => []),
      ]);
      onWorkflowUpdatedRef.current(runRes);
      if (budgetRes) setLocalBudget(budgetRes);
      setLocalTraces(traceRes);
      setLocalInterventions(intRes);
      if (newEvents.length > 0) {
        const maxSeq = Math.max(...newEvents.map((e) => e.sequence_number));
        lastSeqRef.current = Math.max(lastSeqRef.current, maxSeq);
        setLocalEvents((prev) => {
          const seen = new Set(prev.map((p) => p.id));
          const merged = [...prev, ...newEvents.filter((n) => !seen.has(n.id))];
          return merged.slice(-250);
        });
      }
      setLocalLastUpdatedAt(new Date().toLocaleTimeString());
      setLocalPollError(null);
      backoffRef.current = 2500;
      return runRes;
    },
    []
  );

  useEffect(() => {
    lastSeqRef.current = 0;
    setLocalEvents([]);
    setLocalBudget(workflow?.budget ?? null);
    setLocalPollError(null);
    backoffRef.current = 2500;
  }, [workflow?.id]);

  // When drawer opens while managed by ProjectWorkspaceLayout, fetch auxiliary traces/interventions once
  useEffect(() => {
    if (!isOpen || !workflow?.id || !managedExternally) return;
    void onRequestSyncRef.current?.();
  }, [isOpen, workflow?.id, managedExternally]);

  // Standalone fallback sync/poll only when NOT managed externally by ProjectWorkspaceLayout
  useEffect(() => {
    if (managedExternally || !isOpen || !workflow?.id) return;
    const controller = new AbortController();
    let timerId: number | undefined;
    let cancelled = false;
    let currentStatus = workflow.status;

    const runCycle = async () => {
      try {
        const latestRun = await syncStandalone(workflow.id, controller.signal);
        currentStatus = latestRun.status;
      } catch (err: unknown) {
        if (isAbortError(err)) return;
        setLocalPollError(toErrorMessage(err, 'Connection error while polling workflow.'));
        backoffRef.current = Math.min(15000, backoffRef.current * 2);
      }
      if (!cancelled && isWorkflowActiveStatus(currentStatus)) {
        timerId = window.setTimeout(runCycle, backoffRef.current);
      }
    };

    void runCycle();

    return () => {
      cancelled = true;
      controller.abort();
      if (timerId !== undefined) window.clearTimeout(timerId);
    };
  }, [managedExternally, isOpen, workflow?.id, workflow?.status, syncStandalone]);

  const handleManualRefresh = async () => {
    if (!workflow) return;
    if (managedExternally && onRequestSyncRef.current) {
      await onRequestSyncRef.current();
    } else {
      await syncStandalone(workflow.id);
    }
  };

  const runAction = async (fn: () => Promise<WorkflowRun>, successMsg: string) => {
    setActionBusy(true);
    try {
      const updated = await fn();
      onWorkflowUpdatedRef.current(updated);
      if (managedExternally && onRequestSyncRef.current) {
        void onRequestSyncRef.current();
      }
      pushToast(successMsg, 'success');
    } catch (err: unknown) {
      pushToast(toErrorMessage(err, 'Workflow operation failed.'), 'danger');
    } finally {
      setActionBusy(false);
    }
  };

  const pendingCheckpoints = (workflow?.checkpoints || []).filter((c) =>
    isCheckpointPendingStatus(c.status)
  );
  const caps = getWorkflowCapabilities(workflow);

  const visibleEvents = React.useMemo(() => {
    const q = eventSearch.trim().toLowerCase();
    return [...events]
      .reverse()
      .filter((ev) => {
        if (eventSeverityFilter !== 'all' && ev.severity !== eventSeverityFilter) return false;
        if (q && !ev.event_type.toLowerCase().includes(q) && !ev.message.toLowerCase().includes(q)) {
          return false;
        }
        return true;
      });
  }, [events, eventSeverityFilter, eventSearch]);

  return (
    <Drawer
      isOpen={isOpen}
      onClose={onClose}
      title="Autonomous Workflow Activity"
      width="560px"
    >
      {!workflow ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
          <Alert tone="info" title="No autonomous workflow run started yet">
            Start a persistent MCP-orchestrated run for this research topic. Choose deterministic
            execution (zero paid API calls) or inspect project workspaces directly.
          </Alert>
          <Button
            variant="primary"
            loading={actionBusy}
            leftIcon={<Play size={15} />}
            onClick={() =>
              runAction(
                () =>
                  startAutonomousWorkflow(project.id, {
                    execution_mode: 'collaborative',
                    approval_policy: 'collaborative',
                    start_immediately: true,
                    background: true,
                    budget: {
                      authorize_llm: false,
                      max_llm_calls: 0,
                      max_llm_tokens: 0,
                      max_estimated_cost_usd: 0,
                      max_provider_queries: 150,
                    },
                  }),
                'Started persistent collaborative workflow run.'
              )
            }
          >
            Start Collaborative Run (Deterministic)
          </Button>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
          {/* Status & Controls */}
          <div
            style={{
              padding: 'var(--space-4)',
              background: 'var(--color-surface-muted)',
              borderRadius: 'var(--radius-lg)',
              border: '1px solid var(--color-border)',
              display: 'flex',
              flexDirection: 'column',
              gap: 'var(--space-3)',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                <WorkflowStatusBadge status={workflow.status} />
                <Badge tone="neutral">Mode: {workflow.execution_mode}</Badge>
                <Badge tone="neutral">Run #{workflow.run_number}</Badge>
              </div>
              {lastUpdatedAt && (
                <span style={{ fontSize: '0.7rem', color: 'var(--color-text-muted)' }}>
                  Updated {lastUpdatedAt}
                </span>
              )}
            </div>

            {workflow.current_stage_key && (
              <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>
                Active stage: <strong>{workflow.current_stage_key.replace(/_/g, ' ')}</strong>
              </div>
            )}

            {workflow.status === 'pausing' && (
              <Alert tone="warning" title="Safe pause requested">
                Waiting for the currently executing scientific stage to reach a safe boundary before
                unlocking interventions or resume actions.
              </Alert>
            )}

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
              {caps.canStartRun && (
                <Button
                  size="sm"
                  variant="primary"
                  loading={actionBusy}
                  leftIcon={<Play size={14} />}
                  onClick={() => runAction(() => startWorkflowRun(workflow.id, true), 'Workflow run started.')}
                >
                  Start Run
                </Button>
              )}
              {caps.canPause && (
                <Button
                  size="sm"
                  variant="secondary"
                  loading={actionBusy}
                  leftIcon={<Pause size={14} />}
                  onClick={() => runAction(() => pauseWorkflowRun(workflow.id), 'Pause requested cleanly.')}
                >
                  Pause
                </Button>
              )}
              {caps.canResume && (
                <Button
                  size="sm"
                  variant="primary"
                  loading={actionBusy}
                  leftIcon={<Play size={14} />}
                  onClick={() => runAction(() => resumeWorkflowRun(workflow.id, true), 'Workflow resumed.')}
                >
                  Resume Run
                </Button>
              )}
              {caps.canOpenIntervention && (
                <Button
                  size="sm"
                  variant="secondary"
                  leftIcon={<Edit3 size={14} />}
                  onClick={() => setInterventionOpen(true)}
                >
                  {workflow.status === 'pausing' || workflow.status === 'running'
                    ? 'Draft / Pause to Intervene'
                    : 'Intervene'}
                </Button>
              )}
              {caps.canCancel && (
                <Button
                  size="sm"
                  variant="danger"
                  disabled={actionBusy}
                  leftIcon={<Square size={13} />}
                  onClick={() => setCancelConfirmOpen(true)}
                >
                  Cancel Run
                </Button>
              )}
              {caps.canLaunchFollowUpRun && (
                <Button
                  size="sm"
                  variant="primary"
                  loading={actionBusy}
                  leftIcon={<Play size={14} />}
                  onClick={() =>
                    runAction(
                      () =>
                        startAutonomousWorkflow(project.id, {
                          execution_mode: workflow.execution_mode,
                          approval_policy: workflow.approval_policy,
                          start_immediately: true,
                          background: true,
                          budget: {
                            authorize_llm: false,
                            max_llm_calls: 0,
                            max_llm_tokens: 0,
                            max_estimated_cost_usd: 0,
                            max_provider_queries: Math.max(200, (workflow.budget?.max_provider_queries || 150) + 100),
                          },
                        }),
                      'Started new follow-up workflow run.'
                    )
                  }
                >
                  Start Follow-Up Run
                </Button>
              )}
              <Button
                size="sm"
                variant="ghost"
                leftIcon={<RefreshCw size={13} />}
                onClick={() => void handleManualRefresh()}
              >
                Refresh
              </Button>
            </div>
          </div>

          {pollError && (
            <Alert tone="warning" title="Live polling degraded">
              {pollError}
              {lastUpdatedAt ? ` Last successful sync at ${lastUpdatedAt}.` : ''}
            </Alert>
          )}

          {caps.guidanceTitle && caps.guidanceMessage && workflow.status !== 'pausing' && (
            <Alert tone={caps.guidanceTone} title={caps.guidanceTitle}>
              {caps.guidanceMessage}
            </Alert>
          )}

          {pendingCheckpoints.map((cp) => {
            const isFinalReportGate = cp.stage_key === 'final_approval_gate';
            return (
              <Alert
                key={cp.id}
                tone="info"
                title={`Checkpoint awaiting approval: ${cp.stage_key.replace(/_/g, ' ')}`}
                actions={
                  isFinalReportGate ? (
                    <Button
                      size="sm"
                      variant="primary"
                      leftIcon={<FileCheck2 size={14} />}
                      onClick={() => {
                        onClose();
                        if (onOpenReport) {
                          onOpenReport();
                        } else {
                          window.location.assign(`/projects/${project.id}/report`);
                        }
                      }}
                    >
                      Open Report for Final Approval
                    </Button>
                  ) : (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, width: '100%' }}>
                      <input
                        id="checkpoint-decision-notes"
                        name="checkpoint_decision_notes"
                        aria-label="Checkpoint approval or rejection notes"
                        className="rm-input"
                        placeholder="Optional approval or rejection notes..."
                        value={checkpointNote}
                        onChange={(e) => setCheckpointNote(e.target.value)}
                      />
                      <div style={{ display: 'flex', gap: 8 }}>
                        <Button
                          size="sm"
                          variant="success"
                          loading={actionBusy}
                          leftIcon={<CheckCircle2 size={14} />}
                          onClick={() =>
                            runAction(
                              () => approveWorkflowCheckpoint(workflow.id, cp.id, checkpointNote, true, true),
                              'Checkpoint approved and workflow resumed.'
                            )
                          }
                        >
                          Approve &amp; Continue
                        </Button>
                        <Button
                          size="sm"
                          variant="danger"
                          loading={actionBusy}
                          leftIcon={<XCircle size={14} />}
                          onClick={() =>
                            runAction(
                              () => rejectWorkflowCheckpoint(workflow.id, cp.id, checkpointNote),
                              'Checkpoint rejected; awaiting human intervention.'
                            )
                          }
                        >
                          Reject
                        </Button>
                      </div>
                    </div>
                  )
                }
              >
                {isFinalReportGate
                  ? 'Final workflow sign-off must be completed inside the Report workspace after validating and finalizing the authoritative report.'
                  : 'Inspect extracted artifacts in Literature / Evidence / Gaps before approving.'}
              </Alert>
            );
          })}

          <Tabs
            activeId={tab}
            onChange={setTab}
            ariaLabel="Workflow activity sections"
            items={[
              { id: 'stages', label: 'Stages', badge: workflow.stages.length },
              { id: 'events', label: 'Timeline', badge: events.length },
              { id: 'mcp', label: 'MCP Traces', badge: traces.length },
              { id: 'budget', label: 'Budget & Audit', badge: interventions.length || undefined },
            ]}
          />

          {tab === 'stages' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {workflow.stages.map((st) => (
                <div
                  key={st.id}
                  style={{
                    padding: 'var(--space-3)',
                    border: '1px solid var(--color-border)',
                    borderRadius: 'var(--radius-md)',
                    background: 'var(--color-surface)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 8,
                  }}
                >
                  <div>
                    <div style={{ fontSize: 'var(--text-sm)', fontWeight: 600 }}>{st.display_name}</div>
                    <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)' }}>
                      {st.stage_key}
                      {st.duration_ms != null ? ` · ${(st.duration_ms / 1000).toFixed(2)}s` : ''}
                      {st.warnings.length > 0 ? ` · ${st.warnings.length} warning(s)` : ''}
                    </div>
                    {st.error_message && (
                      <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-danger)', marginTop: 2 }}>
                        {st.error_message}
                      </div>
                    )}
                  </div>
                  <WorkflowStatusBadge status={st.status} />
                </div>
              ))}
            </div>
          )}

          {tab === 'events' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                <input
                  type="search"
                  aria-label="Filter workflow events"
                  className="rm-input"
                  style={{ flex: '1 1 180px' }}
                  placeholder="Search event type or message..."
                  value={eventSearch}
                  onChange={(e) => setEventSearch(e.target.value)}
                />
                <select
                  aria-label="Filter event severity"
                  className="rm-input"
                  style={{ width: 'auto' }}
                  value={eventSeverityFilter}
                  onChange={(e) => setEventSeverityFilter(e.target.value)}
                >
                  <option value="all">All Severities</option>
                  <option value="info">Info</option>
                  <option value="warning">Warning</option>
                  <option value="error">Error</option>
                </select>
                {syncedHasEarlierEvents && onLoadEarlierEvents && (
                  <Button
                    size="sm"
                    variant="secondary"
                    loading={loadingOlderEvents}
                    onClick={async () => {
                      setLoadingOlderEvents(true);
                      try {
                        await onLoadEarlierEvents();
                      } finally {
                        setLoadingOlderEvents(false);
                      }
                    }}
                  >
                    Load Earlier Events
                  </Button>
                )}
              </div>

              {visibleEvents.length === 0 ? (
                <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-muted)' }}>
                  No matching persisted workflow events.
                </p>
              ) : (
                visibleEvents.map((ev) => (
                  <div
                    key={ev.id}
                    style={{
                      padding: 'var(--space-2) var(--space-3)',
                      borderLeft: `3px solid ${
                        ev.severity === 'error'
                          ? 'var(--color-danger)'
                          : ev.severity === 'warning'
                            ? 'var(--color-warning)'
                            : 'var(--color-primary)'
                      }`,
                      background: 'var(--color-surface-muted)',
                      borderRadius: 'var(--radius-sm)',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.7rem', color: 'var(--color-text-muted)' }}>
                      <span className="mono">#{ev.sequence_number} · {ev.event_type}</span>
                      <span>{new Date(ev.created_at).toLocaleTimeString()}</span>
                    </div>
                    <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-primary)', marginTop: 2 }}>
                      {ev.message}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {tab === 'mcp' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {traces.length === 0 ? (
                <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-muted)' }}>
                  No MCP tool invocation traces recorded for this run yet.
                </p>
              ) : (
                traces.map((tr) => (
                  <div
                    key={tr.id}
                    style={{
                      padding: 'var(--space-3)',
                      border: '1px solid var(--color-border)',
                      borderRadius: 'var(--radius-md)',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                      <span className="mono" style={{ fontSize: 'var(--text-xs)', fontWeight: 700, display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                        <Cpu size={13} aria-hidden="true" />
                        {tr.tool_name}
                      </span>
                      <Badge
                        tone={
                          tr.status === 'succeeded' || tr.status === 'success' || tr.status === 'reconciled'
                            ? 'success'
                            : 'danger'
                        }
                      >
                        {tr.status}
                      </Badge>
                    </div>
                    <div style={{ fontSize: '0.72rem', color: 'var(--color-text-muted)', marginTop: 4 }}>
                      Transport: {tr.transport} · Latency: {tr.latency_ms.toFixed(1)} ms
                    </div>
                    {tr.error_message && (
                      <div style={{ fontSize: '0.72rem', color: 'var(--color-danger)', marginTop: 2 }}>
                        {tr.error_message}
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          )}

          {tab === 'budget' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
              {budget && (
                <div
                  style={{
                    padding: 'var(--space-4)',
                    border: '1px solid var(--color-border)',
                    borderRadius: 'var(--radius-md)',
                    display: 'grid',
                    gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
                    gap: 'var(--space-3)',
                  }}
                >
                  <div>
                    <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)', display: 'flex', alignItems: 'center', gap: 4 }}>
                      <Coins size={12} /> LLM Authorization
                    </div>
                    <div style={{ fontWeight: 700, fontSize: 'var(--text-sm)' }}>
                      {budget.authorize_llm ? 'Authorized' : 'Deterministic only'}
                    </div>
                  </div>
                  <div>
                    <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)' }}>
                      LLM Calls
                    </div>
                    <div className="mono" style={{ fontWeight: 700, fontSize: 'var(--text-sm)' }}>
                      {budget.used_llm_calls} / {budget.max_llm_calls}
                    </div>
                  </div>
                  <div>
                    <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)' }}>
                      Provider Queries
                    </div>
                    <div className="mono" style={{ fontWeight: 700, fontSize: 'var(--text-sm)' }}>
                      {budget.used_provider_queries} / {budget.max_provider_queries}
                    </div>
                  </div>
                  <div>
                    <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)', display: 'flex', alignItems: 'center', gap: 4 }}>
                      <Activity size={12} /> Tokens / Runtime
                    </div>
                    <div className="mono" style={{ fontWeight: 700, fontSize: 'var(--text-sm)' }}>
                      {budget.used_llm_tokens} tok · {budget.elapsed_runtime_seconds.toFixed(1)}s
                    </div>
                  </div>
                </div>
              )}

              <div>
                <h4 style={{ fontSize: 'var(--text-xs)', fontWeight: 700, textTransform: 'uppercase', color: 'var(--color-text-muted)', marginBottom: 8 }}>
                  Human Intervention Audit Log ({interventions.length})
                </h4>
                {interventions.length === 0 ? (
                  <p style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)' }}>
                    No human interventions applied in this workflow run.
                  </p>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                    {interventions.map((iv) => (
                      <div
                        key={iv.id}
                        style={{
                          padding: 'var(--space-2) var(--space-3)',
                          border: '1px solid var(--color-border)',
                          borderRadius: 'var(--radius-sm)',
                          fontSize: 'var(--text-xs)',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 600 }}>
                          <span>{iv.intervention_type.replace(/_/g, ' ')}</span>
                          <Badge tone="neutral">{iv.status}</Badge>
                        </div>
                        {iv.raw_instruction && (
                          <div style={{ color: 'var(--color-text-secondary)', marginTop: 2 }}>{iv.raw_instruction}</div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      <ConfirmDialog
        isOpen={cancelConfirmOpen}
        onCancel={() => setCancelConfirmOpen(false)}
        onConfirm={() => {
          setCancelConfirmOpen(false);
          if (workflow) {
            void runAction(() => cancelWorkflowRun(workflow.id), 'Workflow cancellation requested.');
          }
        }}
        title="Cancel active workflow?"
        message="Persisted scientific artifacts produced by completed stages will be preserved, while active execution will stop."
        confirmLabel="Cancel Workflow"
        destructive
      />

      {workflow && (
        <HumanInterventionModal
          isOpen={interventionOpen}
          onClose={() => setInterventionOpen(false)}
          workflow={workflow}
          onApplied={async () => {
            await handleManualRefresh();
          }}
        />
      )}
    </Drawer>
  );
};
