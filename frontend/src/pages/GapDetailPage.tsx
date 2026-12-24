import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Edit3, ShieldAlert, Sparkles } from 'lucide-react';
import {
  getCandidateGap,
  getGapCounterevidenceAssessments,
  getGapCounterevidenceProfile,
  getGapCounterevidenceQueries,
  getPhase7Results,
  reviewCounterevidenceAssessment,
  reviewGapAssessment,
} from '../services/api';
import { useProjectWorkspace } from '../components/workspace/ProjectWorkspaceLayout';
import { HumanInterventionModal } from '../components/workflow/HumanInterventionModal';
import { isWorkflowLockActive, isWorkflowMutationBlocked } from '../utils/workflowLocks';
import { isAbortError, isNotFoundError, toErrorMessage } from '../types/state';
import { formatZeroToHundredScore } from '../utils/metricFormatters';
import {
  Alert,
  Badge,
  Breadcrumb,
  Button,
  Card,
  CardHeader,
  ErrorState,
  GapClassificationBadge,
  LoadingState,
  useToast,
} from '../components/ui';
import { CandidateResearchGap } from '../types/synthesis';
import {
  CounterevidenceAssessment,
  CounterevidenceProfile,
  CounterevidenceQuery,
  CounterevidenceRelevance,
} from '../types/counterevidence';
import { ResearchGapAssessment } from '../types/gapAssessment';
import { InterventionType } from '../types/workflow';

