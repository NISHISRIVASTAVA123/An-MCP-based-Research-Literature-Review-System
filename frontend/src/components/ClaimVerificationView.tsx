import React, { useState, useEffect, useMemo } from 'react';
import {
  CheckCircle2,
  XCircle,
  AlertTriangle,
  HelpCircle,
  Scale,
  ShieldCheck,
  GitBranch,
  FileSearch,
  Play,
  Edit3,
  RefreshCw,
  BookOpen,
  Layers,
  Filter,
  History,
  Flag,
  ChevronRight,
  AlertCircle,
} from 'lucide-react';
import { CandidateResearchGap } from '../types/synthesis';
import {
  ClaimWithVerification,
  ClaimSubgraph,
  ClaimVerificationReport,
  ClaimVerificationRun,
  VerificationOutcome,
  ClaimEvidenceRelationship,
} from '../types/claimVerification';
import {
  getSynthesisRuns,
  getCandidateGaps,
  getGapClaims,
  startGapClaimVerification,
  startRequestClaimVerification,
  getClaimVerificationRuns,
  getClaimEvidenceSubgraph,
  getGapVerificationReport,
  reassessClaim,
  reviewClaimAssessment,
  reviewClaimEvidenceRelationship,
} from '../services/api';

interface ClaimVerificationViewProps {
  requestId: string;
}

const OUTCOME_BADGE: Record<
  VerificationOutcome,
  { label: string; bg: string; color: string; border: string }
> = {
  supported: {
    label: 'Supported',
    bg: 'rgba(16,185,129,0.16)',
    color: '#34d399',
    border: 'rgba(16,185,129,0.4)',
  },
  contradicted: {
    label: 'Contradicted',
    bg: 'rgba(244,63,94,0.16)',
    color: '#fb7185',
    border: 'rgba(244,63,94,0.4)',
  },
  partially_supported: {
    label: 'Partially Supported',
    bg: 'rgba(245,158,11,0.16)',
    color: '#fbbf24',
    border: 'rgba(245,158,11,0.4)',
  },
  qualified: {
    label: 'Qualified',
    bg: 'rgba(56,189,248,0.16)',
    color: '#38bdf8',
    border: 'rgba(56,189,248,0.4)',
  },
  conflicting_evidence: {
    label: 'Conflicting Evidence',
    bg: 'rgba(168,85,247,0.18)',
    color: '#c084fc',
    border: 'rgba(168,85,247,0.45)',
  },
  insufficient_evidence: {
    label: 'Insufficient Evidence',
    bg: 'rgba(148,163,184,0.16)',
    color: '#94a3b8',
    border: 'rgba(148,163,184,0.35)',
  },
};

const LEVEL_BADGE: Record<string, { label: string; color: string }> = {
  level_1_fulltext_verified: { label: 'L1 · Full-Text Verified', color: '#34d399' },
  level_2_fulltext_unverified: { label: 'L2 · Full-Text Unverified', color: '#38bdf8' },
  level_3_abstract_supported: { label: 'L3 · Abstract Supported', color: '#fbbf24' },
  level_4_metadata_only: { label: 'L4 · Metadata Only', color: '#94a3b8' },
  level_5_model_inference: { label: 'L5 · Model Inference', color: '#f87171' },
};

const EDGE_COLOR: Record<string, string> = {
  SUPPORTS: '#10b981',
  PARTIALLY_SUPPORTS: '#34d399',
  CONTRADICTS: '#f43f5e',
  PARTIALLY_CONTRADICTS: '#fb7185',
  QUALIFIES: '#38bdf8',
  RELATED_TO: '#94a3b8',
  REPORTS_LIMITATION: '#f59e0b',
  HAS_EVIDENCE: '#6366f1',
  USES_METHOD: '#8b5cf6',
  USES_DATASET: '#eab308',
};

