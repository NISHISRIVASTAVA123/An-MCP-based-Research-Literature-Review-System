import React, { useCallback, useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate, useOutletContext, useParams } from 'react-router-dom';
import { BookOpen, Network, Target, FileText, LayoutDashboard, Activity } from 'lucide-react';
import { getResearchRequest, listRequestWorkflows } from '../../services/api';
import { useWorkspace } from '../../context/WorkspaceContext';
import { ResearchRequest } from '../../types';
import { WorkflowRun } from '../../types/workflow';
import { ErrorState, LoadingState, WorkflowStatusBadge, Button, Badge } from '../ui';
import { WorkflowActivityDrawer } from './WorkflowActivityDrawer';

export interface ProjectOutletContext {
  project: ResearchRequest;
  workflow: WorkflowRun | null;
  reloadProject: () => Promise<void>;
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

export const ProjectWorkspaceLayout: React.FC = () => {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const { setActiveProjectContext, activityDrawerOpen, setActivityDrawerOpen, refreshProjects } = useWorkspace();

  const [project, setProject] = useState<ResearchRequest | null>(null);
  const [workflow, setWorkflow] = useState<WorkflowRun | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadWorkspace = useCallback(async () => {
    if (!projectId) return;
    setLoading(true);
    setError(null);
    try {
      const [reqData, runs] = await Promise.all([
        getResearchRequest(projectId),
        listRequestWorkflows(projectId).catch(() => []),
      ]);
      const latestRun = runs[0] || null;
      setProject(reqData);
      setWorkflow(latestRun);
      setActiveProjectContext(reqData, latestRun);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to load this research project.');
    } finally {
      setLoading(false);
    }
  }, [projectId, setActiveProjectContext]);

  useEffect(() => {
    void loadWorkspace();
    return () => {
      setActiveProjectContext(null, null);
    };
  }, [loadWorkspace, setActiveProjectContext]);

  const latestStatusRef = React.useRef<string | undefined>(workflow?.status);
  useEffect(() => {
    latestStatusRef.current = workflow?.status;
  }, [workflow?.status]);

  const handleWorkflowSynced = useCallback(
    (updated: WorkflowRun) => {
      const statusChanged = latestStatusRef.current !== updated.status;
      latestStatusRef.current = updated.status;
      setWorkflow(updated);
      if (project) {
        setActiveProjectContext(project, updated);
      }
      if (statusChanged) {
        void refreshProjects();
      }
    },
    [project, refreshProjects, setActiveProjectContext]
  );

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
      <Outlet context={{ project, workflow, reloadProject: loadWorkspace, setWorkflow }} />

      {/* Live Workflow Activity Slide-over Drawer */}
      <WorkflowActivityDrawer
        isOpen={activityDrawerOpen}
        onClose={() => setActivityDrawerOpen(false)}
        project={project}
        workflow={workflow}
        onWorkflowUpdated={handleWorkflowSynced}
      />
    </div>
  );
};
