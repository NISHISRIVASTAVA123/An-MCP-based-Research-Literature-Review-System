import React, { useState, useEffect } from 'react';
import {
  BarChart3,
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  Compass,
  Layers,
  Award,
  Play,
  RefreshCw,
  ShieldCheck,
  Edit3,
  Flag,
  HelpCircle,
  GitMerge,
  BookOpen,
  ArrowUpDown,
} from 'lucide-react';
import {
  Phase7ResultsSummary,
  ResearchGapAssessment,
  FinalGapClassification,
  CoverageStatus,
} from '../types/gapAssessment';
import { ClaimVerificationReport } from '../types/claimVerification';
import {
  getPhase7Results,
  startRequestGapAssessment,
  startSingleGapAssessment,
  reassessGap,
  getGapRankings,
  reviewGapAssessment,
  getGapVerificationReport,
} from '../services/api';

interface GapAssessmentViewProps {
  requestId: string;
}

const CLASS_STYLE: Record<
  FinalGapClassification,
  { label: string; bg: string; color: string; border: string }
> = {
  strong_research_opportunity: {
    label: 'Strong Research Opportunity',
    bg: 'rgba(16,185,129,0.18)',
    color: '#34d399',
    border: 'rgba(16,185,129,0.45)',
  },
  promising_requires_further_investigation: {
    label: 'Promising · Needs Investigation',
    bg: 'rgba(56,189,248,0.16)',
    color: '#38bdf8',
    border: 'rgba(56,189,248,0.45)',
  },
  partially_addressed_research_gap: {
    label: 'Partially Addressed Gap',
    bg: 'rgba(245,158,11,0.16)',
    color: '#fbbf24',
    border: 'rgba(245,158,11,0.45)',
  },
  insufficiently_supported_research_gap: {
    label: 'Insufficiently Supported',
    bg: 'rgba(148,163,184,0.16)',
    color: '#94a3b8',
    border: 'rgba(148,163,184,0.35)',
  },
  already_addressed_or_substantially_resolved: {
    label: 'Already Addressed / Resolved',
    bg: 'rgba(244,63,94,0.18)',
    color: '#fb7185',
    border: 'rgba(244,63,94,0.45)',
  },
  inconclusive_due_to_insufficient_coverage: {
    label: 'Inconclusive · Insufficient Coverage',
    bg: 'rgba(168,85,247,0.18)',
    color: '#d8b4fe',
    border: 'rgba(168,85,247,0.45)',
  },
};

const COV_STYLE: Record<CoverageStatus, { label: string; color: string }> = {
  high_coverage: { label: 'High Coverage', color: '#34d399' },
  moderate_coverage: { label: 'Moderate Coverage', color: '#38bdf8' },
  low_coverage: { label: 'Low Coverage', color: '#fbbf24' },
  insufficient_coverage: { label: 'Insufficient Coverage', color: '#fb7185' },
  not_assessable: { label: 'Not Assessable', color: '#94a3b8' },
};

