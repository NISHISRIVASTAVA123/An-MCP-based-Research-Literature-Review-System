import React from 'react';
import { FileCheck2, FileText, Database, Sparkles, Cpu, AlertTriangle } from 'lucide-react';
import { Badge, BadgeTone } from './Badge';
import { StatusIndicator, StatusKind } from './StatusIndicator';

export const EvidenceLevelBadge: React.FC<{ level?: string | null }> = ({ level }) => {
  const norm = (level || '').toLowerCase();
  if (norm === 'full_text' || norm === 'level_1_fulltext_verified') {
    return (
      <Badge
        tone="success"
        icon={<FileCheck2 size={12} aria-hidden="true" />}
        title="Backed directly by parsed full-text document passages"
      >
        Full-text verified
      </Badge>
    );
  }
  if (norm === 'level_2_fulltext_unverified') {
    return (
      <Badge
        tone="info"
        icon={<FileText size={12} aria-hidden="true" />}
        title="Derived from full-text extraction awaiting verification"
      >
        Full-text (unverified)
      </Badge>
    );
  }
  if (
    norm === 'abstract_only' ||
    norm === 'level_2_abstract_level' ||
    norm === 'level_3_abstract_supported'
  ) {
    return (
      <Badge
        tone="info"
        icon={<FileText size={12} aria-hidden="true" />}
        title="Extracted from paper abstract only; full PDF text was not verified for this passage"
      >
        Abstract-level
      </Badge>
    );
  }
  if (norm === 'level_5_model_inference') {
    return (
      <Badge
        tone="warning"
        icon={<Sparkles size={12} aria-hidden="true" />}
        title="Model synthesis inference without direct verbatim quote"
      >
        Model inference
      </Badge>
    );
  }
  return (
    <Badge
      tone="warning"
      icon={<Database size={12} aria-hidden="true" />}
      title="Metadata-only signal without full-text or abstract verification"
    >
      Metadata-only
    </Badge>
  );
};

export const ExecutionSourceBadge: React.FC<{ source?: string | null }> = ({ source }) => {
  const norm = (source || '').toLowerCase();
  if (!norm || norm === 'rule_based' || norm === 'deterministic') {
    return (
      <Badge
        tone="neutral"
        icon={<Cpu size={12} aria-hidden="true" />}
        title="Generated using deterministic domain rules without hosted LLM calls"
      >
        Deterministic rules
      </Badge>
    );
  }
  if (norm === 'llm_cached') {
    return (
      <Badge
        tone="primary"
        icon={<Sparkles size={12} aria-hidden="true" />}
        title="Served from verified cached model output"
      >
        AI assisted (cached)
      </Badge>
    );
  }
  if (norm.includes('fallback')) {
    return (
      <Badge
        tone="warning"
        icon={<AlertTriangle size={12} aria-hidden="true" />}
        title={`Backend execution fell back to deterministic rules (${source})`}
      >
        Deterministic fallback
      </Badge>
    );
  }
  if (norm.includes('normalized')) {
    return (
      <Badge
        tone="primary"
        icon={<Sparkles size={12} aria-hidden="true" />}
        title={`Live model output normalized into schema (${source})`}
      >
        AI assisted (live · normalized)
      </Badge>
    );
  }
  return (
    <Badge
      tone="primary"
      icon={<Sparkles size={12} aria-hidden="true" />}
      title={`Executed via hosted LLM (${source})`}
    >
      AI assisted (live)
    </Badge>
  );
};

const WORKFLOW_STATUS_LABELS: Record<string, { kind: StatusKind; label: string }> = {
  created: { kind: 'idle', label: 'Configured' },
  queued: { kind: 'waiting', label: 'Queued' },
  running: { kind: 'running', label: 'Running' },
  pausing: { kind: 'warning', label: 'Pausing Safely' },
  paused: { kind: 'paused', label: 'Paused' },
  paused_budget_limit: { kind: 'warning', label: 'Budget Limit Reached' },
  waiting_for_approval: { kind: 'waiting', label: 'Awaiting Approval' },
  waiting_for_human_input: { kind: 'waiting', label: 'Awaiting Human Input' },
  interrupted_by_restart: { kind: 'warning', label: 'Recoverable Interruption' },
  cancelling: { kind: 'warning', label: 'Cancelling' },
  cancelled: { kind: 'idle', label: 'Cancelled' },
  completed: { kind: 'completed', label: 'Completed' },
  completed_with_warnings: { kind: 'warning', label: 'Completed with Warnings' },
  completed_insufficient_evidence: { kind: 'warning', label: 'Completed (Insufficient Evidence)' },
  partially_completed: { kind: 'warning', label: 'Partially Completed' },
  failed: { kind: 'error', label: 'Failed' },
};

export const WorkflowStatusBadge: React.FC<{ status?: string | null }> = ({ status }) => {
  const key = (status || 'created').toLowerCase();
  const meta = WORKFLOW_STATUS_LABELS[key] || { kind: 'idle' as StatusKind, label: status || 'Unknown' };
  return <StatusIndicator kind={meta.kind} label={meta.label} />;
};

export const GapClassificationBadge: React.FC<{ classification?: string | null }> = ({ classification }) => {
  const map: Record<string, { label: string; tone: BadgeTone }> = {
    strong_research_opportunity: { label: 'Strong Research Opportunity', tone: 'success' },
    promising_requires_further_investigation: { label: 'Promising — Requires Investigation', tone: 'primary' },
    partially_addressed_research_gap: { label: 'Partially Addressed Gap', tone: 'info' },
    insufficiently_supported_research_gap: { label: 'Insufficiently Supported Gap', tone: 'warning' },
    already_addressed_or_substantially_resolved: { label: 'Already Addressed / Resolved', tone: 'danger' },
    inconclusive_due_to_insufficient_coverage: { label: 'Inconclusive (Insufficient Coverage)', tone: 'neutral' },
    genuine_underexplored_gap: { label: 'Genuine Underexplored Gap', tone: 'success' },
    weakly_supported_gap: { label: 'Weakly Supported Gap', tone: 'primary' },
    methodologically_inconclusive_gap: { label: 'Methodologically Inconclusive', tone: 'info' },
    contradictory_evidence_gap: { label: 'Contradictory Evidence Gap', tone: 'warning' },
    insufficient_evidence_gap: { label: 'Insufficient Evidence', tone: 'neutral' },
    false_gap_addressed_elsewhere: { label: 'False Gap (Addressed Elsewhere)', tone: 'danger' },
  };
  const info = map[classification || ''] || {
    label: (classification || 'Unclassified').replace(/_/g, ' '),
    tone: 'neutral' as BadgeTone,
  };
  return <Badge tone={info.tone}>{info.label}</Badge>;
};
