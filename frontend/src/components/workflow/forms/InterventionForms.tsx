import React, { useEffect, useState } from 'react';
import { FileUp, CheckCircle2 } from 'lucide-react';
import { stageWorkflowPdfUpload } from '../../../services/api';
import { InterventionType, StagedPdfUploadResponse } from '../../../types/workflow';
import { Alert, Badge, Input, Select, Textarea } from '../../ui';

export interface TypedInterventionFormProps {
  workflowRunId: string;
  interventionType: InterventionType;
  payload: Record<string, any>;
  targetEntityId?: string;
  targetEntityType?: string;
  initialFileToStage?: File | null;
  onChangePayload: (nextPayload: Record<string, any>) => void;
  onTargetIdChange?: (nextId: string) => void;
}

const SCREENING_DECISIONS = [
  { value: 'included', label: 'Included' },
  { value: 'excluded', label: 'Excluded' },
  { value: 'needs_human_review', label: 'Needs Human Review' },
];

const EVIDENCE_STATUSES = [
  { value: 'user_verified', label: 'User Verified' },
  { value: 'flagged_incorrect', label: 'Flagged Incorrect' },
  { value: 'unsupported_needs_review', label: 'Unsupported / Needs Review' },
  { value: 'machine_extracted', label: 'Machine Extracted' },
];

const CE_RELEVANCE_OPTIONS = [
  { value: 'direct_counterevidence', label: 'Direct Counterevidence' },
  { value: 'partial_counterevidence', label: 'Partial Counterevidence' },
  { value: 'related_evidence', label: 'Related Evidence' },
  { value: 'not_relevant', label: 'Not Relevant' },
  { value: 'insufficient_information', label: 'Insufficient Information' },
];

const CE_IMPACT_OPTIONS = [
  { value: '', label: 'Default / Auto-determined' },
  { value: 'disproves_gap', label: 'Disproves Gap' },
  { value: 'narrows_gap_scope', label: 'Narrows Gap Scope' },
  { value: 'confirms_gap_with_caveats', label: 'Confirms Gap with Caveats' },
  { value: 'neutral', label: 'Neutral' },
];

const CLAIM_OUTCOME_OPTIONS = [
  { value: 'supported', label: 'Supported' },
  { value: 'partially_supported', label: 'Partially Supported' },
  { value: 'contradicted', label: 'Contradicted' },
  { value: 'insufficient_evidence', label: 'Insufficient Evidence' },
  { value: 'conflicting_evidence', label: 'Conflicting Evidence' },
  { value: 'qualified', label: 'Qualified' },
];

const GAP_CLASSIFICATIONS = [
  { value: 'strong_research_opportunity', label: 'Strong Research Opportunity' },
  { value: 'promising_requires_further_investigation', label: 'Promising — Requires Further Investigation' },
  { value: 'partially_addressed_research_gap', label: 'Partially Addressed Research Gap' },
  { value: 'insufficiently_supported_research_gap', label: 'Insufficiently Supported Research Gap' },
  { value: 'already_addressed_or_substantially_resolved', label: 'Already Addressed / Substantially Resolved' },
  { value: 'inconclusive_due_to_insufficient_coverage', label: 'Inconclusive (Insufficient Coverage)' },
];

