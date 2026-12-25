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
  ListChecks,
  History,
  BookOpenCheck,
} from 'lucide-react';
import {
  changeReportCitationStyle,
  createResearchReport,
  editReportSection,
  exportResearchReport,
  finalizeResearchReport,
  finalizeWorkflowReport,
  generateCompleteReport,
  generateReportOutline,
  getReportPrerequisites,
  getResearchReport,
  getWorkflowLineage,
  listResearchReports,
  listRequestWorkflows,
  regenerateReportSection,
  updateReportOutline,
  validateResearchReport,
} from '../services/api';
import { useProjectWorkspace } from '../components/workspace/ProjectWorkspaceLayout';
import { HumanInterventionModal } from '../components/workflow/HumanInterventionModal';
import { isWorkflowLockActive, isWorkflowMutationBlocked } from '../utils/workflowLocks';
import { getReportFinalApprovalReadiness } from '../utils/workflowCapabilities';
import { isAbortError, isNotFoundError, toErrorMessage } from '../types/state';
import { formatUnitRatioAsPercent, formatZeroToHundredScore } from '../utils/metricFormatters';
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
  OutlineSectionSpec,
  ReportDepth,
  ReportPrerequisites,
  ReportScope,
  ResearchReportDetail,
  ResearchReportSummary,
} from '../types/report';

type ReportTab = 'reader' | 'outline' | 'edit' | 'validation' | 'exports';

interface FinalApprovalReview {
  reportId: string;
  version: number;
  snapshotHash: string;
  runId: string | null;
  warnings: string[];
}

const MANUSCRIPT_CHANGED = 'The manuscript changed. Review the current report and confirm again before finalizing.';
const APPROVAL_UNVERIFIED = 'Could not verify final approval. Refresh approval status and try again.';

function matchesReviewedManuscript(report: ResearchReportDetail, review: FinalApprovalReview) {
  return report.id === review.reportId && report.report_version === review.version &&
    report.reviewed_snapshot_hash === review.snapshotHash;
}

function reportApprovalBlock(report: ResearchReportDetail): string | undefined {
  if (!report.is_current || report.is_stale) return 'Review the current, up-to-date report before finalizing.';
  if (!/^[a-f0-9]{64}$/.test(report.reviewed_snapshot_hash)) return 'Reload the report to verify its reviewed snapshot.';
  if (['finalized', 'cancelled', 'generating_sections'].includes(report.status)) {
    return 'This report version is not available for finalization.';
  }
  if (report.latest_validation && !report.latest_validation.can_finalize) {
    return 'Resolve the scientific validation failures before finalizing.';
  }
}

const EXPORT_FORMATS: { format: ExportFormat; label: string }[] = [
  { format: 'pdf', label: 'Manuscript PDF' },
  { format: 'docx', label: 'Word Document (.docx)' },
  { format: 'markdown', label: 'Markdown (.md)' },
  { format: 'html', label: 'Standalone HTML' },
  { format: 'audit_pdf', label: 'Audit Companion PDF' },
  { format: 'audit_markdown', label: 'Audit Trail Markdown' },
  { format: 'audit_json', label: 'Machine-Readable Audit JSON' },
];

const SCOPE_OPTIONS: { value: ReportScope; label: string }[] = [
  { value: 'complete_report', label: 'Complete Literature & Gap Report' },
  { value: 'gap_assessment_report', label: 'Research Gap Assessment Report' },
  { value: 'executive_summary', label: 'Executive Summary' },
  { value: 'literature_review_only', label: 'Literature Review Only' },
  { value: 'methodology_only', label: 'Methodology Only' },
  { value: 'comparative_analysis_only', label: 'Comparative Analysis Only' },
  { value: 'future_directions_only', label: 'Future Research Directions' },
];

