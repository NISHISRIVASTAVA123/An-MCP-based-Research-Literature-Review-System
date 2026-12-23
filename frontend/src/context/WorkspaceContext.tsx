import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { listResearchRequests } from '../services/api';
import { ResearchRequest, ResearchRequestSummary } from '../types';
import { WorkflowRun } from '../types/workflow';

interface WorkspaceContextValue {
  recentProjects: ResearchRequestSummary[];
  loadingProjects: boolean;
  projectsError: string | null;
  refreshProjects: () => Promise<void>;
  activeProject: ResearchRequest | null;
  activeWorkflow: WorkflowRun | null;
  setActiveProjectContext: (project: ResearchRequest | null, workflow: WorkflowRun | null) => void;
  activityDrawerOpen: boolean;
  setActivityDrawerOpen: React.Dispatch<React.SetStateAction<boolean>>;
}

const WorkspaceContext = createContext<WorkspaceContextValue>({
  recentProjects: [],
  loadingProjects: false,
  projectsError: null,
  refreshProjects: async () => {},
  activeProject: null,
  activeWorkflow: null,
  setActiveProjectContext: () => {},
  activityDrawerOpen: false,
  setActivityDrawerOpen: () => {},
});

export const WorkspaceProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [recentProjects, setRecentProjects] = useState<ResearchRequestSummary[]>([]);
  const [loadingProjects, setLoadingProjects] = useState(true);
  const [projectsError, setProjectsError] = useState<string | null>(null);
  const [activeProject, setActiveProject] = useState<ResearchRequest | null>(null);
  const [activeWorkflow, setActiveWorkflow] = useState<WorkflowRun | null>(null);
  const [activityDrawerOpen, setActivityDrawerOpen] = useState(false);

  const refreshProjects = useCallback(async () => {
    setLoadingProjects(true);
    setProjectsError(null);
    try {
      const list = await listResearchRequests();
      setRecentProjects(list);
    } catch (err: unknown) {
      setProjectsError(err instanceof Error ? err.message : 'Unable to load research projects.');
    } finally {
      setLoadingProjects(false);
    }
  }, []);

  useEffect(() => {
    void refreshProjects();
  }, [refreshProjects]);

  const setActiveProjectContext = useCallback(
    (project: ResearchRequest | null, workflow: WorkflowRun | null) => {
      setActiveProject(project);
      setActiveWorkflow(workflow);
    },
    []
  );

  return (
    <WorkspaceContext.Provider
      value={{
        recentProjects,
        loadingProjects,
        projectsError,
        refreshProjects,
        activeProject,
        activeWorkflow,
        setActiveProjectContext,
        activityDrawerOpen,
        setActivityDrawerOpen,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
};

export function useWorkspace() {
  return useContext(WorkspaceContext);
}
