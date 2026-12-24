import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Play,
  ArrowRight,
  BookOpen,
  Network,
  Target,
  FileText,
  Activity,
  CheckCircle2,
  AlertTriangle,
} from 'lucide-react';
import {
  getPhase7Results,
  getRequestEvidenceLibrary,
  getResearchSummaryMetrics,
  listResearchReports,
  startAutonomousWorkflow,
} from '../services/api';
import { useWorkspace } from '../context/WorkspaceContext';
import { useProjectWorkspace } from '../components/workspace/ProjectWorkspaceLayout';
import {
  Alert,
  Badge,
  Button,
  Card,
  CardHeader,
  GapClassificationBadge,
  MetricCard,
  SkeletonCard,
  WorkflowStatusBadge,
} from '../components/ui';
import { ResearchRequestSummaryMetrics } from '../types';
import { isNotFoundError } from '../types/state';
import { isCheckpointPendingStatus } from '../utils/workflowLocks';
import { ResearchGapAssessment } from '../types/gapAssessment';
import { ResearchReportSummary } from '../types/report';

export const ProjectOverviewPage: React.FC = () => {
  const { project, workflow, ownershipState, artifactVersions, reloadProject } = useProjectWorkspace();
  const { setActivityDrawerOpen } = useWorkspace();

  const [summary, setSummary] = useState<ResearchRequestSummaryMetrics | null>(null);
  const [fallbackEvidenceCount, setFallbackEvidenceCount] = useState(0);
  const [gaps, setGaps] = useState<ResearchGapAssessment[]>([]);
  const [report, setReport] = useState<ResearchReportSummary | null>(null);
  const [loadingStats, setLoadingStats] = useState(true);
  const [statsError, setStatsError] = useState<string | null>(null);
  const [launching, setLaunching] = useState(false);

  const loadOverviewStats = React.useCallback(async (signal?: AbortSignal) => {
    setLoadingStats(true);
    setStatsError(null);
    try {
      const results = await Promise.allSettled([
        getResearchSummaryMetrics(project.id, signal),
        getRequestEvidenceLibrary(project.id, signal),
        getPhase7Results(project.id, signal),
        listResearchReports(project.id, signal),
      ]);
      if (signal?.aborted) return;

      const failedMessages: string[] = [];
      const [metricsRes, evRes, phase7Res, reportsRes] = results;

      if (metricsRes.status === 'fulfilled') {
        setSummary(metricsRes.value);
      } else if (!isNotFoundError(metricsRes.reason)) {
        failedMessages.push('corpus summary metrics');
      }

      if (evRes.status === 'fulfilled') {
        setFallbackEvidenceCount(evRes.value.records?.length || 0);
      } else if (!isNotFoundError(evRes.reason)) {
        failedMessages.push('evidence library');
      }

      if (phase7Res.status === 'fulfilled') {
        setGaps(phase7Res.value?.assessments || []);
      } else if (!isNotFoundError(phase7Res.reason)) {
        failedMessages.push('gap assessments');
      }

      if (reportsRes.status === 'fulfilled') {
        const current = reportsRes.value.find((r) => r.is_current) || reportsRes.value[0] || null;
        setReport(current);
      } else if (!isNotFoundError(reportsRes.reason)) {
        failedMessages.push('reports');
      }

      if (failedMessages.length > 0) {
        setStatsError(
          `Unable to refresh ${failedMessages.join(', ')}. Showing last verified workspace metrics where available.`
        );
      }
    } finally {
      if (!signal?.aborted) {
        setLoadingStats(false);
      }
    }
  }, [project.id]);

  useEffect(() => {
    const controller = new AbortController();
    void loadOverviewStats(controller.signal);
    return () => {
      controller.abort();
    };
  }, [loadOverviewStats, workflow?.updated_at, artifactVersions.global]);

  const initialCount = summary ? summary.initial_retrieval_papers : project.total_papers_count || 0;
  const ceCount = summary?.counterevidence_papers || 0;
  const manualCount = summary?.manual_papers || 0;
  const evidenceCount = summary ? summary.extracted_evidence_records : fallbackEvidenceCount;
  const assessedGapCount = summary ? summary.assessed_gaps : gaps.length;
  const completedStages =
    workflow?.stages.filter(
      (s) => s.status === 'completed' || s.status === 'completed_with_warnings' || s.status === 'skipped'
    ).length || 0;
  const totalStages = workflow?.stages.length || 0;
  const pendingCheckpoints = workflow?.checkpoints.filter((c) => isCheckpointPendingStatus(c.status)) || [];

  const handleQuickStart = async () => {
    setLaunching(true);
    try {
      await startAutonomousWorkflow(project.id, {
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
      });
      await reloadProject();
      setActivityDrawerOpen(true);
    } finally {
      setLaunching(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
      {statsError && (
        <Alert
          tone="warning"
          title="Some overview metrics could not be refreshed"
          actions={
            <Button size="sm" variant="secondary" onClick={() => void loadOverviewStats()}>
              Retry
            </Button>
          }
        >
          {statsError}
        </Alert>
      )}

      {pendingCheckpoints.length > 0 && (
        <Alert
          tone="warning"
          title="Human Review Gate Paused for Your Decision"
          actions={
            <Button size="sm" variant="primary" onClick={() => setActivityDrawerOpen(true)}>
              Review &amp; Approve Checkpoint
            </Button>
          }
        >
          Stage <strong>{pendingCheckpoints[0].stage_key.replace(/_/g, ' ')}</strong> is awaiting approval before downstream synthesis proceeds.
        </Alert>
      )}

      {/* Truthful Quantitative Overview Cards */}
      {loadingStats ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 'var(--space-4)' }}>
          <SkeletonCard lines={2} />
          <SkeletonCard lines={2} />
          <SkeletonCard lines={2} />
          <SkeletonCard lines={2} />
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 'var(--space-4)' }}>
          <MetricCard
            label="Initial Retrieval Corpus"
            value={initialCount}
            hint={
              ceCount > 0 || manualCount > 0
                ? `+ ${ceCount} counterevidence records retrieved${manualCount > 0 ? ` · ${manualCount} manual` : ''} (${summary?.total_canonical_papers ?? initialCount + ceCount + manualCount} total)`
                : summary
                  ? `${summary.included_papers} included · ${summary.total_canonical_papers} canonical works`
                  : 'Distinct canonical works from search'
            }
          />
          <MetricCard
            label="Structured Extractions"
            value={evidenceCount}
            accentColor="var(--color-info)"
            hint={
              summary
                ? `${summary.evidence_passages} verified passages · ${summary.fulltext_documents} full-text docs`
                : 'Papers with structured evidence & source scope'
            }
          />
          <MetricCard
            label="Assessed Research Gaps"
            value={assessedGapCount}
            accentColor="var(--color-success)"
            hint={
              summary
                ? `${summary.candidate_gaps} candidate gaps · ${summary.claims_count} atomic claims`
                : 'Evaluated via counterevidence & 8 coverage gates'
            }
          />
          <MetricCard
            label="Workflow Stages"
            value={workflow ? `${completedStages}/${totalStages}` : 'Manual'}
            accentColor="var(--color-primary)"
            hint={workflow ? `Run #${workflow.run_number} (${workflow.status})` : 'No autonomous run active'}
          />
        </div>
      )}

      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))',
          gap: 'var(--space-5)',
        }}
      >
        {/* Research Scope & Questions */}
        <Card>
          <CardHeader title="Research Scope & Questions" subtitle={`Preferred citation style: ${project.citation_style}`} />
          <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)', fontSize: 'var(--text-sm)' }}>
            <div>
              <div className="section-label" style={{ marginBottom: 4 }}>Objective</div>
              <p style={{ color: 'var(--color-text-secondary)' }}>{project.objective}</p>
            </div>
            <div>
              <div className="section-label" style={{ marginBottom: 6 }}>
                Research Questions ({project.questions.length})
              </div>
              {project.questions.length === 0 ? (
                <p style={{ color: 'var(--color-text-muted)', fontSize: 'var(--text-xs)' }}>No explicit research questions recorded.</p>
              ) : (
                <ul style={{ paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 4, color: 'var(--color-text-primary)' }}>
                  {project.questions.map((q) => (
                    <li key={q.id}>{q.question_text}</li>
                  ))}
                </ul>
              )}
            </div>
            {project.preferred_databases && project.preferred_databases.length > 0 && (
              <div>
                <div className="section-label" style={{ marginBottom: 6 }}>Configured Providers</div>
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                  {project.preferred_databases.map((db) => (
                    <Badge key={db} tone="neutral">{db}</Badge>
                  ))}
                </div>
              </div>
            )}
          </div>
        </Card>

        {/* Workflow Execution & Workspace Shortcuts */}
        <Card>
          <CardHeader
            title="Autonomous Pipeline & Workspaces"
            actions={
              workflow ? (
                <WorkflowStatusBadge status={workflow.status} />
              ) : ownershipState === 'unlocked' ? (
                <Button size="sm" variant="primary" loading={launching} leftIcon={<Play size={14} />} onClick={handleQuickStart}>
                  Start Collaborative Run
                </Button>
              ) : (
                <Badge tone="warning">Workflow status unverified</Badge>
              )
            }
          />
          <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
            {workflow && (
              <div
                style={{
                  padding: 'var(--space-3)',
                  borderRadius: 'var(--radius-md)',
                  background: 'var(--color-surface-muted)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 8,
                }}
              >
                <div style={{ fontSize: 'var(--text-xs)' }}>
                  <strong>Run #{workflow.run_number}</strong> · Mode: {workflow.execution_mode} · Stage:{' '}
                  {workflow.current_stage_key || 'Finished'}
                </div>
                <Button size="sm" variant="secondary" leftIcon={<Activity size={13} />} onClick={() => setActivityDrawerOpen(true)}>
                  Inspect Live
                </Button>
              </div>
            )}

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 'var(--space-2)' }}>
              <Link to="literature" className="rm-btn rm-btn-secondary" style={{ justifyContent: 'space-between' }}>
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                  <BookOpen size={14} /> Literature
                </span>
                <ArrowRight size={14} />
              </Link>
              <Link to="evidence" className="rm-btn rm-btn-secondary" style={{ justifyContent: 'space-between' }}>
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                  <Network size={14} /> Evidence &amp; Graph
                </span>
                <ArrowRight size={14} />
              </Link>
              <Link to="gaps" className="rm-btn rm-btn-secondary" style={{ justifyContent: 'space-between' }}>
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                  <Target size={14} /> Research Gaps
                </span>
                <ArrowRight size={14} />
              </Link>
              <Link to="report" className="rm-btn rm-btn-secondary" style={{ justifyContent: 'space-between' }}>
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                  <FileText size={14} /> Report &amp; Export
                </span>
                <ArrowRight size={14} />
              </Link>
            </div>

            {/* Key Findings & Report Status */}
            <div style={{ marginTop: 6, paddingTop: 10, borderTop: '1px solid var(--color-border)' }}>
              <div className="section-label" style={{ marginBottom: 6 }}>Key Gap Classifications</div>
              {gaps.length === 0 ? (
                <p style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)' }}>
                  No gap assessments finalized yet. Open Research Gaps or run the pipeline.
                </p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                  {gaps.slice(0, 3).map((gap) => (
                    <Link
                      key={gap.id}
                      to={`gaps/${gap.candidate_gap_id}`}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        gap: 8,
                        padding: '6px 10px',
                        borderRadius: 'var(--radius-sm)',
                        background: 'var(--color-surface-subtle)',
                        border: '1px solid var(--color-border)',
                        textDecoration: 'none',
                        color: 'var(--color-text-primary)',
                        fontSize: 'var(--text-xs)',
                      }}
                    >
                      <span className="truncate" style={{ fontWeight: 600 }}>
                        {gap.gap_title || gap.residual_gap_description}
                      </span>
                      <GapClassificationBadge classification={gap.final_classification} />
                    </Link>
                  ))}
                </div>
              )}

              {report && (
                <div style={{ marginTop: 10, display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: 'var(--text-xs)' }}>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                    {report.status === 'finalized' ? (
                      <CheckCircle2 size={14} style={{ color: 'var(--color-success)' }} />
                    ) : (
                      <AlertTriangle size={14} style={{ color: 'var(--color-warning)' }} />
                    )}
                    Manuscript v{report.report_version} · <strong>{report.status}</strong>
                  </span>
                  <Link to="report" style={{ color: 'var(--color-primary)', fontWeight: 600 }}>
                    Open Report →
                  </Link>
                </div>
              )}
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
};
