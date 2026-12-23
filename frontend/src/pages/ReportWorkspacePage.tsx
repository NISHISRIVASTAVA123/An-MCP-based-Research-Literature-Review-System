import React, { useCallback, useEffect, useState } from 'react';
import {
  FileText,
  Download,
  Lock,
  CheckCircle2,
  Edit3,
  RefreshCw,
  ShieldCheck,
  AlertTriangle,
} from 'lucide-react';
import {
  changeReportCitationStyle,
  createResearchReport,
  editReportSection,
  exportResearchReport,
  finalizeResearchReport,
  finalizeWorkflowReport,
  generateCompleteReport,
  getReportPrerequisites,
  getResearchReport,
  listResearchReports,
  validateResearchReport,
} from '../services/api';
import { useProjectWorkspace } from '../components/workspace/ProjectWorkspaceLayout';
import { HumanInterventionModal } from '../components/workflow/HumanInterventionModal';
import { isWorkflowLockActive } from '../utils/workflowLocks';
import {
  Alert,
  Badge,
  Button,
  Card,
  CardHeader,
  ConfirmDialog,
  EmptyState,
  LoadingState,
  Select,
  Tabs,
  Textarea,
  useToast,
} from '../components/ui';
import {
  ExportFormat,
  ReportPrerequisites,
  ResearchReportDetail,
  ResearchReportSummary,
} from '../types/report';

type ReportTab = 'reader' | 'edit' | 'validation' | 'exports';

const EXPORT_FORMATS: { format: ExportFormat; label: string }[] = [
  { format: 'pdf', label: 'Manuscript PDF' },
  { format: 'docx', label: 'Word Document (.docx)' },
  { format: 'markdown', label: 'Markdown (.md)' },
  { format: 'html', label: 'Standalone HTML' },
  { format: 'audit_pdf', label: 'Audit Companion PDF' },
  { format: 'audit_markdown', label: 'Audit Trail Markdown' },
  { format: 'audit_json', label: 'Machine-Readable Audit JSON' },
];

/** Safe inline Markdown fragment renderer avoiding raw HTML injection while supporting **bold** and *italic*. */
function renderInlineFormatted(text: string): React.ReactNode[] {
  const tokens = text.split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g);
  return tokens.map((tok, i) => {
    if (tok.startsWith('**') && tok.endsWith('**') && tok.length > 4) {
      return <strong key={i}>{tok.slice(2, -2)}</strong>;
    }
    if (tok.startsWith('*') && tok.endsWith('*') && tok.length > 2) {
      return <em key={i}>{tok.slice(1, -1)}</em>;
    }
    if (tok.startsWith('`') && tok.endsWith('`') && tok.length > 2) {
      return (
        <code key={i} className="mono" style={{ background: 'var(--color-surface-muted)', padding: '0 4px', borderRadius: 4 }}>
          {tok.slice(1, -1)}
        </code>
      );
    }
    return tok;
  });
}

const SafeMarkdownBlock: React.FC<{ markdown: string }> = ({ markdown }) => {
  const lines = (markdown || '').split('\n');
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: 'var(--text-sm)', lineHeight: 1.7, color: 'var(--color-text-secondary)' }}>
      {lines.map((raw, idx) => {
        const line = raw.trim();
        if (!line) return <div key={idx} style={{ height: 4 }} />;
        if (line.startsWith('### ')) {
          return (
            <h4 key={idx} style={{ fontSize: 'var(--text-base)', fontWeight: 700, marginTop: 6 }}>
              {renderInlineFormatted(line.slice(4))}
            </h4>
          );
        }
        if (line.startsWith('## ')) {
          return (
            <h3 key={idx} style={{ fontSize: 'var(--text-lg)', fontWeight: 700, marginTop: 8 }}>
              {renderInlineFormatted(line.slice(3))}
            </h3>
          );
        }
        if (line.startsWith('- ') || line.startsWith('* ')) {
          return (
            <div key={idx} style={{ display: 'flex', gap: 8, paddingLeft: 10 }}>
              <span aria-hidden="true">•</span>
              <span>{renderInlineFormatted(line.slice(2))}</span>
            </div>
          );
        }
        return <p key={idx}>{renderInlineFormatted(line)}</p>;
      })}
    </div>
  );
};

