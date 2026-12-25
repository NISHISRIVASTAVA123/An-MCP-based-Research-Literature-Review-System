import React from 'react';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { ProjectOutletContext } from '../components/workspace/ProjectWorkspaceLayout';
import { ToastProvider } from '../components/ui';
import { ReportWorkspacePage } from '../pages/ReportWorkspacePage';
import * as api from '../services/api';
import { ApiError } from '../services/http';
import type { ResearchReportDetail } from '../types/report';
import type { WorkflowRun } from '../types/workflow';
import { createInitialArtifactVersions } from '../utils/workflowLocks';

const report: ResearchReportDetail = {
  id: 'report-2',
  research_request_id: 'project-1',
  report_version: 2,
  title: 'Reviewed manuscript',
  report_scope: 'complete_report',
  report_depth: 'standard',
  citation_style: 'APA',
  language: 'en',
  status: 'validated',
  generation_stage: 'completed',
  is_partial: false,
  is_current: true,
  is_stale: false,
  created_at: '',
  updated_at: '',
  reviewed_snapshot_hash: 'a'.repeat(64),
  included_sections: [],
  keywords: [],
  author_metadata: {},
  configuration_snapshot: {},
  source_snapshot: {},
  sections: [],
  citations: [],
  exports: [],
  latest_validation: {
    id: 'validation-2',
    report_id: 'report-2',
    report_version: 2,
    validation_type: 'full',
    passed: true,
    can_finalize: true,
    critical_failures: [],
    warnings: ['Review the small sample size.'],
    acknowledged_warnings: [],
    quality_dimensions: {},
    validated_at: '',
  },
};

const workflow: WorkflowRun = {
  id: 'run-1',
  research_request_id: report.research_request_id,
  run_number: 1,
  execution_mode: 'autonomous',
  approval_policy: 'auto_draft',
  status: 'waiting_for_approval',
  worker_owner: null,
  configuration_snapshot: {},
  checkpoint_policies: {},
  recovery_attempt_count: 0,
  error_details: {},
  created_at: '',
  updated_at: '',
  stages: [
    {
      id: 'generate-1',
      workflow_run_id: 'run-1',
      stage_key: 'generate_report',
      phase_number: 8,
      display_name: 'Generate Report',
      status: 'completed',
      execution_order: 1,
      attempt_count: 1,
      depends_on: [],
      output_artifact_ids: [report.id],
      output_summary: {},
      warnings: [],
    },
    {
      id: 'final-1',
      workflow_run_id: 'run-1',
      stage_key: 'final_approval_gate',
      phase_number: 8,
      display_name: 'Final Approval',
      status: 'waiting_approval',
      execution_order: 2,
      attempt_count: 1,
      depends_on: ['generate_report'],
      output_artifact_ids: [],
      output_summary: {},
      warnings: [],
    },
  ],
  checkpoints: [{
    id: 'checkpoint-1',
    workflow_run_id: 'run-1',
    stage_execution_id: 'final-1',
    stage_key: 'final_approval_gate',
    checkpoint_type: 'final_approval',
    status: 'pending_approval',
    state_snapshot: {},
    artifact_versions: {},
    created_at: '',
  }],
};

function workspace(context: Partial<ProjectOutletContext>) {
  return (
    <MemoryRouter>
      <ToastProvider>
        <Routes>
          <Route element={<Outlet context={{
            project: { id: report.research_request_id },
            workflow,
            workflowFetchError: null,
            pollError: null,
            artifactVersions: createInitialArtifactVersions(),
            reloadProject: vi.fn().mockResolvedValue(undefined),
            ...context,
          }} />}>
            <Route index element={<ReportWorkspacePage />} />
          </Route>
        </Routes>
      </ToastProvider>
    </MemoryRouter>
  );
}

const finalizeButton = (container: typeof screen | ReturnType<typeof within> = screen) =>
  container.getByRole('button', { name: 'Finalize Report', exact: true });

