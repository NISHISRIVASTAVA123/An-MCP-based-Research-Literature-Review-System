import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AppRoutes } from '../App';
import { ToastProvider } from '../components/ui';
import { PreferencesProvider } from '../context/PreferencesContext';
import { WorkspaceProvider } from '../context/WorkspaceContext';
import { ALL_WORKFLOW_STATUSES, getWorkflowCapabilities } from '../utils/workflowCapabilities';
import * as api from '../services/api';

function renderApp(initialEntry: string) {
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

describe('Milestone 11R-E Checkpoints, Config/Preferences Parity, 15-State Matrix & MCP Traces', () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
    vi.spyOn(api, 'listResearchRequests').mockResolvedValue([]);
  });

  it('DEF-11-19: maps every one of the 15 backend workflow statuses explicitly', () => {
    expect(ALL_WORKFLOW_STATUSES).toHaveLength(15);

    const created = getWorkflowCapabilities({ status: 'created' } as any);
    expect(created.canStartRun).toBe(true);
    expect(created.canPause).toBe(false);

    const pausing = getWorkflowCapabilities({ status: 'pausing' } as any);
    expect(pausing.isActive).toBe(true);
    expect(pausing.canOpenIntervention).toBe(true);
    expect(pausing.guidanceTitle).toMatch(/Safe Pause Requested/i);

    const budgetPaused = getWorkflowCapabilities({ status: 'paused_budget_limit' } as any);
    expect(budgetPaused.canLaunchFollowUpRun).toBe(true);
    expect(budgetPaused.guidanceTitle).toMatch(/Budget Limit Reached/i);

    const restart = getWorkflowCapabilities({ status: 'interrupted_by_restart' } as any);
    expect(restart.canResume).toBe(true);

    const warnDone = getWorkflowCapabilities({ status: 'completed_with_warnings' } as any);
    expect(warnDone.isTerminal).toBe(true);
    expect(warnDone.canLaunchFollowUpRun).toBe(true);

    const insuff = getWorkflowCapabilities({ status: 'completed_insufficient_evidence' } as any);
    expect(insuff.isTerminal).toBe(true);
  });

  it('DEF-11-17 & DEF-11-18: persists Settings preferences into NewResearch and submits full config', async () => {
    vi.spyOn(api, 'getLiveLlmStatus').mockResolvedValue({ configured: false });

    const sView = renderApp('/settings');
    fireEvent.change(screen.getByLabelText(/Default Citation Style/i), { target: { value: 'IEEE' } });
    fireEvent.change(screen.getByLabelText(/Preferred Workflow Mode/i), { target: { value: 'autonomous' } });
    fireEvent.change(screen.getByLabelText(/Live Workflow Polling Cadence/i), { target: { value: '5000' } });
    fireEvent.click(screen.getByRole('button', { name: /Save Browser Preferences/i }));
    sView.unmount();

    const createSpy = vi.spyOn(api, 'createResearchRequest').mockResolvedValue({
      id: 'req-e1',
      topic: 'Custom Materials Benchmark',
      objective: 'Evaluate federated property predictors across domains.',
      domain: 'Computational Chemistry',
      start_year: 2020,
      end_year: 2026,
      max_papers: 25,
      citation_style: 'IEEE',
      inclusion_criteria: [],
      exclusion_criteria: [],
      preferred_databases: ['openalex'],
      publication_types: ['journal', 'conference', 'review', 'preprint'],
      specific_dois: [],
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
      questions: [],
      has_strategy: false,
      has_retrieved_papers: false,
      total_papers_count: 0,
    });
    const startSpy = vi.spyOn(api, 'startAutonomousWorkflow').mockResolvedValue({
      id: 'wf-e1',
      research_request_id: 'req-e1',
      run_number: 1,
      execution_mode: 'autonomous',
      approval_policy: 'auto_draft',
      status: 'running',
      configuration_snapshot: {},
      checkpoint_policies: {},
      recovery_attempt_count: 0,
      stages: [],
      checkpoints: [],
      error_details: {},
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    });

    renderApp('/research/new');

    expect(screen.getByRole('radio', { name: /Autonomous/i })).toHaveAttribute('aria-checked', 'true');

    fireEvent.change(screen.getByLabelText(/Research Topic/i), {
      target: { value: 'Custom Materials Benchmark' },
    });
    fireEvent.change(screen.getByLabelText(/Scientific Objective/i), {
      target: { value: 'Evaluate federated property predictors across domains.' },
    });
    fireEvent.change(screen.getByLabelText(/Scientific Domain/i), {
      target: { value: 'Other / Custom Domain' },
    });
    fireEvent.change(screen.getByLabelText(/Custom Domain Name/i), {
      target: { value: 'Computational Chemistry' },
    });
    fireEvent.click(screen.getByLabelText(/Authorize hosted LLM assistance/i));
    expect(screen.getByText(/External LLM Data-Sharing Disclosure/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Start Research Workflow/i }));

    await waitFor(() =>
      expect(createSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          domain: 'Computational Chemistry',
          citation_style: 'IEEE',
          publication_types: ['journal', 'conference', 'review', 'preprint'],
        })
      )
    );
    expect(startSpy).toHaveBeenCalledWith(
      'req-e1',
      expect.objectContaining({
        execution_mode: 'autonomous',
        budget: expect.objectContaining({
          authorize_llm: true,
          max_llm_tokens: 32000,
          max_total_runtime_seconds: 1800,
        }),
      })
    );
  });

  it('DEF-11-23: renders persisted MCP Execution Traces Audit tab cleanly', async () => {
    vi.spyOn(api, 'listMcpTools').mockResolvedValue({
      mcp_server: 'researchmind-mcp',
      protocol_version: '2024-11-05',
      tool_count: 1,
      live_registered_count: 1,
      tools: [{ name: 'search_openalex', description: 'Search works', parameters: {} }],
    });
    vi.spyOn(api, 'listResearchRequests').mockResolvedValue([
      {
        id: 'req-mcp',
        topic: 'Clinical Evidence Synthesis',
        objective: 'Check MCP traces',
        domain: 'AI',
        start_year: 2020,
        end_year: 2026,
        max_papers: 25,
        created_at: '2026-01-01T00:00:00Z',
        updated_at: '2026-01-01T00:00:00Z',
        total_papers: 4,
        total_questions: 1,
        has_strategy: true,
      },
    ]);
    vi.spyOn(api, 'listRequestWorkflows').mockResolvedValue([
      {
        id: 'wf-mcp-1',
        research_request_id: 'req-mcp',
        run_number: 1,
        execution_mode: 'autonomous',
        approval_policy: 'auto_draft',
        status: 'completed',
        configuration_snapshot: {},
        checkpoint_policies: {},
        recovery_attempt_count: 0,
        stages: [],
        checkpoints: [],
        error_details: {},
        created_at: '2026-01-01T00:00:00Z',
        updated_at: '2026-01-01T00:00:00Z',
      },
    ]);
    vi.spyOn(api, 'listWorkflowMcpTraces').mockResolvedValue([
      {
        id: 'tr-1',
        workflow_run_id: 'wf-mcp-1',
        tool_name: 'execute_stage_mcp',
        transport: 'stdio',
        arguments_digest: 'abcdef1234567890',
        status: 'success',
        latency_ms: 42.5,
        result_summary: { ok: true },
        created_at: '2026-01-01T00:00:00Z',
      },
    ]);

    renderApp('/mcp');
    const traceTab = await screen.findByRole('tab', { name: /Execution Traces Audit/i });
    fireEvent.click(traceTab);
    await waitFor(() => expect(screen.getByText('execute_stage_mcp')).toBeInTheDocument());
    expect(screen.getByText('42.5 ms')).toBeInTheDocument();
  });
});
