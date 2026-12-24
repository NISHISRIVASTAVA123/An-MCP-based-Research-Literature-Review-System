import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ExternalLink, Upload, FileText } from 'lucide-react';
import {
  getDocumentStatus,
  getPaperDetails,
  getPaperEvidence,
  uploadPaperPdf,
} from '../services/api';
import { useProjectWorkspace } from '../components/workspace/ProjectWorkspaceLayout';
import { HumanInterventionModal } from '../components/workflow/HumanInterventionModal';
import { isWorkflowLockActive, isWorkflowMutationBlocked } from '../utils/workflowLocks';
import { isAbortError, isNotFoundError, toErrorMessage } from '../types/state';
import {
  Alert,
  Badge,
  Breadcrumb,
  Card,
  CardHeader,
  ErrorState,
  EvidenceLevelBadge,
  ExecutionSourceBadge,
  LoadingState,
  useToast,
} from '../components/ui';
import { DocumentStatus, EvidenceRecord, Paper } from '../types';

export const PaperDetailPage: React.FC = () => {
  const { project, workflow, workflowFetchError, artifactVersions, reloadProject } = useProjectWorkspace();
  const { paperId = '' } = useParams<{ paperId: string }>();
  const { pushToast } = useToast();
  const locked = isWorkflowLockActive(workflow);
  const mutationBlocked = isWorkflowMutationBlocked(workflow, workflowFetchError);
  const [pdfInterventionFile, setPdfInterventionFile] = useState<File | null>(null);
  const [pdfInterventionOpen, setPdfInterventionOpen] = useState(false);

  const [paper, setPaper] = useState<Paper | null>(null);
  const [docStatus, setDocStatus] = useState<DocumentStatus | null>(null);
  const [evidence, setEvidence] = useState<EvidenceRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [auxError, setAuxError] = useState<string | null>(null);

  const loadPaper = React.useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    setAuxError(null);
    try {
      const p = await getPaperDetails(paperId, signal);
      if (signal?.aborted) return;
      if (p.request_id && p.request_id !== project.id) {
        setPaper(null);
        setError('This publication belongs to a different research project.');
        return;
      }

      const [dsRes, evRes] = await Promise.allSettled([
        getDocumentStatus(paperId, signal),
        getPaperEvidence(paperId, signal),
      ]);
      if (signal?.aborted) return;

      setPaper(p);
      const auxErrors: string[] = [];
      if (dsRes.status === 'fulfilled') {
        setDocStatus(dsRes.value);
      } else if (isNotFoundError(dsRes.reason)) {
        setDocStatus(null);
      } else {
        auxErrors.push('document status');
      }

      if (evRes.status === 'fulfilled') {
        setEvidence(evRes.value);
      } else if (isNotFoundError(evRes.reason)) {
        setEvidence(null);
      } else {
        auxErrors.push('structured evidence');
      }

      if (auxErrors.length > 0) {
        setAuxError(`Unable to refresh ${auxErrors.join(' and ')} for this paper.`);
      }
    } catch (err: unknown) {
      if (isAbortError(err)) return;
      setError(toErrorMessage(err, 'Unable to load paper details.'));
    } finally {
      if (!signal?.aborted) {
        setLoading(false);
      }
    }
  }, [paperId, project.id]);

  useEffect(() => {
    setPaper(null);
    setDocStatus(null);
    setEvidence(null);
    if (!paperId) return;
    const controller = new AbortController();
    void loadPaper(controller.signal);
    return () => controller.abort();
  }, [paperId, project.id, artifactVersions.literature, artifactVersions.documents, artifactVersions.evidence, loadPaper]);

  if (loading && !paper) return <LoadingState label="Loading publication record..." />;
  if (error || !paper) {
    return (
      <ErrorState
        title="Publication unavailable"
        message={error || 'Paper record could not be loaded.'}
        onRetry={() => void loadPaper()}
      />
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
      <Breadcrumb
        items={[
          { label: 'Projects', href: '/projects' },
          { label: project.topic, href: `/projects/${project.id}` },
          { label: 'Literature', href: `/projects/${project.id}/literature` },
          { label: paper.title },
        ]}
      />

      <Card padding="lg">
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 8 }}>
          <Badge tone={paper.paper_origin === 'counterevidence' ? 'warning' : 'info'}>
            {paper.paper_origin === 'counterevidence' ? 'Counterevidence Paper' : 'Core Corpus Paper'}
          </Badge>
          {paper.in_timeframe === false && (
            <Badge tone="warning">Outside requested timeframe ({paper.publication_year ?? 'N/A'})</Badge>
          )}
          {paper.is_open_access && <Badge tone="success">Open Access</Badge>}
          {evidence && <EvidenceLevelBadge level={evidence.source_scope} />}
          {evidence && <ExecutionSourceBadge source={evidence.extractor_backend} />}
        </div>

        <h1 style={{ fontSize: 'var(--text-2xl)', fontWeight: 800, lineHeight: 1.3 }}>{paper.title}</h1>
        <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)', marginTop: 8 }}>
          {paper.authors.join(', ') || 'Unknown authors'} · {paper.publication_year ?? 'Year N/A'}
          {paper.venue ? ` · ${paper.venue}` : ''}
          {paper.citation_count != null ? ` · ${paper.citation_count} citations` : ''}
        </p>

        {paper.publication_scope_note && (
          <div style={{ marginTop: 10 }}>
            <Alert tone="info">{paper.publication_scope_note}</Alert>
          </div>
        )}

        {auxError && (
          <div style={{ marginTop: 10 }}>
            <Alert tone="warning">{auxError}</Alert>
          </div>
        )}

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 'var(--space-4)' }}>
          {paper.url && (
            <a href={paper.url} target="_blank" rel="noreferrer" className="rm-btn rm-btn-secondary rm-btn-sm">
              <ExternalLink size={13} /> Publisher Page
            </a>
          )}
          {paper.pdf_url && (
            <a href={paper.pdf_url} target="_blank" rel="noreferrer" className="rm-btn rm-btn-secondary rm-btn-sm">
              <FileText size={13} /> Direct PDF Link
            </a>
          )}
          {(!mutationBlocked || (locked && workflow)) && (
            <label className="rm-btn rm-btn-primary rm-btn-sm" style={{ margin: 0, cursor: 'pointer' }}>
              <Upload size={13} /> {locked ? 'Upload PDF via Intervention' : 'Upload Local PDF'}
              <input
                type="file"
                accept="application/pdf"
                className="sr-only"
                onChange={async (e) => {
                  const file = e.target.files?.[0];
                  e.target.value = '';
                  if (!file) return;
                  if (locked && workflow) {
                    setPdfInterventionFile(file);
                    setPdfInterventionOpen(true);
                    return;
                  }
                  try {
                    await uploadPaperPdf(paper.id, file);
                    pushToast('PDF uploaded and extracted.', 'success');
                    await loadPaper();
                  } catch (err: unknown) {
                    pushToast(err instanceof Error ? err.message : 'PDF upload failed.', 'danger');
                  }
                }}
              />
            </label>
          )}
          <Link to={`/projects/${project.id}/literature`} className="rm-btn rm-btn-ghost rm-btn-sm">
            ← Back to Literature
          </Link>
        </div>
      </Card>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 'var(--space-5)' }}>
        <Card>
          <CardHeader title="Abstract & Provenance" />
          <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)', lineHeight: 1.65 }}>
            {paper.abstract || 'No abstract text was provided by upstream metadata providers.'}
          </p>
          {paper.sources && paper.sources.length > 0 && (
            <div style={{ marginTop: 'var(--space-4)', display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              {paper.sources.map((src) => (
                <Badge key={src.id} tone="neutral">
                  {src.source_database} ({src.external_source_id || src.id.slice(0, 8)})
                </Badge>
              ))}
            </div>
          )}
        </Card>

        <Card>
          <CardHeader title="Document & Extraction Status" />
          <div style={{ fontSize: 'var(--text-sm)', display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div>
              <strong>Document status:</strong> {docStatus?.extraction_status || 'No document record'}
            </div>
            {docStatus?.page_count ? (
              <div>
                <strong>Pages parsed:</strong> {docStatus.page_count} ({docStatus.total_characters_extracted} chars)
              </div>
            ) : null}
            {evidence ? (
              <>
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 4 }}>
                  <EvidenceLevelBadge level={evidence.source_scope} />
                  <ExecutionSourceBadge source={evidence.extractor_backend} />
                </div>
                {evidence.passages.length > 0 && (
                  <div style={{ marginTop: 8 }}>
                    <div className="section-label" style={{ marginBottom: 6 }}>
                      Extracted Passages ({evidence.passages.length})
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                      {evidence.passages.slice(0, 5).map((pas) => (
                        <div
                          key={pas.id}
                          style={{
                            padding: 10,
                            borderRadius: 'var(--radius-md)',
                            background: 'var(--color-surface-muted)',
                            fontSize: 'var(--text-xs)',
                          }}
                        >
                          <div style={{ fontWeight: 700, marginBottom: 2 }}>
                            {pas.category} · {pas.section_heading || 'Section N/A'}
                            {pas.page_number ? ` (p. ${pas.page_number})` : ''}
                          </div>
                          <div>{pas.statement}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </>
            ) : (
              <p style={{ color: 'var(--color-text-muted)' }}>
                Structured evidence has not yet been extracted for this paper.
              </p>
            )}
          </div>
        </Card>
      </div>
      {workflow && (
        <HumanInterventionModal
          isOpen={pdfInterventionOpen}
          onClose={() => {
            setPdfInterventionOpen(false);
            setPdfInterventionFile(null);
          }}
          workflow={workflow}
          initialType="upload_paper_pdf"
          targetEntityType="paper"
          targetEntityId={paper.id}
          targetLabel={paper.title}
          initialStructuredPayload={{ paper_id: paper.id, staged_upload_id: '' }}
          initialFileToStage={pdfInterventionFile}
          onApplied={async () => {
            await reloadProject();
            await loadPaper();
          }}
        />
      )}
    </div>
  );
};