export const ClaimVerificationView: React.FC<ClaimVerificationViewProps> = ({ requestId }) => {
  const [gaps, setGaps] = useState<CandidateResearchGap[]>([]);
  const [selectedGap, setSelectedGap] = useState<CandidateResearchGap | null>(null);
  const [claims, setClaims] = useState<ClaimWithVerification[]>([]);
  const [selectedClaim, setSelectedClaim] = useState<ClaimWithVerification | null>(null);
  const [gapReport, setGapReport] = useState<ClaimVerificationReport | null>(null);
  const [runs, setRuns] = useState<ClaimVerificationRun[]>([]);
  const [subgraph, setSubgraph] = useState<ClaimSubgraph | null>(null);

  const [activeTab, setActiveTab] = useState<'evidence' | 'subgraph' | 'contradictions' | 'history'>('evidence');
  const [graphRelFilter, setGraphRelFilter] = useState<string>('ALL');

  const [isLoading, setIsLoading] = useState(false);
  const [isVerifying, setIsVerifying] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  // Human review form state
  const [reviewOutcome, setReviewOutcome] = useState<VerificationOutcome>('supported');
  const [reviewAction, setReviewAction] = useState<string>('confirm');
  const [reviewComment, setReviewComment] = useState<string>('');
  const [editClaimText, setEditClaimText] = useState<string>('');

  useEffect(() => {
    loadInitial();
  }, [requestId]);

  useEffect(() => {
    if (selectedGap) {
      loadGapVerificationState(selectedGap.id);
    }
  }, [selectedGap]);

  useEffect(() => {
    if (selectedClaim) {
      setEditClaimText(selectedClaim.claim.claim_text);
      if (selectedClaim.current_assessment) {
        setReviewOutcome(selectedClaim.current_assessment.verification_outcome);
      }
      loadSubgraph(selectedClaim.claim.id);
    }
  }, [selectedClaim]);

  const loadInitial = async () => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const [synthRuns, vRuns] = await Promise.all([
        getSynthesisRuns(requestId),
        getClaimVerificationRuns(requestId),
      ]);
      setRuns(vRuns);
      if (synthRuns.length > 0) {
        const candidateGaps = await getCandidateGaps(requestId, synthRuns[0].id);
        setGaps(candidateGaps);
        if (candidateGaps.length > 0) {
          setSelectedGap(candidateGaps[0]);
        }
      }
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to load candidate gaps for verification.');
    } finally {
      setIsLoading(false);
    }
  };

  const loadGapVerificationState = async (gapId: string) => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const [gapClaims, report] = await Promise.all([
        getGapClaims(gapId),
        getGapVerificationReport(gapId),
      ]);
      setClaims(gapClaims);
      setGapReport(report);
      if (gapClaims.length > 0) {
        setSelectedClaim((prev) => {
          const match = prev ? gapClaims.find((c) => c.claim.id === prev.claim.id) : null;
          return match || gapClaims[0];
        });
      } else {
        setSelectedClaim(null);
        setSubgraph(null);
      }
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to fetch claims for gap.');
    } finally {
      setIsLoading(false);
    }
  };

  const loadSubgraph = async (claimId: string) => {
    try {
      const sg = await getClaimEvidenceSubgraph(claimId);
      setSubgraph(sg);
    } catch {
      setSubgraph(null);
    }
  };

  const handleVerifySelectedGap = async () => {
    if (!selectedGap) return;
    setIsVerifying(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const run = await startGapClaimVerification(selectedGap.id, { max_traversal_depth: 2 });
      setStatusMsg(
        `Verification run #${run.run_number} completed: ${run.total_claims_verified} claim(s) verified, ${run.contradictions_detected} contradiction pair(s) analyzed.`
      );
      await loadGapVerificationState(selectedGap.id);
      const updatedRuns = await getClaimVerificationRuns(requestId);
      setRuns(updatedRuns);
    } catch (e: any) {
      setErrorMsg(e.message || 'Gap claim verification failed.');
    } finally {
      setIsVerifying(false);
    }
  };

  const handleVerifyAllGaps = async () => {
    setIsVerifying(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const run = await startRequestClaimVerification(requestId, { max_traversal_depth: 2 });
      setStatusMsg(
        `Full request verification run #${run.run_number} completed across ${run.total_gaps_processed} gap(s) and ${run.total_claims_verified} claim(s).`
      );
      if (selectedGap) await loadGapVerificationState(selectedGap.id);
      const updatedRuns = await getClaimVerificationRuns(requestId);
      setRuns(updatedRuns);
    } catch (e: any) {
      setErrorMsg(e.message || 'Request claim verification failed.');
    } finally {
      setIsVerifying(false);
    }
  };

  const handleSubmitReview = async () => {
    if (!selectedClaim?.current_assessment) return;
    setIsLoading(true);
    setErrorMsg(null);
    try {
      await reviewClaimAssessment(selectedClaim.current_assessment.id, {
        reviewer_id: 'Senior Researcher',
        action: reviewAction,
        revised_outcome: reviewAction === 'override_outcome' ? reviewOutcome : undefined,
        reviewer_comment: reviewComment || `Human action: ${reviewAction}`,
        revised_claim_text: reviewAction === 'edit_claim' ? editClaimText : undefined,
      });
      if (reviewAction === 'edit_claim' && editClaimText.trim()) {
        await reassessClaim(selectedClaim.claim.id, { revised_claim_text: editClaimText.trim() });
      }
      setReviewComment('');
      setStatusMsg('Human verification decision saved. Original automated outcome preserved in audit history.');
      if (selectedGap) await loadGapVerificationState(selectedGap.id);
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to save human review.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleRejectRelationship = async (rel: ClaimEvidenceRelationship) => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      await reviewClaimEvidenceRelationship(rel.id, {
        reviewer_id: 'Senior Researcher',
        reject: !rel.is_rejected_by_reviewer,
        reviewer_notes: rel.is_rejected_by_reviewer
          ? 'Restored by human reviewer'
          : 'Rejected by human reviewer due to mismatch',
      });
      if (selectedClaim) {
        await reassessClaim(selectedClaim.claim.id);
      }
      if (selectedGap) await loadGapVerificationState(selectedGap.id);
      setStatusMsg(
        rel.is_rejected_by_reviewer
          ? 'Evidence link restored and claim reassessed.'
          : 'Evidence link rejected and claim reassessed.'
      );
    } catch (e: any) {
      setErrorMsg(e.message || 'Failed to update evidence link.');
    } finally {
      setIsLoading(false);
    }
  };

  // Layout SVG subgraph coordinates cleanly in concentric rings around claim
  const subgraphLayout = useMemo(() => {
    if (!subgraph || subgraph.nodes.length === 0) return { positioned: [], filteredEdges: [] };
    const filteredEdges =
      graphRelFilter === 'ALL'
        ? subgraph.edges
        : subgraph.edges.filter((e) => e.relationship_type === graphRelFilter);

    const visibleNodeIds = new Set<string>();
    const claimNode = subgraph.nodes.find((n) => n.node_type === 'RESEARCH_CLAIM');
    if (claimNode) visibleNodeIds.add(claimNode.id);
    filteredEdges.forEach((e) => {
      visibleNodeIds.add(e.source_node_id);
      visibleNodeIds.add(e.target_node_id);
    });

    const cx = 360;
    const cy = 190;
    const activeNodes = subgraph.nodes.filter((n) => visibleNodeIds.has(n.id));
    const others = activeNodes.filter((n) => n.node_type !== 'RESEARCH_CLAIM');

    const positioned = activeNodes.map((n) => {
      if (n.node_type === 'RESEARCH_CLAIM') {
        return { ...n, x: cx, y: cy };
      }
      const idx = others.findIndex((o) => o.id === n.id);
      const angle = (2 * Math.PI * idx) / Math.max(others.length, 1);
      const radius = n.node_type === 'EVIDENCE_PASSAGE' ? 120 : 195;
      return {
        ...n,
        x: cx + Math.cos(angle) * radius * 1.35,
        y: cy + Math.sin(angle) * radius * 0.78,
      };
    });

    return { positioned, filteredEdges };
  }, [subgraph, graphRelFilter]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', color: '#e2e8f0' }}>
      {/* Top Action Header */}
      <div
        style={{
          background: 'linear-gradient(135deg, rgba(8,51,68,0.85), rgba(30,27,75,0.92))',
          border: '1px solid rgba(34,211,238,0.28)',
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
            <Scale size={22} color="#22d3ee" />
            <h2 style={{ margin: 0, fontSize: '1.25rem', fontWeight: 700, color: '#fff' }}>
              Phase 6: Evidence-Graph-Based Claim Verification
            </h2>
          </div>
          <p style={{ margin: '0.35rem 0 0', fontSize: '0.84rem', color: 'rgba(255,255,255,0.68)' }}>
            Decomposes candidate research gaps into atomic verifiable assertions, traverses Phase 3 graph & Phase 5 counterevidence, analyzes cross-paper contradictions, and preserves source-level provenance.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap' }}>
          <button title="Decompose and verify atomic claims for the selected gap against the evidence graph"
            onClick={handleVerifySelectedGap}
            disabled={!selectedGap || isVerifying}
            className="btn btn-sm"
            style={{
              background: 'linear-gradient(135deg, #0891b2, #06b6d4)',
              color: '#fff',
              border: 'none',
              padding: '0.55rem 1rem',
              fontWeight: 600,
              cursor: !selectedGap || isVerifying ? 'not-allowed' : 'pointer',
              opacity: !selectedGap || isVerifying ? 0.6 : 1,
            }}
          >
            {isVerifying ? <RefreshCw size={15} className="spin" /> : <Play size={15} />}
            <span>{isVerifying ? 'Verifying Claims...' : 'Verify Selected Gap Claims'}</span>
          </button>

          <button title="Verify atomic claims for all candidate gaps against the evidence graph"
            onClick={handleVerifyAllGaps}
            disabled={gaps.length === 0 || isVerifying}
            className="btn btn-sm"
            style={{
              background: 'rgba(99,102,241,0.28)',
              color: '#c7d2fe',
              border: '1px solid rgba(129,140,248,0.45)',
              padding: '0.55rem 1rem',
              fontWeight: 600,
            }}
          >
            <ShieldCheck size={15} />
            <span>Verify All Gaps ({gaps.length})</span>
          </button>
        </div>
      </div>

      {/* Feedback Alerts */}
      {errorMsg && (
        <div
          style={{
            background: 'rgba(244,63,94,0.14)',
            border: '1px solid rgba(244,63,94,0.4)',
            borderRadius: '0.6rem',
            padding: '0.75rem 1rem',
            color: '#fda4af',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            fontSize: '0.85rem',
          }}
        >
          <AlertCircle size={16} />
          <span>{errorMsg}</span>
        </div>
      )}
      {statusMsg && (
        <div
          style={{
            background: 'rgba(16,185,129,0.14)',
            border: '1px solid rgba(16,185,129,0.4)',
            borderRadius: '0.6rem',
            padding: '0.75rem 1rem',
            color: '#6ee7b7',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            fontSize: '0.85rem',
          }}
        >
          <CheckCircle2 size={16} />
          <span>{statusMsg}</span>
        </div>
      )}

      {/* Main Split Workspace */}
      <div style={{ display: 'grid', gridTemplateColumns: '320px 1fr', gap: '1.25rem', alignItems: 'start' }}>
        {/* Left Column: Candidate Gap Selector & Run Summary */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div
            style={{
              background: 'rgba(15,23,42,0.85)',
              border: '1px solid rgba(255,255,255,0.1)',
              borderRadius: '0.75rem',
              padding: '1rem',
            }}
          >
            <h3 style={{ margin: '0 0 0.75rem', fontSize: '0.9rem', fontWeight: 700, color: '#cbd5e1', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
              <Layers size={16} color="#22d3ee" />
              <span>Candidate Research Gaps ({gaps.length})</span>
            </h3>

            {gaps.length === 0 ? (
              <div style={{ fontSize: '0.82rem', color: '#94a3b8', padding: '0.75rem 0' }}>
                No candidate research gaps available yet. Run Phase 4 Literature Synthesis first.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
                {gaps.map((g) => {
                  const active = selectedGap?.id === g.id;
                  return (
                    <button title="Select this candidate gap to inspect its detailed breakdown"
                      key={g.id}
                      onClick={() => setSelectedGap(g)}
                      style={{
                        textAlign: 'left',
                        background: active ? 'rgba(6,182,212,0.16)' : 'rgba(30,41,59,0.55)',
                        border: active ? '1px solid rgba(34,211,238,0.55)' : '1px solid rgba(255,255,255,0.08)',
                        borderRadius: '0.6rem',
                        padding: '0.7rem 0.85rem',
                        cursor: 'pointer',
                        color: '#e2e8f0',
                      }}
                    >
                      <div style={{ fontSize: '0.83rem', fontWeight: 600, color: active ? '#22d3ee' : '#f8fafc', marginBottom: '0.25rem' }}>
                        {g.title}
                      </div>
                      <div style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'flex', justifyContent: 'space-between' }}>
                        <span>{g.category.replace(/_/g, ' ')}</span>
                        <span>{g.supporting_paper_ids?.length || 0} base papers</span>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          {/* Gap Verification Summary Report Card (Pre-Phase 7 Factual Summary) */}
          {gapReport && (
            <div
              style={{
                background: 'rgba(15,23,42,0.85)',
                border: '1px solid rgba(34,211,238,0.25)',
                borderRadius: '0.75rem',
                padding: '1rem',
              }}
            >
              <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#22d3ee', textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: '0.5rem' }}>
                Gap Claim Verification Report
              </div>
              <p style={{ fontSize: '0.8rem', color: '#cbd5e1', lineHeight: 1.5, margin: '0 0 0.75rem' }}>
                {gapReport.summary}
              </p>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.4rem', fontSize: '0.75rem' }}>
                <div style={{ background: 'rgba(16,185,129,0.12)', padding: '0.35rem 0.5rem', borderRadius: '0.35rem', color: '#34d399' }}>
                  Supported: <b>{gapReport.supported_claims}</b>
                </div>
                <div style={{ background: 'rgba(244,63,94,0.12)', padding: '0.35rem 0.5rem', borderRadius: '0.35rem', color: '#fb7185' }}>
                  Contradicted: <b>{gapReport.contradicted_claims}</b>
                </div>
                <div style={{ background: 'rgba(168,85,247,0.12)', padding: '0.35rem 0.5rem', borderRadius: '0.35rem', color: '#c084fc' }}>
                  Conflicting: <b>{gapReport.conflicting_evidence_claims}</b>
                </div>
                <div style={{ background: 'rgba(56,189,248,0.12)', padding: '0.35rem 0.5rem', borderRadius: '0.35rem', color: '#38bdf8' }}>
                  Qualified: <b>{gapReport.qualified_claims}</b>
                </div>
                <div style={{ background: 'rgba(245,158,11,0.12)', padding: '0.35rem 0.5rem', borderRadius: '0.35rem', color: '#fbbf24' }}>
                  Partial: <b>{gapReport.partially_supported_claims}</b>
                </div>
                <div style={{ background: 'rgba(148,163,184,0.12)', padding: '0.35rem 0.5rem', borderRadius: '0.35rem', color: '#94a3b8' }}>
                  Insufficient: <b>{gapReport.insufficient_evidence_claims}</b>
                </div>
              </div>
              {gapReport.limitations.length > 0 && (
                <div style={{ marginTop: '0.65rem', fontSize: '0.72rem', color: '#94a3b8' }}>
                  <b>Limitations:</b> {gapReport.limitations.join('; ')}
                </div>
              )}
            </div>
          )}

          {/* Recent Runs */}
          {runs.length > 0 && (
            <div
              style={{
                background: 'rgba(15,23,42,0.85)',
                border: '1px solid rgba(255,255,255,0.08)',
                borderRadius: '0.75rem',
                padding: '0.9rem 1rem',
              }}
            >
              <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#94a3b8', marginBottom: '0.5rem' }}>
                Verification Runs ({runs.length})
              </div>
              {runs.slice(0, 4).map((r) => (
                <div key={r.id} style={{ fontSize: '0.74rem', color: '#cbd5e1', padding: '0.3rem 0', borderBottom: '1px solid rgba(255,255,255,0.06)', display: 'flex', justifyContent: 'space-between' }}>
                  <span>Run #{r.run_number} · {r.total_claims_verified} claims</span>
                  <span style={{ color: r.status === 'completed' ? '#34d399' : '#fbbf24' }}>{r.status}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right Column: Atomic Claims Dashboard + Deep Inspection */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.1rem' }}>
          {/* Claims List */}
          <div
            style={{
              background: 'rgba(15,23,42,0.85)',
              border: '1px solid rgba(255,255,255,0.1)',
              borderRadius: '0.75rem',
              padding: '1.1rem',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem' }}>
              <h3 style={{ margin: 0, fontSize: '0.98rem', fontWeight: 700, color: '#fff' }}>
                Decomposed Atomic Claims ({claims.length})
              </h3>
              {isLoading && <span style={{ fontSize: '0.78rem', color: '#22d3ee' }}>Refreshing...</span>}
            </div>

            {claims.length === 0 ? (
              <div style={{ padding: '1.25rem', textAlign: 'center', color: '#94a3b8', fontSize: '0.85rem', background: 'rgba(30,41,59,0.4)', borderRadius: '0.5rem' }}>
                No atomic claims verified for this gap yet. Click <b>Verify Selected Gap Claims</b> above to decompose and verify claims across the evidence graph.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                {claims.map((bundle) => {
                  const { claim, current_assessment: ass } = bundle;
                  const isSel = selectedClaim?.claim.id === claim.id;
                  const badge = ass ? OUTCOME_BADGE[ass.verification_outcome] : OUTCOME_BADGE.insufficient_evidence;
                  const level = ass ? LEVEL_BADGE[ass.highest_evidence_level] : LEVEL_BADGE.level_4_metadata_only;

                  return (
                    <div
                      key={claim.id}
                      onClick={() => setSelectedClaim(bundle)}
                      style={{
                        background: isSel ? 'rgba(30,58,138,0.35)' : 'rgba(30,41,59,0.55)',
                        border: isSel ? '1px solid rgba(56,189,248,0.65)' : '1px solid rgba(255,255,255,0.08)',
                        borderRadius: '0.65rem',
                        padding: '0.85rem 1rem',
                        cursor: 'pointer',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '0.75rem' }}>
                        <div style={{ flex: 1 }}>
                          <div style={{ display: 'flex', gap: '0.45rem', alignItems: 'center', flexWrap: 'wrap', marginBottom: '0.35rem' }}>
                            <span style={{ fontSize: '0.68rem', fontWeight: 700, background: 'rgba(99,102,241,0.2)', color: '#a5b4fc', padding: '0.15rem 0.5rem', borderRadius: '999px' }}>
                              #{claim.order_index} · {claim.claim_type.replace(/_/g, ' ')}
                            </span>
                            {level && (
                              <span style={{ fontSize: '0.68rem', fontWeight: 600, color: level.color }}>
                                {level.label}
                              </span>
                            )}
                            {ass?.human_review_status && ass.human_review_status !== 'pending_review' && (
                              <span style={{ fontSize: '0.68rem', fontWeight: 700, background: 'rgba(16,185,129,0.18)', color: '#6ee7b7', padding: '0.12rem 0.45rem', borderRadius: '999px' }}>
                                Human: {ass.human_review_status}
                              </span>
                            )}
                          </div>
                          <div style={{ fontSize: '0.9rem', fontWeight: 600, color: '#f8fafc', lineHeight: 1.4 }}>
                            {claim.claim_text}
                          </div>
                        </div>

                        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: '0.35rem', flexShrink: 0 }}>
                          <span
                            style={{
                              fontSize: '0.72rem',
                              fontWeight: 700,
                              background: badge.bg,
                              color: badge.color,
                              border: `1px solid ${badge.border}`,
                              padding: '0.2rem 0.6rem',
                              borderRadius: '999px',
                            }}
                          >
                            {badge.label}
                          </span>
                          {ass && (
                            <div style={{ fontSize: '0.7rem', color: '#94a3b8' }}>
                              +{ass.supporting_evidence_count} sup · -{ass.contradicting_evidence_count} con · ~{ass.qualifying_evidence_count} qual
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Selected Claim Detailed Inspection Workspace */}
          {selectedClaim && (
            <div
              style={{
                background: 'rgba(15,23,42,0.9)',
                border: '1px solid rgba(56,189,248,0.28)',
                borderRadius: '0.75rem',
                padding: '1.25rem',
              }}
            >
              {/* Claim Header & Verdict Explanation */}
              <div style={{ borderBottom: '1px solid rgba(255,255,255,0.1)', paddingBottom: '1rem', marginBottom: '1rem' }}>
                <div style={{ fontSize: '0.74rem', color: '#38bdf8', fontWeight: 700, textTransform: 'uppercase', marginBottom: '0.25rem' }}>
                  Claim Verification Inspection (v{selectedClaim.claim.version})
                </div>
                <h4 style={{ margin: '0 0 0.4rem', fontSize: '1.05rem', color: '#fff' }}>
                  {selectedClaim.claim.claim_text}
                </h4>
                <div style={{ fontSize: '0.75rem', color: '#94a3b8', marginBottom: '0.6rem' }}>
                  <b>Normalized:</b> <code>{selectedClaim.claim.normalized_claim}</code> · <b>Domain:</b> {selectedClaim.claim.research_domain}
                </div>

                {selectedClaim.current_assessment && (
                  <div
                    style={{
                      background: 'rgba(30,41,59,0.75)',
                      borderLeft: `4px solid ${OUTCOME_BADGE[selectedClaim.current_assessment.verification_outcome]?.color || '#38bdf8'}`,
                      padding: '0.75rem 1rem',
                      borderRadius: '0.4rem',
                      fontSize: '0.84rem',
                      color: '#e2e8f0',
                      lineHeight: 1.5,
                    }}
                  >
                    <div>
                      <b>Verdict Explanation ({selectedClaim.current_assessment.evidence_strength.toUpperCase()} strength):</b>{' '}
                      {selectedClaim.current_assessment.explanation}
                    </div>
                    <div style={{ marginTop: '0.35rem', fontSize: '0.75rem', color: '#94a3b8' }}>
                      Original Automated Outcome: <b>{selectedClaim.current_assessment.original_automated_outcome}</b> ·
                      Traversal: <code>{selectedClaim.current_assessment.traversal_strategy}</code> ·
                      Model: <code>{selectedClaim.current_assessment.model_version}</code>
                    </div>
                  </div>
                )}
              </div>

              {/* Sub-Navigation Tabs */}
              <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1rem', flexWrap: 'wrap' }}>
                {[
                  { id: 'evidence', label: `Evidence & Passages (${selectedClaim.evidence_relationships.length})`, icon: FileSearch },
                  { id: 'subgraph', label: 'Evidence Subgraph', icon: GitBranch },
                  { id: 'contradictions', label: `Contradictions (${selectedClaim.contradictions.length})`, icon: AlertTriangle },
                  { id: 'history', label: `Human Review & History (${selectedClaim.assessment_history.length})`, icon: History },
                ].map((t) => {
                  const Icon = t.icon;
                  const active = activeTab === t.id;
                  return (
                    <button title="Switch to this tab view"
                      key={t.id}
                      onClick={() => setActiveTab(t.id as any)}
                      className="btn btn-sm"
                      style={{
                        background: active ? 'rgba(6,182,212,0.22)' : 'rgba(30,41,59,0.6)',
                        color: active ? '#22d3ee' : '#cbd5e1',
                        border: active ? '1px solid rgba(34,211,238,0.5)' : '1px solid rgba(255,255,255,0.1)',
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

              {/* TAB 1: Evidence & Passages */}
              {activeTab === 'evidence' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                  {selectedClaim.evidence_relationships.length === 0 ? (
                    <div style={{ color: '#94a3b8', fontSize: '0.84rem' }}>No graph or corpus evidence items matched this claim.</div>
                  ) : (
                    selectedClaim.evidence_relationships.map((rel) => {
                      const lvl = LEVEL_BADGE[rel.evidence_level] || LEVEL_BADGE.level_4_metadata_only;
                      return (
                        <div
                          key={rel.id}
                          style={{
                            background: rel.is_rejected_by_reviewer ? 'rgba(127,29,29,0.18)' : 'rgba(30,41,59,0.6)',
                            border: '1px solid rgba(255,255,255,0.09)',
                            borderRadius: '0.6rem',
                            padding: '0.9rem',
                            opacity: rel.is_rejected_by_reviewer ? 0.65 : 1,
                          }}
                        >
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '0.75rem', marginBottom: '0.45rem' }}>
                            <div>
                              <div style={{ fontSize: '0.88rem', fontWeight: 700, color: '#f8fafc' }}>
                                {rel.paper_title} ({rel.paper_year || 'n.d.'})
                              </div>
                              <div style={{ fontSize: '0.73rem', color: '#94a3b8', marginTop: '0.15rem' }}>
                                Edge: <code>{rel.graph_relationship_type}</code> · Class: <b>{rel.evidence_classification}</b> · Strength: <b>{rel.evidence_strength}</b> ·{' '}
                                <span style={{ color: lvl.color, fontWeight: 600 }}>{lvl.label}</span>
                                {rel.paper_doi && <> · DOI: <code>{rel.paper_doi}</code></>}
                              </div>
                            </div>

                            <button title="Reject or accept this evidence relationship link"
                              onClick={() => handleRejectRelationship(rel)}
                              className="btn btn-sm"
                              style={{
                                background: rel.is_rejected_by_reviewer ? 'rgba(16,185,129,0.2)' : 'rgba(244,63,94,0.15)',
                                color: rel.is_rejected_by_reviewer ? '#6ee7b7' : '#fda4af',
                                border: '1px solid rgba(255,255,255,0.12)',
                                fontSize: '0.72rem',
                                padding: '0.3rem 0.6rem',
                              }}
                            >
                              {rel.is_rejected_by_reviewer ? 'Restore Evidence' : 'Reject Mismatch'}
                            </button>
                          </div>

                          {/* Exact Source Quote strictly separated from interpretation */}
                          {rel.source_quotation ? (
                            <blockquote
                              style={{
                                margin: '0.45rem 0',
                                padding: '0.55rem 0.85rem',
                                borderLeft: '3px solid #22d3ee',
                                background: 'rgba(15,23,42,0.7)',
                                borderRadius: '0 0.35rem 0.35rem 0',
                                fontSize: '0.82rem',
                                color: '#e2e8f0',
                                fontStyle: 'italic',
                              }}
                            >
                              "{rel.source_quotation}"
                              <div style={{ fontSize: '0.7rem', color: '#94a3b8', fontStyle: 'normal', marginTop: '0.25rem' }}>
                                Section: {rel.section_heading || 'Not reported'} · Page: {rel.page_number ?? 'Not reported'} · Extraction: {rel.extraction_method || 'graph'}
                              </div>
                            </blockquote>
                          ) : (
                            <div style={{ fontSize: '0.76rem', color: '#94a3b8', margin: '0.35rem 0' }}>
                              <i>No verbatim passage quote available (Summary: {rel.evidence_summary})</i>
                            </div>
                          )}

                          <div style={{ fontSize: '0.77rem', color: '#cbd5e1', marginTop: '0.35rem' }}>
                            <b>Strength Basis:</b> {rel.strength_explanation}
                          </div>
                          {rel.model_interpretation && (
                            <div style={{ fontSize: '0.77rem', color: '#a5b4fc', marginTop: '0.2rem' }}>
                              <b>Model Interpretation:</b> {rel.model_interpretation} (Confidence: {Math.round(rel.model_confidence * 100)}%)
                            </div>
                          )}
                        </div>
                      );
                    })
                  )}
                </div>
              )}

              {/* TAB 2: Claim-Specific Evidence Subgraph */}
              {activeTab === 'subgraph' && (
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                    <div style={{ fontSize: '0.8rem', color: '#cbd5e1', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                      <Filter size={14} color="#22d3ee" />
                      <span>Filter Relationships:</span>
                    </div>
                    <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                      {['ALL', 'SUPPORTS', 'CONTRADICTS', 'QUALIFIES', 'PARTIALLY_SUPPORTS', 'PARTIALLY_CONTRADICTS', 'RELATED_TO', 'HAS_EVIDENCE'].map((rt) => (
                        <button title="Filter displayed items by this category"
                          key={rt}
                          onClick={() => setGraphRelFilter(rt)}
                          style={{
                            padding: '0.25rem 0.55rem',
                            borderRadius: '999px',
                            fontSize: '0.7rem',
                            fontWeight: 600,
                            border: '1px solid rgba(255,255,255,0.14)',
                            background: graphRelFilter === rt ? '#0891b2' : 'rgba(30,41,59,0.7)',
                            color: '#fff',
                            cursor: 'pointer',
                          }}
                        >
                          {rt}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div style={{ background: '#090e1a', borderRadius: '0.6rem', border: '1px solid rgba(255,255,255,0.08)', overflow: 'hidden' }}>
                    <svg viewBox="0 0 720 380" style={{ width: '100%', height: 360 }}>
                      {subgraphLayout.filteredEdges.map((edge) => {
                        const src = subgraphLayout.positioned.find((n) => n.id === edge.source_node_id);
                        const tgt = subgraphLayout.positioned.find((n) => n.id === edge.target_node_id);
                        if (!src || !tgt) return null;
                        const col = EDGE_COLOR[edge.relationship_type] || '#64748b';
                        return (
                          <g key={edge.id}>
                            <line
                              x1={src.x}
                              y1={src.y}
                              x2={tgt.x}
                              y2={tgt.y}
                              stroke={col}
                              strokeWidth={edge.is_rejected ? 1 : 2}
                              strokeDasharray={edge.is_rejected ? '4 4' : undefined}
                              opacity={edge.is_rejected ? 0.35 : 0.85}
                            />
                            <text
                              x={(src.x + tgt.x) / 2}
                              y={(src.y + tgt.y) / 2 - 4}
                              fill={col}
                              fontSize="9"
                              textAnchor="middle"
                            >
                              {edge.relationship_type}
                            </text>
                          </g>
                        );
                      })}
                      {subgraphLayout.positioned.map((node) => {
                        const isClaim = node.node_type === 'RESEARCH_CLAIM';
                        const fill = isClaim
                          ? '#0891b2'
                          : node.node_type === 'PAPER'
                          ? '#4338ca'
                          : node.node_type === 'EVIDENCE_PASSAGE'
                          ? '#1e293b'
                          : '#065f46';
                        return (
                          <g key={node.id}>
                            <circle
                              cx={node.x}
                              cy={node.y}
                              r={isClaim ? 22 : 14}
                              fill={fill}
                              stroke="rgba(255,255,255,0.65)"
                              strokeWidth={isClaim ? 2.5 : 1.5}
                            />
                            <text
                              x={node.x}
                              y={node.y + (isClaim ? 34 : 25)}
                              fill="#e2e8f0"
                              fontSize="9.5"
                              textAnchor="middle"
                            >
                              {node.label.length > 26 ? node.label.slice(0, 26) + '...' : node.label}
                            </text>
                          </g>
                        );
                      })}
                    </svg>
                  </div>
                </div>
              )}

              {/* TAB 3: Cross-Paper Contradictions */}
              {activeTab === 'contradictions' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
                  {selectedClaim.contradictions.length === 0 ? (
                    <div style={{ color: '#94a3b8', fontSize: '0.84rem' }}>
                      No cross-paper contradictions detected for this atomic claim.
                    </div>
                  ) : (
                    selectedClaim.contradictions.map((c) => (
                      <div
                        key={c.id}
                        style={{
                          background: 'rgba(30,41,59,0.7)',
                          border: '1px solid rgba(168,85,247,0.35)',
                          borderRadius: '0.6rem',
                          padding: '0.95rem',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.55rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                          <span style={{ fontSize: '0.75rem', fontWeight: 700, color: '#c084fc', textTransform: 'uppercase' }}>
                            {c.contradiction_type.replace(/_/g, ' ')}
                          </span>
                          <span style={{ fontSize: '0.72rem', color: '#fbbf24' }}>Status: {c.verification_status}</span>
                        </div>

                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginBottom: '0.65rem' }}>
                          <div style={{ background: 'rgba(15,23,42,0.6)', padding: '0.65rem', borderRadius: '0.45rem', borderLeft: '3px solid #10b981' }}>
                            <div style={{ fontSize: '0.76rem', fontWeight: 700, color: '#34d399', marginBottom: '0.25rem' }}>
                              Publication A: {c.publication_a_title}
                            </div>
                            <div style={{ fontSize: '0.78rem', color: '#e2e8f0' }}>{c.passage_a || 'No verbatim quote'}</div>
                          </div>
                          <div style={{ background: 'rgba(15,23,42,0.6)', padding: '0.65rem', borderRadius: '0.45rem', borderLeft: '3px solid #f43f5e' }}>
                            <div style={{ fontSize: '0.76rem', fontWeight: 700, color: '#fb7185', marginBottom: '0.25rem' }}>
                              Publication B: {c.publication_b_title}
                            </div>
                            <div style={{ fontSize: '0.78rem', color: '#e2e8f0' }}>{c.passage_b || 'No verbatim quote'}</div>
                          </div>
                        </div>

                        <div style={{ fontSize: '0.77rem', color: '#cbd5e1' }}>
                          <div><b>Explanation:</b> {c.explanation}</div>
                          {c.methodological_differences.length > 0 && (
                            <div><b>Methodological Differences:</b> {c.methodological_differences.join(' | ')}</div>
                          )}
                          {c.dataset_differences.length > 0 && (
                            <div><b>Dataset Differences:</b> {c.dataset_differences.join(' | ')}</div>
                          )}
                          {c.evaluation_differences.length > 0 && (
                            <div><b>Evaluation Differences:</b> {c.evaluation_differences.join(' | ')}</div>
                          )}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}

              {/* TAB 4: Human Review & Verification History */}
              {activeTab === 'history' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                  {selectedClaim.current_assessment && (
                    <div
                      style={{
                        background: 'rgba(30,41,59,0.65)',
                        border: '1px solid rgba(255,255,255,0.1)',
                        borderRadius: '0.6rem',
                        padding: '1rem',
                      }}
                    >
                      <h5 style={{ margin: '0 0 0.7rem', fontSize: '0.88rem', color: '#fff', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                        <Edit3 size={15} color="#22d3ee" />
                        <span>Human-in-the-Loop Verification Review</span>
                      </h5>

                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginBottom: '0.75rem' }}>
                        <div>
                          <label style={{ display: 'block', fontSize: '0.74rem', color: '#94a3b8', marginBottom: '0.25rem' }}>Review Action</label>
                          <select
                            value={reviewAction}
                            onChange={(e) => setReviewAction(e.target.value)}
                            style={{ width: '100%', padding: '0.45rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.18)', borderRadius: '0.4rem' }}
                          >
                            <option value="confirm">Confirm Assessment</option>
                            <option value="override_outcome">Override Verification Outcome</option>
                            <option value="flag_for_investigation">Flag for Further Investigation</option>
                            <option value="edit_claim">Edit Claim Wording & Reassess</option>
                          </select>
                        </div>

                        {reviewAction === 'override_outcome' && (
                          <div>
                            <label style={{ display: 'block', fontSize: '0.74rem', color: '#94a3b8', marginBottom: '0.25rem' }}>Revised Outcome</label>
                            <select
                              value={reviewOutcome}
                              onChange={(e) => setReviewOutcome(e.target.value as VerificationOutcome)}
                              style={{ width: '100%', padding: '0.45rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.18)', borderRadius: '0.4rem' }}
                            >
                              <option value="supported">Supported</option>
                              <option value="contradicted">Contradicted</option>
                              <option value="partially_supported">Partially Supported</option>
                              <option value="qualified">Qualified</option>
                              <option value="conflicting_evidence">Conflicting Evidence</option>
                              <option value="insufficient_evidence">Insufficient Evidence</option>
                            </select>
                          </div>
                        )}
                      </div>

                      {reviewAction === 'edit_claim' && (
                        <div style={{ marginBottom: '0.75rem' }}>
                          <label style={{ display: 'block', fontSize: '0.74rem', color: '#94a3b8', marginBottom: '0.25rem' }}>Revised Claim Wording</label>
                          <input
                            value={editClaimText}
                            onChange={(e) => setEditClaimText(e.target.value)}
                            style={{ width: '100%', padding: '0.45rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.18)', borderRadius: '0.4rem' }}
                          />
                        </div>
                      )}

                      <div style={{ marginBottom: '0.75rem' }}>
                        <label style={{ display: 'block', fontSize: '0.74rem', color: '#94a3b8', marginBottom: '0.25rem' }}>Reviewer Justification</label>
                        <textarea
                          value={reviewComment}
                          onChange={(e) => setReviewComment(e.target.value)}
                          rows={2}
                          placeholder="Provide scholarly rationale for confirmation, override, or reassessment..."
                          style={{ width: '100%', padding: '0.45rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.18)', borderRadius: '0.4rem' }}
                        />
                      </div>

                      <button title="Save human claim-verification review while preserving automated scores"
                        onClick={handleSubmitReview}
                        disabled={isLoading}
                        className="btn btn-sm"
                        style={{ background: '#0891b2', color: '#fff', border: 'none', padding: '0.45rem 0.9rem', fontWeight: 600 }}
                      >
                        <Flag size={14} />
                        <span>Save Review & Preserve Machine Original</span>
                      </button>
                    </div>
                  )}

                  {/* Audit Log & Assessment History */}
                  <div>
                    <div style={{ fontSize: '0.82rem', fontWeight: 700, color: '#cbd5e1', marginBottom: '0.45rem' }}>
                      Assessment Version History ({selectedClaim.assessment_history.length})
                    </div>
                    {selectedClaim.assessment_history.map((h) => (
                      <div
                        key={h.id}
                        style={{
                          fontSize: '0.78rem',
                          background: 'rgba(15,23,42,0.7)',
                          padding: '0.65rem 0.85rem',
                          borderRadius: '0.45rem',
                          marginBottom: '0.45rem',
                          border: h.is_current ? '1px solid rgba(34,211,238,0.4)' : '1px solid rgba(255,255,255,0.07)',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 600 }}>
                          <span>
                            Outcome: {h.verification_outcome} (Automated Original: {h.original_automated_outcome})
                          </span>
                          <span style={{ color: h.is_current ? '#22d3ee' : '#94a3b8' }}>
                            {h.is_current ? 'CURRENT' : 'HISTORICAL'} · {h.human_review_status}
                          </span>
                        </div>
                        {h.reviews && h.reviews.length > 0 && (
                          <div style={{ marginTop: '0.35rem', color: '#a5b4fc', fontSize: '0.74rem' }}>
                            {h.reviews.map((rv) => (
                              <div key={rv.id}>
                                • [{rv.reviewer_id}] {rv.action}: {rv.reviewer_comment} (orig={rv.original_outcome} → rev={rv.revised_outcome})
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
