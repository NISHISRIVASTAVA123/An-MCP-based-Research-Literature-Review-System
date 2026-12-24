import React from 'react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor, act } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AppRoutes } from '../App';
import { ToastProvider } from '../components/ui';
import { WorkspaceProvider } from '../context/WorkspaceContext';
import * as api from '../services/api';
import { ApiError } from '../services/http';

function renderRoute(initialEntry: string) {
  return render(
    <ToastProvider>
      <WorkspaceProvider>
        <MemoryRouter initialEntries={[initialEntry]}>
          <AppRoutes />
        </MemoryRouter>
      </WorkspaceProvider>
    </ToastProvider>
  );
}

const makeReq = (id: string, topic: string): any => ({
  id,
  topic,
  objective: `Objective for ${topic}`,
  domain: 'Artificial Intelligence',
  start_year: 2020,
  end_year: 2026,
  max_papers: 25,
  citation_style: 'APA',
  inclusion_criteria: [],
  exclusion_criteria: [],
  preferred_databases: ['openalex'],
  publication_types: [],
  specific_dois: [],
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
  questions: [],
  has_strategy: true,
  has_retrieved_papers: true,
  total_papers_count: 1,
});

const ACTIVE_WF: any = {
  id: 'wf-live-1',
  research_request_id: 'req-A',
  run_number: 1,
  execution_mode: 'autonomous',
  approval_policy: 'auto_draft',
  status: 'running',
  current_stage_key: 'literature_retrieval',
  configuration_snapshot: {},
  checkpoint_policies: {},
  recovery_attempt_count: 0,
  stages: [
    {
      id: 'st-1',
      workflow_run_id: 'wf-live-1',
      stage_key: 'literature_retrieval',
      phase_number: 1,
      display_name: 'Literature Retrieval',
      status: 'running',
      execution_order: 1,
      attempt_count: 1,
      depends_on: [],
      output_artifact_ids: [],
      output_summary: {},
      warnings: [],
    },
  ],
  checkpoints: [],
  budget: null,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
};

