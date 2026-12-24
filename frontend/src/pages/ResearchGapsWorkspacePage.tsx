import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Target, Layers, ShieldCheck, ArrowRight, Play, Edit3 } from 'lucide-react';
import {
  createSynthesisRun,
  getCandidateGaps,
  getPhase7Results,
  getRunThemes,
  getSynthesisRuns,
  startRequestGapAssessment,
} from '../services/api';
import { useProjectWorkspace } from '../components/workspace/ProjectWorkspaceLayout';
import { HumanInterventionModal } from '../components/workflow/HumanInterventionModal';
import { isWorkflowLockActive } from '../utils/workflowLocks';
import { isAbortError, isNotFoundError, toErrorMessage } from '../types/state';
import {
  Alert,
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  GapClassificationBadge,
  LoadingState,
  MetricCard,
  Tabs,
  useToast,
} from '../components/ui';
import { Phase7ResultsSummary } from '../types/gapAssessment';
import { CandidateResearchGap, LiteratureTheme } from '../types/synthesis';
import { InterventionType } from '../types/workflow';

type GapsTab = 'assessments' | 'synthesis' | 'coverage';

export const ResearchGapsWorkspacePage: React.FC = () => {
  const { project, workflow, artifactVersions, reloadProject } = useProjectWorkspace();
  const { pushToast } = useToast();
  const locked = isWorkflowLockActive(workflow);

  const [tab, setTab] = useState<GapsTab>('assessments');
  const [phase7, setPhase7] = useState<Phase7ResultsSummary | null>(null);
  const [themes, setThemes] = useState<LiteratureTheme[]>([]);
  const [candidateGaps, setCandidateGaps] = useState<CandidateResearchGap[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [intervention, setIntervention] = useState<{
    open: boolean;
    type: InterventionType;
    targetType?: string;
    targetId?: string;
    targetLabel?: string;
    payload?: Record<string, any>;
  }>({ open: false, type: 'edit_candidate_gap' });

  const loadAll = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setLoadError(null);
    try {
      const [p7Res, runsRes] = await Promise.allSettled([
        getPhase7Results(project.id, signal),
        getSynthesisRuns(project.id, signal),
      ]);
      if (signal?.aborted) return;

      const errs: string[] = [];
      if (p7Res.status === 'fulfilled') {
        setPhase7(p7Res.value);
      } else if (isNotFoundError(p7Res.reason)) {
        setPhase7(null);
      } else {
        errs.push('gap classifications');
      }

      if (runsRes.status === 'fulfilled') {
        const runs = runsRes.value;
        if (runs.length > 0) {
          const latestRun = runs[0];
          const [thRes, cgRes] = await Promise.allSettled([
            getRunThemes(project.id, latestRun.id, signal),
            getCandidateGaps(project.id, latestRun.id, undefined, undefined, signal),
          ]);
          if (signal?.aborted) return;
          if (thRes.status === 'fulfilled') setThemes(thRes.value);
          else if (!isNotFoundError(thRes.reason)) errs.push('themes');
          if (cgRes.status === 'fulfilled') setCandidateGaps(cgRes.value);
          else if (!isNotFoundError(cgRes.reason)) errs.push('candidate gaps');
        } else {
          setThemes([]);
          setCandidateGaps([]);
        }
      } else if (!isNotFoundError(runsRes.reason)) {
        errs.push('synthesis runs');
      }

      if (errs.length > 0) {
        setLoadError(
          `Unable to refresh ${errs.join(', ')}. Showing last verified data where available.`
        );
      }
    } catch (err: unknown) {
      if (isAbortError(err)) return;
      setLoadError(toErrorMessage(err, 'Unable to load research gaps workspace.'));
    } finally {
      if (!signal?.aborted) {
        setLoading(false);
      }
    }
  }, [project.id]);

  useEffect(() => {
    const controller = new AbortController();
    void loadAll(controller.signal);
    return () => controller.abort();
  }, [loadAll, artifactVersions.synthesis, artifactVersions.gaps, artifactVersions.counterevidence]);

  const coverage = phase7?.request_coverage;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
      {loadError && (
        <Alert
          tone="warning"
          title="Research gaps refresh incomplete"
          actions={
            <Button size="sm" variant="secondary" onClick={() => void loadAll()}>
              Retry
            </Button>
          }
        >
          {loadError}
        </Alert>
      )}
      <Tabs
        activeId={tab}
        onChange={(id) => setTab(id as GapsTab)}
        ariaLabel="Research gaps sections"
        items={[
          { id: 'assessments', label: 'Gap Classifications & Rankings', badge: phase7?.assessments.length || candidateGaps.length },
          { id: 'synthesis', label: 'Literature Synthesis & Themes', badge: themes.length },
          { id: 'coverage', label: 'Coverage Audit (8 Dimensions)', badge: coverage?.dimensions.length || 0 },
        ]}
      />

      {loading && !phase7 && candidateGaps.length === 0 ? (
        <LoadingState label="Loading synthesis, counterevidence, and gap assessments..." />
      ) : (
        <>
          {tab === 'assessments' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
              {phase7 && (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 'var(--space-3)' }}>
                  <MetricCard label="Candidate Gaps" value={phase7.total_candidate_gaps} />
                  <MetricCard label="Assessed Gaps" value={phase7.assessed_gaps_count} accentColor="var(--color-success)" />
                  <MetricCard
                    label="Overall Literature Coverage"
                    value={
                      coverage?.overall_coverage_score != null
                        ? `${coverage.overall_coverage_score.toFixed(1)}/100`
                        : 'N/A'
                    }
                    accentColor="var(--color-info)"
                    hint={coverage ? `Confidence: ${coverage.coverage_confidence_label}` : undefined}
                  />
                  <MetricCard
                    label="Stale Assessments"
                    value={phase7.stale_assessments_count}
                    accentColor={phase7.stale_assessments_count > 0 ? 'var(--color-warning)' : 'var(--color-success)'}
                  />
                </div>
              )}

              <Card>
                <CardHeader
                  title="Coverage-Aware Gap Classifications & Opportunity Rankings"
                  subtitle="Every candidate gap passes explicit counterevidence retrieval, atomic claim checks, and non-compensatory scientific gates."
                  actions={
                    !locked ? (
                      <Button
                        size="sm"
                        variant="primary"
                        leftIcon={<Play size={13} />}
                        disabled={busy}
                        onClick={async () => {
                          setBusy(true);
                          try {
                            await startRequestGapAssessment(project.id, { use_llm: false, generate_directions: true, reassess_coverage: true });
                            await loadAll();
                            pushToast('Gap assessment and ranking completed.', 'success');
                          } catch (e: unknown) {
                            pushToast(e instanceof Error ? e.message : 'Gap assessment failed.', 'danger');
                          } finally {
                            setBusy(false);
                          }
                        }}
                      >
                        Run Gap Assessment
                      </Button>
                    ) : undefined
                  }
                />

                {!phase7 || phase7.assessments.length === 0 ? (
                  candidateGaps.length === 0 ? (
                    <EmptyState
                      icon={<Target size={20} />}
                      title="No research gaps assessed yet"
                      description="Run Literature Synthesis and Gap Assessment to classify candidate research gaps."
                    />
                  ) : (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                      {candidateGaps.map((cg) => (
                        <Card key={cg.id} interactive padding="sm" style={{ padding: 'var(--space-4)' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                            <div>
                              <Badge tone="neutral">{cg.category.replace(/_/g, ' ')}</Badge>
                              <h3 style={{ fontSize: 'var(--text-base)', fontWeight: 700, marginTop: 4 }}>{cg.title}</h3>
                              <p style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)', marginTop: 4 }}>
                                {cg.description}
                              </p>
                            </div>
                            <Link to={cg.id} className="rm-btn rm-btn-secondary rm-btn-sm">
                              Inspect Details →
                            </Link>
                          </div>
                        </Card>
                      ))}
                    </div>
                  )
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
                    {phase7.assessments.map((ass) => {
                      const rank = phase7.rankings.find((r) => r.assessment_id === ass.id);
                      return (
                        <Card key={ass.id} interactive padding="sm" style={{ padding: 'var(--space-4)' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12, flexWrap: 'wrap' }}>
                            <div style={{ flex: 1, minWidth: 250 }}>
                              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 6 }}>
                                {rank && <Badge tone="primary">Rank #{rank.ranking_position}</Badge>}
                                <GapClassificationBadge classification={ass.final_classification} />
                                {ass.coverage_gate_applied && (
                                  <Badge tone="warning">Gate: {ass.coverage_gate_applied.replace(/_/g, ' ')}</Badge>
                                )}
                                {ass.is_stale && <Badge tone="warning">Stale — Needs Reassessment</Badge>}
                              </div>
                              <Link
                                to={ass.candidate_gap_id}
                                style={{
                                  fontSize: 'var(--text-base)',
                                  fontWeight: 700,
                                  color: 'var(--color-text-primary)',
                                  textDecoration: 'none',
                                }}
                              >
                                {ass.gap_title || ass.residual_gap_description}
                              </Link>
                              <p style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)', marginTop: 4 }}>
                                {ass.residual_gap_description}
                              </p>
                              <div style={{ fontSize: '0.72rem', color: 'var(--color-text-muted)', marginTop: 6 }}>
                                Confidence: {(ass.classification_confidence * 100).toFixed(0)}% · Contradictions:{' '}
                                {ass.unresolved_contradictions_count} · Counterevidence summary: {ass.counterevidence_summary}
                              </div>
                            </div>
                            <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                              {locked && workflow && (
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  leftIcon={<Edit3 size={13} />}
                                  onClick={() =>
                                    setIntervention({
                                      open: true,
                                      type: 'reclassify_gap_assessment',
                                      targetType: 'gap_assessment',
                                      targetId: ass.id,
                                      targetLabel: ass.gap_title || ass.candidate_gap_id,
                                      payload: {
                                        assessment_id: ass.id,
                                        revised_classification: ass.final_classification,
                                        reviewer_comment: '',
                                      },
                                    })
                                  }
                                >
                                  Reclassify
                                </Button>
                              )}
                              <Link to={ass.candidate_gap_id} className="rm-btn rm-btn-secondary rm-btn-sm">
                                Deep Dive <ArrowRight size={13} />
                              </Link>
                            </div>
                          </div>
                        </Card>
                      );
                    })}
                  </div>
                )}
              </Card>
            </div>
          )}

          {tab === 'synthesis' && (
            <Card>
              <CardHeader
                title="Literature Synthesis Themes & Candidate Gaps"
                subtitle="Cross-study clusters discovered prior to adversarial counterevidence filtering."
                actions={
                  !locked ? (
                    <Button
                      size="sm"
                      variant="primary"
                      disabled={busy}
                      onClick={async () => {
                        setBusy(true);
                        try {
                          await createSynthesisRun(project.id, {});
                          await loadAll();
                          pushToast('Literature synthesis completed.', 'success');
                        } catch (e: unknown) {
                          pushToast(e instanceof Error ? e.message : 'Synthesis failed.', 'danger');
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      Run Literature Synthesis
                    </Button>
                  ) : undefined
                }
              />
              {themes.length === 0 ? (
                <EmptyState
                  icon={<Layers size={20} />}
                  title="No synthesis themes generated yet"
                  description="Synthesize extracted evidence to surface recurring cross-study themes and candidate gaps."
                />
              ) : (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(290px, 1fr))', gap: 'var(--space-3)' }}>
                  {themes.map((th) => (
                    <Card key={th.id} padding="sm" style={{ padding: 'var(--space-4)' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                        <Badge tone="primary">{th.theme_category}</Badge>
                        <span style={{ fontSize: '0.7rem', color: 'var(--color-text-muted)' }}>
                          {th.frequency} occurrences · {(th.confidence * 100).toFixed(0)}% conf.
                        </span>
                      </div>
                      <h3 style={{ fontSize: 'var(--text-sm)', fontWeight: 700 }}>{th.name}</h3>
                      <p style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)', marginTop: 4 }}>
                        {th.description}
                      </p>
                    </Card>
                  ))}
                </div>
              )}
            </Card>
          )}

          {tab === 'coverage' && (
            <Card>
              <CardHeader
                title="Eight-Dimension Literature Coverage Audit"
                subtitle="Evaluates corpus sufficiency honestly; non-assessable dimensions are marked N/A rather than coerced to 0%."
              />
              {!coverage ? (
                <EmptyState
                  icon={<ShieldCheck size={20} />}
                  title="No coverage audit available yet"
                  description="Coverage assessment is computed during Phase 7 gap assessment."
                />
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
                  <Alert tone="info">
                    Overall Coverage Indicator:{' '}
                    <strong>
                      {coverage.overall_coverage_score != null
                        ? `${coverage.overall_coverage_score.toFixed(1)} / 100`
                        : 'N/A (Not Assessable)'}
                    </strong>{' '}
                    · Confidence: <strong>{coverage.coverage_confidence_label}</strong> (
                    {coverage.assessable_dimensions_count} assessable, {coverage.missing_dimensions_count}{' '}
                    missing)
                  </Alert>

                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: 'var(--space-3)' }}>
                    {coverage.dimensions.map((dim) => {
                      const isNa = dim.dimension_score == null || dim.dimension_status === 'not_assessable';
                      const score = dim.dimension_score ?? 0;
                      return (
                        <div
                          key={dim.id}
                          style={{
                            padding: 'var(--space-3)',
                            border: '1px solid var(--color-border)',
                            borderRadius: 'var(--radius-md)',
                          }}
                        >
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                            <strong style={{ fontSize: 'var(--text-xs)', textTransform: 'capitalize' }}>
                              {dim.dimension_name.replace(/_/g, ' ')}
                            </strong>
                            <Badge tone={isNa ? 'neutral' : score >= 70 ? 'success' : score >= 40 ? 'info' : 'warning'}>
                              {isNa ? 'N/A' : `${score.toFixed(1)}/100`}
                            </Badge>
                          </div>
                          {!isNa && (
                            <div
                              style={{
                                width: '100%',
                                height: 6,
                                borderRadius: 4,
                                background: 'var(--color-surface-muted)',
                                overflow: 'hidden',
                                marginBottom: 6,
                              }}
                            >
                              <div
                                style={{
                                  width: `${Math.min(100, Math.max(0, score))}%`,
                                  height: '100%',
                                  background:
                                    score >= 70
                                      ? 'var(--color-success)'
                                      : score >= 40
                                        ? 'var(--color-primary)'
                                        : 'var(--color-warning)',
                                }}
                              />
                            </div>
                          )}
                          <p style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>
                            {dim.explanation}
                          </p>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </Card>
          )}
        </>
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
            await loadAll();
          }}
        />
      )}
    </div>
  );
};
