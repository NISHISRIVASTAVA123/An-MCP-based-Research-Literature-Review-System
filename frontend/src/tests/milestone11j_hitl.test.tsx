import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { ToastProvider } from '../components/ui';
import { HumanInterventionModal } from '../components/workflow/HumanInterventionModal';
import { WorkflowActivityDrawer } from '../components/workspace/WorkflowActivityDrawer';
import * as api from '../services/api';
import { ApiError } from '../services/http';

const WORKFLOW: any = {
  id: 'wf-200',
  research_request_id: 'req-200',
  run_number: 2,
  execution_mode: 'collaborative',
  approval_policy: 'collaborative',
  status: 'paused',
  current_stage_key: 'gap_assessment',
  configuration_snapshot: {},
  checkpoint_policies: {},
  recovery_attempt_count: 0,
  stages: [],
  checkpoints: [],
  budget: null,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
};

const PROJECT: any = {
  id: 'req-200',
  topic: 'Benchmark Calibration',
  objective: 'Verify HITL conflict and recovery.',
  domain: 'AI',
  start_year: 2020,
  end_year: 2026,
  max_papers: 25,
  citation_style: 'APA',
  inclusion_criteria: [],
  exclusion_criteria: [],
  preferred_databases: [],
  publication_types: [],
  specific_dois: [],
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
  questions: [],
  has_strategy: true,
  has_retrieved_papers: true,
  total_papers_count: 4,
};

