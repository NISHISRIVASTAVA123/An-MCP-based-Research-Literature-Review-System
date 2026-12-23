import React from 'react';
import { useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { EvaluationDashboardView } from '../components/EvaluationDashboardView';
import { useWorkspace } from '../context/WorkspaceContext';

export const EvaluationLabPage: React.FC = () => {
  const { experimentId } = useParams<{ experimentId?: string }>();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const location = useLocation();
  const { activeProject, recentProjects } = useWorkspace();

  const currentProject = activeProject || recentProjects[0] || null;
  const initialTab = searchParams.get('tab');

  return (
    <EvaluationDashboardView
      currentRequestId={currentProject?.id ?? null}
      currentRequestTopic={currentProject?.topic ?? null}
      initialExperimentId={experimentId ?? null}
      initialTab={initialTab}
      onNavigateMetric={(url) => navigate(url)}
      onSelectExperiment={(expId) =>
        navigate(`/evaluation/${encodeURIComponent(expId)}${location.search}`)
      }
      onTabChange={(tab) => {
        const sp = new URLSearchParams(searchParams);
        sp.set('tab', tab);
        navigate({ pathname: location.pathname, search: sp.toString() }, { replace: true });
      }}
    />
  );
};

export default EvaluationLabPage;
