import React, { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, Pause, Play, RefreshCw } from 'lucide-react';
import {
  applyWorkflowInterventionPayload,
  discardWorkflowIntervention,
  getWorkflowRun,
  pauseWorkflowRun,
  previewWorkflowInterventionPayload,
} from '../../services/api';
import { ApiError } from '../../services/http';
import { isAbortError, toErrorMessage } from '../../types/state';
import {
  HumanInterventionRequestPayload,
  InterventionPreviewResponse,
  InterventionType,
  WorkflowRun,
} from '../../types/workflow';
import { isWorkflowActiveStatus } from '../../utils/workflowLocks';
import { Alert, Badge, Button, Modal, Textarea, Select, useToast } from '../ui';
import { TypedInterventionForm, validateTypedInterventionForm } from './forms/InterventionForms';

export type InterventionModalPhase =
  | 'editing'
  | 'requesting_pause'
  | 'waiting_for_safe_boundary'
  | 'previewing'
  | 'preview_ready'
  | 'applying'
  | 'applied'
  | 'conflict'
  | 'failed';

export interface HumanInterventionModalProps {
  isOpen: boolean;
  onClose: () => void;
  workflow: WorkflowRun;
  initialType?: InterventionType;
  targetEntityType?: string;
  targetEntityId?: string;
  targetLabel?: string;
  initialStructuredPayload?: Record<string, any>;
  initialFileToStage?: File | null;
  onApplied: () => Promise<void> | void;
}

const INTERVENTION_LABELS: Record<InterventionType, string> = {
  edit_strategy_queries: 'Adjust Search Queries',
  screening_override: 'Override Paper Screening',
  add_user_paper: 'Add User Paper',
  upload_paper_pdf: 'Upload Paper PDF',
  edit_extracted_evidence: 'Correct Extracted Evidence',
  edit_candidate_gap: 'Edit Candidate Gap',
  override_counterevidence: 'Override Counterevidence Assessment',
  override_claim_verification: 'Override Claim Verification',
  reject_claim_relationship: 'Reject / Restore Claim Relationship',
  reclassify_gap_assessment: 'Reclassify Gap Assessment',
  edit_report_section: 'Edit Report Section',
  adjust_scope_or_criteria: 'Adjust Scope or Criteria',
  natural_language_instruction: 'Natural Language Instruction',
};

function defaultPayloadForType(
  type: InterventionType,
  targetId?: string,
  base?: Record<string, any>
): Record<string, any> {
  if (base && Object.keys(base).length > 0) {
    // Normalize known aliases cleanly on open
    const cloned: Record<string, any> = { ...base };
    if (type === 'override_counterevidence' && cloned.override_relevance && !cloned.relevance_classification) {
      cloned.relevance_classification = cloned.override_relevance;
      delete cloned.override_relevance;
    }
    if (type === 'edit_candidate_gap') {
      if (cloned.revised_title && !cloned.title) {
        cloned.title = cloned.revised_title;
        delete cloned.revised_title;
      }
      if (cloned.revised_description && !cloned.description) {
        cloned.description = cloned.revised_description;
        delete cloned.revised_description;
      }
    }
    return cloned;
  }
  switch (type) {
    case 'screening_override':
      return { paper_id: targetId || '', decision: 'included', reviewer_notes: '' };
    case 'add_user_paper':
      return { title: '', authors: [], publication_year: 2025, abstract: '' };
    case 'upload_paper_pdf':
      return { paper_id: targetId || '', staged_upload_id: '' };
    case 'edit_strategy_queries':
      return { add_query_text: '', databases: ['openalex', 'arxiv'] };
    case 'edit_extracted_evidence':
      return { passage_id: targetId || '', verification_status: 'user_verified', statement: '', user_notes: '' };
    case 'edit_candidate_gap':
      return { gap_id: targetId || '', title: '', description: '' };
    case 'override_counterevidence':
      return { assessment_id: targetId || '', relevance_classification: 'not_relevant', reviewer_notes: '' };
    case 'override_claim_verification':
      return { assessment_id: targetId || '', action: 'override_outcome', revised_outcome: 'partially_supported', reviewer_comment: '' };
    case 'reject_claim_relationship':
      return { relationship_id: targetId || '', reject: true, reviewer_notes: '' };
    case 'reclassify_gap_assessment':
      return { assessment_id: targetId || '', action: 'reclassify', revised_classification: 'promising_requires_further_investigation', reviewer_comment: '' };
    case 'edit_report_section':
      return { report_id: '', section_id: targetId || '', content_markdown: '', edit_reason: '' };
    case 'adjust_scope_or_criteria':
      return {};
    case 'natural_language_instruction':
    default:
      return {};
  }
}