export const GapAssessmentView: React.FC<GapAssessmentViewProps> = ({ requestId }) => {
  const [summary, setSummary] = useState<Phase7ResultsSummary | null>(null);
  const [selectedAssessment, setSelectedAssessment] = useState<ResearchGapAssessment | null>(null);
  const [phase6Report, setPhase6Report] = useState<ClaimVerificationReport | null>(null);

  const [activeTab, setActiveTab] = useState<
    'overview' | 'coverage' | 'residual' | 'ranking' | 'directions' | 'review'
  >('overview');
  const [sortDimension, setSortDimension] = useState<string>('composite');

  const [isLoading, setIsLoading] = useState(false);
  const [isRunning, setIsRunning] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  // Human review state
  const [reviewAction, setReviewAction] = useState<string>('confirm');
  const [revisedClass, setRevisedClass] = useState<FinalGapClassification>('strong_research_opportunity');
  const [revisedDesc, setRevisedDesc] = useState<string>('');
  const [reviewComment, setReviewComment] = useState<string>('');

  useEffect(() => {
    loadResults();
  }, [requestId]);

  useEffect(() => {
    if (selectedAssessment) {
      setRevisedClass(selectedAssessment.final_classification);
      setRevisedDesc(selectedAssessment.residual_gap_description);
      loadPhase6Summary(selectedAssessment.candidate_gap_id);
    }
  }, [selectedAssessment]);

  const loadResults = async () => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const data = await getPhase7Results(requestId);
      setSummary(data);
      if (data.assessments.length > 0) {
        setSelectedAssessment((prev) => {
          const match = prev ? data.assessments.find((a) => a.candidate_gap_id === prev.candidate_gap_id) : null;
          return match || data.assessments[0];
        });
      } else {
        setSelectedAssessment(null);
      }
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to load Phase 7 coverage-aware gap assessment.');
    } finally {
      setIsLoading(false);
    }
  };

  const loadPhase6Summary = async (gapId: string) => {
    try {
      const rep = await getGapVerificationReport(gapId);
      setPhase6Report(rep);
    } catch {
      setPhase6Report(null);
    }
  };

  const handleRunAllAssessments = async () => {
    setIsRunning(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const items = await startRequestGapAssessment(requestId, {
        generate_directions: true,
        reassess_coverage: true,
      });
      setStatusMsg(`Completed coverage-aware assessment & prioritization for ${items.length} candidate gap(s).`);
      await loadResults();
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to run coverage-aware gap assessment.');
    } finally {
      setIsRunning(false);
    }
  };

  const handleReassessSelected = async () => {
    if (!selectedAssessment) return;
    setIsRunning(true);
    setErrorMsg(null);
    try {
      const updated = await reassessGap(selectedAssessment.candidate_gap_id);
      setStatusMsg(`Reassessed '${updated.gap_title || updated.candidate_gap_id}' preserving prior history.`);
      await loadResults();
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to reassess candidate gap.');
    } finally {
      setIsRunning(false);
    }
  };

  const handleSortRankings = async (dim: string) => {
    setSortDimension(dim);
    setIsLoading(true);
    try {
      const ranked = await getGapRankings(requestId, dim);
      setSummary((prev) => (prev ? { ...prev, rankings: ranked } : prev));
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to sort rankings.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleSubmitReview = async () => {
    if (!selectedAssessment) return;
    setIsLoading(true);
    setErrorMsg(null);
    try {
      await reviewGapAssessment(selectedAssessment.id, {
        reviewer_id: 'Senior Researcher',
        action: reviewAction,
        revised_classification:
          reviewAction === 'reclassify' || reviewAction === 'reject_unsupported' ? revisedClass : undefined,
        revised_description: reviewAction === 'edit_description' ? revisedDesc : undefined,
        reviewer_comment: reviewComment || `Reviewer action: ${reviewAction}`,
      });
      setReviewComment('');
      setStatusMsg('Review decision saved cleanly. Original automated classification preserved in history.');
      await loadResults();
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to submit review.');
    } finally {
      setIsLoading(false);
    }
  };

  const covAss = selectedAssessment?.coverage_assessment || summary?.request_coverage || null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', color: '#e2e8f0' }}>
      {/* Header Banner */}
      <div
        style={{
          background: 'linear-gradient(135deg, rgba(59,7,100,0.88), rgba(30,27,75,0.95))',
          border: '1px solid rgba(168,85,247,0.35)',
          borderRadius: '0.85rem',
          padding: '1.25rem 1.5rem',
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: '1rem',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <Award size={22} color="#d8b4fe" />
            <h2 style={{ margin: 0, fontSize: '1.25rem', fontWeight: 700, color: '#fff' }}>
              Phase 7: Coverage-Aware Research-Gap Assessment & Prioritization
            </h2>
          </div>
          <p style={{ margin: '0.35rem 0 0', fontSize: '0.84rem', color: 'rgba(255,255,255,0.72)' }}>
            Evaluates 8-dimension literature coverage, integrates Phase 5 counterevidence & Phase 6 claim verdicts, identifies genuine residual opportunities, and applies coverage-gated classifications.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
          <button title="Perform this action"
            onClick={handleRunAllAssessments}
            disabled={isRunning}
            className="btn btn-sm"
            style={{
              background: 'linear-gradient(135deg, #9333ea, #7c3aed)',
              color: '#fff',
              border: 'none',
              padding: '0.55rem 1.05rem',
              fontWeight: 600,
              cursor: isRunning ? 'not-allowed' : 'pointer',
              opacity: isRunning ? 0.65 : 1,
            }}
          >
            {isRunning ? <RefreshCw size={15} className="spin" /> : <Play size={15} />}
            <span>{isRunning ? 'Assessing Coverage & Gaps...' : 'Assess All Gaps & Coverage'}</span>
          </button>

          {selectedAssessment && (
            <button title="Re-run coverage-aware assessment for the selected gap"
              onClick={handleReassessSelected}
              disabled={isRunning}
              className="btn btn-sm"
              style={{
                background: 'rgba(255,255,255,0.1)',
                color: '#e9d5ff',
                border: '1px solid rgba(216,180,254,0.35)',
                padding: '0.55rem 0.9rem',
                fontWeight: 600,
              }}
            >
              <RefreshCw size={14} />
              <span>Reassess Selected Gap</span>
            </button>
          )}
        </div>
      </div>

      {/* Feedback Messages */}
      {errorMsg && (
        <div style={{ background: 'rgba(244,63,94,0.15)', border: '1px solid rgba(244,63,94,0.4)', borderRadius: '0.6rem', padding: '0.75rem 1rem', color: '#fda4af', display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.84rem' }}>
          <AlertCircle size={16} />
          <span>{errorMsg}</span>
        </div>
      )}
      {statusMsg && (
        <div style={{ background: 'rgba(16,185,129,0.15)', border: '1px solid rgba(16,185,129,0.4)', borderRadius: '0.6rem', padding: '0.75rem 1rem', color: '#6ee7b7', display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.84rem' }}>
          <CheckCircle2 size={16} />
          <span>{statusMsg}</span>
        </div>
      )}

      {/* Overview KPI Strip (Honest Assessment Progress) */}
      {summary && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.75rem' }}>
          {[
            { label: 'Candidate Gaps', value: summary.total_candidate_gaps, color: '#e2e8f0' },
            { label: 'Assessed Gaps', value: `${summary.assessed_gaps_count} / ${summary.total_candidate_gaps}`, color: '#38bdf8' },
            { label: 'Strong Opportunities', value: summary.classification_counts.strong_research_opportunity || 0, color: '#34d399' },
            { label: 'Partially Addressed', value: summary.classification_counts.partially_addressed_research_gap || 0, color: '#fbbf24' },
            { label: 'Already Addressed', value: summary.classification_counts.already_addressed_or_substantially_resolved || 0, color: '#fb7185' },
            { label: 'Insufficient Coverage', value: summary.classification_counts.inconclusive_due_to_insufficient_coverage || 0, color: '#d8b4fe' },
            { label: 'Stale / Need Re-run', value: summary.stale_assessments_count, color: summary.stale_assessments_count > 0 ? '#f59e0b' : '#94a3b8' },
          ].map((k) => (
            <div key={k.label} style={{ background: 'rgba(15,23,42,0.85)', border: '1px solid rgba(255,255,255,0.09)', borderRadius: '0.65rem', padding: '0.8rem 1rem' }}>
              <div style={{ fontSize: '0.7rem', color: '#94a3b8', fontWeight: 600 }}>{k.label}</div>
              <div style={{ fontSize: '1.25rem', fontWeight: 800, color: k.color, marginTop: '0.2rem' }}>{k.value}</div>
            </div>
          ))}
        </div>
      )}

      {/* Navigation Tabs */}
      <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
        {[
          { id: 'overview', label: 'Gap Assessments & Scores', icon: BarChart3 },
          { id: 'coverage', label: '8-Dim Literature Coverage', icon: ShieldCheck },
          { id: 'residual', label: 'Residual Gap Refinement', icon: GitMerge },
          { id: 'ranking', label: `Opportunity Ranking (${summary?.rankings.length || 0})`, icon: ArrowUpDown },
          { id: 'directions', label: 'Research Directions', icon: Compass },
          { id: 'review', label: 'Human Review & History', icon: Edit3 },
        ].map((t) => {
          const Icon = t.icon;
          const active = activeTab === t.id;
          return (
            <button title="Switch to this tab view"
              key={t.id}
              onClick={() => setActiveTab(t.id as any)}
              className="btn btn-sm"
              style={{
                background: active ? 'rgba(168,85,247,0.24)' : 'rgba(15,23,42,0.8)',
                color: active ? '#e9d5ff' : '#cbd5e1',
                border: active ? '1px solid rgba(192,132,252,0.55)' : '1px solid rgba(255,255,255,0.1)',
                padding: '0.45rem 0.85rem',
                fontWeight: 600,
              }}
            >
              <Icon size={14} />
              <span>{t.label}</span>
            </button>
          );
        })}
      </div>

      {/* Main Split Workspace */}
      <div style={{ display: 'grid', gridTemplateColumns: '310px 1fr', gap: '1.25rem', alignItems: 'start' }}>
        {/* Left Sidebar: Assessed Gap Selector */}
        <div style={{ background: 'rgba(15,23,42,0.88)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.75rem', padding: '1rem' }}>
          <h3 style={{ margin: '0 0 0.75rem', fontSize: '0.9rem', fontWeight: 700, color: '#cbd5e1', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <Layers size={16} color="#d8b4fe" />
            <span>Assessed Candidate Gaps</span>
          </h3>

          {isLoading && <div style={{ fontSize: '0.78rem', color: '#d8b4fe', marginBottom: '0.5rem' }}>Loading...</div>}

          {!summary || summary.assessments.length === 0 ? (
            <div style={{ fontSize: '0.82rem', color: '#94a3b8', padding: '0.75rem 0' }}>
              No Phase 7 assessments yet. Click <b>Assess All Gaps & Coverage</b> above to analyze candidate gaps across Phases 1–6.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
              {summary.assessments.map((a) => {
                const active = selectedAssessment?.id === a.id;
                const badge = CLASS_STYLE[a.final_classification] || CLASS_STYLE.inconclusive_due_to_insufficient_coverage;
                return (
                  <button title="Select this candidate gap to inspect its detailed breakdown"
                    key={a.id}
                    onClick={() => setSelectedAssessment(a)}
                    style={{
                      textAlign: 'left',
                      background: active ? 'rgba(168,85,247,0.16)' : 'rgba(30,41,59,0.55)',
                      border: active ? '1px solid rgba(192,132,252,0.6)' : '1px solid rgba(255,255,255,0.08)',
                      borderRadius: '0.6rem',
                      padding: '0.75rem',
                      cursor: 'pointer',
                      color: '#e2e8f0',
                    }}
                  >
                    <div style={{ fontSize: '0.82rem', fontWeight: 700, color: '#f8fafc', marginBottom: '0.3rem' }}>
                      {a.gap_title || a.candidate_gap_id}
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap' }}>
                      <span style={{ fontSize: '0.67rem', fontWeight: 700, background: badge.bg, color: badge.color, border: `1px solid ${badge.border}`, padding: '0.12rem 0.45rem', borderRadius: '999px' }}>
                        {badge.label}
                      </span>
                      {a.is_stale && (
                        <span style={{ fontSize: '0.66rem', color: '#fbbf24', fontWeight: 700 }}>STALE</span>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
          )}

          {/* Embedded Phase 6 Verification Summary Card */}
          {phase6Report && (
            <div style={{ marginTop: '1rem', paddingTop: '0.9rem', borderTop: '1px solid rgba(255,255,255,0.08)' }}>
              <div style={{ fontSize: '0.73rem', fontWeight: 700, color: '#22d3ee', marginBottom: '0.35rem' }}>
                Phase 6 Claim Verification Input
              </div>
              <div style={{ fontSize: '0.74rem', color: '#cbd5e1', lineHeight: 1.45 }}>
                Total Claims: <b>{phase6Report.total_claims}</b> ({phase6Report.supported_claims} sup, {phase6Report.contradicted_claims} con, {phase6Report.partially_supported_claims} part, {phase6Report.qualified_claims} qual, {phase6Report.conflicting_evidence_claims} confl, {phase6Report.insufficient_evidence_claims} insuff)
              </div>
            </div>
          )}
        </div>

        {/* Right Detail Area */}
        <div style={{ background: 'rgba(15,23,42,0.9)', border: '1px solid rgba(168,85,247,0.28)', borderRadius: '0.75rem', padding: '1.25rem' }}>
          {!selectedAssessment && activeTab !== 'ranking' && activeTab !== 'coverage' ? (
            <div style={{ textAlign: 'center', padding: '2rem', color: '#94a3b8', fontSize: '0.88rem' }}>
              Select or run a candidate gap assessment to inspect multidimensional scores, literature coverage, residual gap refinement, and research directions.
            </div>
          ) : (
            <>
              {/* Staleness Warning */}
              {selectedAssessment?.is_stale && (
                <div style={{ background: 'rgba(245,158,11,0.14)', border: '1px solid rgba(245,158,11,0.45)', borderRadius: '0.5rem', padding: '0.65rem 0.9rem', color: '#fde68a', fontSize: '0.8rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.75rem' }}>
                  <span>
                    <AlertTriangle size={15} style={{ verticalAlign: 'middle', marginRight: 6 }} />
                    <b>Upstream Data Changed:</b> {selectedAssessment.stale_reason}
                  </span>
                  <button title="Re-run coverage-aware assessment for the selected gap" onClick={handleReassessSelected} className="btn btn-sm" style={{ background: '#d97706', color: '#fff', border: 'none', padding: '0.3rem 0.65rem' }}>
                    Reassess Now
                  </button>
                </div>
              )}

              {/* TAB 1: Overview & 7-Dim Scoring */}
              {activeTab === 'overview' && selectedAssessment && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                  <div style={{ borderBottom: '1px solid rgba(255,255,255,0.1)', paddingBottom: '0.9rem' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '0.5rem' }}>
                      <div>
                        <div style={{ fontSize: '0.72rem', fontWeight: 700, color: '#d8b4fe', textTransform: 'uppercase' }}>Final Gap Classification</div>
                        <h3 style={{ margin: '0.2rem 0', fontSize: '1.1rem', color: '#fff' }}>{selectedAssessment.gap_title}</h3>
                      </div>
                      <span style={{
                        fontSize: '0.78rem', fontWeight: 700,
                        background: CLASS_STYLE[selectedAssessment.final_classification]?.bg,
                        color: CLASS_STYLE[selectedAssessment.final_classification]?.color,
                        border: `1px solid ${CLASS_STYLE[selectedAssessment.final_classification]?.border}`,
                        padding: '0.3rem 0.75rem', borderRadius: '999px',
                      }}>
                        {CLASS_STYLE[selectedAssessment.final_classification]?.label}
                      </span>
                    </div>

                    <p style={{ fontSize: '0.85rem', color: '#e2e8f0', lineHeight: 1.5, margin: '0.6rem 0' }}>
                      {selectedAssessment.assessment_explanation}
                    </p>
                    <div style={{ fontSize: '0.74rem', color: '#94a3b8' }}>
                      Classification Confidence: <b>{Math.round(selectedAssessment.classification_confidence * 100)}%</b> ·
                      Composite Decision-Support Indicator: <b>{selectedAssessment.composite_decision_indicator ?? 'N/A'}</b> ·
                      Original Automated: <b>{selectedAssessment.original_automated_classification}</b>
                      {selectedAssessment.coverage_gate_applied && <> · Gate Applied: <code style={{ color: '#fbbf24' }}>{selectedAssessment.coverage_gate_applied}</code></>}
                    </div>
                  </div>

                  {/* Evidence, Counterevidence & Claim Integration Summaries */}
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.75rem' }}>
                    <div style={{ background: 'rgba(30,41,59,0.6)', padding: '0.8rem', borderRadius: '0.55rem', borderLeft: '3px solid #10b981' }}>
                      <div style={{ fontSize: '0.74rem', fontWeight: 700, color: '#34d399', marginBottom: '0.25rem' }}>Evidence Support</div>
                      <div style={{ fontSize: '0.78rem', color: '#cbd5e1' }}>{selectedAssessment.evidence_support_summary}</div>
                    </div>
                    <div style={{ background: 'rgba(30,41,59,0.6)', padding: '0.8rem', borderRadius: '0.55rem', borderLeft: '3px solid #f43f5e' }}>
                      <div style={{ fontSize: '0.74rem', fontWeight: 700, color: '#fb7185', marginBottom: '0.25rem' }}>Counterevidence Impact</div>
                      <div style={{ fontSize: '0.78rem', color: '#cbd5e1' }}>{selectedAssessment.counterevidence_summary}</div>
                    </div>
                    <div style={{ background: 'rgba(30,41,59,0.6)', padding: '0.8rem', borderRadius: '0.55rem', borderLeft: '3px solid #38bdf8' }}>
                      <div style={{ fontSize: '0.74rem', fontWeight: 700, color: '#38bdf8', marginBottom: '0.25rem' }}>Phase 6 Claim Consistency</div>
                      <div style={{ fontSize: '0.78rem', color: '#cbd5e1' }}>{selectedAssessment.claim_consistency_summary}</div>
                    </div>
                  </div>

                  {/* 7 Assessment Dimensions */}
                  <div>
                    <h4 style={{ margin: '0 0 0.65rem', fontSize: '0.9rem', color: '#fff' }}>Transparent 7-Dimension Scoring Breakdown</h4>
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '0.65rem' }}>
                      {selectedAssessment.dimensions.map((d) => (
                        <div key={d.id} style={{ background: 'rgba(30,41,59,0.55)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: '0.55rem', padding: '0.75rem' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem' }}>
                            <span style={{ fontSize: '0.8rem', fontWeight: 700, color: '#f8fafc', textTransform: 'capitalize' }}>
                              {d.dimension_name.replace(/_/g, ' ')}
                            </span>
                            <span style={{ fontSize: '0.85rem', fontWeight: 800, color: d.dimension_score == null ? '#94a3b8' : d.dimension_score >= 65 ? '#34d399' : d.dimension_score >= 40 ? '#fbbf24' : '#fb7185' }}>
                              {d.dimension_score !== null && d.dimension_score !== undefined ? `${d.dimension_score}/100` : 'Not Assessable'}
                            </span>
                          </div>
                          {d.dimension_score !== null && d.dimension_score !== undefined && (
                            <div style={{ width: '100%', height: 6, background: 'rgba(255,255,255,0.08)', borderRadius: 3, marginBottom: '0.45rem', overflow: 'hidden' }}>
                              <div style={{ width: `${d.dimension_score}%`, height: '100%', background: d.dimension_score >= 65 ? '#10b981' : d.dimension_score >= 40 ? '#f59e0b' : '#f43f5e' }} />
                            </div>
                          )}
                          <div style={{ fontSize: '0.75rem', color: '#cbd5e1', lineHeight: 1.4 }}>{d.explanation}</div>
                          <div style={{ fontSize: '0.68rem', color: '#94a3b8', marginTop: '0.25rem' }}>Rule: <code>{d.calculation_rule}</code></div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {/* TAB 2: 8-Dimension Literature Coverage Dashboard */}
              {activeTab === 'coverage' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                  {!covAss ? (
                    <div style={{ color: '#94a3b8', fontSize: '0.86rem' }}>No literature coverage assessment available yet.</div>
                  ) : (
                    <>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', borderBottom: '1px solid rgba(255,255,255,0.1)', paddingBottom: '0.85rem' }}>
                        <div>
                          <div style={{ fontSize: '0.74rem', color: '#94a3b8', fontWeight: 700, textTransform: 'uppercase' }}>
                            Literature Coverage Completeness vs Confidence
                          </div>
                          <div style={{ fontSize: '1.1rem', fontWeight: 700, color: COV_STYLE[covAss.coverage_status]?.color || '#fff' }}>
                            {COV_STYLE[covAss.coverage_status]?.label} · Score: {covAss.overall_coverage_score ?? 'Not Assessable'}/100
                          </div>
                        </div>
                        <div style={{ textAlign: 'right', fontSize: '0.78rem', color: '#cbd5e1' }}>
                          <div>Coverage Confidence: <b>{covAss.coverage_confidence_label.toUpperCase()} ({Math.round(covAss.coverage_confidence * 100)}%)</b></div>
                          <div style={{ color: '#94a3b8' }}>Assessable: {covAss.assessable_dimensions_count}/8 · Missing: {covAss.missing_dimensions_count}</div>
                        </div>
                      </div>

                      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(290px, 1fr))', gap: '0.75rem' }}>
                        {covAss.dimensions.map((d) => {
                          const st = COV_STYLE[d.dimension_status] || COV_STYLE.not_assessable;
                          return (
                            <div key={d.id} style={{ background: 'rgba(30,41,59,0.58)', border: '1px solid rgba(255,255,255,0.08)', borderRadius: '0.55rem', padding: '0.85rem' }}>
                              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.3rem' }}>
                                <span style={{ fontSize: '0.82rem', fontWeight: 700, color: '#fff', textTransform: 'capitalize' }}>
                                  {d.dimension_name.replace(/_/g, ' ')}
                                </span>
                                <span style={{ fontSize: '0.76rem', fontWeight: 700, color: st.color }}>
                                  {d.dimension_score !== null && d.dimension_score !== undefined ? `${d.dimension_score}/100` : st.label}
                                </span>
                              </div>
                              <div style={{ fontSize: '0.76rem', color: '#cbd5e1', lineHeight: 1.4 }}>{d.explanation}</div>
                              <div style={{ fontSize: '0.7rem', color: '#94a3b8', marginTop: '0.35rem' }}>
                                Source: {d.data_source} · Conf: <b>{d.confidence_level}</b>
                              </div>
                              {d.missing_information.length > 0 && (
                                <div style={{ fontSize: '0.7rem', color: '#fbbf24', marginTop: '0.25rem' }}>
                                  Missing: {d.missing_information.join(' | ')}
                                </div>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    </>
                  )}
                </div>
              )}

              {/* TAB 3: Residual Gap Identification (Side-by-Side Comparison) */}
              {activeTab === 'residual' && selectedAssessment?.residual_gap && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.85rem' }}>
                    <div style={{ background: 'rgba(30,41,59,0.65)', padding: '0.9rem', borderRadius: '0.6rem', borderLeft: '3px solid #94a3b8' }}>
                      <div style={{ fontSize: '0.74rem', fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase', marginBottom: '0.3rem' }}>
                        Original Phase 4 Gap (Preserved Intact)
                      </div>
                      <div style={{ fontSize: '0.84rem', color: '#e2e8f0', lineHeight: 1.5 }}>
                        {selectedAssessment.residual_gap.original_gap_description}
                      </div>
                    </div>

                    <div style={{ background: 'rgba(88,28,135,0.22)', padding: '0.9rem', borderRadius: '0.6rem', borderLeft: '3px solid #d8b4fe' }}>
                      <div style={{ fontSize: '0.74rem', fontWeight: 700, color: '#d8b4fe', textTransform: 'uppercase', marginBottom: '0.3rem' }}>
                        Refined Residual Research Opportunity (v{selectedAssessment.residual_gap.version})
                      </div>
                      <div style={{ fontSize: '0.84rem', color: '#fff', lineHeight: 1.5 }}>
                        {selectedAssessment.residual_gap.refined_gap_description}
                      </div>
                    </div>
                  </div>

                  <div style={{ fontSize: '0.8rem', color: '#cbd5e1', background: 'rgba(30,41,59,0.5)', padding: '0.75rem', borderRadius: '0.5rem' }}>
                    <b>Refinement Justification:</b> {selectedAssessment.residual_gap.refinement_justification}
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.85rem' }}>
                    <div style={{ background: 'rgba(15,23,42,0.7)', padding: '0.85rem', borderRadius: '0.5rem', border: '1px solid rgba(244,63,94,0.25)' }}>
                      <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#fb7185', marginBottom: '0.4rem' }}>
                        Already Addressed / Contradicted Components ({selectedAssessment.residual_gap.addressed_components.length})
                      </div>
                      {selectedAssessment.residual_gap.addressed_components.length === 0 ? (
                        <div style={{ fontSize: '0.75rem', color: '#94a3b8' }}>None identified in retrieved counterevidence.</div>
                      ) : (
                        selectedAssessment.residual_gap.addressed_components.map((ac, idx) => (
                          <div key={idx} style={{ fontSize: '0.76rem', color: '#e2e8f0', marginBottom: '0.3rem' }}>• {ac}</div>
                        ))
                      )}
                    </div>

                    <div style={{ background: 'rgba(15,23,42,0.7)', padding: '0.85rem', borderRadius: '0.5rem', border: '1px solid rgba(16,185,129,0.25)' }}>
                      <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#34d399', marginBottom: '0.4rem' }}>
                        Remaining Unexplored Components ({selectedAssessment.residual_gap.remaining_unexplored_components.length})
                      </div>
                      {selectedAssessment.residual_gap.remaining_unexplored_components.map((rc, idx) => (
                        <div key={idx} style={{ fontSize: '0.76rem', color: '#e2e8f0', marginBottom: '0.3rem' }}>• {rc}</div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {/* TAB 4: Research Opportunity Ranking */}
              {activeTab === 'ranking' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
                    <h4 style={{ margin: 0, fontSize: '0.95rem', color: '#fff' }}>Prioritized Research Opportunities</h4>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontSize: '0.78rem' }}>
                      <span style={{ color: '#94a3b8' }}>Sort Dimension:</span>
                      <select
                        value={sortDimension}
                        onChange={(e) => handleSortRankings(e.target.value)}
                        style={{ padding: '0.35rem 0.6rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.2)', borderRadius: '0.4rem' }}
                      >
                        <option value="composite">Composite + Decision Gates</option>
                        <option value="research_significance">Research Significance</option>
                        <option value="novelty_potential">Residual Novelty Potential</option>
                        <option value="research_feasibility">Research Feasibility</option>
                        <option value="evidence_support">Evidence Support</option>
                        <option value="literature_coverage">Literature Coverage</option>
                        <option value="counterevidence_resistance">Counterevidence Resistance</option>
                      </select>
                    </div>
                  </div>

                  {!summary || summary.rankings.length === 0 ? (
                    <div style={{ color: '#94a3b8', fontSize: '0.84rem' }}>No ranked gaps yet. Assess all gaps first.</div>
                  ) : (
                    summary.rankings.map((rk) => {
                      const badge = CLASS_STYLE[rk.final_classification] || CLASS_STYLE.inconclusive_due_to_insufficient_coverage;
                      return (
                        <div key={rk.id} style={{ background: 'rgba(30,41,59,0.6)', border: '1px solid rgba(255,255,255,0.09)', borderRadius: '0.6rem', padding: '0.9rem' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '0.75rem', marginBottom: '0.4rem' }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                              <span style={{ width: 28, height: 28, borderRadius: '50%', background: 'rgba(168,85,247,0.25)', color: '#e9d5ff', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 800, fontSize: '0.8rem' }}>
                                #{rk.ranking_position}
                              </span>
                              <div>
                                <div style={{ fontSize: '0.9rem', fontWeight: 700, color: '#fff' }}>{rk.gap_title}</div>
                                <span style={{ fontSize: '0.68rem', fontWeight: 700, color: badge.color }}>{badge.label}</span>
                              </div>
                            </div>
                            <div style={{ fontSize: '1.05rem', fontWeight: 800, color: '#38bdf8' }}>{rk.ranking_score}</div>
                          </div>
                          <div style={{ fontSize: '0.77rem', color: '#cbd5e1', marginBottom: '0.3rem' }}>{rk.ranking_explanation}</div>
                          <div style={{ fontSize: '0.72rem', color: '#94a3b8' }}>
                            +{rk.supporting_evidence_count} supporting claim links · -{rk.contradicting_evidence_count} contradicting claim links
                          </div>
                        </div>
                      );
                    })
                  )}
                </div>
              )}

              {/* TAB 5: Grounded Research Direction Recommendations */}
              {activeTab === 'directions' && selectedAssessment?.recommendation && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
                  <div style={{ background: 'rgba(30,41,59,0.65)', padding: '0.9rem', borderRadius: '0.55rem' }}>
                    <div style={{ fontSize: '0.73rem', fontWeight: 700, color: '#d8b4fe', textTransform: 'uppercase' }}>Refined Research Problem</div>
                    <div style={{ fontSize: '0.88rem', color: '#fff', fontWeight: 600, marginTop: '0.25rem' }}>{selectedAssessment.recommendation.research_problem}</div>
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                    <div style={{ background: 'rgba(30,41,59,0.55)', padding: '0.85rem', borderRadius: '0.55rem' }}>
                      <div style={{ fontSize: '0.74rem', fontWeight: 700, color: '#34d399', marginBottom: '0.25rem' }}>Proposed Methodology & Techniques</div>
                      <div style={{ fontSize: '0.8rem', color: '#e2e8f0' }}>{selectedAssessment.recommendation.proposed_methodology}</div>
                      <div style={{ fontSize: '0.74rem', color: '#94a3b8', marginTop: '0.35rem' }}>
                        Observed Methods: {selectedAssessment.recommendation.potential_techniques.join(', ') || 'None in graph'}
                      </div>
                    </div>
                    <div style={{ background: 'rgba(30,41,59,0.55)', padding: '0.85rem', borderRadius: '0.55rem' }}>
                      <div style={{ fontSize: '0.74rem', fontWeight: 700, color: '#38bdf8', marginBottom: '0.25rem' }}>Evaluation & Grounded Datasets</div>
                      <div style={{ fontSize: '0.8rem', color: '#e2e8f0' }}>{selectedAssessment.recommendation.evaluation_strategy}</div>
                      <div style={{ fontSize: '0.74rem', color: '#94a3b8', marginTop: '0.35rem' }}>
                        Observed Datasets: {selectedAssessment.recommendation.potential_datasets.join(', ') || 'No explicit datasets in corpus'}
                      </div>
                    </div>
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                    <div style={{ background: 'rgba(15,23,42,0.7)', padding: '0.8rem', borderRadius: '0.5rem', border: '1px solid rgba(16,185,129,0.25)' }}>
                      <div style={{ fontSize: '0.74rem', fontWeight: 700, color: '#34d399', marginBottom: '0.35rem' }}>Evidence-Supported Grounding</div>
                      {selectedAssessment.recommendation.evidence_supported_points.map((pt, i) => (
                        <div key={i} style={{ fontSize: '0.76rem', color: '#cbd5e1', marginBottom: '0.2rem' }}>• {pt}</div>
                      ))}
                    </div>
                    <div style={{ background: 'rgba(15,23,42,0.7)', padding: '0.8rem', borderRadius: '0.5rem', border: '1px solid rgba(168,85,247,0.25)' }}>
                      <div style={{ fontSize: '0.74rem', fontWeight: 700, color: '#d8b4fe', marginBottom: '0.35rem' }}>Model-Generated Suggestions (Require Validation)</div>
                      {selectedAssessment.recommendation.model_generated_suggestions.map((sg, i) => (
                        <div key={i} style={{ fontSize: '0.76rem', color: '#cbd5e1', marginBottom: '0.2rem' }}>• {sg}</div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {/* TAB 6: Human Review & Assessment History */}
              {activeTab === 'review' && selectedAssessment && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                  <div style={{ background: 'rgba(30,41,59,0.65)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.6rem', padding: '1rem' }}>
                    <h4 style={{ margin: '0 0 0.75rem', fontSize: '0.9rem', color: '#fff', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                      <Edit3 size={15} color="#d8b4fe" />
                      <span>Human-in-the-Loop Gap Classification Review</span>
                    </h4>

                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginBottom: '0.75rem' }}>
                      <div>
                        <label style={{ display: 'block', fontSize: '0.74rem', color: '#94a3b8', marginBottom: '0.25rem' }}>Review Action</label>
                        <select value={reviewAction} onChange={(e) => setReviewAction(e.target.value)} style={{ width: '100%', padding: '0.45rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.18)', borderRadius: '0.4rem' }}>
                          <option value="confirm">Confirm Classification</option>
                          <option value="reclassify">Reclassify Final Gap Status</option>
                          <option value="edit_description">Refine Residual Gap Description</option>
                          <option value="approve_refined_gap">Approve Refined Research Gap</option>
                          <option value="flag_for_investigation">Flag for Further Investigation</option>
                          <option value="request_reassessment">Request Reassessment (Mark Stale)</option>
                          <option value="reject_unsupported">Reject Unsupported Gap</option>
                        </select>
                      </div>

                      {(reviewAction === 'reclassify' || reviewAction === 'reject_unsupported') && (
                        <div>
                          <label style={{ display: 'block', fontSize: '0.74rem', color: '#94a3b8', marginBottom: '0.25rem' }}>Revised Classification</label>
                          <select value={revisedClass} onChange={(e) => setRevisedClass(e.target.value as FinalGapClassification)} style={{ width: '100%', padding: '0.45rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.18)', borderRadius: '0.4rem' }}>
                            <option value="strong_research_opportunity">Strong Research Opportunity</option>
                            <option value="promising_requires_further_investigation">Promising · Requires Further Investigation</option>
                            <option value="partially_addressed_research_gap">Partially Addressed Research Gap</option>
                            <option value="insufficiently_supported_research_gap">Insufficiently Supported Research Gap</option>
                            <option value="already_addressed_or_substantially_resolved">Already Addressed / Resolved</option>
                            <option value="inconclusive_due_to_insufficient_coverage">Inconclusive · Insufficient Coverage</option>
                          </select>
                        </div>
                      )}
                    </div>

                    {reviewAction === 'edit_description' && (
                      <div style={{ marginBottom: '0.75rem' }}>
                        <label style={{ display: 'block', fontSize: '0.74rem', color: '#94a3b8', marginBottom: '0.25rem' }}>Refined Residual Gap Description</label>
                        <textarea value={revisedDesc} onChange={(e) => setRevisedDesc(e.target.value)} rows={3} style={{ width: '100%', padding: '0.45rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.18)', borderRadius: '0.4rem' }} />
                      </div>
                    )}

                    <div style={{ marginBottom: '0.75rem' }}>
                      <label style={{ display: 'block', fontSize: '0.74rem', color: '#94a3b8', marginBottom: '0.25rem' }}>Reviewer Justification</label>
                      <textarea value={reviewComment} onChange={(e) => setReviewComment(e.target.value)} rows={2} placeholder="Document rationale for classification adjustment or refinement..." style={{ width: '100%', padding: '0.45rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.18)', borderRadius: '0.4rem' }} />
                    </div>

                    <button title="Save human gap-assessment review while preserving automated scores" onClick={handleSubmitReview} disabled={isLoading} className="btn btn-sm" style={{ background: '#9333ea', color: '#fff', border: 'none', padding: '0.45rem 0.95rem', fontWeight: 600 }}>
                      <Flag size={14} />
                      <span>Save Review (Preserve Automated Original)</span>
                    </button>
                  </div>

                  <div>
                    <div style={{ fontSize: '0.82rem', fontWeight: 700, color: '#cbd5e1', marginBottom: '0.45rem' }}>
                      Human Audit Log ({selectedAssessment.reviews.length})
                    </div>
                    {selectedAssessment.reviews.length === 0 ? (
                      <div style={{ fontSize: '0.78rem', color: '#94a3b8' }}>No human reviews recorded yet. Automated original: <b>{selectedAssessment.original_automated_classification}</b>.</div>
                    ) : (
                      selectedAssessment.reviews.map((rv) => (
                        <div key={rv.id} style={{ fontSize: '0.78rem', background: 'rgba(15,23,42,0.7)', padding: '0.65rem 0.85rem', borderRadius: '0.45rem', marginBottom: '0.4rem', border: '1px solid rgba(255,255,255,0.08)' }}>
                          <div><b>[{rv.reviewer_id}]</b> {rv.action} ({rv.original_classification} → {rv.revised_classification})</div>
                          <div style={{ color: '#94a3b8', marginTop: '0.15rem' }}>{rv.reviewer_comment}</div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};
