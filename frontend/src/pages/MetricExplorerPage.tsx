import React from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { MetricDetailView } from '../components/MetricDetailView';

export const MetricExplorerPage: React.FC = () => {
  const { experimentId = '', metricSlug = '', runId } = useParams<{
    experimentId: string;
    metricSlug: string;
    runId?: string;
  }>();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  return (
    <MetricDetailView
      experimentId={experimentId}
      metricSlug={metricSlug}
      initialConfig={searchParams.get('config')}
      initialRunId={runId || searchParams.get('run_id')}
      initialDomain={searchParams.get('domain')}
      onNavigateMetric={(url) => navigate(url)}
      onBackToEvaluation={() =>
        navigate(experimentId ? `/evaluation/${encodeURIComponent(experimentId)}` : '/evaluation')
      }
    />
  );
};

export default MetricExplorerPage;
