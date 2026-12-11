import React, { useEffect, useState } from 'react';
import {
  FileText,
  CheckCircle2,
  AlertTriangle,
  AlertCircle,
  Play,
  RefreshCw,
  Edit3,
  ShieldCheck,
  Download,
  Layers,
  ListChecks,
  BookOpen,
  Link2,
  Lock,
} from 'lucide-react';
import {
  ReportPrerequisites,
  ResearchReportSummary,
  ResearchReportDetail,
  ReportSection,
  ReportClaim,
  ReportScope,
  ReportDepth,
  CitationStyle,
  ExportFormat,
} from '../types/report';
import {
  getReportPrerequisites,
  listResearchReports,
  createResearchReport,
  getResearchReport,
  updateReportOutline,
  generateCompleteReport,
  regenerateReportSection,
  editReportSection,
  changeReportCitationStyle,
  validateResearchReport,
  finalizeResearchReport,
  exportResearchReport,
} from '../services/api';

interface ReportGenerationViewProps {
  requestId: string;
}

const renderInlineBoldCode = (text: string): React.ReactNode => {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return <strong key={idx} style={{ color: '#f8fafc' }}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return <code key={idx} style={{ background: 'rgba(15,23,42,0.7)', padding: '0.1rem 0.3rem', borderRadius: '0.25rem', fontSize: '0.78rem', color: '#7dd3fc' }}>{part.slice(1, -1)}</code>;
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
};