describe('Milestone 11I & 11J Live Activity Polling & HITL Preview/Conflict/Discard', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('handles intervention preview, 409 stale conflict recovery, confirm apply, and discard cleanly', async () => {
    const onApplied = vi.fn();
    const onClose = vi.fn();

    const previewSpy = vi
      .spyOn(api, 'previewWorkflowInterventionPayload')
      .mockResolvedValueOnce({
        is_valid: true,
        validation_errors: [],
        resolved_intervention_type: 'natural_language_instruction',
        impact_analysis: {
          root_stages: ['gap_assessment'],
          affected_stages: ['gap_assessment', 'report_generation'],
          preserved_upstream_stages: ['literature_retrieval', 'screening'],
        },
        preview_snapshot_hash: 'hash-v1',
      })
      .mockResolvedValueOnce({
        is_valid: true,
        validation_errors: [],
        resolved_intervention_type: 'natural_language_instruction',
        impact_analysis: {
          root_stages: ['gap_assessment'],
          affected_stages: ['gap_assessment', 'report_generation'],
          preserved_upstream_stages: ['literature_retrieval', 'screening'],
        },
        preview_snapshot_hash: 'hash-v2',
      });

    const applySpy = vi
      .spyOn(api, 'applyWorkflowInterventionPayload')
      .mockRejectedValueOnce(new ApiError('Stale version token', 409, 'stale_version_conflict'))
      .mockResolvedValueOnce({
        id: 'iv-1',
        workflow_run_id: 'wf-200',
        research_request_id: 'req-200',
        intervention_type: 'natural_language_instruction',
        structured_payload: {},
        validation_status: 'valid',
        validation_errors: [],
        impact_analysis: {},
        status: 'applied',
        submitted_by: 'researcher',
        created_at: '2026-01-01T00:00:00Z',
      });

    const discardSpy = vi.spyOn(api, 'discardWorkflowIntervention').mockResolvedValue({
      id: 'iv-discard',
      workflow_run_id: 'wf-200',
      research_request_id: 'req-200',
      intervention_type: 'natural_language_instruction',
      structured_payload: {},
      validation_status: 'discarded',
      validation_errors: [],
      impact_analysis: {},
      status: 'discarded',
      submitted_by: 'researcher',
      created_at: '2026-01-01T00:00:00Z',
    });

    render(
      <ToastProvider>
        <HumanInterventionModal
          isOpen={true}
          onClose={onClose}
          workflow={WORKFLOW}
          onApplied={onApplied}
        />
      </ToastProvider>
    );

    fireEvent.change(screen.getByLabelText(/Research Instruction/i), {
      target: { value: 'Narrow gap scope to multi-center ICU trials' },
    });

    fireEvent.click(screen.getByRole('button', { name: /Preview Dependency Impact/i }));
    await waitFor(() => expect(screen.getByText(/Token: hash-v1/i)).toBeInTheDocument());
    expect(screen.getByText(/Preserved Upstream Stages \(2\)/i)).toBeInTheDocument();

    // First apply hits 409 stale conflict
    fireEvent.click(screen.getByRole('button', { name: /Confirm & Apply/i }));
    await waitFor(() =>
      expect(screen.getByRole('alert')).toHaveTextContent(/Workflow State Changed Since Preview/i)
    );
    expect(applySpy).toHaveBeenCalledWith(
      'wf-200',
      expect.objectContaining({ expected_version_token: 'hash-v1' }),
      true
    );

    // Refresh preview token -> gets hash-v2 -> confirm succeeds
    fireEvent.click(screen.getByRole('button', { name: /Refresh Preview Token/i }));
    await waitFor(() => expect(screen.getByText(/Token: hash-v2/i)).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /Confirm & Apply/i }));
    await waitFor(() => expect(onApplied).toHaveBeenCalledTimes(1));
    expect(previewSpy).toHaveBeenCalledTimes(2);
    expect(applySpy).toHaveBeenLastCalledWith(
      'wf-200',
      expect.objectContaining({ expected_version_token: 'hash-v2' }),
      true
    );

    // Discard path leaves artifacts unmodified
    fireEvent.click(screen.getByRole('button', { name: /Discard Draft/i }));
    expect(await screen.findByText(/discarded (and workflow execution resumed|without changing scientific artifacts)/i))
      .toBeInTheDocument();
    expect(discardSpy).toHaveBeenCalledTimes(1);
  });

  it('polls incremental workflow events cleanly without active timers once closed/unmounted', async () => {
    const getRunSpy = vi.spyOn(api, 'getWorkflowRun').mockResolvedValue(WORKFLOW);
    const eventsSpy = vi.spyOn(api, 'listWorkflowEvents').mockResolvedValue([
      {
        id: 'ev1',
        workflow_run_id: 'wf-200',
        sequence_number: 4,
        event_type: 'stage_paused',
        severity: 'info',
        message: 'Paused safely after gap_assessment',
        payload: {},
        created_at: '2026-01-01T00:00:00Z',
      },
    ]);
    vi.spyOn(api, 'getWorkflowBudget').mockResolvedValue(null as any);
    vi.spyOn(api, 'listWorkflowMcpTraces').mockResolvedValue([]);
    vi.spyOn(api, 'listWorkflowInterventions').mockResolvedValue([]);

    const { unmount } = render(
      <ToastProvider>
        <WorkflowActivityDrawer
          isOpen={true}
          onClose={vi.fn()}
          project={PROJECT}
          workflow={WORKFLOW}
          onWorkflowUpdated={vi.fn()}
        />
      </ToastProvider>
    );

    await waitFor(() => expect(eventsSpy).toHaveBeenCalledWith('wf-200', 0, 100, expect.any(AbortSignal)));
    expect(getRunSpy).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole('tab', { name: /Timeline/i }));
    expect(screen.getByText(/Paused safely after gap_assessment/i)).toBeInTheDocument();
    unmount();
  });

  it('does NOT trigger a polling storm when onWorkflowUpdated re-renders parent on non-active status', async () => {
    const waitingRun = { ...WORKFLOW, status: 'waiting_for_approval' };
    const getRunSpy = vi.spyOn(api, 'getWorkflowRun').mockResolvedValue(waitingRun);
    vi.spyOn(api, 'listWorkflowEvents').mockResolvedValue([]);
    vi.spyOn(api, 'getWorkflowBudget').mockResolvedValue(null as any);
    vi.spyOn(api, 'listWorkflowMcpTraces').mockResolvedValue([]);
    vi.spyOn(api, 'listWorkflowInterventions').mockResolvedValue([]);

    const ParentHarness = () => {
      const [wf, setWf] = React.useState(waitingRun);
      return (
        <WorkflowActivityDrawer
          isOpen={true}
          onClose={vi.fn()}
          project={PROJECT}
          workflow={wf}
          onWorkflowUpdated={(next) => setWf({ ...next })}
        />
      );
    };

    const { unmount } = render(
      <ToastProvider>
        <ParentHarness />
      </ToastProvider>
    );

    await waitFor(() => expect(getRunSpy).toHaveBeenCalledTimes(1));
    await new Promise((r) => setTimeout(r, 80));
    expect(getRunSpy).toHaveBeenCalledTimes(1);
    unmount();
  });
});
