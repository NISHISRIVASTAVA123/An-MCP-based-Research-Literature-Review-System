import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { ToastProvider } from '../components/ui';
import { HumanInterventionModal } from '../components/workflow/HumanInterventionModal';
import { InterventionType } from '../types/workflow';
import * as api from '../services/api';

const PAUSED_WF: any = {
  id: 'wf-300',
  research_request_id: 'req-300',
  run_number: 1,
  execution_mode: 'collaborative',
  approval_policy: 'collaborative',
  status: 'paused',
  current_stage_key: 'gap_assessment',
  configuration_snapshot: {},
  checkpoint_policies: {},
  recovery_attempt_count: 0,
  worker_owner: null,
  stages: [],
  checkpoints: [],
  budget: null,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
};

const ALL_TYPES: InterventionType[] = [
  'edit_strategy_queries',
  'screening_override',
  'add_user_paper',
  'upload_paper_pdf',
  'edit_extracted_evidence',
  'edit_candidate_gap',
  'override_counterevidence',
  'override_claim_verification',
  'reject_claim_relationship',
  'reclassify_gap_assessment',
  'edit_report_section',
  'adjust_scope_or_criteria',
  'natural_language_instruction',
];

describe('Milestone 11R-C Typed HITL Forms, PDF Staging & Safe Boundary State Machine', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('DEF-11-03: renders typed form fields for every one of the 13 intervention types', () => {
    const { rerender } = render(
      <ToastProvider>
        <HumanInterventionModal
          isOpen={true}
          onClose={vi.fn()}
          workflow={PAUSED_WF}
          initialType="edit_strategy_queries"
          onApplied={vi.fn()}
        />
      </ToastProvider>
    );

    for (const t of ALL_TYPES) {
      rerender(
        <ToastProvider>
          <HumanInterventionModal
            isOpen={true}
            onClose={vi.fn()}
            workflow={PAUSED_WF}
            initialType={t}
            targetEntityId="ent-1"
            onApplied={vi.fn()}
          />
        </ToastProvider>
      );
      expect(screen.getByLabelText(/Intervention Type/i)).toHaveValue(t);
    }
  });

  it('DEF-11-04: stages real PDF via stageWorkflowPdfUpload and submits staged_upload_id cleanly', async () => {
    const stageSpy = vi.spyOn(api, 'stageWorkflowPdfUpload').mockResolvedValue({
      staged_upload_id: 'stg-abc123',
      workflow_run_id: 'wf-300',
      paper_id: 'paper-1',
      filename: 'trial.pdf',
      file_size_bytes: 2048,
      sha256: 'deadbeef12345678',
      expires_at: '2026-01-02T00:00:00Z',
    });

    const prevSpy = vi.spyOn(api, 'previewWorkflowInterventionPayload').mockResolvedValue({
      is_valid: true,
      validation_errors: [],
      resolved_intervention_type: 'upload_paper_pdf',
      impact_analysis: { root_stages: ['screening_and_extraction'], affected_stages: ['screening_and_extraction'], preserved_upstream_stages: ['literature_retrieval'] },
      preview_snapshot_hash: 'tok-pdf-1',
    });

    const applySpy = vi.spyOn(api, 'applyWorkflowInterventionPayload').mockResolvedValue({
      id: 'iv-pdf',
      workflow_run_id: 'wf-300',
      research_request_id: 'req-300',
      intervention_type: 'upload_paper_pdf',
      structured_payload: {},
      validation_status: 'valid',
      validation_errors: [],
      impact_analysis: {},
      status: 'applied',
      submitted_by: 'researcher',
      created_at: '2026-01-01T00:00:00Z',
    });

    const pdfFile = new File(['%PDF-1.4\n'], 'trial.pdf', { type: 'application/pdf' });

    render(
      <ToastProvider>
        <HumanInterventionModal
          isOpen={true}
          onClose={vi.fn()}
          workflow={PAUSED_WF}
          initialType="upload_paper_pdf"
          targetEntityType="paper"
          targetEntityId="paper-1"
          initialStructuredPayload={{ paper_id: 'paper-1', staged_upload_id: '' }}
          initialFileToStage={pdfFile}
          onApplied={vi.fn()}
        />
      </ToastProvider>
    );

    await waitFor(() => expect(stageSpy).toHaveBeenCalledWith('wf-300', 'paper-1', pdfFile));
    await waitFor(() => expect(screen.getByText(/Staged: trial\.pdf/i)).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /Preview Dependency Impact/i }));
    await waitFor(() =>
      expect(prevSpy).toHaveBeenCalledWith(
        'wf-300',
        expect.objectContaining({
          intervention_type: 'upload_paper_pdf',
          structured_payload: expect.objectContaining({ paper_id: 'paper-1', staged_upload_id: 'stg-abc123' }),
        })
      )
    );

    fireEvent.click(screen.getByRole('button', { name: /Confirm & Apply/i }));
    await waitFor(() =>
      expect(applySpy).toHaveBeenCalledWith(
        'wf-300',
        expect.objectContaining({ expected_version_token: 'tok-pdf-1' }),
        true
      )
    );
  });

  it('DEF-11-05 & Safe Boundary: validates empty forms client-side and requires safe pause before apply on running workflow', async () => {
    const runningWf = { ...PAUSED_WF, status: 'running', worker_owner: 'worker-1' };
    const pauseSpy = vi.spyOn(api, 'pauseWorkflowRun').mockResolvedValue(PAUSED_WF);
    vi.spyOn(api, 'previewWorkflowInterventionPayload').mockResolvedValue({
      is_valid: true,
      validation_errors: [],
      resolved_intervention_type: 'edit_candidate_gap',
      impact_analysis: { root_stages: ['counterevidence_retrieval'], affected_stages: ['counterevidence_retrieval'], preserved_upstream_stages: ['literature_retrieval'] },
      preview_snapshot_hash: 'tok-gap-1',
    });

    render(
      <ToastProvider>
        <HumanInterventionModal
          isOpen={true}
          onClose={vi.fn()}
          workflow={runningWf}
          initialType="edit_candidate_gap"
          targetEntityType="candidate_gap"
          targetEntityId="gap-1"
          initialStructuredPayload={{ gap_id: 'gap-1', revised_title: '', revised_description: '' }}
          onApplied={vi.fn()}
        />
      </ToastProvider>
    );

    // Blank title/description blocked client-side before preview call
    fireEvent.click(screen.getByRole('button', { name: /Preview Dependency Impact/i }));
    await waitFor(() =>
      expect(screen.getByText(/Enter an updated title or description/i)).toBeInTheDocument()
    );

    // Fill title and preview while workflow is running
    fireEvent.change(screen.getByLabelText(/Updated Gap Title/i), {
      target: { value: 'Refined Clinical Benchmark Gap' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Preview Dependency Impact/i }));
    await waitFor(() => expect(screen.getByText(/Token: tok-gap-1/i)).toBeInTheDocument());

    // Confirm & Apply must remain disabled until safe pause reaches 'paused'
    expect(screen.getByRole('button', { name: /Confirm & Apply/i })).toBeDisabled();

    fireEvent.click(screen.getByRole('button', { name: /Request Safe Pause/i }));
    await waitFor(() => expect(pauseSpy).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(screen.getByRole('button', { name: /Confirm & Apply/i })).not.toBeDisabled());
  });
});
