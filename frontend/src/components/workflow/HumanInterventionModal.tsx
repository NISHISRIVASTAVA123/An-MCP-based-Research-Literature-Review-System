import React, { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, RefreshCw } from 'lucide-react';
import {
  applyWorkflowInterventionPayload,
  discardWorkflowIntervention,
  previewWorkflowInterventionPayload,
} from '../../services/api';
import { ApiError } from '../../services/http';
import {
  HumanInterventionRequestPayload,
  InterventionPreviewResponse,
  InterventionType,
  WorkflowRun,
} from '../../types/workflow';
import { Alert, Badge, Button, Modal, Textarea, Select, useToast } from '../ui';

export interface HumanInterventionModalProps {
  isOpen: boolean;
  onClose: () => void;
  workflow: WorkflowRun;
  initialType?: InterventionType;
  targetEntityType?: string;
  targetEntityId?: string;
  targetLabel?: string;
  initialStructuredPayload?: Record<string, any>;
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
  reject_claim_relationship: 'Reject Claim-Evidence Relationship',
  reclassify_gap_assessment: 'Reclassify Gap Assessment',
  edit_report_section: 'Edit Report Section',
  adjust_scope_or_criteria: 'Adjust Scope or Criteria',
  natural_language_instruction: 'Natural Language Instruction',
};

export const HumanInterventionModal: React.FC<HumanInterventionModalProps> = ({
  isOpen,
  onClose,
  workflow,
  initialType = 'natural_language_instruction',
  targetEntityType,
  targetEntityId,
  targetLabel,
  initialStructuredPayload,
  onApplied,
}) => {
  const { pushToast } = useToast();
  const [interventionType, setInterventionType] = useState<InterventionType>(initialType);
  const [instruction, setInstruction] = useState('');
  const [structuredJson, setStructuredJson] = useState('{}');
  const [autoRecompute, setAutoRecompute] = useState(true);
  const [preview, setPreview] = useState<InterventionPreviewResponse | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [applyLoading, setApplyLoading] = useState(false);
  const [discardLoading, setDiscardLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [staleConflict, setStaleConflict] = useState(false);

  useEffect(() => {
    if (isOpen) {
      setInterventionType(initialType);
      setInstruction('');
      setStructuredJson(JSON.stringify(initialStructuredPayload ?? {}, null, 2));
      setPreview(null);
      setError(null);
      setStaleConflict(false);
      setAutoRecompute(true);
    }
  }, [isOpen, initialType, initialStructuredPayload]);

  const buildPayload = (expectedToken?: string): HumanInterventionRequestPayload => {
    let parsedStructured: Record<string, any> | undefined;
    if (interventionType !== 'natural_language_instruction') {
      try {
        parsedStructured = JSON.parse(structuredJson || '{}');
      } catch {
        throw new Error('Structured payload must be valid JSON.');
      }
    }
    return {
      intervention_type: interventionType,
      target_entity_type: targetEntityType,
      target_entity_id: targetEntityId,
      raw_instruction: instruction.trim() || undefined,
      structured_payload: parsedStructured,
      expected_version_token: expectedToken,
      submitted_by: 'researcher',
      auto_recompute: autoRecompute,
    };
  };

  const handlePreview = async () => {
    setError(null);
    setStaleConflict(false);
    setPreviewLoading(true);
    try {
      const payload = buildPayload();
      const res = await previewWorkflowInterventionPayload(workflow.id, payload);
      setPreview(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to preview intervention impact.');
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleApply = async () => {
    if (!preview) return;
    setError(null);
    setStaleConflict(false);
    setApplyLoading(true);
    try {
      const payload = buildPayload(preview.preview_snapshot_hash);
      await applyWorkflowInterventionPayload(workflow.id, payload, true);
      pushToast('Intervention applied and logged to workflow audit trail.', 'success');
      await onApplied();
      onClose();
    } catch (err: unknown) {
      if (err instanceof ApiError && err.kind === 'stale_version_conflict') {
        setStaleConflict(true);
        setError(err.message);
      } else {
        setError(err instanceof Error ? err.message : 'Unable to apply intervention.');
      }
    } finally {
      setApplyLoading(false);
    }
  };

  const handleDiscard = async () => {
    setError(null);
    setDiscardLoading(true);
    try {
      await discardWorkflowIntervention(
        workflow.id,
        {
          raw_instruction: instruction.trim() || INTERVENTION_LABELS[interventionType],
          discarded_by: 'researcher',
          reason: 'Discarded during human review without mutating state',
          auto_resume: workflow.status === 'paused' || workflow.status === 'waiting_for_human_input',
        },
        true
      );
      pushToast('Intervention discarded without changing scientific artifacts.', 'info');
      await onApplied();
      onClose();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to discard intervention.');
    } finally {
      setDiscardLoading(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Workflow Intervention & Dependency Preview"
      subtitle={`Run #${workflow.run_number} (${workflow.status})`}
      maxWidth="680px"
      footer={
        <>
          <Button variant="ghost" size="sm" onClick={handleDiscard} loading={discardLoading}>
            Discard Draft
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={handlePreview}
            loading={previewLoading}
            leftIcon={<RefreshCw size={14} />}
          >
            {preview ? 'Refresh Impact Preview' : 'Preview Dependency Impact'}
          </Button>
          <Button
            variant="primary"
            size="sm"
            disabled={!preview || !preview.is_valid || staleConflict}
            onClick={handleApply}
            loading={applyLoading}
            leftIcon={<CheckCircle2 size={14} />}
          >
            Confirm &amp; Apply
          </Button>
        </>
      }
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
        <Alert tone="info" title="Stage-level dependency preservation">
          Preview analyzes affected stages and generates an optimistic version token before modifying
          any persisted records. Selective recomputation invalidates the modified stage and its
          downstream stages while preserving valid upstream stages.
        </Alert>

        {targetLabel && (
          <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>
            Target entity: <Badge tone="primary">{targetLabel}</Badge>
          </div>
        )}

        <Select
          label="Intervention Type"
          value={interventionType}
          onChange={(e) => {
            setInterventionType(e.target.value as InterventionType);
            setPreview(null);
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
          rows={3}
          placeholder="Describe what to update or why this override applies..."
          value={instruction}
          onChange={(e) => {
            setInstruction(e.target.value);
            setPreview(null);
          }}
        />

        {interventionType !== 'natural_language_instruction' && (
          <Textarea
            label="Structured Override Payload (JSON)"
            rows={4}
            className="mono"
            value={structuredJson}
            onChange={(e) => {
              setStructuredJson(e.target.value);
              setPreview(null);
            }}
            hint="Verified against backend schema during impact preview."
          />
        )}

        <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 'var(--text-sm)' }}>
          <input
            type="checkbox"
            checked={autoRecompute}
            onChange={(e) => setAutoRecompute(e.target.checked)}
            style={{ accentColor: 'var(--color-primary)' }}
          />
          <span>Automatically recompute invalidated downstream stages after applying</span>
        </label>

        {error && (
          <Alert
            tone="danger"
            title={staleConflict ? 'Workflow State Changed Since Preview (HTTP 409)' : 'Intervention Error'}
            actions={
              staleConflict ? (
                <Button size="sm" variant="secondary" onClick={handlePreview}>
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
