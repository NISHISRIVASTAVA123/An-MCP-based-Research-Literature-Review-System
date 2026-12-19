import React, { useEffect, useState } from 'react';
import {
  ArrowLeft,
  ChevronRight,
  ChevronLeft,
  ChevronDown,
  ChevronUp,
  Info,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  BookOpen,
  Layers,
  GitBranch,
  BarChart2,
  ShieldCheck,
} from 'lucide-react';
import { MetricDetailPayload, MetricComparisonRow } from '../types/evaluation';
import { getExperimentMetricDetail } from '../services/api';
import {
  formatMetricValue,
  formatConfidenceInterval,
  formatPValue,
  formatGapClassLabel,
} from '../utils/metricFormatters';
import {
  STATIC_METRIC_CATALOG,
  buildMetricDetailUrl,
  resolveClientMetricMeta,
} from '../utils/metricRegistry';
import { MathFormula } from './MathFormula';

interface MetricDetailViewProps {
  experimentId: string;
  metricSlug: string;
  initialConfig?: string | null;
  initialRunId?: string | null;
  initialDomain?: string | null;
  onNavigateMetric: (url: string) => void;
  onBackToEvaluation: () => void;
}

const DIRECTION_LABEL: Record<string, string> = {
  higher: 'Higher values preferred',
  lower: 'Lower values preferred',
  target: 'Target-aligned value preferred',
  context_dependent: 'Context-dependent (requires complementary metrics)',
};