export const GapDetailPage: React.FC = () => {
  const { project, workflow, workflowFetchError, artifactVersions, reloadProject } = useProjectWorkspace();
  const { gapId = '' } = useParams<{ gapId: string }>();
  const { pushToast } = useToast();
  const locked = isWorkflowLockActive(workflow);
  const mutationBlocked = isWorkflowMutationBlocked(workflow, workflowFetchError);

  const [gap, setGap] = useState<CandidateResearchGap | null>(null);
  const [assessment, setAssessment] = useState<ResearchGapAssessment | null>(null);
  const [ceProfile, setCeProfile] = useState<CounterevidenceProfile | null>(null);
  const [ceQueries, setCeQueries] = useState<CounterevidenceQuery[]>([]);
  const [ceAssessments, setCeAssessments] = useState<CounterevidenceAssessment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [partialError, setPartialError] = useState<string | null>(null);

  const [intervention, setIntervention] = useState<{
    open: boolean;
    type: InterventionType;
    targetType?: string;
    targetId?: string;
    targetLabel?: string;
    payload?: Record<string, any>;
  }>({ open: false, type: 'edit_candidate_gap' });

  const loadDetail = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    setPartialError(null);
    try {
      const gRes = await getCandidateGap(project.id, gapId, signal);
      if (signal?.aborted) return;
      if (gRes.research_request_id && gRes.research_request_id !== project.id) {
        setGap(null);
        setError('This candidate gap belongs to a different research project.');
        return;
      }

      const [p7Res, profRes, qRes, assRes] = await Promise.allSettled([
        getPhase7Results(project.id, signal),
        getGapCounterevidenceProfile(gapId, signal),
        getGapCounterevidenceQueries(gapId, signal),
        getGapCounterevidenceAssessments(gapId, signal),
      ]);
      if (signal?.aborted) return;

      setGap(gRes);
      const errs: string[] = [];

      if (p7Res.status === 'fulfilled') {
        setAssessment(p7Res.value?.assessments.find((a) => a.candidate_gap_id === gapId) || null);
      } else if (isNotFoundError(p7Res.reason)) {
        setAssessment(null);
      } else {
        errs.push('gap classification');
      }

      if (profRes.status === 'fulfilled') {
        setCeProfile(profRes.value);
      } else if (isNotFoundError(profRes.reason)) {
        setCeProfile(null);
      } else {
        errs.push('counterevidence profile');
      }

      if (qRes.status === 'fulfilled') {
        setCeQueries(qRes.value);
      } else if (isNotFoundError(qRes.reason)) {
        setCeQueries([]);
      } else {
        errs.push('counterevidence queries');
      }

      if (assRes.status === 'fulfilled') {
        setCeAssessments(assRes.value);
      } else if (isNotFoundError(assRes.reason)) {
        setCeAssessments([]);
      } else {
        errs.push('counterevidence assessments');
      }

      if (errs.length > 0) {
        setPartialError(`Unable to load ${errs.join(', ')}. Showing last verified details where available.`);
      }
    } catch (err: unknown) {
      if (isAbortError(err)) return;
      setError(toErrorMessage(err, 'Unable to load gap details.'));
    } finally {
      if (!signal?.aborted) {
        setLoading(false);
      }
    }
  }, [project.id, gapId]);

  useEffect(() => {
    setGap(null);
    setAssessment(null);
    setCeProfile(null);
    setCeQueries([]);
    setCeAssessments([]);
    if (!gapId) return;
    const controller = new AbortController();
    void loadDetail(controller.signal);
    return () => controller.abort();
  }, [gapId, project.id, artifactVersions.gaps, artifactVersions.counterevidence, loadDetail]);

  if (loading && !gap) return <LoadingState label="Loading gap evaluation & counterevidence..." />;
  if (error || !gap) {
    return (
      <ErrorState
        title="Gap record unavailable"
        message={error || 'Candidate research gap could not be found.'}
        onRetry={() => void loadDetail()}
      />
    );
  }

  const handleCeOverride = async (ce: CounterevidenceAssessment, rel: CounterevidenceRelevance) => {
    if (mutationBlocked && !locked) {
      pushToast('Workflow ownership status is unverified; retry before editing.', 'danger');
      return;
    }
    if (locked && workflow) {
      setIntervention({
        open: true,
        type: 'override_counterevidence',
        targetType: 'counterevidence_assessment',
        targetId: ce.id,
        targetLabel: ce.publication?.title || ce.id,
        payload: { assessment_id: ce.id, relevance_classification: rel, reviewer_notes: 'Reviewer override' },
      });
      return;
    }
    try {
      await reviewCounterevidenceAssessment(ce.id, {
        override_relevance: rel,
        reviewer_notes: 'Updated from Gap Detail view',
      });
      await loadDetail();
      pushToast(`Counterevidence relevance updated to "${rel}".`, 'success');
    } catch (e: unknown) {
      pushToast(e instanceof Error ? e.message : 'Failed to update counterevidence.', 'danger');
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
      <Breadcrumb
        items={[
          { label: 'Projects', href: '/projects' },
          { label: project.topic, href: `/projects/${project.id}` },
          { label: 'Research Gaps', href: `/projects/${project.id}/gaps` },
          { label: gap.title },
        ]}
      />

      {partialError && (
        <Alert
          tone="warning"
          title="Some downstream details could not be refreshed"
          actions={
            <Button size="sm" variant="secondary" onClick={() => void loadDetail()}>
              Retry
            </Button>
          }
        >
          {partialError}
        </Alert>
      )}

      {/* Gap Classification Header */}
      <Card padding="lg">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 12 }}>
          <div style={{ flex: 1 }}>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 8 }}>
              <Badge tone="neutral">{gap.category.replace(/_/g, ' ')}</Badge>
              {assessment && <GapClassificationBadge classification={assessment.final_classification} />}
              {assessment?.coverage_gate_applied && (
                <Badge tone="warning">Gate applied: {assessment.coverage_gate_applied.replace(/_/g, ' ')}</Badge>
              )}
            </div>
            <h1 style={{ fontSize: 'var(--text-2xl)', fontWeight: 800, lineHeight: 1.3 }}>{gap.title}</h1>
            <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)', marginTop: 8 }}>
              {assessment?.residual_gap_description || gap.description}
            </p>
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            {locked && workflow ? (
              <>
                <Button
                  size="sm"
                  variant="secondary"
                  leftIcon={<Edit3 size={14} />}
                  onClick={() =>
                    setIntervention({
                      open: true,
                      type: 'edit_candidate_gap',
                      targetType: 'candidate_gap',
                      targetId: gap.id,
                      targetLabel: gap.title,
                      payload: { gap_id: gap.id, title: gap.title, description: gap.description },
                    })
                  }
                >
                  Edit Gap
                </Button>
                {assessment && (
                  <Button
                    size="sm"
                    variant="primary"
                    leftIcon={<ShieldAlert size={14} />}
                    onClick={() =>
                      setIntervention({
                        open: true,
                        type: 'reclassify_gap_assessment',
                        targetType: 'gap_assessment',
                        targetId: assessment.id,
                        targetLabel: gap.title,
                        payload: {
                          assessment_id: assessment.id,
                          revised_classification: assessment.final_classification,
                          reviewer_comment: '',
                        },
                      })
                    }
                  >
                    Reclassify
                  </Button>
                )}
              </>
            ) : assessment ? (
              <Button
                size="sm"
                variant="secondary"
                onClick={async () => {
                  try {
                    await reviewGapAssessment(assessment.id, {
                      action: 'confirm',
                      reviewer_comment: 'Confirmed by researcher',
                    });
                    await loadDetail();
                    pushToast('Gap classification confirmed.', 'success');
                  } catch (e: unknown) {
                    pushToast(e instanceof Error ? e.message : 'Review failed.', 'danger');
                  }
                }}
              >
                Confirm Classification
              </Button>
            ) : null}
            <Link to={`/projects/${project.id}/gaps`} className="rm-btn rm-btn-ghost rm-btn-sm">
              ← All Gaps
            </Link>
          </div>
        </div>
      </Card>

      {/* Non-Compensatory Decision Trace & 7 Dimensions */}
      {assessment && (
        <Card>
          <CardHeader
            title="Non-Compensatory Decision Gates & 7-Dimension Audit"
            subtitle={assessment.assessment_explanation}
          />
          {assessment.decision_rule_trace.length > 0 && (
            <Alert tone="info" title="Triggered Scientific Decision Rules">
              <ul style={{ paddingLeft: 18 }}>
                {assessment.decision_rule_trace.map((rule, idx) => (
                  <li key={idx} style={{ fontSize: 'var(--text-xs)' }}>{rule}</li>
                ))}
              </ul>
            </Alert>
          )}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 10, marginTop: 'var(--space-3)' }}>
            {assessment.dimensions.map((d) => (
              <div
                key={d.id}
                style={{
                  padding: 'var(--space-3)',
                  border: '1px solid var(--color-border)',
                  borderRadius: 'var(--radius-md)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                  <strong style={{ fontSize: 'var(--text-xs)', textTransform: 'capitalize' }}>
                    {d.dimension_name.replace(/_/g, ' ')}
                  </strong>
                  <Badge tone="neutral">
                    {formatZeroToHundredScore(d.dimension_score)}
                  </Badge>
                </div>
                <p style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>{d.explanation}</p>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Adversarial Counterevidence Inspection */}
      <Card>
        <CardHeader
          title="Adversarial Counterevidence Inspection"
          subtitle={
            ceProfile
              ? `Impact: ${(ceProfile.impact_assessment || 'inconclusive').replace(/_/g, ' ')} · ${
                  (ceProfile as any).total_queries_executed ?? ceQueries.length
                } queries · ${(ceProfile as any).total_retrieved ?? ceProfile.total_publications_found ?? ceAssessments.length} retrieved works`
              : 'Counterevidence search audit'
          }
        />
        {ceQueries.length === 0 ? (
          <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-muted)' }}>
            No counterevidence queries recorded for this candidate gap yet.
          </p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              {ceQueries.map((q) => {
                const execFailed = (q as any).execution_status === 'failed';
                return (
                  <Badge
                    key={q.id}
                    tone={execFailed ? 'danger' : q.results_count === 0 ? 'neutral' : 'primary'}
                  >
                    {q.query_type}: “{q.query_text.slice(0, 48)}” (
                    {execFailed ? 'query failed' : `${q.results_count} results`})
                  </Badge>
                );
              })}
            </div>
            {ceAssessments.length === 0 ? (
              <Alert tone="info">
                Executed counterevidence queries completed with 0 challenging publications matched.
              </Alert>
            ) : (
              ceAssessments.map((ca) => {
                const rel =
                  (ca as any).relevance_classification ||
                  (ca as any).relevance ||
                  'insufficient_information';
                const paperTitle =
                  (ca as any).paper_title || ca.publication?.title || (ca as any).paper_id || ca.id;
                const notes = (ca as any).explanation || ca.assessment_notes;
                const isReviewed =
                  Boolean(ca.human_reviewed) ||
                  ((ca as any).human_review_status &&
                    (ca as any).human_review_status !== 'pending_review');
                return (
                  <div
                    key={ca.id}
                    style={{
                      padding: 'var(--space-3)',
                      border: '1px solid var(--color-border)',
                      borderRadius: 'var(--radius-md)',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'flex-start',
                      gap: 12,
                      flexWrap: 'wrap',
                    }}
                  >
                    <div style={{ flex: 1, minWidth: 240 }}>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 4 }}>
                        <Badge
                          tone={
                            rel === 'direct_counterevidence'
                              ? 'danger'
                              : rel === 'partial_counterevidence'
                                ? 'warning'
                                : 'neutral'
                          }
                        >
                          {String(rel).replace(/_/g, ' ')}
                        </Badge>
                        {isReviewed && <Badge tone="primary">Human Reviewed</Badge>}
                      </div>
                      <div style={{ fontWeight: 700, fontSize: 'var(--text-sm)' }}>
                        {paperTitle}
                      </div>
                      {notes && (
                        <p style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)', marginTop: 4 }}>
                          {notes}
                        </p>
                      )}
                    </div>
                    <div style={{ display: 'flex', gap: 6 }}>
                      <Button size="sm" variant="secondary" onClick={() => void handleCeOverride(ca, 'direct_counterevidence')}>
                        Direct Challenge
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => void handleCeOverride(ca, 'not_relevant')}>
                        Mark Not Relevant
                      </Button>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        )}
      </Card>

      {/* Recommended Future Direction */}
      {assessment?.recommendation && (
        <Card>
          <CardHeader
            title={
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                <Sparkles size={16} style={{ color: 'var(--color-primary)' }} /> Recommended Research Direction
              </span>
            }
            subtitle="Explicitly separates evidence-backed observations from proposed hypothetical investigation directions."
          />
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10, fontSize: 'var(--text-sm)' }}>
            <div>
              <strong>Problem Formulation:</strong> {assessment.recommendation.research_problem}
            </div>
            <div>
              <strong>Proposed Methodology (Hypothetical):</strong> {assessment.recommendation.proposed_methodology}
            </div>
            <div>
              <strong>Evaluation Strategy:</strong> {assessment.recommendation.evaluation_strategy}
            </div>
          </div>
        </Card>
      )}

      {workflow && (
        <HumanInterventionModal
          isOpen={intervention.open}
          onClose={() => setIntervention((s) => ({ ...s, open: false }))}
          workflow={workflow}
          initialType={intervention.type}
          targetEntityType={intervention.targetType}
          targetEntityId={intervention.targetId}
          targetLabel={intervention.targetLabel}
          initialStructuredPayload={intervention.payload}
          onApplied={async () => {
            await reloadProject();
            await loadDetail();
          }}
        />
      )}
    </div>
  );
};