export function validateTypedInterventionForm(
  interventionType: InterventionType,
  payload: Record<string, any>,
  rawInstruction: string,
  targetEntityId?: string
): string | null {
  switch (interventionType) {
    case 'natural_language_instruction':
      return rawInstruction.trim()
        ? null
        : 'Enter a clear research instruction before previewing.';
    case 'edit_strategy_queries': {
      const hasNew = Boolean(String(payload.add_query_text || '').trim());
      const hasQueries = Array.isArray(payload.queries) && payload.queries.length > 0;
      return hasNew || hasQueries
        ? null
        : 'Provide a query to add or edit at least one strategy query.';
    }
    case 'screening_override': {
      const pid = targetEntityId || payload.paper_id;
      if (!pid) return 'Paper ID is required to override screening.';
      if (!['included', 'excluded', 'needs_human_review'].includes(payload.decision)) {
        return 'Choose a valid screening decision.';
      }
      return null;
    }
    case 'add_user_paper':
      return String(payload.title || '').trim()
        ? null
        : 'Paper title is required.';
    case 'upload_paper_pdf': {
      const pid = targetEntityId || payload.paper_id;
      if (!pid) return 'Target paper ID is required for PDF upload.';
      if (!payload.staged_upload_id) {
        return 'Select and stage a PDF file before previewing or applying.';
      }
      return null;
    }
    case 'edit_extracted_evidence': {
      const hasTarget = Boolean(targetEntityId || payload.passage_id || payload.evidence_record_id);
      if (!hasTarget) return 'Passage ID or Evidence Record ID is required.';
      return null;
    }
    case 'edit_candidate_gap': {
      const gid = targetEntityId || payload.gap_id;
      if (!gid) return 'Candidate Gap ID is required.';
      if (!String(payload.title || '').trim() && !String(payload.description || '').trim()) {
        return 'Enter an updated title or description for the candidate gap.';
      }
      return null;
    }
    case 'override_counterevidence': {
      const aid = targetEntityId || payload.assessment_id;
      if (!aid) return 'Counterevidence Assessment ID is required.';
      if (!payload.relevance_classification) return 'Choose a relevance classification.';
      return null;
    }
    case 'override_claim_verification': {
      const aid = targetEntityId || payload.assessment_id;
      if (!aid) return 'Claim Assessment ID is required.';
      if ((payload.action ?? 'override_outcome') === 'override_outcome' && !payload.revised_outcome) {
        return 'Choose a revised claim verification outcome.';
      }
      return null;
    }
    case 'reject_claim_relationship': {
      const rid = targetEntityId || payload.relationship_id;
      if (!rid) return 'Claim-Evidence Relationship ID is required.';
      return null;
    }
    case 'reclassify_gap_assessment': {
      const aid = targetEntityId || payload.assessment_id;
      if (!aid) return 'Gap Assessment ID is required.';
      if ((payload.action ?? 'reclassify') === 'reclassify' && !payload.revised_classification) {
        return 'Choose a revised gap classification.';
      }
      return null;
    }
    case 'edit_report_section': {
      if (!payload.report_id) return 'Report ID is required.';
      if (!payload.section_id && !targetEntityId && !payload.section_key) {
        return 'Section ID or section key is required.';
      }
      if (!String(payload.content_markdown || '').trim()) {
        return 'Updated section markdown content cannot be empty.';
      }
      return null;
    }
    case 'adjust_scope_or_criteria': {
      const sy = payload.start_year;
      const ey = payload.end_year;
      if (sy != null && ey != null && Number(sy) > Number(ey)) {
        return 'Start year cannot exceed end year.';
      }
      const hasAny =
        sy != null ||
        ey != null ||
        payload.inclusion_criteria != null ||
        payload.exclusion_criteria != null ||
        Boolean(payload.explicit_start_stage);
      return hasAny ? null : 'Specify at least one scope or criteria adjustment.';
    }
  }
}

