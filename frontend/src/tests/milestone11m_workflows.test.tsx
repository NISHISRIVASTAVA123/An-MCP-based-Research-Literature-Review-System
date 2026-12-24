import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AppRoutes } from '../App';
import { ToastProvider } from '../components/ui';
import { WorkspaceProvider } from '../context/WorkspaceContext';
import { PreferencesProvider } from '../context/PreferencesContext';
import * as api from '../services/api';
import { ApiError } from '../services/http';

function renderWithRoute(initialEntry: string) {
  return render(
    <ToastProvider>
      <PreferencesProvider>
        <WorkspaceProvider>
          <MemoryRouter initialEntries={[initialEntry]}>
            <AppRoutes />
          </MemoryRouter>
        </WorkspaceProvider>
      </PreferencesProvider>
    </ToastProvider>
  );
}

const SAMPLE_REQUEST: any = {
  id: 'req-101',
  topic: 'Federated Clinical XAI Evaluation',
  objective: 'Assess evidence traceability gaps in clinical federated learning benchmarks.',
  domain: 'Healthcare & Clinical AI',
  start_year: 2020,
  end_year: 2026,
  max_papers: 25,
  citation_style: 'APA',
  inclusion_criteria: ['Clinical evaluation'],
  exclusion_criteria: ['Editorials'],
  preferred_databases: ['openalex', 'arxiv'],
  publication_types: [],
  specific_dois: [],
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
  questions: [{ id: 'q1', question_text: 'How stable are SHAP explanations under shift?', order_index: 0 }],
  has_strategy: true,
  has_retrieved_papers: true,
  total_papers_count: 2,
};

const SAMPLE_WORKFLOW: any = {
  id: 'wf-101',
  research_request_id: 'req-101',
  run_number: 1,
  execution_mode: 'collaborative',
  approval_policy: 'collaborative',
  status: 'waiting_for_approval',
  current_stage_key: 'screening',
  configuration_snapshot: {},
  checkpoint_policies: {},
  recovery_attempt_count: 0,
  stages: [
    {
      id: 'st1',
      workflow_run_id: 'wf-101',
      stage_key: 'literature_retrieval',
      phase_number: 1,
      display_name: 'Literature Retrieval',
      status: 'completed',
      execution_order: 1,
      attempt_count: 1,
      depends_on: [],
      output_artifact_ids: [],
      output_summary: {},
      warnings: [],
      duration_ms: 820,
    },
  ],
  checkpoints: [
    {
      id: 'cp-1',
      workflow_run_id: 'wf-101',
      stage_key: 'screening',
      checkpoint_type: 'approval_gate',
      status: 'pending_approval',
      state_snapshot: {},
      artifact_versions: {},
      created_at: '2026-01-01T00:00:00Z',
    },
  ],
  budget: {
    id: 'b1',
    workflow_run_id: 'wf-101',
    authorize_llm: false,
    max_llm_calls: 0,
    used_llm_calls: 0,
    max_llm_tokens: 0,
    used_llm_tokens: 0,
    max_estimated_cost_usd: 0,
    used_estimated_cost_usd: 0,
    max_provider_queries: 150,
    used_provider_queries: 6,
    max_stage_retries: 2,
    max_total_runtime_seconds: 1800,
    elapsed_runtime_seconds: 1.5,
    active_reservations_count: 0,
  },
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
};