export const MetricDetailView: React.FC<MetricDetailViewProps> = ({
  experimentId,
  metricSlug,
  initialConfig,
  initialRunId,
  initialDomain,
  onNavigateMetric,
  onBackToEvaluation,
}) => {
  const [data, setData] = useState<MetricDetailPayload | null>(null);
  const [selectedConfig, setSelectedConfig] = useState<string>(initialConfig || '');
  const [selectedRunId, setSelectedRunId] = useState<string>(initialRunId || '');
  const [selectedDomain, setSelectedDomain] = useState<string>(initialDomain || '');
  const [loading, setLoading] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [techOpen, setTechOpen] = useState<boolean>(false);

  useEffect(() => {
    setSelectedConfig(initialConfig || '');
    setSelectedRunId(initialRunId || '');
    setSelectedDomain(initialDomain || '');
  }, [experimentId, metricSlug, initialConfig, initialRunId, initialDomain]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setErrorMsg(null);
    getExperimentMetricDetail(experimentId, metricSlug, {
      config: selectedConfig || undefined,
      runId: selectedRunId || undefined,
      domain: selectedDomain || undefined,
    })
      .then((res) => {
        if (!active) return;
        setData(res);
      })
      .catch((err: any) => {
        if (!active) return;
        setErrorMsg(err?.message || 'Unable to load metric details for this experiment.');
        setData(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [experimentId, metricSlug, selectedConfig, selectedRunId, selectedDomain]);

  const currentIdx = STATIC_METRIC_CATALOG.findIndex(
    (m) => m.slug === metricSlug || m.id === metricSlug || m.aliases.includes(metricSlug)
  );
  const prevMetric = currentIdx > 0 ? STATIC_METRIC_CATALOG[currentIdx - 1] : null;
  const nextMetric =
    currentIdx >= 0 && currentIdx < STATIC_METRIC_CATALOG.length - 1
      ? STATIC_METRIC_CATALOG[currentIdx + 1]
      : null;

  const fallbackMeta = resolveClientMetricMeta(metricSlug);

  if (loading) {
    return (
      <div style={{ background: '#0f172a', borderRadius: '0.85rem', padding: '2rem', color: '#e2e8f0', border: '1px solid rgba(56,189,248,0.2)' }}>
        <div style={{ fontSize: '0.95rem', fontWeight: 700, color: '#38bdf8' }}>Loading Metric Explorer: {fallbackMeta.displayName}...</div>
        <div style={{ fontSize: '0.8rem', color: '#94a3b8', marginTop: '0.35rem' }}>Retrieving persisted experiment telemetry, comparisons, and formula breakdown without re-running experiments.</div>
      </div>
    );
  }

  if (errorMsg || !data) {
    return (
      <div style={{ background: '#0f172a', borderRadius: '0.85rem', padding: '1.75rem', color: '#e2e8f0', border: '1px solid rgba(244,63,94,0.4)' }}>
        <button
          type="button"
          onClick={onBackToEvaluation}
          style={{
            background: 'rgba(56,189,248,0.16)', color: '#7dd3fc', border: '1px solid rgba(56,189,248,0.35)',
            borderRadius: '0.45rem', padding: '0.4rem 0.85rem', fontSize: '0.78rem', fontWeight: 700, cursor: 'pointer',
            display: 'inline-flex', alignItems: 'center', gap: '0.4rem', marginBottom: '1rem',
          }}
        >
          <ArrowLeft size={14} /> Back to Evaluation Dashboard
        </button>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#fda4af', fontWeight: 700, fontSize: '1rem' }}>
          <AlertTriangle size={18} /> Unable to Load Metric Detail
        </div>
        <p style={{ fontSize: '0.84rem', color: '#cbd5e1', marginTop: '0.5rem' }}>{errorMsg || 'Experiment or metric route is invalid.'}</p>
      </div>
    );
  }

  const { definition: defn, context: ctx, observed: obs, breakdown, comparisons, domain_breakdown, statistical_reliability: statRel, interpretation, related_metrics } = data;
  const ciStr = formatConfidenceInterval(obs.ci95_low, obs.ci95_high, defn.valueType);
  const formattedObserved = obs.is_available
    ? formatMetricValue(obs.value, defn.valueType, { precision: 'detail' })
    : (ctx.selected_configuration_meta?.is_live_llm && defn.id === 'hosted_llm_cost_usd' ? 'Unknown / unverified' : 'Not available');

  const validRangeLabel = defn.validRange && (defn.validRange.min !== null || defn.validRange.max !== null)
    ? `[${defn.validRange.min ?? '-∞'}, ${defn.validRange.max ?? '+∞'}]`
    : 'Unbounded';

  const navLinkClick = (e: React.MouseEvent, targetUrl: string) => {
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) return;
    e.preventDefault();
    onNavigateMetric(targetUrl);
  };

  const renderComparisonSection = (title: string, subtitle: string, rows: MetricComparisonRow[], accentHex: string) => {
    const numericRows = rows.filter((r) => r.value !== null && r.value !== undefined);
    const isBoundedRate = defn.valueType === 'percentage' || (defn.validRange?.min === 0 && defn.validRange?.max === 1);
    const maxAxisVal = isBoundedRate
      ? 1.0
      : Math.max(0.0001, ...numericRows.map((r) => Math.abs(Number(r.value || 0))));

    return (
      <section style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', padding: '1.25rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.85rem' }}>
          <div>
            <h3 style={{ margin: 0, fontSize: '1rem', fontWeight: 800, color: '#f8fafc', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
              <BarChart2 size={17} color={accentHex} /> {title}
            </h3>
            <p style={{ margin: '0.2rem 0 0', fontSize: '0.78rem', color: '#94a3b8' }}>{subtitle}</p>
          </div>
          <span style={{ fontSize: '0.72rem', color: '#cbd5e1', background: '#1e293b', padding: '0.25rem 0.6rem', borderRadius: '0.35rem', border: '1px solid rgba(255,255,255,0.08)' }}>
            {DIRECTION_LABEL[defn.preferredDirection]}
          </span>
        </div>

        {rows.length === 0 ? (
          <div style={{ fontSize: '0.8rem', color: '#94a3b8', padding: '0.6rem', background: '#1e293b', borderRadius: '0.45rem' }}>
            No configurations in this group were executed in this experiment.
          </div>
        ) : (
          <>
            {numericRows.length > 0 && (
              <div style={{ marginBottom: '1rem', background: '#1e293b', borderRadius: '0.6rem', padding: '0.85rem' }}>
                <svg
                  role="img"
                  aria-label={`${title} bar chart comparing ${defn.displayName} across ${numericRows.length} configurations`}
                  viewBox={`0 0 760 ${Math.max(90, numericRows.length * 36 + 34)}`}
                  style={{ width: '100%', display: 'block' }}
                >
                  {numericRows.map((r, idx) => {
                    const raw = Number(r.value || 0);
                    const pctWidth = Math.min(100, (Math.abs(raw) / maxAxisVal) * 100);
                    const y = 16 + idx * 36;
                    const barFill = r.is_selected ? '#38bdf8' : accentHex;
                    const valTxt = formatMetricValue(raw, defn.valueType, { precision: 'detail' });
                    return (
                      <g key={r.configuration_id}>
                        <text x={4} y={y + 16} fill={r.is_selected ? '#f8fafc' : '#cbd5e1'} fontSize="11.5" fontWeight={r.is_selected ? 700 : 500}>
                          {r.display_name.length > 36 ? `${r.display_name.slice(0, 35)}…` : r.display_name}
                        </text>
                        <rect x={285} y={y + 4} width={350} height={16} rx={3} fill="#0f172a" />
                        <rect x={285} y={y + 4} width={Math.max(3, (pctWidth / 100) * 350)} height={16} rx={3} fill={barFill} />
                        <text x={645} y={y + 16} fill="#f8fafc" fontSize="11.5" fontWeight={700}>
                          {valTxt}
                        </text>
                      </g>
                    );
                  })}
                  <text x={285} y={numericRows.length * 36 + 26} fill="#94a3b8" fontSize="10">
                    Scale: 0 to {isBoundedRate ? '100% (1.0)' : formatMetricValue(maxAxisVal, defn.valueType, { precision: 'summary' })} | Sample N={ctx.total_gap_instances} gap instances
                  </text>
                </svg>
              </div>
            )}

            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.78rem' }}>
                <thead>
                  <tr style={{ background: '#1e293b', textAlign: 'left', color: '#94a3b8' }}>
                    <th style={{ padding: '0.5rem' }}>Configuration</th>
                    <th style={{ padding: '0.5rem' }}>Type</th>
                    <th style={{ padding: '0.5rem' }}>Observed</th>
                    <th style={{ padding: '0.5rem' }}>Delta vs Selected</th>
                    <th style={{ padding: '0.5rem' }}>Relative Change</th>
                    <th style={{ padding: '0.5rem' }}>Notes / Removed Component</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => {
                    const deltaTxt = r.is_selected
                      ? 'Selected reference'
                      : r.percentage_point_diff !== null && r.percentage_point_diff !== undefined
                      ? `${r.percentage_point_diff > 0 ? '+' : ''}${r.percentage_point_diff.toFixed(2)} pp (${(r.absolute_diff ?? 0) > 0 ? '+' : ''}${(r.absolute_diff ?? 0).toFixed(4)})`
                      : r.absolute_diff !== null && r.absolute_diff !== undefined
                      ? `${r.absolute_diff > 0 ? '+' : ''}${r.absolute_diff.toFixed(4)}`
                      : 'Unavailable';
                    const relTxt = r.is_selected
                      ? '—'
                      : r.relative_change_pct !== null && r.relative_change_pct !== undefined
                      ? `${r.relative_change_pct > 0 ? '+' : ''}${r.relative_change_pct.toFixed(1)}%`
                      : r.value === 0
                      ? 'Undefined (baseline = 0)'
                      : 'Unavailable';
                    const cfgUrl = buildMetricDetailUrl(experimentId, defn.slug, {
                      config: r.configuration_id,
                      domain: selectedDomain || undefined,
                    });
                    return (
                      <tr key={r.configuration_id} style={{ borderBottom: '1px solid rgba(255,255,255,0.06)', background: r.is_selected ? 'rgba(56,189,248,0.08)' : 'transparent' }}>
                        <td style={{ padding: '0.5rem', fontWeight: 700 }}>
                          <a
                            href={cfgUrl}
                            onClick={(e) => {
                              e.preventDefault();
                              setSelectedConfig(r.configuration_id);
                              setSelectedRunId('');
                              onNavigateMetric(cfgUrl);
                            }}
                            style={{ color: r.is_selected ? '#38bdf8' : '#e2e8f0', textDecoration: 'underline', textDecorationColor: 'rgba(56,189,248,0.4)' }}
                          >
                            {r.display_name}
                          </a>
                        </td>
                        <td style={{ padding: '0.5rem', color: '#94a3b8' }}>{r.category}</td>
                        <td style={{ padding: '0.5rem', fontWeight: 700, color: '#fff' }}>
                          {r.is_available ? formatMetricValue(r.value, defn.valueType, { precision: 'detail' }) : (r.unavailable_reason ? 'Unavailable' : 'Not available')}
                        </td>
                        <td style={{ padding: '0.5rem', color: '#cbd5e1' }}>{deltaTxt}</td>
                        <td style={{ padding: '0.5rem', color: '#cbd5e1' }}>{relTxt}</td>
                        <td style={{ padding: '0.5rem', color: '#94a3b8', fontSize: '0.73rem' }}>
                          {r.component_removed || r.unavailable_reason || `n=${r.sample_size ?? 0}`}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>
    );
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.15rem', color: '#e2e8f0', maxWidth: 1180, margin: '0 auto' }}>
      {/* A. Breadcrumb & Back / Prev-Next Navigation */}
      <nav aria-label="Metric Detail Breadcrumb" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', background: '#0f172a', padding: '0.75rem 1rem', borderRadius: '0.65rem', border: '1px solid rgba(255,255,255,0.1)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap', fontSize: '0.78rem', color: '#94a3b8' }}>
          <button
            type="button"
            onClick={onBackToEvaluation}
            style={{ background: 'rgba(56,189,248,0.15)', color: '#7dd3fc', border: '1px solid rgba(56,189,248,0.35)', borderRadius: '0.4rem', padding: '0.32rem 0.65rem', fontWeight: 700, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '0.3rem', marginRight: '0.4rem' }}
          >
            <ArrowLeft size={13} /> Back to Evaluation
          </button>
          <span>Evaluation</span>
          <ChevronRight size={13} />
          <span>{ctx.experiment_name}</span>
          <ChevronRight size={13} />
          <span>Metric Explorer</span>
          <ChevronRight size={13} />
          <strong style={{ color: '#f8fafc' }}>{defn.displayName}</strong>
        </div>

        <div style={{ display: 'flex', gap: '0.4rem' }}>
          {prevMetric && (
            <a
              href={buildMetricDetailUrl(experimentId, prevMetric.slug, { config: ctx.selected_configuration })}
              onClick={(e) => navLinkClick(e, buildMetricDetailUrl(experimentId, prevMetric.slug, { config: ctx.selected_configuration }))}
              style={{ display: 'inline-flex', alignItems: 'center', gap: '0.25rem', padding: '0.3rem 0.6rem', borderRadius: '0.4rem', background: '#1e293b', color: '#cbd5e1', border: '1px solid rgba(255,255,255,0.1)', fontSize: '0.73rem', textDecoration: 'none' }}
            >
              <ChevronLeft size={13} /> {prevMetric.shortName}
            </a>
          )}
          {nextMetric && (
            <a
              href={buildMetricDetailUrl(experimentId, nextMetric.slug, { config: ctx.selected_configuration })}
              onClick={(e) => navLinkClick(e, buildMetricDetailUrl(experimentId, nextMetric.slug, { config: ctx.selected_configuration }))}
              style={{ display: 'inline-flex', alignItems: 'center', gap: '0.25rem', padding: '0.3rem 0.6rem', borderRadius: '0.4rem', background: '#1e293b', color: '#cbd5e1', border: '1px solid rgba(255,255,255,0.1)', fontSize: '0.73rem', textDecoration: 'none' }}
            >
              {nextMetric.shortName} <ChevronRight size={13} />
            </a>
          )}
        </div>
      </nav>

      {/* B & C. Header + Observed Result Overview */}
      <header style={{ background: 'linear-gradient(135deg, #0f172a 0%, #1e1b4b 60%, #0c2d48 100%)', border: '1px solid rgba(56,189,248,0.3)', borderRadius: '0.85rem', padding: '1.35rem 1.5rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1.25rem' }}>
          <div style={{ flex: '1 1 280px', minWidth: 0 }}>
            <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap', marginBottom: '0.45rem' }}>
              <span style={{ fontSize: '0.7rem', fontWeight: 700, padding: '0.18rem 0.55rem', borderRadius: '999px', background: 'rgba(56,189,248,0.18)', color: '#7dd3fc', border: '1px solid rgba(56,189,248,0.35)' }}>
                {defn.category}
              </span>
              <span style={{ fontSize: '0.7rem', fontWeight: 700, padding: '0.18rem 0.55rem', borderRadius: '999px', background: 'rgba(99,102,241,0.2)', color: '#c7d2fe', border: '1px solid rgba(99,102,241,0.4)' }}>
                {defn.abbreviation}
              </span>
              {defn.researchQuestionIds.map((rq) => (
                <span key={rq} style={{ fontSize: '0.7rem', fontWeight: 700, padding: '0.18rem 0.5rem', borderRadius: '999px', background: 'rgba(16,185,129,0.16)', color: '#6ee7b7' }}>
                  {rq}
                </span>
              ))}
            </div>
            <h1 style={{ margin: 0, fontSize: '1.45rem', fontWeight: 800, color: '#ffffff' }}>{defn.displayName}</h1>
            <p style={{ margin: '0.4rem 0 0', fontSize: '0.88rem', color: '#cbd5e1', lineHeight: 1.5 }}>{defn.summary}</p>

            {/* Interactive Context Switchers preserving experiment state */}
            <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap', marginTop: '0.9rem' }}>
              <div>
                <label htmlFor="metric-cfg-select" style={{ display: 'block', fontSize: '0.68rem', color: '#94a3b8', marginBottom: 3 }}>Configuration Context</label>
                <select
                  id="metric-cfg-select"
                  value={ctx.selected_configuration}
                  onChange={(e) => {
                    const nextCfg = e.target.value;
                    setSelectedConfig(nextCfg);
                    setSelectedRunId('');
                    onNavigateMetric(buildMetricDetailUrl(experimentId, defn.slug, { config: nextCfg, domain: selectedDomain || undefined }));
                  }}
                  style={{ padding: '0.38rem 0.6rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.18)', borderRadius: '0.4rem', fontSize: '0.76rem' }}
                >
                  {ctx.available_configurations.map((c) => (
                    <option key={c.id} value={c.id}>{c.display_name}</option>
                  ))}
                </select>
              </div>
              {ctx.domains_evaluated.length > 1 && (
                <div>
                  <label htmlFor="metric-domain-select" style={{ display: 'block', fontSize: '0.68rem', color: '#94a3b8', marginBottom: 3 }}>Domain Scope</label>
                  <select
                    id="metric-domain-select"
                    value={selectedDomain}
                    onChange={(e) => {
                      const nextDom = e.target.value;
                      setSelectedDomain(nextDom);
                      onNavigateMetric(buildMetricDetailUrl(experimentId, defn.slug, { config: ctx.selected_configuration, domain: nextDom || undefined }));
                    }}
                    style={{ padding: '0.38rem 0.6rem', background: '#0f172a', color: '#fff', border: '1px solid rgba(255,255,255,0.18)', borderRadius: '0.4rem', fontSize: '0.76rem' }}
                  >
                    <option value="">All Evaluated Domains ({ctx.domains_evaluated.length})</option>
                    {ctx.domains_evaluated.map((d) => <option key={d} value={d}>{d}</option>)}
                  </select>
                </div>
              )}
            </div>
          </div>

          {/* Observed KPI Panel */}
          <div style={{ flex: '0 1 340px', maxWidth: '100%', minWidth: 0, background: 'rgba(15,23,42,0.88)', border: '1px solid rgba(56,189,248,0.35)', borderRadius: '0.75rem', padding: '1rem 1.15rem' }}>
            <div style={{ fontSize: '0.7rem', color: '#94a3b8', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
              Observed Value · {ctx.selected_configuration_meta.display_name}
            </div>
            <div style={{ fontSize: '2rem', fontWeight: 800, color: obs.is_available ? '#38bdf8' : '#fbbf24', margin: '0.25rem 0' }}>
              {formattedObserved}
            </div>
            <div style={{ fontSize: '0.75rem', color: '#cbd5e1', display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
              <div><strong>Direction:</strong> {DIRECTION_LABEL[defn.preferredDirection]}</div>
              <div><strong>Unit / Range:</strong> {defn.unit} ({validRangeLabel})</div>
              {ciStr && <div><strong>95% Bootstrap CI:</strong> {ciStr}</div>}
              {breakdown.numerator !== null && breakdown.numerator !== undefined && breakdown.denominator !== null && breakdown.denominator !== undefined && (
                <div><strong>Ratio:</strong> {breakdown.numerator} / {breakdown.denominator} ({breakdown.numerator_label})</div>
              )}
              <div><strong>Sample & Aggregation:</strong> {obs.aggregation_method} ({ctx.is_aggregated ? 'Aggregated' : `Run #${ctx.selected_run_number}`})</div>
              <div><strong>Experiment Status:</strong> {ctx.experiment_status}</div>
              {!obs.is_available && obs.unavailable_reason && (
                <div style={{ marginTop: '0.35rem', padding: '0.45rem', background: 'rgba(245,158,11,0.12)', border: '1px solid rgba(245,158,11,0.3)', borderRadius: '0.35rem', color: '#fde68a' }}>
                  {obs.unavailable_reason}
                </div>
              )}
            </div>
          </div>
        </div>
      </header>

      {/* D & E. What Does It Measure + Why Important */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 260px), 1fr))', gap: '1rem' }}>
        <section style={{ minWidth: 0, background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', padding: '1.15rem' }}>
          <h2 style={{ margin: '0 0 0.5rem', fontSize: '1rem', fontWeight: 800, color: '#fff', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <Info size={16} color="#38bdf8" /> What Does This Metric Measure?
          </h2>
          <p style={{ margin: 0, fontSize: '0.84rem', color: '#cbd5e1', lineHeight: 1.6 }}>{defn.detailedDescription}</p>
        </section>

        <section style={{ minWidth: 0, background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', padding: '1.15rem' }}>
          <h2 style={{ margin: '0 0 0.5rem', fontSize: '1rem', fontWeight: 800, color: '#fff', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <ShieldCheck size={16} color="#10b981" /> Why Is It Important & Research Relevance?
          </h2>
          <p style={{ margin: 0, fontSize: '0.84rem', color: '#cbd5e1', lineHeight: 1.6 }}>{defn.purpose}</p>
        </section>
      </div>

      {/* F & G. Mathematical Formulation & Variable Table */}
      <section style={{ minWidth: 0, background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', padding: '1.25rem' }}>
        <h2 style={{ margin: '0 0 0.75rem', fontSize: '1rem', fontWeight: 800, color: '#fff' }}>Mathematical Formulation & Variable Definitions</h2>
        <div style={{ overflowX: 'auto', maxWidth: '100%' }}>
          <MathFormula latex={defn.formulaLatex} fallbackFormula={defn.formula} ariaLabel={`${defn.displayName} formula: ${defn.formula}`} />
        </div>
        <div style={{ overflowX: 'auto', marginTop: '0.85rem' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.78rem' }}>
            <thead>
              <tr style={{ background: '#1e293b', textAlign: 'left', color: '#94a3b8' }}>
                <th style={{ padding: '0.5rem' }}>Symbol</th>
                <th style={{ padding: '0.5rem' }}>Definition</th>
                <th style={{ padding: '0.5rem' }}>Unit</th>
                <th style={{ padding: '0.5rem' }}>Interpretation</th>
              </tr>
            </thead>
            <tbody>
              {defn.formulaVariables.map((v) => (
                <tr key={v.symbol} style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
                  <td style={{ padding: '0.5rem', fontFamily: 'Georgia, serif', fontWeight: 700, color: '#7dd3fc' }}>{v.symbol}</td>
                  <td style={{ padding: '0.5rem', color: '#f8fafc' }}>{v.definition}</td>
                  <td style={{ padding: '0.5rem', color: '#94a3b8' }}>{v.unit}</td>
                  <td style={{ padding: '0.5rem', color: '#cbd5e1' }}>{v.interpretation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* H & I. Framework Calculation & Illustrative Worked Example */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 260px), 1fr))', gap: '1rem' }}>
        <section style={{ minWidth: 0, background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', padding: '1.15rem' }}>
          <h2 style={{ margin: '0 0 0.5rem', fontSize: '0.98rem', fontWeight: 800, color: '#fff' }}>How It Is Calculated in Our Framework</h2>
          <p style={{ margin: 0, fontSize: '0.82rem', color: '#cbd5e1', lineHeight: 1.6 }}>{defn.calculationMethodology}</p>
          {breakdown.numerator !== null && breakdown.numerator !== undefined && breakdown.denominator !== null && breakdown.denominator !== undefined && (
            <div style={{ marginTop: '0.75rem', padding: '0.6rem 0.75rem', background: '#1e293b', borderRadius: '0.45rem', fontSize: '0.78rem', borderLeft: '3px solid #38bdf8' }}>
              <strong>Observed Calculation Breakdown:</strong> {breakdown.numerator} ({breakdown.numerator_label}) ÷ {breakdown.denominator} ({breakdown.denominator_label}) = <strong>{formattedObserved}</strong>
            </div>
          )}
        </section>

        {defn.calculationExample && (
          <section style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', padding: '1.15rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.45rem' }}>
              <h2 style={{ margin: 0, fontSize: '0.98rem', fontWeight: 800, color: '#fff' }}>Worked Calculation Example</h2>
              <span style={{ fontSize: '0.68rem', fontWeight: 700, padding: '0.15rem 0.45rem', borderRadius: '0.3rem', background: 'rgba(245,158,11,0.18)', color: '#fde68a' }}>
                {defn.calculationExample.label}
              </span>
            </div>
            <p style={{ margin: '0 0 0.5rem', fontSize: '0.8rem', color: '#cbd5e1' }}>{defn.calculationExample.scenario}</p>
            <ul style={{ margin: 0, paddingLeft: '1.15rem', fontSize: '0.78rem', color: '#94a3b8', lineHeight: 1.55 }}>
              {defn.calculationExample.steps.map((st, idx) => <li key={idx}>{st}</li>)}
            </ul>
            <div style={{ marginTop: '0.45rem', fontSize: '0.8rem', color: '#6ee7b7', fontWeight: 700 }}>
              Example Result: {defn.calculationExample.result}
            </div>
          </section>
        )}
      </div>

      {/* J & K. Interpretation Guidelines & Dynamic Observed Significance */}
      <section style={{ background: '#0f172a', border: '1px solid rgba(56,189,248,0.22)', borderRadius: '0.8rem', padding: '1.25rem' }}>
        <h2 style={{ margin: '0 0 0.65rem', fontSize: '1rem', fontWeight: 800, color: '#fff' }}>Observed Result Significance & Interpretation Guide</h2>
        <div style={{ background: 'rgba(56,189,248,0.08)', border: '1px solid rgba(56,189,248,0.25)', borderRadius: '0.55rem', padding: '0.8rem 1rem', fontSize: '0.86rem', color: '#f8fafc', lineHeight: 1.55, marginBottom: '0.85rem' }}>
          {interpretation.summary}
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '1rem', fontSize: '0.8rem' }}>
          <div>
            <h3 style={{ margin: '0 0 0.35rem', fontSize: '0.82rem', color: '#6ee7b7' }}>What Can Reasonably Be Concluded</h3>
            <ul style={{ margin: 0, paddingLeft: '1.1rem', color: '#cbd5e1', lineHeight: 1.55 }}>
              {interpretation.what_can_conclude.map((it, i) => <li key={i}>{it}</li>)}
            </ul>
          </div>
          <div>
            <h3 style={{ margin: '0 0 0.35rem', fontSize: '0.82rem', color: '#fda4af' }}>What Cannot Be Concluded</h3>
            <ul style={{ margin: 0, paddingLeft: '1.1rem', color: '#cbd5e1', lineHeight: 1.55 }}>
              {interpretation.what_cannot_conclude.map((it, i) => <li key={i}>{it}</li>)}
            </ul>
          </div>
          <div>
            <h3 style={{ margin: '0 0 0.35rem', fontSize: '0.82rem', color: '#7dd3fc' }}>General Interpretation Rules</h3>
            <ul style={{ margin: 0, paddingLeft: '1.1rem', color: '#cbd5e1', lineHeight: 1.55 }}>
              {defn.interpretationGuidelines.map((it, i) => <li key={i}>{it}</li>)}
            </ul>
          </div>
        </div>
      </section>

      {/* Metric-Specific Visuals (Confusion Matrix / Reliability Diagram / Stress Scenarios / MCP Latency) */}
      {breakdown.confusion_matrix && (
        <section style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', padding: '1.25rem' }}>
          <h3 style={{ margin: '0 0 0.5rem', fontSize: '0.98rem', fontWeight: 800, color: '#fff' }}>Observed 6-Class Confusion Matrix ({ctx.selected_configuration_meta.display_name})</h3>
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.73rem' }}>
              <thead>
                <tr style={{ background: '#1e293b', color: '#94a3b8' }}>
                  <th style={{ padding: '0.45rem', textAlign: 'left' }}>True ↓ / Pred →</th>
                  {breakdown.confusion_matrix.labels.map((lbl) => (
                    <th key={lbl} style={{ padding: '0.45rem', textAlign: 'center' }}>{formatGapClassLabel(lbl)}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {breakdown.confusion_matrix.labels.map((rowLbl) => (
                  <tr key={rowLbl} style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
                    <td style={{ padding: '0.45rem', fontWeight: 700, color: '#cbd5e1' }}>{formatGapClassLabel(rowLbl)}</td>
                    {breakdown.confusion_matrix!.labels.map((colLbl) => {
                      const cnt = breakdown.confusion_matrix!.matrix[rowLbl]?.[colLbl] ?? 0;
                      const isDiag = rowLbl === colLbl;
                      return (
                        <td key={colLbl} style={{ padding: '0.45rem', textAlign: 'center', fontWeight: isDiag ? 800 : 500, background: isDiag && cnt > 0 ? 'rgba(16,185,129,0.2)' : (!isDiag && cnt > 0 ? 'rgba(244,63,94,0.18)' : 'transparent'), color: '#f8fafc' }}>
                          {cnt}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {breakdown.calibration_bins && breakdown.calibration_bins.length > 0 && (
        <section style={{ minWidth: 0, background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', padding: '1.25rem' }}>
          <h3 style={{ margin: '0 0 0.5rem', fontSize: '0.98rem', fontWeight: 800, color: '#fff' }}>5-Bin Reliability Diagram (Predicted Confidence vs. Empirical Accuracy)</h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 240px), 1fr))', gap: '1rem', alignItems: 'center' }}>
            <svg role="img" aria-label="5-bin calibration reliability diagram plotting confidence vs empirical accuracy" viewBox="0 0 320 260" style={{ width: '100%', background: '#1e293b', borderRadius: '0.55rem' }}>
              <line x1={40} y1={220} x2={290} y2={20} stroke="#64748b" strokeDasharray="4,4" strokeWidth="1.5" />
              <line x1={40} y1={220} x2={290} y2={220} stroke="#94a3b8" strokeWidth="1" />
              <line x1={40} y1={220} x2={40} y2={20} stroke="#94a3b8" strokeWidth="1" />
              {breakdown.calibration_bins.map((b) => {
                if (b.avg_conf === null || b.avg_conf === undefined || b.accuracy === null || b.accuracy === undefined) return null;
                const cx = 40 + Number(b.avg_conf) * 250;
                const cy = 220 - Number(b.accuracy) * 200;
                const labelY = cy < 42 ? cy + 17 : cy - 11;
                const anchor = cx > 255 ? 'end' : (cx < 85 ? 'start' : 'middle');
                return (
                  <g key={b.bin}>
                    <circle cx={cx} cy={cy} r={6} fill="#38bdf8" stroke="#fff" strokeWidth={1.5} />
                    <text x={cx} y={labelY} fill="#e2e8f0" fontSize="9.5" textAnchor={anchor}>{b.bin} (n={b.count})</text>
                  </g>
                );
              })}
              <text x={165} y={248} fill="#cbd5e1" fontSize="10" textAnchor="middle">Mean Predicted Confidence</text>
              <text x={14} y={120} fill="#cbd5e1" fontSize="10" transform="rotate(-90 14 120)" textAnchor="middle">Empirical Accuracy</text>
            </svg>
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.76rem' }}>
                <thead>
                  <tr style={{ background: '#1e293b', color: '#94a3b8', textAlign: 'left' }}>
                    <th style={{ padding: '0.45rem' }}>Confidence Bin</th>
                    <th style={{ padding: '0.45rem' }}>Count</th>
                    <th style={{ padding: '0.45rem' }}>Mean Confidence</th>
                    <th style={{ padding: '0.45rem' }}>Empirical Accuracy</th>
                  </tr>
                </thead>
                <tbody>
                  {breakdown.calibration_bins.map((b) => (
                    <tr key={b.bin} style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
                      <td style={{ padding: '0.45rem', fontWeight: 700 }}>{b.bin}</td>
                      <td style={{ padding: '0.45rem' }}>{b.count}</td>
                      <td style={{ padding: '0.45rem' }}>{b.avg_conf !== null && b.avg_conf !== undefined ? b.avg_conf.toFixed(4) : 'Empty bin'}</td>
                      <td style={{ padding: '0.45rem' }}>{b.accuracy !== null && b.accuracy !== undefined ? `${(b.accuracy * 100).toFixed(1)}%` : 'Empty bin'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </section>
      )}

      {breakdown.stress_scenarios && breakdown.stress_scenarios.length > 0 && (
        <section style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', padding: '1.25rem' }}>
          <h3 style={{ margin: '0 0 0.6rem', fontSize: '0.98rem', fontWeight: 800, color: '#fff' }}>Adversarial Fail-Closed Stress Scenario Outcomes</h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            {breakdown.stress_scenarios.map((sc) => (
              <div key={sc.name} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.6rem 0.85rem', background: '#1e293b', borderRadius: '0.45rem', fontSize: '0.8rem' }}>
                <div>
                  <strong style={{ color: '#f8fafc' }}>{sc.name.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}</strong>
                  <div style={{ fontSize: '0.73rem', color: '#94a3b8' }}>{sc.detail}</div>
                </div>
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, fontWeight: 700, color: sc.passed ? '#6ee7b7' : '#fda4af' }}>
                  {sc.passed ? <CheckCircle2 size={15} /> : <XCircle size={15} />}
                  {sc.passed ? 'Passed' : 'Failed'}
                </span>
              </div>
            ))}
          </div>
        </section>
      )}

      {breakdown.mcp_details && (
        <section style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', padding: '1.25rem' }}>
          <h3 style={{ margin: '0 0 0.6rem', fontSize: '0.98rem', fontWeight: 800, color: '#fff' }}>Direct Service Call vs. FastMCP Tool Latency Comparison</h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: '0.65rem', fontSize: '0.78rem' }}>
            {[
              { label: 'Direct Mean Latency', val: `${breakdown.mcp_details.direct_mean_ms} ms` },
              { label: 'Direct P95 Latency', val: `${breakdown.mcp_details.direct_p95_ms} ms` },
              { label: 'MCP Tool Mean Latency', val: `${breakdown.mcp_details.mcp_mean_ms} ms` },
              { label: 'MCP Tool P95 Latency', val: `${breakdown.mcp_details.mcp_p95_ms} ms` },
              { label: 'Registered FastMCP Tools', val: `${breakdown.mcp_details.registered_tools_count}` },
              { label: 'Error Recovery Check', val: breakdown.mcp_details.structured_error_recovery_ok ? 'Structured JSON (Passed)' : 'Failed' },
            ].map((item) => (
              <div key={item.label} style={{ background: '#1e293b', padding: '0.65rem', borderRadius: '0.45rem' }}>
                <div style={{ fontSize: '0.7rem', color: '#94a3b8' }}>{item.label}</div>
                <div style={{ fontSize: '0.95rem', fontWeight: 800, color: '#f8fafc', marginTop: 2 }}>{item.val}</div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* L & M. Baseline & Ablation Comparisons */}
      {renderComparisonSection(
        'Baseline Comparison',
        'Compares the selected metric across baseline heuristic and Live LLM configurations evaluated in this experiment.',
        comparisons.baselines,
        '#f59e0b'
      )}
      {renderComparisonSection(
        'Controlled Ablation Study Comparison',
        'Isolates the empirical effect of disabling counterevidence retrieval, claim verification, coverage gates, or the evidence graph.',
        comparisons.ablations,
        '#a855f7'
      )}

      {/* N & O. Domain Breakdown & Statistical Reliability */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '1rem' }}>
        <section style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', padding: '1.15rem' }}>
          <h2 style={{ margin: '0 0 0.6rem', fontSize: '0.98rem', fontWeight: 800, color: '#fff' }}>Domain-Wise Performance ({ctx.selected_configuration_meta.display_name})</h2>
          {domain_breakdown.length === 0 ? (
            <div style={{ fontSize: '0.8rem', color: '#94a3b8' }}>Per-domain breakdown is not separately recorded for this metric in persisted run metadata.</div>
          ) : (
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.76rem' }}>
              <thead>
                <tr style={{ background: '#1e293b', color: '#94a3b8', textAlign: 'left' }}>
                  <th style={{ padding: '0.45rem' }}>Domain</th>
                  <th style={{ padding: '0.45rem' }}>Mean Value</th>
                  <th style={{ padding: '0.45rem' }}>Runs</th>
                </tr>
              </thead>
              <tbody>
                {domain_breakdown.map((d) => (
                  <tr key={d.dataset_id} style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
                    <td style={{ padding: '0.45rem', fontWeight: 700, color: '#e2e8f0' }}>{d.domain}</td>
                    <td style={{ padding: '0.45rem', color: '#38bdf8', fontWeight: 700 }}>{formatMetricValue(d.mean_value, defn.valueType, { precision: 'detail' })}</td>
                    <td style={{ padding: '0.45rem', color: '#94a3b8' }}>{d.observations}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        <section style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', padding: '1.15rem' }}>
          <h2 style={{ margin: '0 0 0.5rem', fontSize: '0.98rem', fontWeight: 800, color: '#fff' }}>Statistical Reliability & Power Context</h2>
          <p style={{ margin: '0 0 0.6rem', fontSize: '0.76rem', color: '#94a3b8' }}>{statRel.note}</p>
          {statRel.available ? (
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.74rem' }}>
                <thead>
                  <tr style={{ background: '#1e293b', color: '#94a3b8', textAlign: 'left' }}>
                    <th style={{ padding: '0.42rem' }}>Comparator vs Full</th>
                    <th style={{ padding: '0.42rem' }}>McNemar p</th>
                    <th style={{ padding: '0.42rem' }}>Bonferroni p_adj</th>
                    <th style={{ padding: '0.42rem' }}>Perm p</th>
                    <th style={{ padding: '0.42rem' }}>Cohen's d</th>
                  </tr>
                </thead>
                <tbody>
                  {statRel.comparisons.map((c) => (
                    <tr key={c.comparator_id} style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
                      <td style={{ padding: '0.42rem', fontWeight: 700 }}>
                        {c.comparator_name}
                        {c.low_power_warning && <span style={{ color: '#fbbf24', marginLeft: 4 }}>(N&lt;15)</span>}
                      </td>
                      <td style={{ padding: '0.42rem' }}>{formatPValue(c.mcnemar_p_value)}</td>
                      <td style={{ padding: '0.42rem' }}>{formatPValue(c.mcnemar_p_value_bonferroni)}</td>
                      <td style={{ padding: '0.42rem' }}>{formatPValue(c.permutation_p_value)}</td>
                      <td style={{ padding: '0.42rem' }}>{c.cohens_d !== null && c.cohens_d !== undefined ? `${c.cohens_d > 0 ? '+' : ''}${c.cohens_d.toFixed(4)}` : 'Unavailable'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div style={{ fontSize: '0.78rem', color: '#94a3b8' }}>No paired statistical tests recorded for this run configuration.</div>
          )}
        </section>
      </div>

      {/* P. Related Metrics Cross-Navigation */}
      <section style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', padding: '1.15rem' }}>
        <h2 style={{ margin: '0 0 0.65rem', fontSize: '0.98rem', fontWeight: 800, color: '#fff', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          <GitBranch size={16} color="#818cf8" /> Related Complementary Metrics
        </h2>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: '0.6rem' }}>
          {related_metrics.map((rm) => {
            const url = buildMetricDetailUrl(experimentId, rm.slug, { config: ctx.selected_configuration });
            return (
              <a
                key={rm.id}
                href={url}
                onClick={(e) => navLinkClick(e, url)}
                style={{ display: 'block', background: '#1e293b', borderRadius: '0.55rem', padding: '0.75rem', border: '1px solid rgba(255,255,255,0.08)', textDecoration: 'none', color: '#f8fafc' }}
              >
                <div style={{ fontSize: '0.68rem', color: '#7dd3fc', fontWeight: 700 }}>{rm.category} · {rm.abbreviation}</div>
                <div style={{ fontSize: '0.84rem', fontWeight: 700, marginTop: 3 }}>{rm.displayName}</div>
                <div style={{ fontSize: '0.7rem', color: '#94a3b8', marginTop: 3 }}>Open Metric Detail →</div>
              </a>
            );
          })}
        </div>
      </section>

      {/* Q & R. Limitations & Verified References */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1rem' }}>
        <section style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', padding: '1.15rem' }}>
          <h2 style={{ margin: '0 0 0.5rem', fontSize: '0.96rem', fontWeight: 800, color: '#fff', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <AlertTriangle size={15} color="#fbbf24" /> Limitations & Caveats
          </h2>
          <ul style={{ margin: 0, paddingLeft: '1.15rem', fontSize: '0.8rem', color: '#cbd5e1', lineHeight: 1.55 }}>
            {defn.limitations.map((l, i) => <li key={i}>{l}</li>)}
          </ul>
        </section>

        <section style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', padding: '1.15rem' }}>
          <h2 style={{ margin: '0 0 0.5rem', fontSize: '0.96rem', fontWeight: 800, color: '#fff', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <BookOpen size={15} color="#38bdf8" /> Verified Implementation & Methodology References
          </h2>
          <ul style={{ margin: 0, paddingLeft: '1.15rem', fontSize: '0.8rem', color: '#cbd5e1', lineHeight: 1.55 }}>
            {defn.sourceReferences.map((sr, i) => (
              <li key={i}><strong>{sr.title}</strong> — <span style={{ color: '#94a3b8' }}>{sr.ref}</span></li>
            ))}
          </ul>
        </section>
      </div>

      {/* S. Collapsible Technical Provenance Metadata */}
      <section style={{ background: '#0f172a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '0.8rem', overflow: 'hidden' }}>
        <button
          type="button"
          onClick={() => setTechOpen(!techOpen)}
          aria-expanded={techOpen}
          style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.85rem 1.15rem', background: '#1e293b', color: '#cbd5e1', border: 'none', cursor: 'pointer', fontSize: '0.82rem', fontWeight: 700 }}
        >
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem' }}><Layers size={15} /> Technical Metric Provenance & Metadata</span>
          {techOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
        </button>
        {techOpen && (
          <div style={{ padding: '0.9rem 1.15rem', fontSize: '0.76rem', color: '#94a3b8', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.6rem' }}>
            <div><strong>Internal Metric ID:</strong> <code>{defn.id}</code></div>
            <div><strong>URL Slug:</strong> <code>{defn.slug}</code></div>
            <div><strong>Methodology Version:</strong> <code>{defn.methodologyVersion || 'phase9-v1.1'}</code></div>
            <div><strong>Calculation Engine:</strong> {defn.backendSource}</div>
            <div><strong>Experiment ID:</strong> <code>{ctx.experiment_id}</code></div>
            <div><strong>Run Mode:</strong> {ctx.is_aggregated ? 'Aggregated across runs' : `Single Run (${ctx.selected_run_id})`}</div>
            <div><strong>Timestamp:</strong> {ctx.result_timestamp || 'Unavailable'}</div>
            <div><strong>Random Seed / Reps:</strong> {ctx.random_seed} / {ctx.repetitions}</div>
          </div>
        )}
      </section>
    </div>
  );
};
