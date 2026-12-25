import React, { useCallback, useEffect, useRef, useState } from 'react';
import { NavLink, Outlet, useNavigate, useOutletContext, useParams } from 'react-router-dom';
import { BookOpen, Network, Target, FileText, LayoutDashboard, Activity } from 'lucide-react';
import {
  getResearchRequest,
  getWorkflowBudget,
  getWorkflowRun,
  listRequestWorkflows,
  listWorkflowEvents,
  listWorkflowInterventions,
  listWorkflowMcpTraces,
} from '../../services/api';
import { useWorkspace } from '../../context/WorkspaceContext';
import { usePreferences } from '../../context/PreferencesContext';
import { ResearchRequest } from '../../types';
import { isAbortError, toErrorMessage } from '../../types/state';
import {
  HumanInterventionRecord,
  McpInvocationTrace,
  WorkflowBudgetStatus,
  WorkflowEvent,
  WorkflowRun,
} from '../../types/workflow';
import {
  ArtifactDomainKey,
  ArtifactVersionMap,
  WorkflowOwnershipState,
  createInitialArtifactVersions,
  domainsForStageKey,
  extractImpactedArtifactDomains,
  getWorkflowOwnershipState,
  isCheckpointPendingStatus,
  isWorkflowActiveStatus,
} from '../../utils/workflowLocks';
import { Alert, ErrorState, LoadingState, WorkflowStatusBadge, Button, Badge } from '../ui';
import { WorkflowActivityDrawer } from './WorkflowActivityDrawer';

export interface ProjectOutletContext {
  project: ResearchRequest;
  workflow: WorkflowRun | null;
  workflowFetchError: string | null;
  ownershipState: WorkflowOwnershipState;
  events: WorkflowEvent[];
  budget: WorkflowBudgetStatus | null;
  traces: McpInvocationTrace[];
  interventions: HumanInterventionRecord[];
  pollError: string | null;
  lastSyncedAt: string | null;
  artifactVersions: ArtifactVersionMap;
  hasEarlierEvents: boolean;
  loadEarlierEvents: () => Promise<number>;
  reloadProject: () => Promise<void>;
  syncWorkflowNow: (includeAux?: boolean) => Promise<WorkflowRun | null>;
  setWorkflow: React.Dispatch<React.SetStateAction<WorkflowRun | null>>;
}

export function useProjectWorkspace() {
  return useOutletContext<ProjectOutletContext>();
}

const WORKSPACE_TABS = [
  { to: '', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: 'literature', label: 'Literature', icon: BookOpen },
  { to: 'evidence', label: 'Evidence', icon: Network },
  { to: 'gaps', label: 'Research Gaps', icon: Target },
  { to: 'report', label: 'Report', icon: FileText },
];

function shouldPollWorkflow(run: WorkflowRun | null): boolean {
  // The worker may publish the checkpoint before releasing its lease.
  return Boolean(run && (isWorkflowActiveStatus(run.status) ||
    (run.status === 'waiting_for_approval' &&
      (run.worker_owner != null || run.stages.some((stage) => stage.status === 'running')))));
}