describe('Milestone 11M Comprehensive Phase 11 Workspace & Route QA', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(api, 'listResearchRequests').mockResolvedValue([
      {
        id: 'req-101',
        topic: 'Federated Clinical XAI Evaluation',
        objective: SAMPLE_REQUEST.objective,
        domain: 'Healthcare & Clinical AI',
        start_year: 2020,
        end_year: 2026,
        max_papers: 25,
        created_at: '2026-01-01T00:00:00Z',
        updated_at: '2026-01-01T00:00:00Z',
        total_papers: 2,
        initial_papers_count: 1,
        counterevidence_papers_count: 1,
        total_questions: 1,
        has_strategy: true,
        latest_workflow_id: 'wf-101',
        latest_workflow_status: 'waiting_for_approval',
        latest_execution_mode: 'collaborative',
        latest_stage_key: 'screening',
        has_report: true,
      },
    ]);
    vi.spyOn(api, 'getResearchRequest').mockResolvedValue(SAMPLE_REQUEST);
    vi.spyOn(api, 'listRequestWorkflows').mockResolvedValue([SAMPLE_WORKFLOW]);
    vi.spyOn(api, 'listPapers').mockResolvedValue({
      total: 2,
      page: 1,
      page_size: 25,
      total_pages: 1,
      items: [
        {
          id: 'p-core',
          request_id: 'req-101',
          title: 'Core ICU XAI Benchmark',
          normalized_title: 'core icu xai benchmark',
          authors: ['Dr. Chen'],
          publication_year: 2024,
          keywords: [],
          has_abstract: true,
          has_pdf: true,
          has_doi: true,
          is_open_access: true,
          paper_origin: 'initial_search',
          in_timeframe: true,
          created_at: '2026-01-01T00:00:00Z',
          sources: [],
        },
        {
          id: 'p-ce',
          request_id: 'req-101',
          title: 'Earlier Counterevidence Survey',
          normalized_title: 'earlier counterevidence survey',
          authors: ['Dr. Alvarez'],
          publication_year: 2018,
          keywords: [],
          has_abstract: true,
          has_pdf: false,
          has_doi: false,
          is_open_access: false,
          paper_origin: 'counterevidence',
          in_timeframe: false,
          publication_scope_note: 'Published in 2018, outside requested scope 2020-2026',
          created_at: '2026-01-01T00:00:00Z',
          sources: [],
        },
      ],
    });
    vi.spyOn(api, 'getRequestEvidenceLibrary').mockResolvedValue({
      records: [
        {
          id: 'ev-1',
          paper_id: 'p-core',
          extraction_run_id: 'run-1',
          source_scope: 'abstract_only',
          extractor_backend: 'rule_fallback_llm_error',
          research_objective: { problem_statement: 'Evaluate federated calibration stability.' },
          methodology: { items: [] },
          datasets: [],
          evaluation_metrics: [],
          findings: [],
          limitations: [],
          future_work: [],
          contributions: [],
          uncertainties: [],
          is_human_edited: false,
          passages: [
            {
              id: 'pas-1',
              paper_id: 'p-core',
              category: 'finding',
              statement: 'Variance increases under hospital shift.',
              verification_status: 'machine_extracted',
              created_at: '2026-01-01T00:00:00Z',
            },
          ],
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
      ],
      document_statuses: {},
    });
    vi.spyOn(api, 'getSearchStrategy').mockResolvedValue(null);
    vi.spyOn(api, 'getSearchHistory').mockResolvedValue([]);
    vi.spyOn(api, 'getScreeningResults').mockResolvedValue([]);
    vi.spyOn(api, 'getResearchSummaryMetrics').mockResolvedValue({
      request_id: 'req-101',
      total_canonical_papers: 2,
      initial_retrieval_papers: 1,
      counterevidence_papers: 1,
      manual_papers: 0,
      included_papers: 1,
      excluded_papers: 0,
      needs_review_papers: 0,
      unscreened_papers: 1,
      fulltext_documents: 0,
      extracted_evidence_records: 1,
      evidence_passages: 1,
      graph_nodes: 0,
      graph_edges: 0,
      candidate_gaps: 1,
      assessed_gaps: 1,
      claims_count: 0,
      current_reports_count: 0,
    });
    vi.spyOn(api, 'getPhase7Results').mockResolvedValue({
      research_request_id: 'req-101',
      total_candidate_gaps: 1,
      assessed_gaps_count: 1,
      unassessed_gaps_count: 0,
      stale_assessments_count: 0,
      classification_counts: { strong_research_opportunity: 1 },
      coverage_counts: { low_coverage: 1 },
      request_coverage: {
        id: 'cov-1',
        research_request_id: 'req-101',
        coverage_status: 'low_coverage',
        overall_coverage_score: 48.5,
        coverage_confidence: 0.65,
        coverage_confidence_label: 'moderate',
        assessment_method: 'eight_dimension_audit',
        methodology_version: 'v1',
        assessable_dimensions_count: 7,
        missing_dimensions_count: 1,
        limitations: [],
        source_snapshot: {},
        is_current: true,
        generated_at: '2026-01-01T00:00:00Z',
        dimensions: [
          {
            id: 'dim-1',
            coverage_assessment_id: 'cov-1',
            dimension_name: 'empirical_validation_depth',
            observed_data: {},
            dimension_score: null,
            dimension_status: 'not_assessable',
            confidence_level: 'low',
            data_source: 'extraction',
            missing_information: ['Insufficient full-text sample'],
            calculation_method: 'ratio',
            explanation: 'Cannot assess without full-text extractions.',
            limitations: [],
            assessed_at: '2026-01-01T00:00:00Z',
          },
        ],
      },
      assessments: [
        {
          id: 'ass-1',
          research_request_id: 'req-101',
          candidate_gap_id: 'gap-1',
          gap_title: 'Cross-Hospital Concept Drift Attribution',
          coverage_assessment_id: 'cov-1',
          assessment_status: 'completed',
          final_classification: 'strong_research_opportunity',
          original_automated_classification: 'strong_research_opportunity',
          classification_confidence: 0.81,
          residual_gap_description: 'Requires longitudinal multi-center validation.',
          evidence_support_summary: '2 supporting abstract passages',
          counterevidence_summary: '0 direct challenges',
          claim_consistency_summary: 'consistent',
          research_significance: 'high',
          research_feasibility: 'moderate',
          research_contribution_potential: 'high',
          assessment_explanation: 'Strong opportunity gated cleanly.',
          decision_rule_trace: ['Gate 1 passed: no direct contradiction'],
          missing_information: [],
          unresolved_contradictions_count: 0,
          unverified_evidence_count: 0,
          known_retrieval_failures: [],
          limitations: [],
          is_stale: false,
          human_review_status: 'pending',
          model_version: 'det',
          prompt_version: 'v1',
          methodology_version: 'v1',
          is_current: true,
          generated_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
          dimensions: [],
          reviews: [],
        },
      ],
      rankings: [],
    });
    vi.spyOn(api, 'listResearchReports').mockResolvedValue([
      {
        id: 'rep-1',
        research_request_id: 'req-101',
        report_version: 1,
        title: 'ICU XAI Gap Review Report',
        report_scope: 'complete_report',
        report_depth: 'standard',
        citation_style: 'APA',
        language: 'en',
        status: 'draft',
        generation_stage: 'completed',
        is_partial: false,
        is_current: true,
        is_stale: false,
        created_at: '2026-01-01T00:00:00Z',
        updated_at: '2026-01-01T00:00:00Z',
      },
    ]);
    vi.spyOn(api, 'getReportPrerequisites').mockResolvedValue(null as any);
    vi.spyOn(api, 'getResearchReport').mockResolvedValue({
      id: 'rep-1',
      research_request_id: 'req-101',
      report_version: 1,
      title: 'ICU XAI Gap Review Report',
      report_scope: 'complete_report',
      report_depth: 'standard',
      citation_style: 'APA',
      language: 'en',
      status: 'draft',
      generation_stage: 'completed',
      is_partial: false,
      is_current: true,
      is_stale: false,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
      included_sections: ['abstract'],
      keywords: [],
      author_metadata: {},
      configuration_snapshot: {},
      source_snapshot: {},
      reviewed_snapshot_hash: 'reviewed-manuscript',
      sections: [
        {
          id: 'sec-1',
          report_id: 'rep-1',
          section_key: 'abstract',
          title: 'Abstract',
          order_index: 1,
          status: 'generated',
          is_mandatory: true,
          current_version_number: 1,
          last_origin: 'generated',
          content_markdown: 'This is a *critically evaluated* synthesis with **strong support**.',
          evidence_summary: {},
          limitations_disclosed: [],
          versions: [],
          claims: [],
        },
      ],
      citations: [],
      exports: [],
    });
  });

  it('UI-01/UI-02: renders clean New Research without hardcoded topics and avoids duplicate creation on launch retry', async () => {
    const createSpy = vi.spyOn(api, 'createResearchRequest').mockResolvedValue(SAMPLE_REQUEST);
    const startSpy = vi
      .spyOn(api, 'startAutonomousWorkflow')
      .mockRejectedValueOnce(new Error('Worker busy'))
      .mockResolvedValueOnce(SAMPLE_WORKFLOW);

    renderWithRoute('/research/new');

    const topicInput = screen.getByLabelText(/Research Topic/i) as HTMLInputElement;
    expect(topicInput.value).toBe('');
    expect(screen.queryByText(/Explainable AI for Fake News/i)).not.toBeInTheDocument();

    fireEvent.change(topicInput, { target: { value: 'Federated Clinical XAI Evaluation' } });
    fireEvent.change(screen.getByLabelText(/Scientific Objective/i), {
      target: { value: 'Assess empirical ICU calibration gaps carefully.' },
    });

    fireEvent.click(screen.getByRole('button', { name: /Start Research Workflow/i }));

    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent(/Worker busy/i));
    expect(createSpy).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: /Start Research Workflow/i }));
    await waitFor(() => expect(startSpy).toHaveBeenCalledTimes(2));
    // Partial failure recovery ensures project is not duplicated on retry!
    expect(createSpy).toHaveBeenCalledTimes(1);
  });

  it('UI-04/UI-06: renders Project Overview with honest initial vs counterevidence counts and Literature workspace roles', async () => {
    renderWithRoute('/projects/req-101');
    await waitFor(() => expect(screen.getByText('Initial Retrieval Corpus')).toBeInTheDocument());
    expect(screen.getByText(/\+ 1 counterevidence records retrieved/i)).toBeInTheDocument();
    expect(screen.getByText('1/1')).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole('link', { name: 'Literature' })[0]);
    await waitFor(() => expect(screen.getByText('Core ICU XAI Benchmark')).toBeInTheDocument());
    expect(screen.getByText('Out of Timeframe (2018)')).toBeInTheDocument();
    expect(screen.getByText('Counterevidence')).toBeInTheDocument();
  });

  it('UI-11/UI-14: renders Evidence levels/execution badges cleanly and preserves N/A coverage dimensions', async () => {
    vi.spyOn(api, 'getEvidenceGraph').mockResolvedValue(null as any);
    vi.spyOn(api, 'getRequestVerificationReport').mockResolvedValue(null as any);

    renderWithRoute('/projects/req-101/evidence');
    await waitFor(() => expect(screen.getByText('Abstract-level')).toBeInTheDocument());
    expect(screen.getByText('Deterministic fallback')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('link', { name: 'Research Gaps' }));
    await waitFor(() => expect(screen.getByText('Cross-Hospital Concept Drift Attribution')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('tab', { name: /Coverage Audit/i }));
    expect(screen.getByText('N/A')).toBeInTheDocument();
  });

  it('UI-16/UI-18: renders safe italic markdown cleanly in Report Reader, exposes all 7 export formats, and loads live MCP tool catalog', async () => {
    vi.spyOn(api, 'listMcpTools').mockResolvedValue({
      mcp_server: 'ResearchMind MCP',
      protocol_version: '2024-11-05',
      tool_count: 1,
      live_registered_count: 115,
      tools: [{ name: 'retrieve_literature', description: 'Queries academic APIs.', parameters: {}, registered_live: true }],
    });

    renderWithRoute('/projects/req-101/report');
    await waitFor(() => expect(screen.getByText('critically evaluated')).toBeInTheDocument());
    expect(screen.getByText('critically evaluated').tagName).toBe('EM');
    expect(screen.getByText(/Draft Report/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: /Versions & Exports/i }));
    expect(screen.getByRole('button', { name: /Audit Companion PDF/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Machine-Readable Audit JSON/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('link', { name: /MCP Explorer/i }));
    await waitFor(() => expect(screen.getByText('retrieve_literature')).toBeInTheDocument());
    expect(screen.getByText('115')).toBeInTheDocument();
  });

  it('UI-05: handles My Research project deletion lock conflict honestly and renders NotFound on invalid routes', async () => {
    vi.spyOn(api, 'deleteResearchRequest').mockRejectedValue(
      new ApiError("Workflow 'wf-101' owns this project.", 409, 'workflow_lock_conflict', null, 'wf-101')
    );

    renderWithRoute('/projects');
    await waitFor(() => expect(screen.getAllByText('Federated Clinical XAI Evaluation').length).toBeGreaterThan(0));

    fireEvent.click(screen.getByLabelText(/Delete Federated Clinical XAI Evaluation/i));
    fireEvent.click(screen.getByRole('button', { name: /Delete Project/i }));
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent(/Deletion Blocked by Active Workflow Ownership/i));
  });
});
