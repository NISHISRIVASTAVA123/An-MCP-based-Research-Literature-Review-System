import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { HistoryModal } from '../components/HistoryModal';
import { PaperModal } from '../components/PaperModal';
import { EvidenceViewModal } from '../components/EvidenceViewModal';
import { McpModal } from '../components/McpModal';
import { ErrorBoundary } from '../components/feedback/ErrorBoundary';
import { ApiError, classifyHttpError } from '../services/http';

describe('Milestone 11A Hardening: Hooks, ErrorBoundary & Error Normalization', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => [],
      })
    );
  });

  it('toggles HistoryModal and McpModal from closed to open and back without Rules-of-Hooks crashes', () => {
    const onClose = vi.fn();
    const { rerender, unmount } = render(
      <HistoryModal isOpen={false} onClose={onClose} onSelectRequest={vi.fn()} />
    );
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();

    rerender(<HistoryModal isOpen={true} onClose={onClose} onSelectRequest={vi.fn()} />);
    expect(screen.getByRole('dialog')).toBeInTheDocument();

    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1);

    rerender(<HistoryModal isOpen={false} onClose={onClose} onSelectRequest={vi.fn()} />);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    unmount();

    const onCloseMcp = vi.fn();
    const { rerender: rerenderMcp, unmount: unmountMcp } = render(
      <McpModal isOpen={false} onClose={onCloseMcp} />
    );
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    rerenderMcp(<McpModal isOpen={true} onClose={onCloseMcp} />);
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    rerenderMcp(<McpModal isOpen={false} onClose={onCloseMcp} />);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    unmountMcp();
  });

  it('toggles PaperModal and EvidenceViewModal cleanly across null -> object transitions', () => {
    const samplePaper: any = {
      id: 'p1',
      request_id: 'r1',
      title: 'Federated Clinical XAI Evaluation',
      normalized_title: 'federated clinical xai evaluation',
      authors: ['Dr. A'],
      publication_year: 2025,
      keywords: [],
      has_abstract: true,
      has_pdf: false,
      has_doi: true,
      is_open_access: true,
      created_at: '2026-01-01T00:00:00Z',
      sources: [],
    };
    const { rerender, unmount } = render(<PaperModal paper={null} onClose={vi.fn()} />);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    rerender(<PaperModal paper={samplePaper} onClose={vi.fn()} />);
    expect(screen.getByRole('dialog')).toHaveTextContent('Federated Clinical XAI Evaluation');
    rerender(<PaperModal paper={null} onClose={vi.fn()} />);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    unmount();

    const sampleEv: any = {
      id: 'e1',
      paper_id: 'p1',
      extraction_run_id: 'run1',
      source_scope: 'abstract_only',
      extractor_backend: 'rule_based',
      research_objective: { problem_statement: 'Evaluate generalizability.' },
      methodology: { items: [] },
      datasets: [],
      evaluation_metrics: [],
      findings: [],
      limitations: [],
      future_work: [],
      contributions: [],
      uncertainties: [],
      is_human_edited: false,
      passages: [],
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    };
    const { rerender: rerenderEv } = render(
      <EvidenceViewModal evidence={null} paperTitle="Paper" onClose={vi.fn()} />
    );
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    rerenderEv(<EvidenceViewModal evidence={sampleEv} paperTitle="Paper" onClose={vi.fn()} />);
    expect(screen.getByRole('dialog')).toHaveTextContent('Evaluate generalizability.');
    rerenderEv(<EvidenceViewModal evidence={null} paperTitle="Paper" onClose={vi.fn()} />);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('catches rendering errors in ErrorBoundary and recovers cleanly on retry', () => {
    let shouldThrow = true;
    const Flaky = () => {
      if (shouldThrow) throw new Error('Simulated chart crash');
      return <div>Recovered view</div>;
    };
    vi.spyOn(console, 'error').mockImplementation(() => {});

    render(
      <ErrorBoundary title="Graph crashed">
        <Flaky />
      </ErrorBoundary>
    );
    expect(screen.getByRole('alert')).toHaveTextContent('Graph crashed');
    shouldThrow = false;
    fireEvent.click(screen.getByText('Retry View'));
    expect(screen.getByText('Recovered view')).toBeInTheDocument();
  });

  it('distinguishes HTTP 409 workflow ownership locks vs stale intervention version conflicts', () => {
    const lockErr = classifyHttpError(
      409,
      { detail: "Autonomous workflow 'wf-123' (status=paused) owns this research request. Use /api/workflows/wf-123/interventions" },
      'Conflict'
    );
    expect(lockErr).toBeInstanceOf(ApiError);
    expect(lockErr.kind).toBe('workflow_lock_conflict');
    expect(lockErr.workflowRunId).toBe('wf-123');

    const staleErr = classifyHttpError(
      409,
      { detail: "Stale intervention conflict: preview token 'abc' does not match current state 'def'." },
      'Conflict'
    );
    expect(staleErr.kind).toBe('stale_version_conflict');

    const valErr = classifyHttpError(422, { detail: [{ loc: ['body', 'objective'], msg: 'too short' }] }, 'Validation');
    expect(valErr.kind).toBe('validation');
    expect(valErr.message).toContain('objective: too short');
  });
});
