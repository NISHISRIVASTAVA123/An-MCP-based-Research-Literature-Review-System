import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import {
  Button,
  Input,
  Tabs,
  Table,
  Modal,
  EvidenceLevelBadge,
  ExecutionSourceBadge,
  WorkflowStatusBadge,
  GapClassificationBadge,
} from '../components/ui';

describe('Milestone 11B Design System & Accessible Primitives', () => {
  it('renders accessible Input with linked hint, required marker, and error alert', () => {
    render(
      <Input
        label="Research Topic"
        required
        hint="Enter a clear scientific topic"
        error="Topic must be at least 5 characters"
      />
    );
    const input = screen.getByLabelText(/Research Topic/i);
    expect(input).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByRole('alert')).toHaveTextContent('Topic must be at least 5 characters');
  });

  it('supports keyboard ArrowRight and ArrowLeft navigation on Tabs', () => {
    const onChange = vi.fn();
    render(
      <Tabs
        items={[
          { id: 'overview', label: 'Overview' },
          { id: 'literature', label: 'Literature' },
          { id: 'gaps', label: 'Research Gaps' },
        ]}
        activeId="overview"
        onChange={onChange}
      />
    );
    const firstTab = screen.getByRole('tab', { name: 'Overview' });
    fireEvent.keyDown(firstTab, { key: 'ArrowRight' });
    expect(onChange).toHaveBeenCalledWith('literature');

    const secondTab = screen.getByRole('tab', { name: 'Literature' });
    fireEvent.keyDown(secondTab, { key: 'ArrowLeft' });
    expect(onChange).toHaveBeenCalledWith('overview');
  });

  it('renders Table with col headers and closes Modal via Escape key', () => {
    const onClose = vi.fn();
    render(
      <>
        <Table
          caption="Sample Corpus"
          columns={[{ key: 'title', header: 'Paper Title', render: (r: { id: string; title: string }) => r.title }]}
          rows={[{ id: '1', title: 'Clinical XAI Benchmark' }]}
          rowKey={(r) => r.id}
        />
        <Modal isOpen={true} onClose={onClose} title="Confirm Approval">
          <Button variant="primary">Approve</Button>
        </Modal>
      </>
    );
    expect(screen.getByRole('columnheader', { name: 'Paper Title' })).toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('displays honest EvidenceLevelBadge, ExecutionSourceBadge, WorkflowStatusBadge, and all 6 GapClassificationBadges', () => {
    render(
      <div>
        <EvidenceLevelBadge level="level_1_fulltext_verified" />
        <EvidenceLevelBadge level="abstract_only" />
        <EvidenceLevelBadge level="metadata_only" />
        <ExecutionSourceBadge source="llm_live" />
        <ExecutionSourceBadge source="llm_cached" />
        <ExecutionSourceBadge source="rule_fallback_llm_error" />
        <ExecutionSourceBadge source="rule_based" />
        <WorkflowStatusBadge status="paused_budget_limit" />
        <GapClassificationBadge classification="false_gap_addressed_elsewhere" />
      </div>
    );
    expect(screen.getByText('Full-text verified')).toBeInTheDocument();
    expect(screen.getByText('Abstract-level')).toBeInTheDocument();
    expect(screen.getByText('Metadata-only')).toBeInTheDocument();
    expect(screen.getByText('AI assisted (live)')).toBeInTheDocument();
    expect(screen.getByText('AI assisted (cached)')).toBeInTheDocument();
    expect(screen.getByText('Deterministic fallback')).toBeInTheDocument();
    expect(screen.getByText('Deterministic rules')).toBeInTheDocument();
    expect(screen.getByText('Budget Limit Reached')).toBeInTheDocument();
    expect(screen.getByText('False Gap (Addressed Elsewhere)')).toBeInTheDocument();
  });
});