export const HumanInterventionModal: React.FC<HumanInterventionModalProps> = ({
  isOpen,
  onClose,
  workflow,
  initialType = 'natural_language_instruction',
  targetEntityType,
  targetEntityId,
  targetLabel,
  initialStructuredPayload,
  initialFileToStage,
  onApplied,
}) => {
  const { pushToast } = useToast();
  const [interventionType, setInterventionType] = useState<InterventionType>(initialType);
  const [targetIdState, setTargetIdState] = useState<string>(targetEntityId || '');
  const [instruction, setInstruction] = useState('');
  const [structuredPayload, setStructuredPayload] = useState<Record<string, any>>({});
  const [structuredJsonText, setStructuredJsonText] = useState('{}');
  const [autoRecompute, setAutoRecompute] = useState(true);
  const [liveWorkflow, setLiveWorkflow] = useState<WorkflowRun>(workflow);

  const [phase, setPhase] = useState<InterventionModalPhase>('editing');
  const [preview, setPreview] = useState<InterventionPreviewResponse | null>(null);
  const [discardLoading, setDiscardLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const openInitKeyRef = React.useRef<string | null>(null);

  useEffect(() => {
    if (isOpen) setLiveWorkflow(workflow);
  }, [isOpen, workflow]);

  useEffect(() => {
    if (!isOpen) {
      openInitKeyRef.current = null;
      return;
    }
    let payloadSig = '';
    try {
      payloadSig = initialStructuredPayload ? JSON.stringify(initialStructuredPayload) : '';
    } catch {
      payloadSig = '';
    }
    const initKey = `${initialType}|${targetEntityId || ''}|${payloadSig}`;
    if (openInitKeyRef.current === initKey) {
      return;
    }
    openInitKeyRef.current = initKey;

    const initial = defaultPayloadForType(initialType, targetEntityId, initialStructuredPayload);
    setInterventionType(initialType);
    setTargetIdState(targetEntityId || '');
    setInstruction('');
    setStructuredPayload(initial);
    setStructuredJsonText(JSON.stringify(initial, null, 2));
    setPreview(null);
    setError(null);
    setAutoRecompute(true);
    setPhase(
      workflow.status === 'pausing'
        ? 'waiting_for_safe_boundary'
        : 'editing'
    );
  }, [isOpen, initialType, targetEntityId, initialStructuredPayload, workflow.status]);

  // Poll cleanly until workflow leaves 'pausing' / worker_owner releases safe boundary
  useEffect(() => {
    if (!isOpen) return;
    if (liveWorkflow.status !== 'pausing' && !(phase === 'waiting_for_safe_boundary' && isWorkflowActiveStatus(liveWorkflow.status))) {
      return;
    }
    const controller = new AbortController();
    let timerId: number | undefined;
    let cancelled = false;

    const checkBoundary = async () => {
      try {
        const updated = await getWorkflowRun(liveWorkflow.id, controller.signal);
        if (cancelled) return;
        setLiveWorkflow(updated);
        const blocked =
          isWorkflowActiveStatus(updated.status) ||
          Boolean(updated.worker_owner) ||
          (updated.stages || []).some((s) => s.status === 'running');
        if (!blocked) {
          setPhase(preview ? 'preview_ready' : 'editing');
          void onApplied();
          return;
        }
      } catch (err: unknown) {
        if (isAbortError(err)) return;
      }
      if (!cancelled) {
        timerId = window.setTimeout(checkBoundary, 900);
      }
    };

    timerId = window.setTimeout(checkBoundary, 900);
    return () => {
      cancelled = true;
      controller.abort();
      if (timerId !== undefined) window.clearTimeout(timerId);
    };
  }, [isOpen, liveWorkflow.id, liveWorkflow.status, phase, preview, onApplied]);

  const isAtSafeBoundary =
    !isWorkflowActiveStatus(liveWorkflow.status) &&
    !liveWorkflow.worker_owner &&
    !(liveWorkflow.stages || []).some((s) => s.status === 'running');

  const updatePayload = (next: Record<string, any>) => {
    setStructuredPayload(next);
    setStructuredJsonText(JSON.stringify(next, null, 2));
    setPreview(null);
    setError(null);
    if (phase === 'preview_ready' || phase === 'conflict' || phase === 'failed') {
      setPhase('editing');
    }
  };

  const buildPayload = (expectedToken?: string): HumanInterventionRequestPayload => {
    const cleanedPayload: Record<string, any> = { ...structuredPayload };
    if (interventionType === 'upload_paper_pdf') {
      delete cleanedPayload.filename;
      delete cleanedPayload.sha256;
    }
    return {
      intervention_type: interventionType,
      target_entity_type: targetEntityType,
      target_entity_id: targetIdState.trim() || undefined,
      raw_instruction: instruction.trim() || undefined,
      structured_payload:
        interventionType === 'natural_language_instruction' ? undefined : cleanedPayload,
      expected_version_token: expectedToken,
      submitted_by: 'researcher',
      auto_recompute: autoRecompute,
    };
  };

  const handleRequestSafePause = async () => {
    setError(null);
    setPhase('requesting_pause');
    try {
      const updated = await pauseWorkflowRun(liveWorkflow.id, 'Paused cleanly before human intervention');
      setLiveWorkflow(updated);
      const blocked = isWorkflowActiveStatus(updated.status) || Boolean(updated.worker_owner);
      setPhase(blocked ? 'waiting_for_safe_boundary' : preview ? 'preview_ready' : 'editing');
      pushToast(
        updated.status === 'pausing'
          ? 'Safe pause requested — waiting for active stage to complete cleanly.'
          : 'Workflow paused at a safe boundary.',
        'info'
      );
      await onApplied();
    } catch (err: unknown) {
      setPhase('failed');
      setError(toErrorMessage(err, 'Unable to pause workflow safely.'));
    }
  };

  const handlePreview = async () => {
    setError(null);
    const localErr = validateTypedInterventionForm(
      interventionType,
      structuredPayload,
      instruction,
      targetIdState
    );
    if (localErr) {
      setError(localErr);
      setPhase('failed');
      return;
    }

    setPhase('previewing');
    try {
      const payload = buildPayload();
      const res = await previewWorkflowInterventionPayload(liveWorkflow.id, payload);
      setPreview(res);
      setPhase(res.is_valid ? 'preview_ready' : 'failed');
    } catch (err: unknown) {
      setPhase('failed');
      setError(toErrorMessage(err, 'Unable to preview intervention impact.'));
    }
  };

  const handleApply = async (recomputeOverride?: boolean) => {
    if (!preview) return;
    if (!isAtSafeBoundary) {
      setError('Pause workflow and wait for the current stage to reach a safe boundary before applying.');
      return;
    }
    setError(null);
    setPhase('applying');
    try {
      const payload = buildPayload(preview.preview_snapshot_hash);
      if (typeof recomputeOverride === 'boolean') {
        payload.auto_recompute = recomputeOverride;
      }
      await applyWorkflowInterventionPayload(liveWorkflow.id, payload, true);
      setPhase('applied');
      pushToast('Intervention applied and logged to workflow audit trail.', 'success');
      await onApplied();
      onClose();
    } catch (err: unknown) {
      if (err instanceof ApiError && err.kind === 'stale_version_conflict') {
        setPhase('conflict');
        setError(err.message);
      } else {
        setPhase('failed');
        setError(toErrorMessage(err, 'Unable to apply intervention.'));
      }
    }
  };

  const handleDiscard = async (autoResume: boolean) => {
    setError(null);
    setDiscardLoading(true);
    try {
      await discardWorkflowIntervention(
        liveWorkflow.id,
        {
          raw_instruction: instruction.trim() || INTERVENTION_LABELS[interventionType],
          discarded_by: 'researcher',
          reason: autoResume
            ? 'Discarded draft and resumed workflow execution'
            : 'Discarded draft without modifying artifacts',
          auto_resume: autoResume,
        },
        true
      );
      pushToast(
        autoResume
          ? 'Draft discarded and workflow execution resumed.'
          : 'Intervention discarded without changing scientific artifacts.',
        'info'
      );
      await onApplied();
      onClose();
    } catch (err: unknown) {
      setError(toErrorMessage(err, 'Unable to discard intervention.'));
    } finally {
      setDiscardLoading(false);
    }
  };

  const canResumeAfterDiscard =
    liveWorkflow.status === 'paused' ||
    liveWorkflow.status === 'waiting_for_human_input';

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Workflow Intervention & Dependency Preview"
      subtitle={`Run #${liveWorkflow.run_number} (${liveWorkflow.status})`}
      maxWidth="700px"
      footer={
        <>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => void handleDiscard(false)}
            loading={discardLoading}
          >
            Discard Draft
          </Button>
          {canResumeAfterDiscard && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => void handleDiscard(true)}
              loading={discardLoading}
              leftIcon={<Play size={13} />}
            >
              Discard &amp; Resume
            </Button>
          )}
          <Button
            variant="secondary"
            size="sm"
            onClick={() => void handlePreview()}
            loading={phase === 'previewing'}
            leftIcon={<RefreshCw size={14} />}
          >
            {preview ? 'Refresh Impact Preview' : 'Preview Dependency Impact'}
          </Button>
          <Button
            variant="primary"
            size="sm"
            disabled={
              !preview ||
              !preview.is_valid ||
              phase === 'conflict' ||
              !isAtSafeBoundary ||
              phase === 'applying'
            }
            onClick={() => void handleApply()}
            loading={phase === 'applying'}
            leftIcon={<CheckCircle2 size={14} />}
          >
            Confirm &amp; Apply
          </Button>
        </>
      }
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
        <Alert tone="info" title="Stage-level dependency preservation">
          Preview analyzes affected stages and binds a single-use cryptographic state token to your
          exact correction before any scientific artifact is modified.
        </Alert>

        {!isAtSafeBoundary && (
          <Alert
            tone="warning"
            title={
              liveWorkflow.status === 'pausing'
                ? 'Safe Pause Requested — Waiting for Stage Boundary'
                : 'Active Execution In Progress'
            }
            actions={
              liveWorkflow.status === 'running' || liveWorkflow.status === 'queued' ? (
                <Button
                  size="sm"
                  variant="secondary"
                  loading={phase === 'requesting_pause'}
                  leftIcon={<Pause size={13} />}
                  onClick={() => void handleRequestSafePause()}
                >
                  Request Safe Pause
                </Button>
              ) : undefined
            }
          >
            {liveWorkflow.status === 'pausing'
              ? 'An active stage is finishing cleanly. You can preview impact now; Confirm & Apply unlocks automatically once safely paused.'
              : 'Request a safe pause so active workers stop before applying edits to database artifacts.'}
          </Alert>
        )}

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <Badge tone="neutral">Modal State: {phase.replace(/_/g, ' ')}</Badge>
          {targetLabel && (
            <Badge tone="primary">Target: {targetLabel}</Badge>
          )}
        </div>

        <Select
          label="Intervention Type"
          value={interventionType}
          onChange={(e) => {
            const nextType = e.target.value as InterventionType;
            setInterventionType(nextType);
            const defaults = defaultPayloadForType(nextType, targetIdState);
            updatePayload(defaults);
          }}
          options={Object.entries(INTERVENTION_LABELS).map(([value, label]) => ({
            value,
            label,
          }))}
        />

        <Textarea
          label={
            interventionType === 'natural_language_instruction'
              ? 'Research Instruction'
              : 'Rationale / Optional Instruction'
          }
          rows={2}
          placeholder="Describe what to update or why this override applies..."
          value={instruction}
          onChange={(e) => {
            setInstruction(e.target.value);
            setPreview(null);
            setError(null);
            if (phase === 'conflict' || phase === 'preview_ready' || phase === 'failed') {
              setPhase('editing');
            }
          }}
        />

        <TypedInterventionForm
          workflowRunId={liveWorkflow.id}
          interventionType={interventionType}
          payload={structuredPayload}
          targetEntityId={targetIdState}
          targetEntityType={targetEntityType}
          initialFileToStage={initialFileToStage}
          onChangePayload={updatePayload}
          onTargetIdChange={(nextId) => {
            setTargetIdState(nextId);
            setPreview(null);
          }}
        />

        {interventionType !== 'natural_language_instruction' && (
          <details style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>
            <summary style={{ cursor: 'pointer', fontWeight: 600 }}>
              Advanced JSON Payload Inspector
            </summary>
            <div style={{ marginTop: 8 }}>
              <Textarea
                label="Structured Override Payload (JSON)"
                rows={4}
                className="mono"
                value={structuredJsonText}
                onChange={(e) => {
                  const text = e.target.value;
                  setStructuredJsonText(text);
                  setPreview(null);
                  try {
                    const parsed = JSON.parse(text || '{}');
                    setStructuredPayload(parsed);
                    setError(null);
                  } catch {
                    setError('Structured payload JSON is malformed.');
                  }
                }}
                hint="Advanced mode: automatically synchronized with the typed fields above."
              />
            </div>
          </details>
        )}

        <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 'var(--text-sm)' }}>
          <input
            type="checkbox"
            checked={autoRecompute}
            onChange={(e) => setAutoRecompute(e.target.checked)}
            style={{ accentColor: 'var(--color-primary)' }}
          />
          <span>Automatically recompute invalidated downstream stages and resume workflow</span>
        </label>

        {error && (
          <Alert
            tone="danger"
            title={
              phase === 'conflict'
                ? 'Workflow State Changed Since Preview (HTTP 409)'
                : 'Intervention Validation Error'
            }
            actions={
              phase === 'conflict' ? (
                <Button size="sm" variant="secondary" onClick={() => void handlePreview()}>
                  Refresh Preview Token
                </Button>
              ) : undefined
            }
          >
            {error}
          </Alert>
        )}

        {preview && (
          <div
            style={{
              background: 'var(--color-surface-muted)',
              border: '1px solid var(--color-border)',
              borderRadius: 'var(--radius-lg)',
              padding: 'var(--space-4)',
              display: 'flex',
              flexDirection: 'column',
              gap: 'var(--space-3)',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
              <span style={{ fontWeight: 700, fontSize: 'var(--text-sm)', display: 'flex', alignItems: 'center', gap: 6 }}>
                {preview.is_valid ? (
                  <CheckCircle2 size={16} style={{ color: 'var(--color-success)' }} />
                ) : (
                  <AlertTriangle size={16} style={{ color: 'var(--color-danger)' }} />
                )}
                Impact Analysis Preview
              </span>
              <span className="mono" style={{ fontSize: '0.7rem', color: 'var(--color-text-muted)' }}>
                Token: {preview.preview_snapshot_hash.slice(0, 12)}...
              </span>
            </div>

            {preview.validation_errors.length > 0 && (
              <ul style={{ color: 'var(--color-danger)', fontSize: 'var(--text-xs)', paddingLeft: 18 }}>
                {preview.validation_errors.map((ve, i) => (
                  <li key={i}>{ve}</li>
                ))}
              </ul>
            )}

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 'var(--space-3)' }}>
              <div>
                <div style={{ fontSize: 'var(--text-xs)', fontWeight: 700, color: 'var(--color-success)' }}>
                  Preserved Upstream Stages ({preview.impact_analysis.preserved_upstream_stages?.length ?? 0})
                </div>
                <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)', marginTop: 4 }}>
                  {(preview.impact_analysis.preserved_upstream_stages || []).join(', ') || 'None'}
                </div>
              </div>
              <div>
                <div style={{ fontSize: 'var(--text-xs)', fontWeight: 700, color: 'var(--color-warning)' }}>
                  Stages Marked for Recomputation ({preview.impact_analysis.affected_stages?.length ?? 0})
                </div>
                <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)', marginTop: 4 }}>
                  {(preview.impact_analysis.affected_stages || []).join(', ') || 'None'}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </Modal>
  );
};