const DEPTH_OPTIONS: { value: ReportDepth; label: string }[] = [
  { value: 'concise', label: 'Concise' },
  { value: 'standard', label: 'Standard' },
  { value: 'detailed', label: 'Detailed' },
  { value: 'comprehensive', label: 'Comprehensive' },
];

/** Safe inline Markdown fragment renderer avoiding raw HTML injection while supporting **bold**, *italic*, and `code`. */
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

function parsePipeRow(line: string): string[] {
  const trimmed = line.trim().replace(/^\|/, '').replace(/\|$/, '');
  return trimmed.split('|').map((cell) => cell.trim());
}

function isGfmSeparator(line: string): boolean {
  const trimmed = line.trim();
  return /^\|?(\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?$/.test(trimmed);
}

/** Safe block Markdown renderer supporting headings, lists, and GFM tables without raw HTML injection. */
const SafeMarkdownBlock: React.FC<{ markdown: string }> = ({ markdown }) => {
  const lines = (markdown || '').split('\n');
  const blocks: React.ReactNode[] = [];

  for (let idx = 0; idx < lines.length; idx++) {
    const raw = lines[idx];
    const line = raw.trim();

    if (!line) {
      blocks.push(<div key={`sp-${idx}`} style={{ height: 4 }} />);
      continue;
    }

    // Detect GFM Table block
    if (line.includes('|') && idx + 1 < lines.length && isGfmSeparator(lines[idx + 1])) {
      const headers = parsePipeRow(lines[idx]);
      idx += 2; // Skip separator line
      const bodyRows: string[][] = [];
      while (idx < lines.length && lines[idx].trim().includes('|')) {
        bodyRows.push(parsePipeRow(lines[idx]));
        idx++;
      }
      idx -= 1; // Adjust for outer loop increment
      blocks.push(
        <div key={`tbl-${idx}`} className="rm-table-wrap" style={{ margin: '6px 0' }}>
          <table className="rm-table">
            <thead>
              <tr>
                {headers.map((h, hIdx) => (
                  <th key={hIdx}>{renderInlineFormatted(h)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {bodyRows.map((row, rIdx) => (
                <tr key={rIdx}>
                  {headers.map((_, cIdx) => (
                    <td key={cIdx}>{renderInlineFormatted(row[cIdx] ?? '')}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    if (line.startsWith('### ')) {
      blocks.push(
        <h4 key={`h4-${idx}`} style={{ fontSize: 'var(--text-base)', fontWeight: 700, marginTop: 6 }}>
          {renderInlineFormatted(line.slice(4))}
        </h4>
      );
      continue;
    }
    if (line.startsWith('## ')) {
      blocks.push(
        <h3 key={`h3-${idx}`} style={{ fontSize: 'var(--text-lg)', fontWeight: 700, marginTop: 8 }}>
          {renderInlineFormatted(line.slice(3))}
        </h3>
      );
      continue;
    }
    if (line.startsWith('- ') || line.startsWith('* ')) {
      blocks.push(
        <div key={`li-${idx}`} style={{ display: 'flex', gap: 8, paddingLeft: 10 }}>
          <span aria-hidden="true">•</span>
          <span>{renderInlineFormatted(line.slice(2))}</span>
        </div>
      );
      continue;
    }
    blocks.push(<p key={`p-${idx}`}>{renderInlineFormatted(line)}</p>);
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: 'var(--text-sm)', lineHeight: 1.7, color: 'var(--color-text-secondary)' }}>
      {blocks}
    </div>
  );
};

export const ReportWorkspacePage: React.FC = () => {
  const { project, workflow, workflowFetchError, pollError, artifactVersions, reloadProject } = useProjectWorkspace();
  const { pushToast } = useToast();
  const locked = isWorkflowLockActive(workflow);
  const mutationBlocked = isWorkflowMutationBlocked(workflow, workflowFetchError);

  const [tab, setTab] = useState<ReportTab>('reader');
  const [prereqs, setPrereqs] = useState<ReportPrerequisites | null>(null);
  const [summaries, setSummaries] = useState<ResearchReportSummary[]>([]);
  const [report, setReport] = useState<ResearchReportDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // New Draft Scope/Depth controls
  const [reportScope, setReportScope] = useState<ReportScope>('complete_report');
  const [reportDepth, setReportDepth] = useState<ReportDepth>('standard');

  // Outline draft state
  const [outlineDraft, setOutlineDraft] = useState<OutlineSectionSpec[]>([]);

  // Section editor & provenance inspection state
  const [selectedSectionId, setSelectedSectionId] = useState('');
  const [draftContent, setDraftContent] = useState('');
  const [editReason, setEditReason] = useState('');
  const [expandedClaimSectionIds, setExpandedClaimSectionIds] = useState<Record<string, boolean>>({});
  const [acknowledgment, setAcknowledgment] = useState<{ hash: string; warnings: string[] } | null>(null);
  const warnings = report?.latest_validation?.warnings ?? [];
  const acknowledgeWarnings = Boolean(report && acknowledgment?.hash === report.reviewed_snapshot_hash &&
    warnings.every((warning) => acknowledgment.warnings.includes(warning)));

  const [finalApprovalReview, setFinalApprovalReview] = useState<FinalApprovalReview | null>(null);
  const [interventionOpen, setInterventionOpen] = useState(false);
  const [interventionSectionKey, setInterventionSectionKey] = useState<string | undefined>(undefined);

  const loadReports = useCallback(
    async (preferredId?: string, signal?: AbortSignal) => {
      setLoading(true);
      setLoadError(null);
      try {
        const [prRes, listRes] = await Promise.allSettled([
          getReportPrerequisites(project.id, signal),
          listResearchReports(project.id, signal),
        ]);
        if (signal?.aborted) return;

        const errs: string[] = [];
        if (prRes.status === 'fulfilled') {
          setPrereqs(prRes.value);
        } else if (!isNotFoundError(prRes.reason)) {
          errs.push('report prerequisites');
        }

        const list = listRes.status === 'fulfilled' ? listRes.value : null;
        if (list) {
          setSummaries(list);
          const target =
            (preferredId && list.find((r) => r.id === preferredId)) ||
            list.find((r) => r.is_current) ||
            list[0];
          if (target) {
            const detail = await getResearchReport(target.id, signal);
            if (signal?.aborted) return;
            if (detail.research_request_id && detail.research_request_id !== project.id) {
              setReport(null);
              errs.push('report ownership verification');
            } else {
              setReport(detail);
              setOutlineDraft(detail.outline?.sections_spec || []);
              if (detail.sections.length > 0) {
                const sec =
                  detail.sections.find((s) => s.id === selectedSectionId) || detail.sections[0];
                setSelectedSectionId(sec.id);
                setDraftContent(sec.content_markdown);
              }
            }
          } else {
            setReport(null);
            setOutlineDraft([]);
          }
        } else if (listRes.status === 'rejected' && !isNotFoundError(listRes.reason)) {
          errs.push('report list');
        }

        if (errs.length > 0) {
          setLoadError(
            `Unable to refresh ${errs.join(', ')}. Showing last verified report state where available.`
          );
        }
      } catch (err: unknown) {
        if (isAbortError(err)) return;
        setLoadError(toErrorMessage(err, 'Unable to load academic report workspace.'));
      } finally {
        if (!signal?.aborted) {
          setLoading(false);
        }
      }
    },
    [project.id, selectedSectionId]
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadReports(undefined, controller.signal);
    return () => controller.abort();
  }, [loadReports, artifactVersions.report]);

  const isFinalized = report?.status === 'finalized';
  const currentSection = report?.sections.find((s) => s.id === selectedSectionId) || null;
  const workflowApproval = report ? getReportFinalApprovalReadiness(workflow ? [workflow] : [], report.id) : null;
  const approvalBlock = (workflowFetchError || pollError) ? APPROVAL_UNVERIFIED
    : workflowApproval?.blockedReason || (report && reportApprovalBlock(report));
  const warningBlock = warnings.length > 0 && !acknowledgeWarnings;

  const handleGenerateDraft = async () => {
    setBusy(true);
    try {
      const created = await createResearchReport(project.id, {
        report_scope: reportScope,
        report_depth: reportDepth,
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
    if (mutationBlocked && !locked) {
      pushToast('Workflow ownership status is unverified; retry before editing.', 'danger');
      return;
    }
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

  const handleRegenerateSection = async () => {
    if (!report || !currentSection) return;
    setBusy(true);
    try {
      await regenerateReportSection(report.id, currentSection.section_key);
      await loadReports(report.id);
      pushToast(`Regenerated section "${currentSection.title}".`, 'success');
    } catch (e: unknown) {
      pushToast(e instanceof Error ? e.message : 'Section regeneration failed.', 'danger');
    } finally {
      setBusy(false);
    }
  };

  const handleSaveOutline = async (approve: boolean) => {
    if (!report) return;
    setBusy(true);
    try {
      await updateReportOutline(report.id, outlineDraft, approve);
      await loadReports(report.id);
      pushToast(approve ? 'Outline updated and approved.' : 'Outline draft updated.', 'success');
    } catch (e: unknown) {
      pushToast(e instanceof Error ? e.message : 'Failed to update outline.', 'danger');
    } finally {
      setBusy(false);
    }
  };

  const handleFinalize = async () => {
    const review = finalApprovalReview;
    if (!review || busy) return;
    if (!report || !matchesReviewedManuscript(report, review)) {
      setFinalApprovalReview(null);
      pushToast(MANUSCRIPT_CHANGED, 'info');
      return;
    }
    setBusy(true);
    try {
      // Verify ownership and the reviewed manuscript from the server; the workspace may be between polls.
      const [runs, current] = await Promise.all([
        listRequestWorkflows(project.id),
        getResearchReport(review.reportId),
      ]).catch(() => { throw new Error(APPROVAL_UNVERIFIED); });
      if (current.research_request_id !== project.id || !matchesReviewedManuscript(current, review) || !current.is_current) {
        await loadReports();
        throw new Error(MANUSCRIPT_CHANGED);
      }
      const reportBlock = reportApprovalBlock(current);
      if (reportBlock) throw new Error(reportBlock);
      if ((current.latest_validation?.warnings ?? []).some((warning) => !review.warnings.includes(warning))) {
        await loadReports();
        throw new Error('Scientific warnings changed. Review and acknowledge the current warnings before finalizing.');
      }

      const readiness = getReportFinalApprovalReadiness(runs, review.reportId);
      if (readiness.blockedReason) throw new Error(readiness.blockedReason);
      if (readiness.runId !== review.runId) {
        throw new Error('Workflow ownership changed. Refresh approval status and review the report before confirming again.');
      }

      if (readiness.runId) {
        await finalizeWorkflowReport(readiness.runId, review.reportId, {
          decision_by: 'researcher',
          notes: 'Finalized via Report Workspace',
          expected_report_version: review.version,
          expected_snapshot_hash: review.snapshotHash,
          acknowledged_warnings: review.warnings,
        });
      } else {
        // Superseded stage outputs can still have persisted workflow ownership.
        const lineage = await Promise.all(runs.map((run) => getWorkflowLineage(run.id, 'generate_report')))
          .catch(() => { throw new Error(APPROVAL_UNVERIFIED); });
        if (lineage.some((records) => records.some((record) => record.artifact_id === review.reportId))) {
          throw new Error('Workflow-owned reports require workflow final approval.');
        }
        await finalizeResearchReport(review.reportId, {
          acknowledged_warnings: review.warnings,
          finalized_by: 'researcher',
        });
      }
      await reloadProject();
      await loadReports(review.reportId);
      pushToast(`Report v${review.version} finalized and locked.`, 'success');
    } catch (e: unknown) {
      pushToast(e instanceof Error ? e.message : 'Finalization failed.', 'danger');
    } finally {
      setBusy(false);
      setFinalApprovalReview(null);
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
      {loadError && (
        <Alert
          tone="warning"
          title="Report workspace refresh incomplete"
          actions={
            <Button size="sm" variant="secondary" onClick={() => void loadReports()}>
              Retry
            </Button>
          }
        >
          {loadError}
        </Alert>
      )}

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
                <>
                  <select
                    aria-label="Report scope"
                    className="rm-input"
                    style={{ width: 'auto' }}
                    value={reportScope}
                    onChange={(e) => setReportScope(e.target.value as ReportScope)}
                  >
                    {SCOPE_OPTIONS.map((o) => (
                      <option key={o.value} value={o.value}>{o.label}</option>
                    ))}
                  </select>
                  <select
                    aria-label="Report depth"
                    className="rm-input"
                    style={{ width: 'auto' }}
                    value={reportDepth}
                    onChange={(e) => setReportDepth(e.target.value as ReportDepth)}
                  >
                    {DEPTH_OPTIONS.map((o) => (
                      <option key={o.value} value={o.value}>{o.label}</option>
                    ))}
                  </select>
                  <Button
                    size="sm"
                    variant="secondary"
                    loading={busy}
                    leftIcon={<RefreshCw size={13} />}
                    onClick={handleGenerateDraft}
                  >
                    {report ? 'New Draft Version' : 'Generate Draft Report'}
                  </Button>
                </>
              )}
              {report && !isFinalized && (
                <Button
                  size="sm"
                  variant="success"
                  disabled={busy || loading || Boolean(loadError || approvalBlock || warningBlock)}
                  data-report-id={report.id}
                  data-report-version={report.report_version}
                  data-reviewed-snapshot={report.reviewed_snapshot_hash}
                  leftIcon={<Lock size={13} />}
                  onClick={() => {
                    if (!workflowApproval || workflowApproval.runId === undefined) return;
                    setFinalApprovalReview({
                      reportId: report.id,
                      version: report.report_version,
                      snapshotHash: report.reviewed_snapshot_hash,
                      runId: workflowApproval.runId,
                      warnings,
                    });
                  }}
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
        {report && !isFinalized && (approvalBlock || warningBlock) && (
          <Alert
            tone="info"
            title="Finalization unavailable"
            actions={approvalBlock && (
              <Button size="sm" variant="secondary" disabled={busy || loading} onClick={async () => {
                await reloadProject();
                await loadReports();
              }}>
                Refresh approval status
              </Button>
            )}
          >
            {approvalBlock || 'Review and acknowledge the scientific warnings in Validation & Quality.'}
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
              { id: 'outline', label: 'Outline', badge: outlineDraft.length || undefined },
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
                .map((sec) => {
                  const claimsExpanded = Boolean(expandedClaimSectionIds[sec.id]);
                  return (
                    <Card key={sec.id} padding="lg">
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10, gap: 8, flexWrap: 'wrap' }}>
                        <h2 style={{ fontSize: 'var(--text-xl)', fontWeight: 700 }}>{sec.title}</h2>
                        <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                          {sec.claims && sec.claims.length > 0 && (
                            <Button
                              size="sm"
                              variant="ghost"
                              leftIcon={<BookOpenCheck size={13} />}
                              onClick={() =>
                                setExpandedClaimSectionIds((p) => ({ ...p, [sec.id]: !p[sec.id] }))
                              }
                            >
                              {claimsExpanded ? 'Hide Provenance' : `Claim Provenance (${sec.claims.length})`}
                            </Button>
                          )}
                          <Badge tone="neutral">v{sec.current_version_number}</Badge>
                        </div>
                      </div>
                      <SafeMarkdownBlock markdown={sec.rendered_markdown || sec.content_markdown} />

                      {claimsExpanded && sec.claims && sec.claims.length > 0 && (
                        <div
                          style={{
                            marginTop: 'var(--space-4)',
                            paddingTop: 'var(--space-3)',
                            borderTop: '1px solid var(--color-border)',
                            display: 'flex',
                            flexDirection: 'column',
                            gap: 8,
                          }}
                        >
                          <div className="section-label">Claim-Level Evidence Provenance</div>
                          {sec.claims.map((cl) => (
                            <div
                              key={cl.id}
                              style={{
                                padding: 10,
                                borderRadius: 'var(--radius-md)',
                                background: 'var(--color-surface-muted)',
                                fontSize: 'var(--text-xs)',
                              }}
                            >
                              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 4 }}>
                                <Badge tone="info">{cl.support_status}</Badge>
                                <Badge tone="neutral">{cl.verification_status}</Badge>
                                <Badge tone="neutral">
                                  Confidence: {formatUnitRatioAsPercent(cl.confidence)}
                                </Badge>
                              </div>
                              <div style={{ fontWeight: 600 }}>{cl.claim_text}</div>
                              {cl.source_locations && cl.source_locations.length > 0 && (
                                <div style={{ marginTop: 6, display: 'flex', flexDirection: 'column', gap: 4 }}>
                                  {cl.source_locations.map((loc, lIdx) => (
                                    <div key={lIdx} style={{ paddingLeft: 8, borderLeft: '2px solid var(--color-border-strong)', color: 'var(--color-text-secondary)' }}>
                                      <strong>{loc.paper_title}</strong> ({loc.year ?? 'Year N/A'})
                                      {loc.page_number ? ` · p.${loc.page_number}` : ''}: “{loc.passage}”
                                    </div>
                                  ))}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </Card>
                  );
                })}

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

          {tab === 'outline' && (
            <Card>
              <CardHeader
                title="Manuscript Outline & Evidence Availability"
                subtitle={
                  report.outline
                    ? `Outline v${report.outline.version} · ${report.outline.is_approved ? 'Approved' : 'Draft Outline'}`
                    : 'No persisted outline loaded'
                }
                actions={
                  !isFinalized && !locked ? (
                    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                      <Button
                        size="sm"
                        variant="secondary"
                        leftIcon={<RefreshCw size={13} />}
                        loading={busy}
                        onClick={async () => {
                          setBusy(true);
                          try {
                            await generateReportOutline(report.id);
                            await loadReports(report.id);
                            pushToast('Regenerated manuscript outline.', 'success');
                          } finally {
                            setBusy(false);
                          }
                        }}
                      >
                        Regenerate Outline
                      </Button>
                      <Button
                        size="sm"
                        variant="primary"
                        leftIcon={<ListChecks size={13} />}
                        loading={busy}
                        onClick={() => void handleSaveOutline(true)}
                      >
                        Save &amp; Approve Outline
                      </Button>
                    </div>
                  ) : undefined
                }
              />
              {outlineDraft.length === 0 ? (
                <EmptyState
                  title="Outline specifications unavailable"
                  description="Regenerate the report outline to customize optional sections."
                />
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {outlineDraft
                    .slice()
                    .sort((a, b) => a.order_index - b.order_index)
                    .map((sec, idx) => (
                      <div
                        key={sec.section_key}
                        style={{
                          padding: 12,
                          border: '1px solid var(--color-border)',
                          borderRadius: 'var(--radius-md)',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          gap: 12,
                          flexWrap: 'wrap',
                        }}
                      >
                        <div style={{ flex: 1 }}>
                          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
                            <strong>{sec.title}</strong>
                            <Badge
                              tone={
                                sec.evidence_availability === 'complete'
                                  ? 'success'
                                  : sec.evidence_availability === 'partial'
                                    ? 'warning'
                                    : 'danger'
                              }
                            >
                              Evidence: {sec.evidence_availability.replace(/_/g, ' ')}
                            </Badge>
                            {sec.is_mandatory && <Badge tone="neutral">Mandatory</Badge>}
                          </div>
                          <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)', marginTop: 4 }}>
                            {sec.description}
                          </div>
                        </div>
                        <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 'var(--text-xs)' }}>
                          <input
                            type="checkbox"
                            disabled={sec.is_mandatory || isFinalized || locked}
                            checked={sec.included}
                            onChange={(e) => {
                              const next = [...outlineDraft];
                              next[idx] = { ...sec, included: e.target.checked };
                              setOutlineDraft(next);
                            }}
                          />
                          Include
                        </label>
                      </div>
                    ))}
                </div>
              )}
            </Card>
          )}

          {tab === 'edit' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
              <Card>
                <CardHeader
                  title="Section Review & Controlled Editing"
                  subtitle={isFinalized ? 'Finalized manuscripts are read-only.' : 'Edit section prose, regenerate from upstream snapshot, or route edits through workflow intervention.'}
                  actions={
                    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                      {!isFinalized && !locked && currentSection && (
                        <Button
                          size="sm"
                          variant="secondary"
                          loading={busy}
                          leftIcon={<RefreshCw size={13} />}
                          onClick={() => void handleRegenerateSection()}
                        >
                          Regenerate Section
                        </Button>
                      )}
                      {!isFinalized && !locked && (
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
                      )}
                    </div>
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

              {currentSection && currentSection.versions && currentSection.versions.length > 0 && (
                <Card>
                  <CardHeader
                    title={
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                        <History size={15} /> Section Revision History ({currentSection.versions.length})
                      </span>
                    }
                  />
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                    {currentSection.versions.map((ver) => (
                      <div
                        key={ver.id}
                        style={{
                          padding: 10,
                          border: '1px solid var(--color-border)',
                          borderRadius: 'var(--radius-sm)',
                          fontSize: 'var(--text-xs)',
                          display: 'flex',
                          justifyContent: 'space-between',
                          gap: 8,
                          flexWrap: 'wrap',
                        }}
                      >
                        <div>
                          <strong>v{ver.version_number}</strong> · {ver.origin}
                          {ver.edited_by ? ` · by ${ver.edited_by}` : ''}
                          {ver.edit_reason ? ` — ${ver.edit_reason}` : ''}
                        </div>
                        <span style={{ color: 'var(--color-text-muted)' }}>
                          {new Date(ver.created_at).toLocaleString()}
                        </span>
                      </div>
                    ))}
                  </div>
                </Card>
              )}
            </div>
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
                      <ul style={{ paddingLeft: 18, marginBottom: 8 }}>
                        {report.latest_validation.warnings.map((w, i) => (
                          <li key={i}>{w}</li>
                        ))}
                      </ul>
                      {!isFinalized && (
                        <label style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontSize: 'var(--text-xs)', fontWeight: 600 }}>
                          <input
                            type="checkbox"
                            checked={acknowledgeWarnings}
                            onChange={(e) => setAcknowledgment(e.target.checked ? {
                              hash: report.reviewed_snapshot_hash,
                              warnings,
                            } : null)}
                          />
                          Acknowledge these scientific warnings during finalization
                        </label>
                      )}
                    </Alert>
                  )}

                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 10 }}>
                    {Object.entries(report.latest_validation.quality_dimensions || {}).map(([name, dim]) => (
                      <div key={name} style={{ padding: 12, border: '1px solid var(--color-border)', borderRadius: 'var(--radius-md)' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                          <strong style={{ fontSize: 'var(--text-xs)', textTransform: 'capitalize' }}>
                            {name.replace(/_/g, ' ')}
                          </strong>
                          <Badge tone={dim.score >= 70 ? 'success' : 'warning'}>
                            {formatZeroToHundredScore(dim.score)}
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
        isOpen={finalApprovalReview !== null}
        onCancel={() => setFinalApprovalReview(null)}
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