export const ReportWorkspacePage: React.FC = () => {
  const { project, workflow, reloadProject } = useProjectWorkspace();
  const { pushToast } = useToast();
  const locked = isWorkflowLockActive(workflow);

  const [tab, setTab] = useState<ReportTab>('reader');
  const [prereqs, setPrereqs] = useState<ReportPrerequisites | null>(null);
  const [summaries, setSummaries] = useState<ResearchReportSummary[]>([]);
  const [report, setReport] = useState<ResearchReportDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  // Section editor state
  const [selectedSectionId, setSelectedSectionId] = useState('');
  const [draftContent, setDraftContent] = useState('');
  const [editReason, setEditReason] = useState('');

  const [finalizeConfirmOpen, setFinalizeConfirmOpen] = useState(false);
  const [interventionOpen, setInterventionOpen] = useState(false);
  const [interventionSectionKey, setInterventionSectionKey] = useState<string | undefined>(undefined);

  const loadReports = useCallback(
    async (preferredId?: string) => {
      setLoading(true);
      try {
        const [pr, list] = await Promise.all([
          getReportPrerequisites(project.id).catch(() => null),
          listResearchReports(project.id).catch(() => []),
        ]);
        setPrereqs(pr);
        setSummaries(list);
        const target =
          (preferredId && list.find((r) => r.id === preferredId)) ||
          list.find((r) => r.is_current) ||
          list[0];
        if (target) {
          const detail = await getResearchReport(target.id);
          setReport(detail);
          if (detail.sections.length > 0) {
            const sec = detail.sections[0];
            setSelectedSectionId(sec.id);
            setDraftContent(sec.content_markdown);
          }
        } else {
          setReport(null);
        }
      } finally {
        setLoading(false);
      }
    },
    [project.id]
  );

  useEffect(() => {
    void loadReports();
  }, [loadReports]);

  const isFinalized = report?.status === 'finalized';

  const handleGenerateDraft = async () => {
    setBusy(true);
    try {
      const created = await createResearchReport(project.id, {
        report_scope: 'complete_report',
        report_depth: 'standard',
        citation_style: project.citation_style || 'APA',
      });
      const generated = await generateCompleteReport(created.id, {});
      await loadReports(generated.id);
      pushToast(`Generated report v${generated.report_version}.`, 'success');
    } catch (e: unknown) {
      pushToast(e instanceof Error ? e.message : 'Report generation failed.', 'danger');
    } finally {
      setBusy(false);
    }
  };

  const handleSaveSection = async () => {
    if (!report || !selectedSectionId) return;
    if (locked && workflow) {
      setInterventionSectionKey(
        report.sections.find((s) => s.id === selectedSectionId)?.section_key
      );
      setInterventionOpen(true);
      return;
    }
    setBusy(true);
    try {
      await editReportSection(report.id, selectedSectionId, {
        content_markdown: draftContent,
        edit_reason: editReason || 'Researcher manuscript revision',
      });
      await loadReports(report.id);
      pushToast('Section edit saved.', 'success');
    } catch (e: unknown) {
      pushToast(e instanceof Error ? e.message : 'Failed to save edit.', 'danger');
    } finally {
      setBusy(false);
    }
  };

  const handleFinalize = async () => {
    if (!report) return;
    setBusy(true);
    try {
      if (workflow && workflow.status !== 'completed') {
        await finalizeWorkflowReport(workflow.id, report.id, {
          decision_by: 'researcher',
          notes: 'Finalized via Phase 11 Report Workspace',
        });
      } else {
        await finalizeResearchReport(report.id);
      }
      await reloadProject();
      await loadReports(report.id);
      pushToast(`Report v${report.report_version} finalized and locked.`, 'success');
    } catch (e: unknown) {
      pushToast(e instanceof Error ? e.message : 'Finalization failed.', 'danger');
    } finally {
      setBusy(false);
      setFinalizeConfirmOpen(false);
    }
  };

  const handleExport = async (format: ExportFormat) => {
    if (!report) return;
    setBusy(true);
    try {
      const exp = await exportResearchReport(report.id, format, report.citation_style);
      pushToast(`Generated ${format.toUpperCase()} export (${exp.file_name}).`, 'success');
      await loadReports(report.id);
      if (exp.download_url) {
        window.open(exp.download_url, '_blank', 'noopener');
      }
    } catch (e: unknown) {
      pushToast(e instanceof Error ? e.message : `Export ${format} failed.`, 'danger');
    } finally {
      setBusy(false);
    }
  };

  if (loading && !report && summaries.length === 0) {
    return <LoadingState label="Loading academic manuscript & validation reports..." />;
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
      {/* Report Version & Status Header */}
      <Card>
        <CardHeader
          title={
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
              <FileText size={17} />
              {report ? report.title : 'Scientific Literature Review Report'}
              {report && (
                <Badge tone={isFinalized ? 'success' : 'warning'}>
                  v{report.report_version} · {isFinalized ? 'Finalized (Immutable)' : 'Draft (Not Finalized)'}
                </Badge>
              )}
              {report?.is_stale && <Badge tone="danger">Stale — Upstream Data Changed</Badge>}
            </span>
          }
          subtitle={
            prereqs
              ? `${prereqs.included_papers_count} included studies · ${prereqs.evidence_records_count} structured extractions · ${prereqs.gap_assessments_count} gap assessments`
              : undefined
          }
          actions={
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
              {summaries.length > 1 && report && (
                <select
                  aria-label="Select report version"
                  className="rm-input"
                  style={{ width: 'auto' }}
                  value={report.id}
                  onChange={(e) => void loadReports(e.target.value)}
                >
                  {summaries.map((s) => (
                    <option key={s.id} value={s.id}>
                      v{s.report_version} ({s.status})
                    </option>
                  ))}
                </select>
              )}
              {!locked && (
                <Button
                  size="sm"
                  variant="secondary"
                  loading={busy}
                  leftIcon={<RefreshCw size={13} />}
                  onClick={handleGenerateDraft}
                >
                  {report ? 'New Draft Version' : 'Generate Draft Report'}
                </Button>
              )}
              {report && !isFinalized && (
                <Button
                  size="sm"
                  variant="success"
                  disabled={busy || Boolean(report.latest_validation && !report.latest_validation.can_finalize)}
                  leftIcon={<Lock size={13} />}
                  onClick={() => setFinalizeConfirmOpen(true)}
                >
                  Finalize Report
                </Button>
              )}
            </div>
          }
        />

        {isFinalized && (
          <Alert tone="success" title="Finalized Immutable Snapshot">
            This report version is permanently locked to preserve scientific reproducibility. Historical
            edits are disabled, while all manuscript and audit exports remain downloadable.
          </Alert>
        )}

        {report && !isFinalized && (
          <Alert tone="warning" title="Draft Report — Validation & Final Approval Required">
            Exports produced prior to finalization are clearly marked as drafts. Run validation checks
            and approve finalization when ready.
          </Alert>
        )}
      </Card>

      {!report ? (
        <EmptyState
          icon={<FileText size={22} />}
          title="No manuscript generated yet"
          description="Run the autonomous workflow or generate a draft manuscript once upstream literature screening and gap assessment are ready."
        />
      ) : (
        <>
          <Tabs
            activeId={tab}
            onChange={(id) => setTab(id as ReportTab)}
            ariaLabel="Report workspace sections"
            items={[
              { id: 'reader', label: 'Manuscript Reader', badge: report.sections.length },
              { id: 'edit', label: isFinalized ? 'Sections (Locked)' : 'Review & Edit' },
              {
                id: 'validation',
                label: 'Validation & Quality',
                badge: report.latest_validation?.critical_failures.length || 0,
              },
              { id: 'exports', label: 'Versions & Exports', badge: report.exports.length },
            ]}
          />

          {tab === 'reader' && (
            <div className="rm-reader-column" style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
              {report.sections
                .slice()
                .sort((a, b) => a.order_index - b.order_index)
                .map((sec) => (
                  <Card key={sec.id} padding="lg">
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                      <h2 style={{ fontSize: 'var(--text-xl)', fontWeight: 700 }}>{sec.title}</h2>
                      <Badge tone="neutral">v{sec.current_version_number}</Badge>
                    </div>
                    <SafeMarkdownBlock markdown={sec.rendered_markdown || sec.content_markdown} />
                  </Card>
                ))}

              {report.citations.length > 0 && (
                <Card padding="lg">
                  <CardHeader
                    title={`References (${report.citations.length})`}
                    subtitle={`Formatted style: ${report.citation_style}`}
                  />
                  <ol style={{ paddingLeft: 20, display: 'flex', flexDirection: 'column', gap: 8, fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>
                    {report.citations.map((cit) => (
                      <li key={cit.id}>
                        {cit.formatted_entries?.[report.citation_style] ||
                          Object.values(cit.formatted_entries || {})[0] ||
                          cit.citation_key}
                      </li>
                    ))}
                  </ol>
                </Card>
              )}
            </div>
          )}

          {tab === 'edit' && (
            <Card>
              <CardHeader
                title="Section Review & Controlled Editing"
                subtitle={isFinalized ? 'Finalized manuscripts are read-only.' : 'Edit section prose or route edits through workflow intervention.'}
                actions={
                  !isFinalized && !locked ? (
                    <Select
                      aria-label="Citation style"
                      value={report.citation_style}
                      onChange={async (e) => {
                        try {
                          await changeReportCitationStyle(report.id, e.target.value);
                          await loadReports(report.id);
                          pushToast(`Citation style switched to ${e.target.value}.`, 'success');
                        } catch (err: unknown) {
                          pushToast(err instanceof Error ? err.message : 'Failed to switch citation style.', 'danger');
                        }
                      }}
                      options={[
                        { value: 'APA', label: 'APA' },
                        { value: 'IEEE', label: 'IEEE' },
                        { value: 'Harvard', label: 'Harvard' },
                        { value: 'Vancouver', label: 'Vancouver' },
                      ]}
                    />
                  ) : undefined
                }
              />

              <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
                <Select
                  label="Manuscript Section"
                  value={selectedSectionId}
                  onChange={(e) => {
                    const id = e.target.value;
                    setSelectedSectionId(id);
                    const sec = report.sections.find((s) => s.id === id);
                    setDraftContent(sec?.content_markdown || '');
                  }}
                  options={report.sections.map((s) => ({ value: s.id, label: s.title }))}
                />
                <Textarea
                  label="Section Markdown"
                  rows={12}
                  disabled={isFinalized}
                  value={draftContent}
                  onChange={(e) => setDraftContent(e.target.value)}
                />
                {!isFinalized && (
                  <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
                    <input
                      className="rm-input"
                      style={{ flex: '1 1 240px' }}
                      placeholder="Edit rationale (recorded in section version history)..."
                      value={editReason}
                      onChange={(e) => setEditReason(e.target.value)}
                    />
                    <Button
                      variant="primary"
                      loading={busy}
                      leftIcon={<Edit3 size={14} />}
                      onClick={handleSaveSection}
                    >
                      {locked ? 'Propose Edit via Intervention' : 'Save Section Revision'}
                    </Button>
                  </div>
                )}
              </div>
            </Card>
          )}

          {tab === 'validation' && (
            <Card>
              <CardHeader
                title="Scientific Quality & Validation Gates"
                subtitle="Verifies evidence traceability, citation consistency, and readiness before finalization."
                actions={
                  !locked ? (
                    <Button
                      size="sm"
                      variant="secondary"
                      loading={busy}
                      leftIcon={<ShieldCheck size={14} />}
                      onClick={async () => {
                        setBusy(true);
                        try {
                          await validateResearchReport(report.id);
                          await loadReports(report.id);
                          pushToast('Validation completed.', 'success');
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      Re-run Validation
                    </Button>
                  ) : undefined
                }
              />

              {!report.latest_validation ? (
                <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-muted)' }}>
                  No validation snapshot recorded yet.
                </p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    <Badge tone={report.latest_validation.passed ? 'success' : 'warning'}>
                      {report.latest_validation.passed ? 'Passed' : 'Validation Issues Detected'}
                    </Badge>
                    <Badge tone={report.latest_validation.can_finalize ? 'success' : 'danger'}>
                      {report.latest_validation.can_finalize ? 'Ready to Finalize' : 'Finalization Blocked'}
                    </Badge>
                  </div>

                  {report.latest_validation.critical_failures.length > 0 && (
                    <Alert tone="danger" title="Critical Finalization Blockers">
                      <ul style={{ paddingLeft: 18 }}>
                        {report.latest_validation.critical_failures.map((cf, i) => (
                          <li key={i}>{cf}</li>
                        ))}
                      </ul>
                    </Alert>
                  )}

                  {report.latest_validation.warnings.length > 0 && (
                    <Alert tone="warning" title="Scientific Warnings">
                      <ul style={{ paddingLeft: 18 }}>
                        {report.latest_validation.warnings.map((w, i) => (
                          <li key={i}>{w}</li>
                        ))}
                      </ul>
                    </Alert>
                  )}

                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 10 }}>
                    {Object.entries(report.latest_validation.quality_dimensions || {}).map(([name, dim]) => (
                      <div key={name} style={{ padding: 12, border: '1px solid var(--color-border)', borderRadius: 'var(--radius-md)' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                          <strong style={{ fontSize: 'var(--text-xs)', textTransform: 'capitalize' }}>
                            {name.replace(/_/g, ' ')}
                          </strong>
                          <Badge tone={dim.score >= 0.7 ? 'success' : 'warning'}>
                            {(dim.score * 100).toFixed(0)}%
                          </Badge>
                        </div>
                        <p style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>
                          {dim.interpretation}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </Card>
          )}

          {tab === 'exports' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
              <Card>
                <CardHeader
                  title="Generate & Download Manuscript or Audit Bundles"
                  subtitle="All seven Phase 8 formats remain supported in both draft and finalized states."
                />
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 'var(--space-3)' }}>
                  {EXPORT_FORMATS.map(({ format, label }) => (
                    <Button
                      key={format}
                      variant="secondary"
                      loading={busy}
                      leftIcon={<Download size={14} />}
                      onClick={() => void handleExport(format)}
                    >
                      {label}
                    </Button>
                  ))}
                </div>
              </Card>

              {report.exports.length > 0 && (
                <Card>
                  <CardHeader title="Generated Export History" />
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                    {report.exports.map((ex) => (
                      <div
                        key={ex.id}
                        style={{
                          padding: 10,
                          border: '1px solid var(--color-border)',
                          borderRadius: 'var(--radius-md)',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          flexWrap: 'wrap',
                          gap: 8,
                          fontSize: 'var(--text-xs)',
                        }}
                      >
                        <div>
                          <strong>{ex.file_name}</strong> · {ex.export_format.toUpperCase()} ({ex.citation_style}) ·{' '}
                          {(ex.file_size_bytes / 1024).toFixed(1)} KB
                        </div>
                        {ex.download_url ? (
                          <a href={ex.download_url} target="_blank" rel="noreferrer" className="rm-btn rm-btn-primary rm-btn-sm">
                            <CheckCircle2 size={13} /> Download
                          </a>
                        ) : (
                          <Badge tone="neutral">
                            <AlertTriangle size={12} /> {ex.status}
                          </Badge>
                        )}
                      </div>
                    ))}
                  </div>
                </Card>
              )}
            </div>
          )}
        </>
      )}

      <ConfirmDialog
        isOpen={finalizeConfirmOpen}
        onCancel={() => setFinalizeConfirmOpen(false)}
        onConfirm={() => void handleFinalize()}
        title="Finalize and lock this manuscript version?"
        message="Finalizing creates a permanently immutable snapshot of this report version. Future revisions will require generating a new version rather than modifying this snapshot."
        confirmLabel="Finalize Report"
        loading={busy}
      />

      {workflow && report && (
        <HumanInterventionModal
          isOpen={interventionOpen}
          onClose={() => setInterventionOpen(false)}
          workflow={workflow}
          initialType="edit_report_section"
          targetEntityType="report_section"
          targetEntityId={selectedSectionId}
          targetLabel={interventionSectionKey}
          initialStructuredPayload={{
            report_id: report.id,
            section_id: selectedSectionId,
            content_markdown: draftContent,
            edit_reason: editReason || 'Human revision during workflow',
          }}
          onApplied={async () => {
            await reloadProject();
            await loadReports(report.id);
          }}
        />
      )}
    </div>
  );
};