export const TypedInterventionForm: React.FC<TypedInterventionFormProps> = ({
  workflowRunId,
  interventionType,
  payload,
  targetEntityId,
  targetEntityType,
  initialFileToStage,
  onChangePayload,
  onTargetIdChange,
}) => {
  const [stagingBusy, setStagingBusy] = useState(false);
  const [stageError, setStageError] = useState<string | null>(null);
  const [stagedInfo, setStagedInfo] = useState<StagedPdfUploadResponse | null>(null);

  const paperIdForPdf = String(targetEntityId || payload.paper_id || '');

  const stageSelectedFile = async (file: File) => {
    if (!paperIdForPdf) {
      setStageError('Specify Target Paper ID before staging a PDF file.');
      return;
    }
    setStagingBusy(true);
    setStageError(null);
    try {
      const res = await stageWorkflowPdfUpload(workflowRunId, paperIdForPdf, file);
      setStagedInfo(res);
      onChangePayload({
        ...payload,
        paper_id: paperIdForPdf,
        staged_upload_id: res.staged_upload_id,
        filename: res.filename,
        sha256: res.sha256,
      });
    } catch (err: unknown) {
      setStageError(err instanceof Error ? err.message : 'PDF staging failed.');
    } finally {
      setStagingBusy(false);
    }
  };

  useEffect(() => {
    if (
      interventionType === 'upload_paper_pdf' &&
      initialFileToStage &&
      paperIdForPdf &&
      !payload.staged_upload_id &&
      !stagingBusy
    ) {
      void stageSelectedFile(initialFileToStage);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [interventionType, initialFileToStage, paperIdForPdf]);

  if (interventionType === 'natural_language_instruction') {
    return (
      <Alert tone="info" title="Free-form research instruction">
        Provide a clear instruction above. When LLM inference is disabled, deterministic keyword
        matching inspects your instruction for scope/recomputation directives.
      </Alert>
    );
  }

  if (interventionType === 'edit_strategy_queries') {
    const dbs: string[] = Array.isArray(payload.databases) ? payload.databases : ['openalex', 'arxiv'];
    const toggleDb = (db: string) => {
      const next = dbs.includes(db) ? dbs.filter((d) => d !== db) : [...dbs, db];
      onChangePayload({ ...payload, databases: next.length > 0 ? next : ['openalex'] });
    };
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
        <Input
          label="Add Search Query"
          placeholder="e.g., ('federated learning' AND 'explainability') AND clinical"
          value={payload.add_query_text || ''}
          onChange={(e) => onChangePayload({ ...payload, add_query_text: e.target.value })}
        />
        <div>
          <div className="section-label" style={{ marginBottom: 6 }}>Target Providers for New Query</div>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            {['openalex', 'arxiv', 'semantic_scholar', 'crossref'].map((db) => (
              <label key={db} style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 'var(--text-xs)' }}>
                <input type="checkbox" checked={dbs.includes(db)} onChange={() => toggleDb(db)} />
                <span>{db}</span>
              </label>
            ))}
          </div>
        </div>
        {Array.isArray(payload.queries) && payload.queries.length > 0 && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <div className="section-label">Existing Queries ({payload.queries.length})</div>
            {payload.queries.map((q: any, idx: number) => (
              <div key={q.id || idx} style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                <Badge tone="neutral">{q.target_database}</Badge>
                <input
                  aria-label={`Query ${idx + 1}`}
                  className="rm-input"
                  value={q.query_text || ''}
                  onChange={(e) => {
                    const updated = [...payload.queries];
                    updated[idx] = { ...q, query_text: e.target.value };
                    onChangePayload({ ...payload, queries: updated });
                  }}
                />
                <label style={{ display: 'inline-flex', alignItems: 'center', gap: 4, fontSize: 'var(--text-xs)' }}>
                  <input
                    type="checkbox"
                    checked={q.is_enabled !== false}
                    onChange={(e) => {
                      const updated = [...payload.queries];
                      updated[idx] = { ...q, is_enabled: e.target.checked };
                      onChangePayload({ ...payload, queries: updated });
                    }}
                  />
                  On
                </label>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  if (interventionType === 'screening_override') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
        <Input
          label="Paper ID"
          value={String(targetEntityId || payload.paper_id || '')}
          readOnly={Boolean(targetEntityId)}
          onChange={(e) => {
            onTargetIdChange?.(e.target.value);
            onChangePayload({ ...payload, paper_id: e.target.value });
          }}
        />
        <Select
          label="Screening Decision"
          value={payload.decision || 'included'}
          onChange={(e) => onChangePayload({ ...payload, decision: e.target.value })}
          options={SCREENING_DECISIONS}
        />
        <Input
          label="Reviewer Notes"
          value={payload.reviewer_notes || ''}
          placeholder="Why should this inclusion/exclusion decision be overridden?"
          onChange={(e) => onChangePayload({ ...payload, reviewer_notes: e.target.value })}
        />
      </div>
    );
  }

  if (interventionType === 'add_user_paper') {
    const authorsText = Array.isArray(payload.authors) ? payload.authors.join(', ') : (payload.authors_text || '');
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
        <Input
          label="Publication Title"
          required
          placeholder="Enter full peer-reviewed paper title"
          value={payload.title || ''}
          onChange={(e) => onChangePayload({ ...payload, title: e.target.value })}
        />
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 'var(--space-3)' }}>
          <Input
            label="Authors (comma-separated)"
            placeholder="Jane Doe, John Smith"
            value={authorsText}
            onChange={(e) =>
              onChangePayload({
                ...payload,
                authors: e.target.value.split(',').map((s) => s.trim()).filter(Boolean),
              })
            }
          />
          <Input
            label="Publication Year"
            type="number"
            value={payload.publication_year ?? 2025}
            onChange={(e) => onChangePayload({ ...payload, publication_year: Number(e.target.value) || undefined })}
          />
          <Input
            label="DOI (optional)"
            placeholder="10.1000/xyz"
            value={payload.doi || ''}
            onChange={(e) => onChangePayload({ ...payload, doi: e.target.value || undefined })}
          />
        </div>
        <Textarea
          label="Abstract (recommended for screening & evidence extraction)"
          rows={3}
          value={payload.abstract || ''}
          onChange={(e) => onChangePayload({ ...payload, abstract: e.target.value })}
        />
      </div>
    );
  }

  if (interventionType === 'upload_paper_pdf') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
        <Input
          label="Target Paper ID"
          required
          value={paperIdForPdf}
          readOnly={Boolean(targetEntityId)}
          onChange={(e) => {
            onTargetIdChange?.(e.target.value);
            onChangePayload({ ...payload, paper_id: e.target.value });
          }}
        />
        <div>
          <label className="rm-label" htmlFor="workflow-pdf-upload-input">
            Select PDF File (staged safely for active workflow replay)
          </label>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', marginTop: 6 }}>
            <label className="rm-btn rm-btn-secondary rm-btn-sm" style={{ margin: 0, cursor: 'pointer' }}>
              <FileUp size={14} aria-hidden="true" />
              {stagingBusy ? 'Staging PDF...' : 'Choose & Stage PDF'}
              <input
                id="workflow-pdf-upload-input"
                type="file"
                accept="application/pdf"
                className="sr-only"
                disabled={stagingBusy}
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) void stageSelectedFile(file);
                }}
              />
            </label>
            {payload.staged_upload_id && (
              <Badge tone="success" icon={<CheckCircle2 size={12} />}>
                Staged: {payload.filename || payload.staged_upload_id}
              </Badge>
            )}
          </div>
        </div>
        {stageError && <Alert tone="danger">{stageError}</Alert>}
        {stagedInfo && (
          <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>
            SHA-256: <code className="mono">{stagedInfo.sha256.slice(0, 16)}...</code> ·{' '}
            {(stagedInfo.file_size_bytes / 1024).toFixed(1)} KB
          </div>
        )}
      </div>
    );
  }

  if (interventionType === 'edit_extracted_evidence') {
    const isPassage = (targetEntityType || '').toLowerCase() === 'evidence_passage' || Boolean(payload.passage_id);
    if (isPassage) {
      return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
          <Input
            label="Evidence Passage ID"
            value={String(targetEntityId || payload.passage_id || '')}
            readOnly={Boolean(targetEntityId)}
            onChange={(e) => {
              onTargetIdChange?.(e.target.value);
              onChangePayload({ ...payload, passage_id: e.target.value });
            }}
          />
          <Select
            label="Verification Status"
            value={payload.verification_status || 'user_verified'}
            onChange={(e) => onChangePayload({ ...payload, verification_status: e.target.value })}
            options={EVIDENCE_STATUSES}
          />
          <Textarea
            label="Extracted Statement"
            rows={2}
            value={payload.statement || ''}
            onChange={(e) => onChangePayload({ ...payload, statement: e.target.value })}
          />
          <Input
            label="Reviewer Notes"
            value={payload.user_notes || ''}
            onChange={(e) => onChangePayload({ ...payload, user_notes: e.target.value })}
          />
        </div>
      );
    }
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
        <Input
          label="Evidence Record ID"
          value={String(targetEntityId || payload.evidence_record_id || '')}
          onChange={(e) => {
            onTargetIdChange?.(e.target.value);
            onChangePayload({ ...payload, evidence_record_id: e.target.value });
          }}
        />
        <Textarea
          label="Human Audit Notes"
          rows={3}
          value={payload.human_notes || ''}
          onChange={(e) => onChangePayload({ ...payload, human_notes: e.target.value })}
        />
      </div>
    );
  }

  if (interventionType === 'edit_candidate_gap') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
        <Input
          label="Candidate Gap ID"
          value={String(targetEntityId || payload.gap_id || '')}
          readOnly={Boolean(targetEntityId)}
          onChange={(e) => {
            onTargetIdChange?.(e.target.value);
            onChangePayload({ ...payload, gap_id: e.target.value });
          }}
        />
        <Input
          label="Updated Gap Title"
          required
          value={payload.title ?? payload.revised_title ?? ''}
          onChange={(e) => onChangePayload({ ...payload, title: e.target.value })}
        />
        <Textarea
          label="Updated Gap Description"
          rows={3}
          value={payload.description ?? payload.revised_description ?? ''}
          onChange={(e) => onChangePayload({ ...payload, description: e.target.value })}
        />
      </div>
    );
  }

  if (interventionType === 'override_counterevidence') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
        <Input
          label="Counterevidence Assessment ID"
          value={String(targetEntityId || payload.assessment_id || '')}
          readOnly={Boolean(targetEntityId)}
          onChange={(e) => {
            onTargetIdChange?.(e.target.value);
            onChangePayload({ ...payload, assessment_id: e.target.value });
          }}
        />
        <Select
          label="Relevance Classification"
          value={payload.relevance_classification || 'not_relevant'}
          onChange={(e) => onChangePayload({ ...payload, relevance_classification: e.target.value })}
          options={CE_RELEVANCE_OPTIONS}
        />
        <Select
          label="Impact Classification"
          value={payload.impact_classification || ''}
          onChange={(e) =>
            onChangePayload({
              ...payload,
              impact_classification: e.target.value || undefined,
            })
          }
          options={CE_IMPACT_OPTIONS}
        />
        <Input
          label="Reviewer Notes"
          value={payload.reviewer_notes || ''}
          onChange={(e) => onChangePayload({ ...payload, reviewer_notes: e.target.value })}
        />
      </div>
    );
  }

  if (interventionType === 'override_claim_verification') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
        <Input
          label="Claim Assessment ID"
          value={String(targetEntityId || payload.assessment_id || '')}
          readOnly={Boolean(targetEntityId)}
          onChange={(e) => {
            onTargetIdChange?.(e.target.value);
            onChangePayload({ ...payload, assessment_id: e.target.value });
          }}
        />
        <Select
          label="Revised Claim Outcome"
          value={payload.revised_outcome || 'partially_supported'}
          onChange={(e) =>
            onChangePayload({ ...payload, action: 'override_outcome', revised_outcome: e.target.value })
          }
          options={CLAIM_OUTCOME_OPTIONS}
        />
        <Input
          label="Reviewer Comment"
          value={payload.reviewer_comment || ''}
          onChange={(e) => onChangePayload({ ...payload, reviewer_comment: e.target.value })}
        />
      </div>
    );
  }

  if (interventionType === 'reject_claim_relationship') {
    const rejectFlag = payload.reject !== false;
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
        <Input
          label="Claim-Evidence Relationship ID"
          value={String(targetEntityId || payload.relationship_id || '')}
          readOnly={Boolean(targetEntityId)}
          onChange={(e) => {
            onTargetIdChange?.(e.target.value);
            onChangePayload({ ...payload, relationship_id: e.target.value });
          }}
        />
        <Select
          label="Relationship Action"
          value={rejectFlag ? 'reject' : 'restore'}
          onChange={(e) => onChangePayload({ ...payload, reject: e.target.value === 'reject' })}
          options={[
            { value: 'reject', label: 'Reject Supporting/Contradicting Link' },
            { value: 'restore', label: 'Restore Previously Rejected Link' },
          ]}
        />
        <Input
          label="Reviewer Notes"
          value={payload.reviewer_notes || ''}
          onChange={(e) => onChangePayload({ ...payload, reviewer_notes: e.target.value })}
        />
      </div>
    );
  }

  if (interventionType === 'reclassify_gap_assessment') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
        <Input
          label="Gap Assessment ID"
          value={String(targetEntityId || payload.assessment_id || '')}
          readOnly={Boolean(targetEntityId)}
          onChange={(e) => {
            onTargetIdChange?.(e.target.value);
            onChangePayload({ ...payload, assessment_id: e.target.value });
          }}
        />
        <Select
          label="Revised Scientific Classification"
          value={payload.revised_classification || 'promising_requires_further_investigation'}
          onChange={(e) =>
            onChangePayload({ ...payload, action: 'reclassify', revised_classification: e.target.value })
          }
          options={GAP_CLASSIFICATIONS}
        />
        <Textarea
          label="Revised Residual Gap Description (optional)"
          rows={2}
          value={payload.revised_description || ''}
          onChange={(e) => onChangePayload({ ...payload, revised_description: e.target.value })}
        />
        <Input
          label="Reviewer Rationale"
          value={payload.reviewer_comment || ''}
          onChange={(e) => onChangePayload({ ...payload, reviewer_comment: e.target.value })}
        />
      </div>
    );
  }

  if (interventionType === 'edit_report_section') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 'var(--space-3)' }}>
          <Input
            label="Report ID"
            value={payload.report_id || ''}
            readOnly={Boolean(payload.report_id && targetEntityId)}
            onChange={(e) => onChangePayload({ ...payload, report_id: e.target.value })}
          />
          <Input
            label="Section ID"
            value={String(targetEntityId || payload.section_id || '')}
            readOnly={Boolean(targetEntityId)}
            onChange={(e) => {
              onTargetIdChange?.(e.target.value);
              onChangePayload({ ...payload, section_id: e.target.value });
            }}
          />
        </div>
        <Textarea
          label="Section Content (Markdown)"
          rows={5}
          value={payload.content_markdown || ''}
          onChange={(e) => onChangePayload({ ...payload, content_markdown: e.target.value })}
        />
        <Input
          label="Edit Reason"
          value={payload.edit_reason || ''}
          onChange={(e) => onChangePayload({ ...payload, edit_reason: e.target.value })}
        />
      </div>
    );
  }

  // adjust_scope_or_criteria
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 'var(--space-3)' }}>
        <Input
          label="Start Year"
          type="number"
          value={payload.start_year ?? ''}
          onChange={(e) =>
            onChangePayload({ ...payload, start_year: e.target.value ? Number(e.target.value) : undefined })
          }
        />
        <Input
          label="End Year"
          type="number"
          value={payload.end_year ?? ''}
          onChange={(e) =>
            onChangePayload({ ...payload, end_year: e.target.value ? Number(e.target.value) : undefined })
          }
        />
      </div>
      <Textarea
        label="Inclusion Criteria (one per line)"
        rows={2}
        value={Array.isArray(payload.inclusion_criteria) ? payload.inclusion_criteria.join('\n') : ''}
        onChange={(e) =>
          onChangePayload({
            ...payload,
            inclusion_criteria: e.target.value.split('\n').map((s) => s.trim()).filter(Boolean),
          })
        }
      />
      <Textarea
        label="Exclusion Criteria (one per line)"
        rows={2}
        value={Array.isArray(payload.exclusion_criteria) ? payload.exclusion_criteria.join('\n') : ''}
        onChange={(e) =>
          onChangePayload({
            ...payload,
            exclusion_criteria: e.target.value.split('\n').map((s) => s.trim()).filter(Boolean),
          })
        }
      />
    </div>
  );
};