describe('Milestone 11R-B Live Sync, State Fidelity, and Cross-Project Isolation', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(api, 'listResearchRequests').mockResolvedValue([]);
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('DEF-11-01 & DEF-11-02: polls active workflow with drawer closed and refreshes Overview when stage completes', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.spyOn(api, 'getResearchRequest').mockResolvedValue(makeReq('req-A', 'Project Alpha'));
    vi.spyOn(api, 'listRequestWorkflows').mockResolvedValue([ACTIVE_WF]);

    const completedWf = {
      ...ACTIVE_WF,
      status: 'completed',
      current_stage_key: 'generate_report',
      updated_at: '2026-01-01T00:02:00Z',
      stages: [
        {
          ...ACTIVE_WF.stages[0],
          status: 'completed',
          completed_at: '2026-01-01T00:01:00Z',
        },
      ],
    };

    const getRunSpy = vi
      .spyOn(api, 'getWorkflowRun')
      .mockResolvedValueOnce(ACTIVE_WF)
      .mockResolvedValue(completedWf);

    vi.spyOn(api, 'listWorkflowEvents')
      .mockResolvedValueOnce([])
      .mockResolvedValue([
        {
          id: 'ev-2',
          workflow_run_id: 'wf-live-1',
          sequence_number: 2,
          event_type: 'stage_completed',
          severity: 'info',
          message: 'Completed Literature Retrieval',
          payload: { stage_key: 'literature_retrieval' },
          created_at: '2026-01-01T00:01:00Z',
        },
      ]);

    const listSummarySpy = vi
      .spyOn(api, 'getResearchSummaryMetrics')
      .mockResolvedValueOnce({
        request_id: 'req-A',
        total_canonical_papers: 0,
        initial_retrieval_papers: 0,
        counterevidence_papers: 0,
        manual_papers: 0,
        included_papers: 0,
        excluded_papers: 0,
        needs_review_papers: 0,
        unscreened_papers: 0,
        fulltext_documents: 0,
        extracted_evidence_records: 0,
        evidence_passages: 0,
        graph_nodes: 0,
        graph_edges: 0,
        candidate_gaps: 0,
        assessed_gaps: 0,
        claims_count: 0,
        current_reports_count: 0,
      })
      .mockResolvedValue({
        request_id: 'req-A',
        total_canonical_papers: 1,
        initial_retrieval_papers: 1,
        counterevidence_papers: 0,
        manual_papers: 0,
        included_papers: 1,
        excluded_papers: 0,
        needs_review_papers: 0,
        unscreened_papers: 0,
        fulltext_documents: 0,
        extracted_evidence_records: 0,
        evidence_passages: 0,
        graph_nodes: 0,
        graph_edges: 0,
        candidate_gaps: 0,
        assessed_gaps: 0,
        claims_count: 0,
        current_reports_count: 0,
      });

    vi.spyOn(api, 'getRequestEvidenceLibrary').mockResolvedValue({ records: [], document_statuses: {} });
    vi.spyOn(api, 'getPhase7Results').mockRejectedValue(new ApiError('Not ready', 404, 'not_found'));
    vi.spyOn(api, 'listResearchReports').mockResolvedValue([]);

    renderRoute('/projects/req-A');

    await waitFor(() => expect(screen.getByRole('heading', { name: 'Project Alpha' })).toBeInTheDocument());
    await waitFor(() => expect(listSummarySpy).toHaveBeenCalledTimes(1));

    await act(async () => {
      await vi.advanceTimersByTimeAsync(2800);
    });

    await waitFor(() => expect(getRunSpy).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(listSummarySpy.mock.calls.length).toBeGreaterThanOrEqual(2));
    expect(screen.getAllByText('Completed').length).toBeGreaterThanOrEqual(1);
  });

  it('DEF-11-15: discards stale in-flight project B/A responses on rapid project switch', async () => {
    let resolveReqA!: (v: any) => void;
    const reqAPromise = new Promise((r) => {
      resolveReqA = r;
    });

    vi.spyOn(api, 'getResearchRequest').mockImplementation((id: string) => {
      if (id === 'req-A') return reqAPromise as any;
      return Promise.resolve(makeReq('req-B', 'Project Beta'));
    });
    vi.spyOn(api, 'listRequestWorkflows').mockResolvedValue([]);
    vi.spyOn(api, 'getResearchSummaryMetrics').mockRejectedValue(new ApiError('Not ready', 404, 'not_found'));
    vi.spyOn(api, 'getRequestEvidenceLibrary').mockResolvedValue({ records: [], document_statuses: {} });
    vi.spyOn(api, 'getPhase7Results').mockRejectedValue(new ApiError('Not ready', 404, 'not_found'));
    vi.spyOn(api, 'listResearchReports').mockResolvedValue([]);

    const { rerender } = render(
      <ToastProvider>
        <WorkspaceProvider>
          <MemoryRouter initialEntries={['/projects/req-A']}>
            <AppRoutes />
          </MemoryRouter>
        </WorkspaceProvider>
      </ToastProvider>
    );

    rerender(
      <ToastProvider>
        <WorkspaceProvider>
          <MemoryRouter initialEntries={['/projects/req-B']}>
            <AppRoutes />
          </MemoryRouter>
        </WorkspaceProvider>
      </ToastProvider>
    );

    resolveReqA(makeReq('req-A', 'Stale Project Alpha'));
    await waitFor(() => {
      expect(screen.queryByRole('heading', { name: 'Stale Project Alpha' })).not.toBeInTheDocument();
    });
  });

  it('DEF-11-15: treats failed workflow fetch as unknown ownership and blocks direct Start/Mutation', async () => {
    vi.spyOn(api, 'getResearchRequest').mockResolvedValue(makeReq('req-A', 'Project Alpha'));
    vi.spyOn(api, 'listRequestWorkflows').mockRejectedValue(new ApiError('500 error', 500, 'server'));
    vi.spyOn(api, 'getResearchSummaryMetrics').mockRejectedValue(new ApiError('Not ready', 404, 'not_found'));
    vi.spyOn(api, 'getRequestEvidenceLibrary').mockResolvedValue({ records: [], document_statuses: {} });
    vi.spyOn(api, 'getPhase7Results').mockRejectedValue(new ApiError('Not ready', 404, 'not_found'));
    vi.spyOn(api, 'listResearchReports').mockResolvedValue([]);

    renderRoute('/projects/req-A');

    await waitFor(() =>
      expect(screen.getByText(/Workflow ownership verification unavailable/i)).toBeInTheDocument()
    );
    expect(screen.getByText(/Workflow status unverified/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Start Collaborative Run/i })).not.toBeInTheDocument();
  });

  it('DEF-11-14: surfaces server errors clearly rather than empty state on workspace refresh failure', async () => {
    vi.spyOn(api, 'getResearchRequest').mockResolvedValue(makeReq('req-A', 'Project Alpha'));
    vi.spyOn(api, 'listRequestWorkflows').mockResolvedValue([]);
    vi.spyOn(api, 'listPapers').mockRejectedValue(new ApiError('Backend unavailable', 503, 'server'));
    vi.spyOn(api, 'getRequestEvidenceLibrary').mockResolvedValue({ records: [], document_statuses: {} });
    vi.spyOn(api, 'getSearchStrategy').mockResolvedValue(null);
    vi.spyOn(api, 'getSearchHistory').mockResolvedValue([]);
    vi.spyOn(api, 'getScreeningResults').mockResolvedValue([]);

    renderRoute('/projects/req-A/literature');

    await waitFor(() => expect(screen.getByText(/Workspace refresh incomplete/i)).toBeInTheDocument());
  });

  it('DEF-11-16: rejects cross-project paper detail access cleanly', async () => {
    vi.spyOn(api, 'getResearchRequest').mockResolvedValue(makeReq('req-A', 'Project Alpha'));
    vi.spyOn(api, 'listRequestWorkflows').mockResolvedValue([]);
    vi.spyOn(api, 'getPaperDetails').mockResolvedValue({
      id: 'paper-foreign',
      request_id: 'req-B',
      title: 'Foreign Paper',
      normalized_title: 'foreign paper',
      authors: ['Dr. Other'],
      keywords: [],
      has_abstract: true,
      has_pdf: false,
      has_doi: false,
      is_open_access: false,
      created_at: '2026-01-01T00:00:00Z',
      sources: [],
    });

    renderRoute('/projects/req-A/literature/paper-foreign');

    await waitFor(() =>
      expect(screen.getByText(/This publication belongs to a different research project/i)).toBeInTheDocument()
    );
    expect(screen.queryByText('Foreign Paper')).not.toBeInTheDocument();
  });
});