export const ProjectWorkspaceLayout: React.FC = () => {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const { setActiveProjectContext, activityDrawerOpen, setActivityDrawerOpen, refreshProjects } =
    useWorkspace();
  const { preferences } = usePreferences();
  const basePollMs = preferences.pollingIntervalMs || 2500;

  const [project, setProject] = useState<ResearchRequest | null>(null);
  const [workflow, setWorkflow] = useState<WorkflowRun | null>(null);
  const [workflowFetchError, setWorkflowFetchError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [events, setEvents] = useState<WorkflowEvent[]>([]);
  const [budget, setBudget] = useState<WorkflowBudgetStatus | null>(null);
  const [traces, setTraces] = useState<McpInvocationTrace[]>([]);
  const [interventions, setInterventions] = useState<HumanInterventionRecord[]>([]);
  const [pollError, setPollError] = useState<string | null>(null);
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null);
  const [hasEarlierEvents, setHasEarlierEvents] = useState(false);
  const [artifactVersions, setArtifactVersions] = useState<ArtifactVersionMap>(
    createInitialArtifactVersions
  );

  // Generation & request-isolation guards prevent out-of-order responses from leaking across projects.
  const generationRef = useRef(0);
  const activeProjectIdRef = useRef<string | undefined>(projectId);
  const projectRef = useRef<ResearchRequest | null>(null);
  const workflowRef = useRef<WorkflowRun | null>(null);
  const drawerOpenRef = useRef(activityDrawerOpen);
  const lastSeqRef = useRef(0);
  const minSeqRef = useRef<number | null>(null);
  const seenEventIdsRef = useRef<Set<string>>(new Set());
  const stageSignatureRef = useRef<Record<string, string>>({});
  const pollInFlightRef = useRef(false);
  const backoffRef = useRef(basePollMs);

  useEffect(() => {
    drawerOpenRef.current = activityDrawerOpen;
  }, [activityDrawerOpen]);

  useEffect(() => {
    projectRef.current = project;
  }, [project]);

  useEffect(() => {
    workflowRef.current = workflow;
  }, [workflow]);

  const applyWorkflowDiffsAndEvents = useCallback(
    (nextRun: WorkflowRun, newEvents: WorkflowEvent[], generation: number) => {
      if (generation !== generationRef.current) return;
      if (activeProjectIdRef.current && nextRun.research_request_id !== activeProjectIdRef.current) {
        return;
      }

      const impactedDomains = new Set<ArtifactDomainKey>();

      // Detect newly completed/changed stages on the run itself
      const nextSigs: Record<string, string> = {};
      for (const st of nextRun.stages || []) {
        const sig = `${st.status}|${st.attempt_count}|${st.completed_at || ''}|${(st.output_artifact_ids || []).join(',')}`;
        nextSigs[st.stage_key] = sig;
        const prevSig = stageSignatureRef.current[st.stage_key];
        if (prevSig !== undefined && prevSig !== sig) {
          for (const d of domainsForStageKey(st.stage_key)) {
            impactedDomains.add(d);
          }
        }
      }
      stageSignatureRef.current = nextSigs;

      // Detect semantic workflow mutation events
      const freshEvents: WorkflowEvent[] = [];
      for (const ev of newEvents) {
        if (!seenEventIdsRef.current.has(ev.id)) {
          seenEventIdsRef.current.add(ev.id);
          freshEvents.push(ev);
          for (const d of extractImpactedArtifactDomains(ev)) {
            impactedDomains.add(d);
          }
        }
      }

      if (freshEvents.length > 0) {
        const maxSeq = Math.max(...freshEvents.map((e) => e.sequence_number));
        const minSeq = Math.min(...freshEvents.map((e) => e.sequence_number));
        lastSeqRef.current = Math.max(lastSeqRef.current, maxSeq);
        minSeqRef.current = minSeqRef.current === null ? minSeq : Math.min(minSeqRef.current, minSeq);
        setHasEarlierEvents((minSeqRef.current ?? 1) > 1);
        setEvents((prev) => [...prev, ...freshEvents]);
      }

      const prevStatus = workflowRef.current?.status;
      setWorkflow(nextRun);
      workflowRef.current = nextRun;
      setWorkflowFetchError(null);
      setPollError(null);
      setLastSyncedAt(new Date().toLocaleTimeString());
      if (nextRun.budget) {
        setBudget(nextRun.budget);
      }

      if (projectRef.current) {
        setActiveProjectContext(projectRef.current, nextRun);
      }

      if (impactedDomains.size > 0) {
        setArtifactVersions((prev) => {
          const next = { ...prev, global: prev.global + 1 };
          for (const d of impactedDomains) {
            next[d] = (next[d] || 0) + 1;
          }
          return next;
        });
      }

      if (prevStatus && prevStatus !== nextRun.status) {
        void refreshProjects();
      }
    },
    [refreshProjects, setActiveProjectContext]
  );

  const syncWorkflowRunDetails = useCallback(
    async (
      runId: string,
      includeAux: boolean = false,
      signal?: AbortSignal,
      expectedGen?: number
    ): Promise<WorkflowRun | null> => {
      const gen = expectedGen ?? generationRef.current;
      const [runRes, newEvents] = await Promise.all([
        getWorkflowRun(runId, signal),
        listWorkflowEvents(runId, lastSeqRef.current, 200, signal),
      ]);
      if (gen !== generationRef.current || signal?.aborted) return null;

      const stageChanged =
        (runRes.stages || []).some((st) => {
          const sig = `${st.status}|${st.attempt_count}|${st.completed_at || ''}|${(st.output_artifact_ids || []).join(',')}`;
          return stageSignatureRef.current[st.stage_key] !== sig;
        }) || workflowRef.current?.status !== runRes.status;

      applyWorkflowDiffsAndEvents(runRes, newEvents, gen);

      if (includeAux || drawerOpenRef.current || stageChanged) {
        const [budgetRes, traceRes, intRes] = await Promise.allSettled([
          getWorkflowBudget(runId, signal),
          listWorkflowMcpTraces(runId, 100, signal),
          listWorkflowInterventions(runId, signal),
        ]);
        if (gen !== generationRef.current || signal?.aborted) return runRes;
        if (budgetRes.status === 'fulfilled') setBudget(budgetRes.value);
        if (traceRes.status === 'fulfilled') setTraces(traceRes.value);
        if (intRes.status === 'fulfilled') setInterventions(intRes.value);
      }

      return runRes;
    },
    [applyWorkflowDiffsAndEvents]
  );

  const loadWorkspace = useCallback(
    async (signal?: AbortSignal) => {
      if (!projectId) return;
      const gen = generationRef.current;
      setLoading(true);
      setError(null);
      try {
        const reqData = await getResearchRequest(projectId, signal);
        if (gen !== generationRef.current) return;

        let latestRun: WorkflowRun | null = null;
        let wfErr: string | null = null;
        try {
          const runs = await listRequestWorkflows(projectId, signal);
          if (gen !== generationRef.current) return;
          latestRun = runs[0] || null;
        } catch (err: unknown) {
          if (isAbortError(err)) return;
          wfErr = toErrorMessage(
            err,
            'Workflow status could not be verified; mutating controls are safely locked.'
          );
        }

        setProject(reqData);
        projectRef.current = reqData;
        setWorkflowFetchError(wfErr);
        if (!wfErr) setPollError(null);

        if (latestRun) {
          const isNewRun = workflowRef.current?.id !== latestRun.id;
          if (isNewRun) {
            lastSeqRef.current = 0;
            seenEventIdsRef.current = new Set();
            stageSignatureRef.current = Object.fromEntries(
              (latestRun.stages || []).map((st) => [
                st.stage_key,
                `${st.status}|${st.attempt_count}|${st.completed_at || ''}|${(st.output_artifact_ids || []).join(',')}`,
              ])
            );
            setEvents([]);
            setTraces([]);
            setInterventions([]);
          }
          setWorkflow(latestRun);
          workflowRef.current = latestRun;
          setBudget(latestRun.budget ?? null);
          setActiveProjectContext(reqData, latestRun);
          setLastSyncedAt(new Date().toLocaleTimeString());

          if (isNewRun) {
            // Hydrate initial timeline/traces in background without blocking initial route paint
            void syncWorkflowRunDetails(latestRun.id, drawerOpenRef.current, signal, gen).catch((e) => {
              if (!isAbortError(e) && gen === generationRef.current) {
                setPollError(toErrorMessage(e, 'Unable to load initial workflow activity.'));
              }
            });
          }
        } else if (!wfErr) {
          setWorkflow(null);
          workflowRef.current = null;
          setEvents([]);
          setBudget(null);
          setTraces([]);
          setInterventions([]);
          setActiveProjectContext(reqData, null);
        } else {
          // Workflow fetch failed on initial switch: keep null workflow + unknown ownership error
          setWorkflow(null);
          workflowRef.current = null;
          setActiveProjectContext(reqData, null);
        }
      } catch (err: unknown) {
        if (isAbortError(err) || gen !== generationRef.current) return;
        setError(toErrorMessage(err, 'Unable to load this research project.'));
      } finally {
        if (gen === generationRef.current) {
          setLoading(false);
        }
      }
    },
    [projectId, setActiveProjectContext, syncWorkflowRunDetails]
  );

  // Reset per-project workspace state immediately on project switch & abort stale requests
  useEffect(() => {
    generationRef.current += 1;
    activeProjectIdRef.current = projectId;
    const controller = new AbortController();

    lastSeqRef.current = 0;
    minSeqRef.current = null;
    setHasEarlierEvents(false);
    seenEventIdsRef.current = new Set();
    stageSignatureRef.current = {};
    backoffRef.current = basePollMs;
    pollInFlightRef.current = false;

    setProject(null);
    projectRef.current = null;
    setWorkflow(null);
    workflowRef.current = null;
    setWorkflowFetchError(null);
    setEvents([]);
    setBudget(null);
    setTraces([]);
    setInterventions([]);
    setPollError(null);
    setLastSyncedAt(null);
    setArtifactVersions(createInitialArtifactVersions());

    void loadWorkspace(controller.signal);

    return () => {
      controller.abort();
      setActiveProjectContext(null, null);
    };
  }, [projectId, loadWorkspace, setActiveProjectContext]);

  const workflowNeedsPolling = shouldPollWorkflow(workflow);

  // Continuous project-scoped polling for active workflows EVEN WHEN drawer is closed (DEF-11-01 / DEF-11-02)
  useEffect(() => {
    if (!workflow?.id || !workflowNeedsPolling) return;

    const runId = workflow.id;
    const gen = generationRef.current;
    const controller = new AbortController();
    let timerId: number | undefined;
    let cancelled = false;

    const scheduleNext = (delayMs: number) => {
      if (cancelled) return;
      timerId = window.setTimeout(() => {
        void pollOnce();
      }, delayMs);
    };

    const pollOnce = async () => {
      if (cancelled || gen !== generationRef.current) return;
      if (pollInFlightRef.current) {
        scheduleNext(800);
        return;
      }
      pollInFlightRef.current = true;
      let nextDelay = basePollMs;
      let needsPolling = true;
      try {
        const latestRun = await syncWorkflowRunDetails(runId, drawerOpenRef.current, controller.signal, gen);
        if (latestRun) {
          needsPolling = shouldPollWorkflow(latestRun);
          backoffRef.current = basePollMs;
          nextDelay = basePollMs;
        }
      } catch (err: unknown) {
        if (isAbortError(err) || cancelled || gen !== generationRef.current) return;
        setPollError(toErrorMessage(err, 'Live synchronization interrupted; retrying cleanly...'));
        backoffRef.current = Math.min(15000, backoffRef.current * 2);
        nextDelay = backoffRef.current;
      } finally {
        pollInFlightRef.current = false;
      }

      if (!cancelled && needsPolling && gen === generationRef.current) {
        scheduleNext(nextDelay);
      }
    };

    scheduleNext(backoffRef.current);

    return () => {
      cancelled = true;
      controller.abort();
      if (timerId !== undefined) window.clearTimeout(timerId);
    };
  }, [workflow?.id, workflowNeedsPolling, basePollMs, syncWorkflowRunDetails]);

  const handleWorkflowSynced = useCallback(
    (updated: WorkflowRun) => {
      const gen = generationRef.current;
      if (activeProjectIdRef.current && updated.research_request_id !== activeProjectIdRef.current) {
        return;
      }
      applyWorkflowDiffsAndEvents(updated, [], gen);
    },
    [applyWorkflowDiffsAndEvents]
  );

  const syncWorkflowNow = useCallback(
    async (includeAux = true): Promise<WorkflowRun | null> => {
      if (!workflowRef.current?.id) {
        await loadWorkspace();
        return workflowRef.current;
      }
      try {
        return await syncWorkflowRunDetails(workflowRef.current.id, includeAux);
      } catch (err: unknown) {
        if (!isAbortError(err)) {
          setPollError(toErrorMessage(err, 'Unable to refresh workflow run state.'));
        }
        return null;
      }
    },
    [loadWorkspace, syncWorkflowRunDetails]
  );

  const loadEarlierEvents = useCallback(async (): Promise<number> => {
    const runId = workflowRef.current?.id;
    const minSeq = minSeqRef.current;
    if (!runId || minSeq === null || minSeq <= 1) {
      setHasEarlierEvents(false);
      return 0;
    }
    const older = await listWorkflowEvents(runId, 0, 200, undefined, { beforeSeq: minSeq });
    if (older.length === 0) {
      setHasEarlierEvents(false);
      return 0;
    }
    const freshOlder = older.filter((ev) => !seenEventIdsRef.current.has(ev.id));
    freshOlder.forEach((ev) => seenEventIdsRef.current.add(ev.id));
    const nextMin = Math.min(minSeq, ...older.map((e) => e.sequence_number));
    minSeqRef.current = nextMin;
    setHasEarlierEvents(nextMin > 1);
    if (freshOlder.length > 0) {
      setEvents((prev) => [...freshOlder, ...prev]);
    }
    return freshOlder.length;
  }, []);

  const ownershipState = getWorkflowOwnershipState(workflow, workflowFetchError);

  if (loading && !project) {
    return <LoadingState label="Loading research workspace..." />;
  }

  if (error || !project) {
    return (
      <ErrorState
        title="Project unavailable"
        message={error || 'Research project could not be found.'}
        onRetry={() => void loadWorkspace()}
      />
    );
  }

  const pendingCheckpoints = (workflow?.checkpoints || []).filter((c) =>
    isCheckpointPendingStatus(c.status)
  );
  const completedStages = (workflow?.stages || []).filter(
    (s) => s.status === 'completed' || s.status === 'completed_with_warnings' || s.status === 'skipped'
  ).length;
  const totalStages = workflow?.stages.length || 0;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
      {/* Project Header Card */}
      <div
        className="rm-card"
        style={{
          padding: 'var(--space-5)',
          display: 'flex',
          flexDirection: 'column',
          gap: 'var(--space-4)',
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'flex-start',
            justifyContent: 'space-between',
            gap: 'var(--space-4)',
            flexWrap: 'wrap',
          }}
        >
          <div style={{ flex: 1, minWidth: 260 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', flexWrap: 'wrap', marginBottom: 6 }}>
              <Badge tone="primary">{project.domain}</Badge>
              <Badge tone="neutral">
                {project.start_year}–{project.end_year}
              </Badge>
              <Badge tone="neutral">{project.citation_style}</Badge>
              {workflow && <WorkflowStatusBadge status={workflow.status} />}
              {workflow && totalStages > 0 && (
                <Badge tone="neutral">
                  {completedStages}/{totalStages} stages
                </Badge>
              )}
              {pendingCheckpoints.length > 0 && (
                <Badge tone="warning">
                  {pendingCheckpoints.length} checkpoint pending
                </Badge>
              )}
            </div>
            <h1 style={{ fontSize: 'var(--text-xl)', fontWeight: 700, lineHeight: 1.3 }}>
              {project.topic}
            </h1>
            <p
              className="line-clamp-2"
              style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)', marginTop: 4 }}
            >
              {project.objective}
            </p>
            {workflow && isWorkflowActiveStatus(workflow.status) && workflow.current_stage_key && (
              <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-primary)', marginTop: 6, fontWeight: 600 }}>
                Live stage: {workflow.current_stage_key.replace(/_/g, ' ')}
                {lastSyncedAt ? ` · synced ${lastSyncedAt}` : ''}
              </div>
            )}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', flexWrap: 'wrap' }}>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setActivityDrawerOpen(true)}
              leftIcon={<Activity size={14} />}
            >
              {workflow ? 'Live Run & Controls' : 'Run Controls'}
            </Button>
            <Button variant="ghost" size="sm" onClick={() => navigate('/projects')}>
              All Projects
            </Button>
          </div>
        </div>

        {workflowFetchError && (
          <Alert
            tone="warning"
            title="Workflow ownership verification unavailable"
            actions={
              <Button size="sm" variant="secondary" onClick={() => void loadWorkspace()}>
                Retry Verification
              </Button>
            }
          >
            {workflowFetchError} Direct mutations remain blocked until workflow status is confirmed.
          </Alert>
        )}

        {/* Project secondary navigation strip */}
        <nav aria-label="Project sections" className="rm-tablist" style={{ marginTop: 2 }}>
          {WORKSPACE_TABS.map((tab) => {
            const Icon = tab.icon;
            return (
              <NavLink
                key={tab.label}
                to={tab.to}
                end={tab.end}
                style={({ isActive }) => ({
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.45rem',
                  padding: '0.6rem 0.9rem',
                  borderBottom: isActive ? '2px solid var(--color-primary)' : '2px solid transparent',
                  color: isActive ? 'var(--color-primary)' : 'var(--color-text-secondary)',
                  fontWeight: 600,
                  fontSize: 'var(--text-sm)',
                  textDecoration: 'none',
                  whiteSpace: 'nowrap',
                })}
              >
                <Icon size={15} aria-hidden="true" />
                <span>{tab.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>

      {/* Child Workspace Route */}
      <Outlet
        context={{
          project,
          workflow,
          workflowFetchError,
          ownershipState,
          events,
          budget,
          traces,
          interventions,
          pollError,
          lastSyncedAt,
          artifactVersions,
          hasEarlierEvents,
          loadEarlierEvents,
          reloadProject: () => loadWorkspace(),
          syncWorkflowNow,
          setWorkflow,
        }}
      />

      {/* Live Workflow Activity Slide-over Drawer */}
      <WorkflowActivityDrawer
        isOpen={activityDrawerOpen}
        onClose={() => setActivityDrawerOpen(false)}
        project={project}
        workflow={workflow}
        onWorkflowUpdated={handleWorkflowSynced}
        managedExternally
        syncedEvents={events}
        syncedBudget={budget}
        syncedTraces={traces}
        syncedInterventions={interventions}
        syncedPollError={pollError}
        syncedLastUpdatedAt={lastSyncedAt}
        syncedHasEarlierEvents={hasEarlierEvents}
        onLoadEarlierEvents={loadEarlierEvents}
        onRequestSync={() => syncWorkflowNow(true)}
        onOpenReport={() => navigate(`/projects/${project.id}/report`)}
      />
    </div>
  );
};