const FormattedSectionMarkdown: React.FC<{ markdown: string }> = ({ markdown }) => {
  const cleaned = markdown.replace(/<!--[\s\S]*?-->/g, '').trim();
  const lines = cleaned.split(/\r?\n/);
  const blocks: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i].trimEnd();
    if (!line.trim()) {
      i++;
      continue;
    }
    if (line.startsWith('|') && i + 1 < lines.length && lines[i + 1].trim().startsWith('|')) {
      const tableLines: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith('|')) {
        tableLines.push(lines[i].trim());
        i++;
      }
      const rows = tableLines
        .filter((l, idx) => idx !== 1 || !/^\|[\s:-]+\|/.test(l))
        .map((r) => r.slice(1, -1).split('|').map((c) => c.trim()));
      if (rows.length > 0) {
        const [header, ...body] = rows;
        blocks.push(
          <div key={`tbl-${i}`} style={{ overflowX: 'auto', margin: '0.75rem 0', borderRadius: '0.45rem', border: '1px solid rgba(255,255,255,0.1)' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.76rem' }}>
              <thead>
                <tr style={{ background: 'rgba(30,41,59,0.95)' }}>
                  {header.map((h, ci) => (
                    <th key={ci} style={{ padding: '0.45rem 0.6rem', textAlign: 'left', color: '#e2e8f0', borderBottom: '1px solid rgba(255,255,255,0.12)', fontWeight: 700 }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {body.map((row, ri) => (
                  <tr key={ri} style={{ background: ri % 2 === 0 ? 'rgba(15,23,42,0.45)' : 'rgba(30,41,59,0.35)' }}>
                    {row.map((cell, ci) => (
                      <td key={ci} style={{ padding: '0.42rem 0.6rem', color: '#cbd5e1', borderBottom: '1px solid rgba(255,255,255,0.06)', verticalAlign: 'top', wordBreak: 'break-word' }}>
                        {renderInlineBoldCode(cell)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
      }
      continue;
    }
    if (/^#{1,4}\s+/.test(line)) {
      const level = (line.match(/^#+/) || ['##'])[0].length;
      const text = line.replace(/^#+\s+/, '');
      blocks.push(
        <div key={`h-${i}`} style={{ fontSize: level <= 2 ? '0.98rem' : '0.88rem', fontWeight: 800, color: level <= 2 ? '#f8fafc' : '#cbd5e1', marginTop: '0.9rem', marginBottom: '0.4rem' }}>
          {text}
        </div>
      );
      i++;
      continue;
    }
    if (line.startsWith('>')) {
      blocks.push(
        <div key={`bq-${i}`} style={{ borderLeft: '3px solid #38bdf8', padding: '0.45rem 0.75rem', margin: '0.5rem 0', background: 'rgba(56,189,248,0.08)', borderRadius: '0 0.35rem 0.35rem 0', fontSize: '0.8rem', color: '#cbd5e1' }}>
          {renderInlineBoldCode(line.replace(/^>\s*/, ''))}
        </div>
      );
      i++;
      continue;
    }
    if (/^[-*]\s+/.test(line) || /^\d+\.\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && (/^[-*]\s+/.test(lines[i].trim()) || /^\d+\.\s+/.test(lines[i].trim()))) {
        items.push(lines[i].trim().replace(/^([-*]|\d+\.)\s+/, ''));
        i++;
      }
      blocks.push(
        <ul key={`ul-${i}`} style={{ margin: '0.4rem 0 0.65rem', paddingLeft: '1.25rem', color: '#e2e8f0', fontSize: '0.82rem', lineHeight: 1.6 }}>
          {items.map((it, idx) => <li key={idx} style={{ marginBottom: '0.25rem' }}>{renderInlineBoldCode(it)}</li>)}
        </ul>
      );
      continue;
    }
    blocks.push(
      <p key={`p-${i}`} style={{ margin: '0 0 0.65rem', fontSize: '0.83rem', lineHeight: 1.65, color: '#e2e8f0' }}>
        {renderInlineBoldCode(line)}
      </p>
    );
    i++;
  }

  return <div>{blocks}</div>;
};

export const ReportGenerationView: React.FC<ReportGenerationViewProps> = ({ requestId }) => {
  const [prereq, setPrereq] = useState<ReportPrerequisites | null>(null);
  const [reports, setReports] = useState<ResearchReportSummary[]>([]);
  const [activeReport, setActiveReport] = useState<ResearchReportDetail | null>(null);
  const [selectedSectionKey, setSelectedSectionKey] = useState<string>('abstract');
  const [activeTab, setActiveTab] = useState<'outline' | 'editor' | 'traceability' | 'quality' | 'exports'>('editor');

  // Config controls
  const [title, setTitle] = useState<string>('');
  const [scope, setScope] = useState<ReportScope>('complete_report');
  const [depth, setDepth] = useState<ReportDepth>('standard');
  const [citStyle, setCitStyle] = useState<CitationStyle>('APA');
  const [authorsText, setAuthorsText] = useState<string>('');

  // Section editor state
  const [editingSectionId, setEditingSectionId] = useState<string | null>(null);
  const [editDraft, setEditDraft] = useState<string>('');
  const [editReason, setEditReason] = useState<string>('Academic clarity & evidence refinement');
  const [selectedClaim, setSelectedClaim] = useState<ReportClaim | null>(null);

  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [statusNote, setStatusNote] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadWorkspace = async (selectReportId?: string) => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const [pr, reps] = await Promise.all([
        getReportPrerequisites(requestId),
        listResearchReports(requestId),
      ]);
      setPrereq(pr);
      setReports(reps);
      const targetId = selectReportId || (reps.length > 0 ? reps[0].id : undefined);
      if (targetId) {
        const detail = await getResearchReport(targetId);
        setActiveReport(detail);
        if (detail.sections.length > 0 && !detail.sections.some((s) => s.section_key === selectedSectionKey)) {
          setSelectedSectionKey(detail.sections[0].section_key);
        }
      } else {
        setActiveReport(null);
      }
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to load Phase 8 workspace');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadWorkspace();
  }, [requestId]);

  const handleCreateAndGenerate = async (generateNow: boolean) => {
    setIsLoading(true);
    setErrorMsg(null);
    setStatusNote(generateNow ? 'Preparing Phases 1–7 context & generating academic sections...' : 'Creating draft & structured outline...');
    try {
      const created = await createResearchReport(requestId, {
        title: title.trim() || undefined,
        report_scope: scope,
        report_depth: depth,
        citation_style: citStyle,
        author_metadata: authorsText.trim() ? { Authors: authorsText.trim() } : {},
      });
      if (generateNow) {
        const generated = await generateCompleteReport(created.id, { report_scope: scope, report_depth: depth, citation_style: citStyle });
        setActiveReport(generated);
        setActiveTab('editor');
        setStatusNote(`Generated v${generated.report_version} (${generated.sections.length} sections, ${generated.citations.length} verified citations).`);
      } else {
        setActiveReport(created);
        setActiveTab('outline');
        setStatusNote(`Created draft v${created.report_version} outline. Review sections before generating.`);
      }
      const reps = await listResearchReports(requestId);
      setReports(reps);
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to create report');
    } finally {
      setIsLoading(false);
    }
  };

  const handleApproveAndGenerate = async () => {
    if (!activeReport?.outline) return;
    setIsLoading(true);
    setErrorMsg(null);
    try {
      await updateReportOutline(activeReport.id, activeReport.outline.sections_spec, true);
      const generated = await generateCompleteReport(activeReport.id);
      setActiveReport(generated);
      setActiveTab('editor');
      setStatusNote('Outline approved & full report generated cleanly.');
    } catch (e: any) {
      setErrorMsg(e.message || 'Outline generation failed');
    } finally {
      setIsLoading(false);
    }
  };

  const handleToggleOutlineSection = async (sKey: string) => {
    if (!activeReport?.outline) return;
    const nextSpec = activeReport.outline.sections_spec.map((s) =>
      s.section_key === sKey && !s.is_mandatory ? { ...s, included: !s.included } : s
    );
    const updated = await updateReportOutline(activeReport.id, nextSpec, false);
    setActiveReport({ ...activeReport, outline: updated });
  };

  const handleRegenerateSection = async (sKey: string) => {
    if (!activeReport) return;
    setIsLoading(true);
    setErrorMsg(null);
    try {
      await regenerateReportSection(activeReport.id, sKey);
      await loadWorkspace(activeReport.id);
      setStatusNote(`Section '${sKey}' regenerated cleanly with prior versions preserved.`);
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to regenerate section');
    } finally {
      setIsLoading(false);
    }
  };

  const handleSaveEdit = async (sec: ReportSection) => {
    if (!activeReport) return;
    setIsLoading(true);
    setErrorMsg(null);
    try {
      await editReportSection(activeReport.id, sec.id, {
        content_markdown: editDraft,
        edit_reason: editReason,
      });
      setEditingSectionId(null);
      await loadWorkspace(activeReport.id);
      setStatusNote(`Saved manual revision on '${sec.title}' and re-validated citations.`);
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to save section edit');
    } finally {
      setIsLoading(false);
    }
  };

  const handleStyleSwitch = async (nextStyle: CitationStyle) => {
    setCitStyle(nextStyle);
    if (!activeReport) return;
    setIsLoading(true);
    try {
      const updated = await changeReportCitationStyle(activeReport.id, nextStyle);
      setActiveReport(updated);
      setStatusNote(`Switched rendering style to ${nextStyle} without altering evidence links.`);
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to switch citation style');
    } finally {
      setIsLoading(false);
    }
  };

  const handleValidate = async () => {
    if (!activeReport) return;
    setIsLoading(true);
    try {
      await validateResearchReport(activeReport.id);
      await loadWorkspace(activeReport.id);
      setActiveTab('quality');
    } catch (e: any) {
      setErrorMsg(e.message || 'Validation failed');
    } finally {
      setIsLoading(false);
    }
  };

  const handleFinalize = async () => {
    if (!activeReport) return;
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const fin = await finalizeResearchReport(activeReport.id);
      setActiveReport(fin);
      setStatusNote(`Report v${fin.report_version} validated & finalized.`);
    } catch (e: any) {
      setErrorMsg(e.message || 'Cannot finalize report — resolve critical validation issues first.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleExport = async (fmt: ExportFormat) => {
    if (!activeReport) return;
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const exp = await exportResearchReport(activeReport.id, fmt, activeReport.citation_style);
      await loadWorkspace(activeReport.id);
      setActiveTab('exports');
      if (exp.status === 'completed') {
        setStatusNote(`Exported ${exp.file_name} (${Math.round(exp.file_size_bytes / 1024)} KB).`);
      } else {
        setErrorMsg(exp.error_message || 'Export failed gracefully.');
      }
    } catch (e: any) {
      setErrorMsg(e.message || 'Export error');
    } finally {
      setIsLoading(false);
    }
  };

  const currentSection = activeReport?.sections.find((s) => s.section_key === selectedSectionKey) || activeReport?.sections[0] || null;
  const allClaims: ReportClaim[] = activeReport ? activeReport.sections.flatMap((s) => s.claims || []) : [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', color: '#e2e8f0' }}>
      {/* Top Banner */}
      <div style={{
        background: 'linear-gradient(135deg, #0f172a 0%, #1e1b4b 55%, #0f2942 100%)',
        border: '1px solid rgba(56,189,248,0.28)',
        borderRadius: '0.85rem',
        padding: '1.25rem 1.5rem',
      }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: '1rem' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.35rem' }}>
              <FileText size={20} color="#38bdf8" />
              <h2 style={{ margin: 0, fontSize: '1.2rem', fontWeight: 800, color: '#fff' }}>
                Phase 8: Evidence-Traceable Academic Report Generator & Exporter
              </h2>
            </div>
            <p style={{ margin: 0, fontSize: '0.82rem', color: '#94a3b8' }}>
              Assembles verified Phases 1–7 outputs into a versioned academic manuscript with claim provenance, citation checks, 12-dimension quality audits, and PDF/DOCX/Markdown/HTML exports.
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            {activeReport && (
              <>
                <button title="Run Quality Audit" onClick={handleValidate} disabled={isLoading} style={{ background: 'rgba(99,102,241,0.22)', color: '#c7d2fe', border: '1px solid rgba(99,102,241,0.45)', borderRadius: '0.5rem', padding: '0.45rem 0.85rem', fontSize: '0.78rem', fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                  <ShieldCheck size={14} /> Run Quality Audit
                </button>
                <button title="Finalize Report" onClick={handleFinalize} disabled={isLoading} style={{ background: 'rgba(16,185,129,0.22)', color: '#6ee7b7', border: '1px solid rgba(16,185,129,0.45)', borderRadius: '0.5rem', padding: '0.45rem 0.85rem', fontSize: '0.78rem', fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                  <CheckCircle2 size={14} /> Finalize Report
                </button>
              </>
            )}
          </div>
        </div>

        {/* Upstream Prerequisites & Readiness Row */}
        {prereq && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem', marginTop: '1rem' }}>
            {prereq.readiness_status && (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'center', fontSize: '0.74rem' }}>
                <span style={{ background: 'rgba(56,189,248,0.16)', color: '#38bdf8', border: '1px solid rgba(56,189,248,0.4)', borderRadius: '100px', padding: '0.2rem 0.65rem', fontWeight: 700 }}>
                  Readiness: {prereq.readiness_status.replace(/_/g, ' ')}
                </span>
                {prereq.evidence_adequacy_status && (
                  <span style={{ background: 'rgba(168,85,247,0.16)', color: '#d8b4fe', border: '1px solid rgba(168,85,247,0.4)', borderRadius: '100px', padding: '0.2rem 0.65rem', fontWeight: 700 }}>
                    Evidence Adequacy: {prereq.evidence_adequacy_status.replace(/_/g, ' ')}
                  </span>
                )}
                {prereq.single_study_mode && (
                  <span style={{ background: 'rgba(245,158,11,0.16)', color: '#fcd34d', border: '1px solid rgba(245,158,11,0.4)', borderRadius: '100px', padding: '0.2rem 0.65rem', fontWeight: 700 }}>
                    Single-Study Baseline Mode
                  </span>
                )}
              </div>
            )}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(135px, 1fr))', gap: '0.6rem' }}>
              {[
                { label: 'Initial Corpus', val: `${prereq.papers_count} (${prereq.included_papers_count} incl.)` },
                { label: 'CE Audit Papers', val: `${prereq.counterevidence_only_papers_count ?? 0}` },
                { label: 'Evidence Records', val: `${prereq.evidence_records_count}` },
                { label: 'Graph Nodes', val: `${prereq.graph_nodes_count}` },
                { label: 'Canonical Gaps', val: `${prereq.candidate_gaps_count}${prereq.duplicate_gaps_superseded ? ` (-${prereq.duplicate_gaps_superseded} dup)` : ''}` },
                { label: 'Verified Claims', val: `${prereq.claim_assessments_count}` },
                { label: 'Phase 7 Assessments', val: `${prereq.gap_assessments_count}` },
              ].map((kpi) => (
                <div key={kpi.label} style={{ background: 'rgba(15,23,42,0.6)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: '0.5rem', padding: '0.5rem 0.65rem' }}>
                  <div style={{ fontSize: '0.65rem', color: '#94a3b8', textTransform: 'uppercase', letterSpacing: '0.06em' }}>{kpi.label}</div>
                  <div style={{ fontSize: '0.92rem', fontWeight: 700, color: '#f8fafc' }}>{kpi.val}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {prereq && prereq.warnings.length > 0 && (
          <div style={{ marginTop: '0.8rem', background: 'rgba(245,158,11,0.12)', border: '1px solid rgba(245,158,11,0.35)', borderRadius: '0.5rem', padding: '0.6rem 0.85rem', fontSize: '0.77rem', color: '#fcd34d' }}>
            <strong>Upstream Disclosures ({prereq.warnings.length}):</strong> {prereq.warnings.join(' · ')}
          </div>
        )}
      </div>

      {statusNote && (
        <div style={{ background: 'rgba(16,185,129,0.14)', border: '1px solid rgba(16,185,129,0.4)', borderRadius: '0.55rem', padding: '0.65rem 1rem', fontSize: '0.8rem', color: '#6ee7b7', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <CheckCircle2 size={16} /> {statusNote}
        </div>
      )}

      {errorMsg && (
        <div style={{ background: 'rgba(244,63,94,0.15)', border: '1px solid rgba(244,63,94,0.45)', borderRadius: '0.55rem', padding: '0.65rem 1rem', fontSize: '0.8rem', color: '#fda4af', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <AlertCircle size={16} /> {errorMsg}
        </div>
      )}

      {/* Report Configuration + History Bar */}
      <div style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.75rem', padding: '1rem' }}>
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr 1fr 1.5fr', gap: '0.65rem', alignItems: 'end' }}>
          <div>
            <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Custom Report Title (Optional)</label>
            <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Defaults to Research Topic title..." style={{ width: '100%', padding: '0.45rem 0.65rem', background: '#1e293b', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.45rem', color: '#fff', fontSize: '0.8rem' }} />
          </div>
          <div>
            <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Scope</label>
            <select value={scope} onChange={(e) => setScope(e.target.value as ReportScope)} style={{ width: '100%', padding: '0.45rem', background: '#1e293b', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.45rem', color: '#fff', fontSize: '0.78rem' }}>
              <option value="complete_report">Complete Report (17 Sections)</option>
              <option value="literature_review_only">Literature Review Only</option>
              <option value="methodology_only">Methodology Only</option>
              <option value="comparative_analysis_only">Comparative Analysis Only</option>
              <option value="gap_assessment_report">Gap Assessment Report</option>
              <option value="future_directions_only">Future Directions Only</option>
              <option value="executive_summary">Executive Summary</option>
            </select>
          </div>
          <div>
            <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Depth</label>
            <select value={depth} onChange={(e) => setDepth(e.target.value as ReportDepth)} style={{ width: '100%', padding: '0.45rem', background: '#1e293b', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.45rem', color: '#fff', fontSize: '0.78rem' }}>
              <option value="concise">Concise</option>
              <option value="standard">Standard</option>
              <option value="detailed">Detailed</option>
              <option value="comprehensive">Comprehensive</option>
            </select>
          </div>
          <div>
            <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Citation Style</label>
            <select value={citStyle} onChange={(e) => handleStyleSwitch(e.target.value as CitationStyle)} style={{ width: '100%', padding: '0.45rem', background: '#1e293b', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.45rem', color: '#fff', fontSize: '0.78rem' }}>
              <option value="APA">APA 7th</option>
              <option value="IEEE">IEEE</option>
              <option value="Harvard">Harvard</option>
              <option value="Vancouver">Vancouver</option>
            </select>
          </div>
          <div>
            <label style={{ display: 'block', fontSize: '0.7rem', color: '#94a3b8', marginBottom: 4 }}>Author Metadata (User-Provided)</label>
            <input value={authorsText} onChange={(e) => setAuthorsText(e.target.value)} placeholder="Leave blank to avoid fabrication" style={{ width: '100%', padding: '0.45rem 0.65rem', background: '#1e293b', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.45rem', color: '#fff', fontSize: '0.8rem' }} />
          </div>
        </div>

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '0.85rem', flexWrap: 'wrap', gap: '0.6rem' }}>
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            <button title="Draft and inspect the customizable report outline before generating full prose" onClick={() => handleCreateAndGenerate(false)} disabled={isLoading} style={{ background: 'rgba(56,189,248,0.16)', color: '#38bdf8', border: '1px solid rgba(56,189,248,0.4)', borderRadius: '0.45rem', padding: '0.45rem 0.85rem', fontSize: '0.78rem', fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
              <ListChecks size={14} /> 1. Draft Outline First
            </button>
            <button title="Generate a complete 17-section literature review report with verified citations" onClick={() => handleCreateAndGenerate(true)} disabled={isLoading} style={{ background: 'linear-gradient(135deg, #6366f1, #38bdf8)', color: '#fff', border: 'none', borderRadius: '0.45rem', padding: '0.45rem 1rem', fontSize: '0.78rem', fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
              <Play size={14} /> Generate Complete Report
            </button>
          </div>

          {reports.length > 0 && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontSize: '0.75rem' }}>
              <span style={{ color: '#94a3b8' }}>Versions:</span>
              {reports.map((r) => (
                <button title="Load this report version into the workspace"
                  key={r.id}
                  onClick={() => loadWorkspace(r.id)}
                  style={{
                    padding: '0.28rem 0.6rem',
                    borderRadius: '0.4rem',
                    border: activeReport?.id === r.id ? '1px solid #38bdf8' : '1px solid rgba(255,255,255,0.12)',
                    background: activeReport?.id === r.id ? 'rgba(56,189,248,0.2)' : '#1e293b',
                    color: '#e2e8f0',
                    cursor: 'pointer',
                    fontSize: '0.72rem',
                    fontWeight: 600,
                  }}
                >
                  v{r.report_version} · {r.status}{r.is_stale ? ' (STALE)' : ''}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Main Active Report Workspace */}
      {activeReport && (
        <div style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', overflow: 'hidden' }}>
          {/* Status + Navigation Tabs */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.7rem 1rem', background: 'rgba(30,41,59,0.75)', borderBottom: '1px solid rgba(255,255,255,0.08)', flexWrap: 'wrap', gap: '0.5rem' }}>
            <div style={{ display: 'flex', gap: '0.4rem' }}>
              {[
                { id: 'outline', label: 'Outline Editor', icon: ListChecks },
                { id: 'editor', label: `Sections (${activeReport.sections.length})`, icon: BookOpen },
                { id: 'traceability', label: `Evidence Traceability (${allClaims.length})`, icon: Link2 },
                { id: 'quality', label: 'Quality & Citations', icon: ShieldCheck },
                { id: 'exports', label: `Exports (${activeReport.exports.length})`, icon: Download },
              ].map((t) => {
                const Icon = t.icon;
                const active = activeTab === t.id;
                return (
                  <button title="Switch to this tab view"
                    key={t.id}
                    onClick={() => setActiveTab(t.id as any)}
                    style={{
                      display: 'flex', alignItems: 'center', gap: '0.35rem',
                      padding: '0.4rem 0.75rem', borderRadius: '0.45rem',
                      fontSize: '0.76rem', fontWeight: 700, cursor: 'pointer',
                      border: active ? '1px solid #6366f1' : '1px solid transparent',
                      background: active ? 'rgba(99,102,241,0.25)' : 'transparent',
                      color: active ? '#fff' : '#94a3b8',
                    }}
                  >
                    <Icon size={14} /> {t.label}
                  </button>
                );
              })}
            </div>
            <div style={{ fontSize: '0.73rem', color: '#94a3b8', display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
              <span>Stage: <strong style={{ color: '#e2e8f0' }}>{activeReport.generation_stage}</strong></span>
              <span>Status: <strong style={{ color: activeReport.status === 'finalized' ? '#34d399' : '#fbbf24' }}>{activeReport.status}</strong></span>
              {activeReport.is_stale && (
                <span style={{ color: '#fb7185', fontWeight: 700 }}>STALE (Upstream Updated)</span>
              )}
            </div>
          </div>

          {/* Tab 1: Outline */}
          {activeTab === 'outline' && activeReport.outline && (
            <div style={{ padding: '1rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
                <div style={{ fontSize: '0.85rem', fontWeight: 700 }}>
                  Proposed Outline (v{activeReport.outline.version}) {activeReport.outline.is_approved ? '· APPROVED' : '· Pending Review'}
                </div>
                <button title="Approve the report outline and generate all report sections" onClick={handleApproveAndGenerate} disabled={isLoading} style={{ background: '#10b981', color: '#022c22', border: 'none', borderRadius: '0.45rem', padding: '0.4rem 0.9rem', fontSize: '0.76rem', fontWeight: 800, cursor: 'pointer' }}>
                  Approve Outline & Generate All Sections
                </button>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
                {activeReport.outline.sections_spec.map((sp) => (
                  <div key={sp.section_key} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: '#1e293b', borderRadius: '0.5rem', padding: '0.55rem 0.85rem', border: '1px solid rgba(255,255,255,0.06)' }}>
                    <div>
                      <div style={{ fontSize: '0.8rem', fontWeight: 700, color: '#f8fafc' }}>
                        {sp.order_index}. {sp.title} {sp.is_mandatory && <Lock size={11} style={{ display: 'inline', marginLeft: 4, color: '#94a3b8' }} />}
                      </div>
                      <div style={{ fontSize: '0.72rem', color: '#94a3b8' }}>{sp.description}</div>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                      <span style={{
                        fontSize: '0.68rem', padding: '0.15rem 0.45rem', borderRadius: '100px', fontWeight: 700,
                        background: sp.evidence_availability === 'complete' ? 'rgba(16,185,129,0.2)' : sp.evidence_availability === 'partial' ? 'rgba(245,158,11,0.2)' : 'rgba(244,63,94,0.2)',
                        color: sp.evidence_availability === 'complete' ? '#34d399' : sp.evidence_availability === 'partial' ? '#fbbf24' : '#fb7185',
                      }}>
                        {sp.evidence_availability.replace(/_/g, ' ')}
                      </span>
                      <input type="checkbox" checked={sp.included} disabled={sp.is_mandatory} onChange={() => handleToggleOutlineSection(sp.section_key)} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Tab 2: Section Preview & Editor */}
          {activeTab === 'editor' && (
            <div style={{ display: 'grid', gridTemplateColumns: '240px 1fr', minHeight: 480 }}>
              <div style={{ borderRight: '1px solid rgba(255,255,255,0.08)', padding: '0.65rem', display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                {activeReport.sections.map((sec) => (
                  <button title={`Open ${sec.title} for preview or editing`}
                    key={sec.id}
                    onClick={() => { setSelectedSectionKey(sec.section_key); setEditingSectionId(null); }}
                    style={{
                      textAlign: 'left', padding: '0.45rem 0.6rem', borderRadius: '0.4rem', border: 'none', cursor: 'pointer',
                      background: currentSection?.section_key === sec.section_key ? 'rgba(56,189,248,0.2)' : 'transparent',
                      color: currentSection?.section_key === sec.section_key ? '#fff' : '#94a3b8',
                      fontSize: '0.74rem', fontWeight: 600,
                    }}
                  >
                    <div>{sec.title}</div>
                    <div style={{ fontSize: '0.64rem', color: '#64748b' }}>v{sec.current_version_number} · {sec.last_origin}</div>
                  </button>
                ))}
              </div>

              <div style={{ padding: '1rem 1.25rem' }}>
                {currentSection ? (
                  <>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', borderBottom: '1px solid rgba(255,255,255,0.08)', paddingBottom: '0.55rem' }}>
                      <div>
                        <h3 style={{ margin: 0, fontSize: '1rem', color: '#fff' }}>{currentSection.title}</h3>
                        <span style={{ fontSize: '0.7rem', color: '#94a3b8' }}>
                          Version {currentSection.current_version_number} · Origin: {currentSection.last_origin} · Claims Tracked: {currentSection.claims.length}
                        </span>
                      </div>
                      <div style={{ display: 'flex', gap: '0.45rem' }}>
                        <button title="Edit Text" onClick={() => { setEditingSectionId(currentSection.id); setEditDraft(currentSection.content_markdown); }} style={{ background: 'rgba(245,158,11,0.18)', color: '#fbbf24', border: '1px solid rgba(245,158,11,0.4)', borderRadius: '0.4rem', padding: '0.35rem 0.65rem', fontSize: '0.72rem', fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                          <Edit3 size={12} /> Edit Text
                        </button>
                        <button title="Regenerate this report section from verified evidence and citations" onClick={() => handleRegenerateSection(currentSection.section_key)} disabled={isLoading} style={{ background: 'rgba(99,102,241,0.2)', color: '#a5b4fc', border: '1px solid rgba(99,102,241,0.4)', borderRadius: '0.4rem', padding: '0.35rem 0.65rem', fontSize: '0.72rem', fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                          <RefreshCw size={12} /> Regenerate
                        </button>
                      </div>
                    </div>

                    {editingSectionId === currentSection.id ? (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                        <textarea value={editDraft} onChange={(e) => setEditDraft(e.target.value)} rows={14} style={{ width: '100%', background: '#1e293b', color: '#f8fafc', border: '1px solid rgba(56,189,248,0.4)', borderRadius: '0.5rem', padding: '0.75rem', fontFamily: 'JetBrains Mono, monospace', fontSize: '0.78rem' }} />
                        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                          <input value={editReason} onChange={(e) => setEditReason(e.target.value)} placeholder="Edit reason..." style={{ flex: 1, background: '#1e293b', color: '#fff', border: '1px solid rgba(255,255,255,0.12)', borderRadius: '0.4rem', padding: '0.4rem 0.6rem', fontSize: '0.76rem' }} />
                          <button title="Save manual edits as a new immutable section revision" onClick={() => handleSaveEdit(currentSection)} style={{ background: '#10b981', color: '#022c22', border: 'none', borderRadius: '0.4rem', padding: '0.4rem 0.85rem', fontWeight: 800, fontSize: '0.75rem', cursor: 'pointer' }}>Save Revision</button>
                          <button title="Discard edits and exit section edit mode" onClick={() => setEditingSectionId(null)} style={{ background: '#334155', color: '#e2e8f0', border: 'none', borderRadius: '0.4rem', padding: '0.4rem 0.75rem', fontSize: '0.75rem', cursor: 'pointer' }}>Cancel</button>
                        </div>
                      </div>
                    ) : (
                      <FormattedSectionMarkdown markdown={currentSection.rendered_markdown || currentSection.content_markdown} />
                    )}
                  </>
                ) : (
                  <div style={{ color: '#94a3b8', fontSize: '0.85rem' }}>Click "Generate Complete Report" or approve the outline to write sections.</div>
                )}
              </div>
            </div>
          )}

          {/* Tab 3: Claim-Level Evidence Traceability */}
          {activeTab === 'traceability' && (
            <div style={{ padding: '1rem', display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem', maxHeight: 460, overflowY: 'auto' }}>
                {allClaims.map((cl) => (
                  <div
                    key={cl.id}
                    onClick={() => setSelectedClaim(cl)}
                    style={{
                      padding: '0.65rem', borderRadius: '0.5rem', cursor: 'pointer',
                      background: selectedClaim?.id === cl.id ? 'rgba(99,102,241,0.22)' : '#1e293b',
                      border: selectedClaim?.id === cl.id ? '1px solid #818cf8' : '1px solid rgba(255,255,255,0.06)',
                    }}
                  >
                    <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#f8fafc', marginBottom: 4 }}>{cl.claim_text}</div>
                    <div style={{ fontSize: '0.68rem', color: '#94a3b8' }}>
                      Category: {cl.claim_category} · Status: <strong>{cl.verification_status}</strong> · Support: {cl.support_status} · Sources: {cl.source_locations.length}
                    </div>
                  </div>
                ))}
                {allClaims.length === 0 && <div style={{ color: '#94a3b8', fontSize: '0.82rem' }}>No tracked claims available yet.</div>}
              </div>

              <div style={{ background: '#1e293b', borderRadius: '0.6rem', padding: '0.9rem', border: '1px solid rgba(255,255,255,0.08)' }}>
                {selectedClaim ? (
                  <>
                    <h4 style={{ margin: '0 0 0.5rem', fontSize: '0.88rem', color: '#fff' }}>Source Evidence Provenance</h4>
                    <div style={{ fontSize: '0.76rem', color: '#cbd5e1', marginBottom: '0.75rem' }}>{selectedClaim.claim_text}</div>
                    {selectedClaim.source_locations.map((loc, i) => (
                      <div key={i} style={{ background: '#0f172a', borderRadius: '0.45rem', padding: '0.6rem', marginBottom: '0.5rem', border: '1px solid rgba(255,255,255,0.06)' }}>
                        <div style={{ fontSize: '0.75rem', fontWeight: 700, color: '#38bdf8' }}>{loc.paper_title} ({loc.year || 'n.d.'})</div>
                        <div style={{ fontSize: '0.68rem', color: '#94a3b8', marginBottom: 4 }}>
                          DOI: {loc.doi || 'Unavailable'} · Section: {loc.section_heading || 'N/A'} · Page: {loc.page_number ?? 'N/A'}
                        </div>
                        <div style={{ fontSize: '0.73rem', color: '#e2e8f0', fontStyle: 'italic' }}>"{loc.passage}"</div>
                      </div>
                    ))}
                  </>
                ) : (
                  <div style={{ color: '#94a3b8', fontSize: '0.8rem' }}>Select any report claim on the left to inspect source paper passages and page coordinates.</div>
                )}
              </div>
            </div>
          )}

          {/* Tab 4: 12-Dimension Quality & Citation Integrity */}
          {activeTab === 'quality' && activeReport.latest_validation && (
            <div style={{ padding: '1rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem' }}>
                <div>
                  <span style={{ fontSize: '0.9rem', fontWeight: 800, color: activeReport.latest_validation.can_finalize ? '#34d399' : '#fb7185' }}>
                    {activeReport.latest_validation.can_finalize ? 'READY FOR FINALIZATION' : 'FINALIZATION BLOCKED — ISSUES DETECTED'}
                  </span>
                  <div style={{ fontSize: '0.73rem', color: '#94a3b8' }}>
                    12 Transparent Quality Dimensions Preserved Individually · Cited References: {activeReport.citations.length}
                  </div>
                </div>
              </div>

              {activeReport.latest_validation.critical_failures.length > 0 && (
                <div style={{ background: 'rgba(244,63,94,0.15)', border: '1px solid rgba(244,63,94,0.45)', borderRadius: '0.5rem', padding: '0.65rem 0.85rem', marginBottom: '0.75rem', fontSize: '0.76rem', color: '#fda4af' }}>
                  <strong>Critical Failures:</strong> {activeReport.latest_validation.critical_failures.join(' | ')}
                </div>
              )}

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(230px, 1fr))', gap: '0.6rem' }}>
                {Object.entries(activeReport.latest_validation.quality_dimensions).map(([k, d]) => (
                  <div key={k} style={{ background: '#1e293b', borderRadius: '0.5rem', padding: '0.65rem', border: '1px solid rgba(255,255,255,0.06)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.76rem', fontWeight: 700, marginBottom: 4 }}>
                      <span style={{ textTransform: 'capitalize' }}>{k.replace(/_/g, ' ')}</span>
                      <span style={{ color: d.score >= 85 ? '#34d399' : d.score >= 65 ? '#fbbf24' : '#fb7185' }}>{d.score}/100</span>
                    </div>
                    <div style={{ fontSize: '0.69rem', color: '#94a3b8' }}>{d.interpretation}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Tab 5: Multi-Format Exports */}
          {activeTab === 'exports' && (
            <div style={{ padding: '1rem' }}>
              <div style={{ fontSize: '0.74rem', fontWeight: 700, color: '#cbd5e1', marginBottom: '0.45rem' }}>
                Publication Manuscript Exports
              </div>
              <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap', marginBottom: '0.9rem' }}>
                {(['pdf', 'docx', 'markdown', 'html'] as ExportFormat[]).map((fmt) => (
                  <button title={`Export publication manuscript as ${fmt.toUpperCase()}`}
                    key={fmt}
                    onClick={() => handleExport(fmt)}
                    disabled={isLoading}
                    style={{
                      background: 'rgba(56,189,248,0.18)', color: '#38bdf8', border: '1px solid rgba(56,189,248,0.45)',
                      borderRadius: '0.45rem', padding: '0.5rem 0.9rem', fontSize: '0.78rem', fontWeight: 700, cursor: 'pointer',
                      display: 'flex', alignItems: 'center', gap: '0.4rem', textTransform: 'uppercase',
                    }}
                  >
                    <Download size={14} /> Export {fmt}
                  </button>
                ))}
              </div>

              <div style={{ fontSize: '0.74rem', fontWeight: 700, color: '#cbd5e1', marginBottom: '0.45rem' }}>
                Supplementary Evidence Audit & Reproducibility Exports
              </div>
              <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
                {(['audit_pdf', 'audit_markdown', 'audit_json'] as ExportFormat[]).map((fmt) => (
                  <button title={`Export complete supplementary evidence & screening audit (${fmt.replace('audit_', '').toUpperCase()})`}
                    key={fmt}
                    onClick={() => handleExport(fmt)}
                    disabled={isLoading}
                    style={{
                      background: 'rgba(168,85,247,0.16)', color: '#d8b4fe', border: '1px solid rgba(168,85,247,0.4)',
                      borderRadius: '0.45rem', padding: '0.45rem 0.85rem', fontSize: '0.75rem', fontWeight: 700, cursor: 'pointer',
                      display: 'flex', alignItems: 'center', gap: '0.4rem', textTransform: 'uppercase',
                    }}
                  >
                    <Download size={13} /> {fmt.replace('audit_', 'Audit ')}
                  </button>
                ))}
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
                {activeReport.exports.map((ex) => (
                  <div key={ex.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: '#1e293b', borderRadius: '0.5rem', padding: '0.6rem 0.85rem', border: '1px solid rgba(255,255,255,0.07)' }}>
                    <div>
                      <div style={{ fontSize: '0.8rem', fontWeight: 700, color: '#fff' }}>{ex.file_name}</div>
                      <div style={{ fontSize: '0.7rem', color: '#94a3b8' }}>
                        Format: {ex.export_format.toUpperCase()} · Style: {ex.citation_style} · v{ex.report_version} · {(ex.file_size_bytes / 1024).toFixed(1)} KB · Status: {ex.status}
                      </div>
                    </div>
                    {ex.download_url && ex.status === 'completed' && (
                      <a href={ex.download_url} target="_blank" rel="noreferrer" style={{ background: '#10b981', color: '#022c22', textDecoration: 'none', padding: '0.35rem 0.75rem', borderRadius: '0.4rem', fontSize: '0.74rem', fontWeight: 800 }}>
                        Download
                      </a>
                    )}
                  </div>
                ))}
                {activeReport.exports.length === 0 && <div style={{ color: '#94a3b8', fontSize: '0.8rem' }}>Select any export format above to generate and download a formatted report.</div>}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