async function openValidation() {
  fireEvent.click(await screen.findByRole('tab', { name: /Validation & Quality/ }));
  fireEvent.click(screen.getByLabelText(/Acknowledge these scientific warnings/i));
}

async function openConfirmation() {
  await openValidation();
  await waitFor(() => expect(finalizeButton()).toBeEnabled());
  fireEvent.click(finalizeButton());
}

describe('Report workspace final approval', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(api, 'getReportPrerequisites').mockRejectedValue(new ApiError('Not ready', 404, 'not_found'));
    vi.spyOn(api, 'listResearchReports').mockResolvedValue([report]);
    vi.spyOn(api, 'getResearchReport').mockResolvedValue(report);
    vi.spyOn(api, 'listRequestWorkflows').mockResolvedValue([workflow]);
    vi.spyOn(api, 'finalizeResearchReport').mockRejectedValue(new Error('Unexpected standalone request'));
    vi.spyOn(api, 'finalizeWorkflowReport').mockResolvedValue({
      report_id: report.id,
      report_version: report.report_version,
      status: 'finalized',
      finalized_at: '2026-12-25T00:00:00Z',
      workflow_run_id: workflow.id,
      workflow_status: 'completed_with_warnings',
    });
  });

  it('waits for the frontend to synchronize a ready backend before opening confirmation', async () => {
    const staleWorkflow = { ...workflow, status: 'running', checkpoints: [] };
    const { rerender } = render(workspace({ workflow: staleWorkflow }));
    await openValidation();
    expect(finalizeButton()).toBeDisabled();
    expect(screen.getByText(/waiting for the workflow to reach final approval/i)).toBeVisible();

    rerender(workspace({}));
    expect(finalizeButton()).toBeEnabled();
  });

  it('uses the authoritative workflow if frontend status becomes stale while confirmation is open', async () => {
    const finalizedReport: ResearchReportDetail = { ...report, status: 'finalized', finalized_at: '2026-12-25T00:00:00Z' };
    const reloadProject = vi.fn().mockResolvedValue(undefined);
    const { rerender } = render(workspace({ reloadProject }));
    await openConfirmation();
    const dialog = screen.getByRole('dialog', { name: /Finalize and lock/i });
    rerender(workspace({ workflow: { ...workflow, status: 'running', checkpoints: [] }, reloadProject }));
    vi.mocked(api.finalizeWorkflowReport).mockImplementation(async () => {
      vi.mocked(api.listResearchReports).mockResolvedValue([finalizedReport]);
      vi.mocked(api.getResearchReport).mockResolvedValue(finalizedReport);
      return {
        report_id: report.id,
        report_version: report.report_version,
        status: 'finalized',
        finalized_at: '2026-12-25T00:00:00Z',
        workflow_run_id: workflow.id,
        workflow_status: 'completed_with_warnings',
      };
    });
    fireEvent.click(finalizeButton(within(dialog)));

    await waitFor(() => expect(api.finalizeWorkflowReport).toHaveBeenCalledWith(workflow.id, report.id, {
      decision_by: 'researcher',
      notes: 'Finalized via Report Workspace',
      expected_report_version: report.report_version,
      expected_snapshot_hash: report.reviewed_snapshot_hash,
      acknowledged_warnings: report.latest_validation!.warnings,
    }));
    expect(api.listRequestWorkflows).toHaveBeenCalled();
    expect(api.finalizeResearchReport).not.toHaveBeenCalled();
    expect(reloadProject).toHaveBeenCalled();
    await screen.findByText(/finalized and locked/i);
    await screen.findByText(/v2 · Finalized \(Immutable\)/i);
    expect(screen.queryByRole('button', { name: /^Finalize Report$/ })).not.toBeInTheDocument();
  });

  it.each([
    ['the worker lease is held', { workflow: { ...workflow, worker_owner: 'worker-1' } }],
    ['the final checkpoint is missing', { workflow: { ...workflow, checkpoints: [] } }],
    ['workflow status is unknown', { workflow: null, workflowFetchError: 'Unavailable' }],
    ['the workflow produced a different report', {
      workflow: {
        ...workflow,
        stages: [{ ...workflow.stages[0], output_artifact_ids: ['different-report'] }, workflow.stages[1]],
      },
    }],
  ] satisfies Array<[string, Partial<ProjectOutletContext>]>)('blocks finalization when %s', async (_, context) => {
    render(workspace(context));
    await openValidation();
    expect(finalizeButton()).toBeDisabled();
    expect(api.finalizeResearchReport).not.toHaveBeenCalled();
    expect(api.finalizeWorkflowReport).not.toHaveBeenCalled();
  });

  it('blocks confirmation if the authoritative workflow request fails', async () => {
    vi.mocked(api.listRequestWorkflows).mockRejectedValue(new Error('Request failed'));
    render(workspace({}));
    await openConfirmation();
    fireEvent.click(finalizeButton(within(screen.getByRole('dialog'))));
    await screen.findByText(/could not verify final approval/i);
    expect(api.finalizeResearchReport).not.toHaveBeenCalled();
    expect(api.finalizeWorkflowReport).not.toHaveBeenCalled();
  });

  it('does not finalize a report as standalone when only persisted workflow lineage identifies it', async () => {
    const oldRun = { ...workflow, status: 'failed', stages: [], checkpoints: [] };
    vi.mocked(api.listRequestWorkflows).mockResolvedValue([oldRun]);
    const lineage = vi.spyOn(api, 'getWorkflowLineage').mockResolvedValue([{
      id: 'lineage-1',
      stage_key: 'generate_report',
      artifact_type: 'report',
      artifact_id: report.id,
      version: 1,
      is_current: false,
      parent_artifact_ids: [],
      created_at: '',
    }]);
    render(workspace({ workflow: oldRun }));
    await openConfirmation();
    fireEvent.click(finalizeButton(within(screen.getByRole('dialog'))));
    await screen.findByText(/workflow-owned reports require workflow final approval/i);
    expect(lineage).toHaveBeenCalledWith(workflow.id, 'generate_report');
    expect(api.finalizeResearchReport).not.toHaveBeenCalled();
    expect(api.finalizeWorkflowReport).not.toHaveBeenCalled();
  });

  it.each([true, false])('requires a fresh confirmation when the snapshot changes (workspace refreshed: %s)', async (refreshed) => {
    const { rerender } = render(workspace({}));
    await openConfirmation();
    const updated = { ...report, title: 'Updated manuscript', reviewed_snapshot_hash: 'b'.repeat(64) };
    vi.mocked(api.getResearchReport).mockResolvedValue(updated);
    if (refreshed) {
      rerender(workspace({ artifactVersions: { ...createInitialArtifactVersions(), report: 1 } }));
      await screen.findByText('Updated manuscript');
    }
    fireEvent.click(finalizeButton(within(screen.getByRole('dialog'))));
    await screen.findByText(/the manuscript changed/i);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(finalizeButton()).toBeDisabled();
    expect(api.finalizeResearchReport).not.toHaveBeenCalled();
    expect(api.finalizeWorkflowReport).not.toHaveBeenCalled();

    fireEvent.click(screen.getByLabelText(/Acknowledge these scientific warnings/i));
    await waitFor(() => expect(finalizeButton()).toBeEnabled());
    fireEvent.click(finalizeButton());
    fireEvent.click(finalizeButton(within(screen.getByRole('dialog'))));
    await waitFor(() => expect(api.finalizeWorkflowReport).toHaveBeenCalledWith(
      workflow.id,
      report.id,
      expect.objectContaining({ expected_snapshot_hash: updated.reviewed_snapshot_hash }),
    ));
    await screen.findByText(/finalized and locked/i);
  });
});
