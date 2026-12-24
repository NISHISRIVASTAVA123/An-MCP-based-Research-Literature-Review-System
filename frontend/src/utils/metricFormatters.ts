/**
 * Centralized Phase 9 Metric Value & Identifier Formatting Utilities.
 * Ensures consistent scientific notation, small p-value safety, missing-value
 * honesty, and preserved acronym capitalization across all UI views.
 */

const PRESERVED_ACRONYMS: Record<string, string> = {
  llm: 'LLM',
  mcp: 'MCP',
  f1: 'F1',
  fgr: 'FGR',
  mrr: 'MRR',
  ndcg: 'nDCG',
  ece: 'ECE',
  doi: 'DOI',
  p95: 'P95',
  p50: 'P50',
  api: 'API',
  usd: 'USD',
  mb: 'MB',
  ms: 'ms',
  sql: 'SQL',
  db: 'DB',
  ci: 'CI',
  rq: 'RQ',
};

const SPECIAL_NAMES: Record<string, string> = {
  false_gap_rate: 'False Research-Gap Rate (FGR)',
  fgr: 'False Research-Gap Rate (FGR)',
  gap_accuracy: 'Research-Gap Classification Accuracy',
  gap_classification_accuracy: 'Research-Gap Classification Accuracy',
  overall_planned_accuracy: 'Overall Planned-Case Accuracy',
  gap_macro_f1: 'Macro-Averaged F1 Score',
  macro_f1: 'Macro-Averaged F1 Score',
  genuine_gap_recall: 'Genuine Opportunity Recall',
  genuine_gap_precision: 'Genuine Opportunity Precision',
  abstention_rate: 'Inconclusive Abstention Rate',
  counterevidence_recall: 'Counterevidence Recall',
  counterevidence_precision: 'Counterevidence Precision',
  claim_verification_accuracy: 'Claim Verification Accuracy',
  evidence_grounding_rate: 'Evidence Grounding Rate',
  citation_precision: 'Citation Precision',
  citation_validity: 'Citation Validity Rate',
  passage_validity: 'Passage Grounding Validity Rate',
  evidence_completeness: 'Supporting Evidence Completeness',
  unsupported_claim_rate: 'Unsupported Claim Rate',
  ndcg_ranking: 'Normalized Discounted Cumulative Gain (nDCG@K)',
  ndcg_at_k: 'Normalized Discounted Cumulative Gain (nDCG@K)',
  precision_at_k: 'Precision at K (P@K)',
  recall_at_k: 'Recall at K (R@K)',
  mrr: 'Mean Reciprocal Rank (MRR)',
  f1_score: 'F1 Score',
  brier_score: 'Brier Score',
  ece: 'Expected Calibration Error (ECE)',
  p_value: 'Statistical Significance (p-value)',
  adjusted_p_value: 'Adjusted p-value (Bonferroni)',
  p_value_bonferroni: 'Adjusted p-value (Bonferroni)',
  cohens_d: "Cohen's d Effect Size",
  cohens_d_gap_accuracy: "Cohen's d Effect Size",
  bootstrap_ci: 'Bootstrap Confidence Interval (95% CI)',
  classification_consistency: 'Cross-Repetition Verdict Consistency',
  execution_duration_ms: 'Execution Time',
  runtime_ms: 'Execution Time',
  memory_mb_delta: 'Process Memory Usage Change',
  memory_delta_mb: 'Process Memory Usage Change',
  db_query_count: 'SQLite Database Query Count',
  payload_token_estimate: 'Context Payload Size (Estimated Tokens)',
  llm_tokens_used: 'LLM Token Consumption',
  hosted_llm_cost_usd: 'LLM API Cost',
  llm_cost_usd: 'LLM API Cost',
  mcp_overhead: 'MCP Orchestration Overhead',
  mcp_serialization_overhead_ms: 'MCP Orchestration Overhead',
  robustness_pass_rate: 'Robustness Test Pass Rate',
  cohens_kappa: "Cohen's Kappa (Inter-Rater Agreement)",
  fleiss_kappa: "Fleiss' Kappa (Multi-Rater Agreement)",
  human_rubric_score: 'Blinded Human Evaluation Score',
  valid_response_rate: 'Valid Response Rate',
  completion_rate: 'Task Completion Rate',
};

const CONFIG_DISPLAY_MAP: Record<string, string> = {
  full_framework: 'Full Proposed Framework',
  baseline_b_single_pass: 'Baseline B — Single-Pass Approach',
  baseline_c_sequential: 'Baseline C — Sequential Approach',
  baseline_d_summary: 'Baseline D — Summary-Only Approach',
  live_llm_single_pass: 'Baseline E — Live LLM Single-Pass Prompt',
  live_llm_structured: 'Baseline F — Live LLM Structured Decomposition',
  ablation_no_counterevidence: 'Without Counterevidence Retrieval',
  ablation_no_claim_verification: 'Without Claim Verification',
  ablation_no_coverage_gates: 'Without Coverage-Aware Decision Gates',
  ablation_no_evidence_graph: 'Without Evidence Knowledge Graph',
  ablation_no_specialized_agents: 'Without Specialized Agents',
  ablation_no_mcp_orchestration: 'Without MCP Orchestration (Direct Calls)',
  pending_human_annotation: 'Awaiting Human Evaluation',
  annotated: 'Human Evaluation Recorded',
};

export function formatFallbackMetricName(metricId: string): string {
  const clean = (metricId || '').trim();
  if (!clean) return 'Unknown Metric';
  if (SPECIAL_NAMES[clean]) return SPECIAL_NAMES[clean];
  if (typeof console !== 'undefined' && console.warn) {
    console.warn(`[MetricRegistry] Unregistered metric identifier encountered: "${clean}"`);
  }
  return clean
    .split(/[_\-\s]+/)
    .filter(Boolean)
    .map((part) => {
      const low = part.toLowerCase();
      if (PRESERVED_ACRONYMS[low]) return PRESERVED_ACRONYMS[low];
      return part.charAt(0).toUpperCase() + part.slice(1);
    })
    .join(' ');
}

export function formatConfigurationName(configId: string): string {
  const clean = (configId || '').trim();
  if (!clean) return 'Unknown Configuration';
  if (CONFIG_DISPLAY_MAP[clean]) return CONFIG_DISPLAY_MAP[clean];
  return formatFallbackMetricName(clean);
}

export function formatPValue(val: number | null | undefined): string {
  if (val === null || val === undefined || !Number.isFinite(val)) return 'Not available';
  if (val === 0) return '0.0000';
  if (val > 0 && val < 0.0001) {
    return val < 1e-6 ? val.toExponential(2) : '< 0.0001';
  }
  return val.toFixed(4);
}

export interface FormatMetricOptions {
  precision?: 'summary' | 'detail';
  missingLabel?: 'Not available' | 'Not applicable' | 'Not yet evaluated';
  alreadyPercent?: boolean;
}

export function formatMetricValue(
  value: number | null | undefined,
  valueType: string = 'decimal',
  options: FormatMetricOptions = {}
): string {
  const { precision = 'summary', missingLabel = 'Not available', alreadyPercent = false } = options;
  if (value === null || value === undefined || typeof value !== 'number' || !Number.isFinite(value)) {
    return missingLabel;
  }

  switch (valueType) {
    case 'percentage': {
      const pct = alreadyPercent ? value : value * 100;
      const decimals = precision === 'detail' ? 2 : 1;
      const formatted = Number.isInteger(pct) && precision === 'summary' ? pct.toFixed(0) : pct.toFixed(decimals);
      return `${formatted}%`;
    }
    case 'p_value':
      return formatPValue(value);
    case 'signed_decimal': {
      const sign = value > 0 ? '+' : '';
      return `${sign}${value.toFixed(precision === 'detail' ? 4 : 3)}`;
    }
    case 'duration_ms': {
      if (value >= 1000 && precision === 'summary') {
        return `${(value / 1000).toFixed(2)} s (${value.toFixed(0)} ms)`;
      }
      return `${value.toFixed(precision === 'detail' ? 2 : 1)} ms`;
    }
    case 'memory_mb':
      return `${value.toFixed(precision === 'detail' ? 3 : 2)} MB`;
    case 'integer':
      return Math.round(value).toLocaleString();
    case 'currency_usd':
      return `$${value.toFixed(4)}`;
    case 'interval':
    case 'decimal':
    default:
      return precision === 'detail' ? value.toFixed(4) : Number(value.toFixed(4)).toString();
  }
}

export function formatConfidenceInterval(
  low: number | null | undefined,
  high: number | null | undefined,
  valueType: string = 'decimal'
): string | null {
  if (low === null || high === null || low === undefined || high === undefined) return null;
  if (!Number.isFinite(low) || !Number.isFinite(high)) return null;
  if (valueType === 'percentage') {
    return `[${(low * 100).toFixed(1)}%, ${(high * 100).toFixed(1)}%]`;
  }
  if (valueType === 'duration_ms') {
    return `[${low.toFixed(1)} ms, ${high.toFixed(1)} ms]`;
  }
  return `[${low.toFixed(4)}, ${high.toFixed(4)}]`;
}

export function formatGapClassLabel(rawClass: string | null | undefined): string {
  const map: Record<string, string> = {
    strong_research_opportunity: 'Strong Research Opportunity',
    promising_requires_further_investigation: 'Promising (Requires Further Investigation)',
    partially_addressed_research_gap: 'Partially Addressed Research Gap',
    already_addressed_or_substantially_resolved: 'Already Addressed / Substantially Resolved',
    insufficiently_supported_research_gap: 'Insufficiently Supported Research Gap',
    inconclusive_due_to_insufficient_coverage: 'Inconclusive (Insufficient Coverage)',
  };
  if (!rawClass) return 'Not available';
  return map[rawClass] || formatFallbackMetricName(rawClass);
}

/**
 * Explicitly formats a 0-100 scale scientific score (such as Phase 7 coverage
 * or 7-dimension gap scores) without heuristic scaling.
 */
export function formatZeroToHundredScore(
  value: number | null | undefined,
  decimals: number = 1
): string {
  if (value === null || value === undefined || typeof value !== 'number' || !Number.isFinite(value)) {
    return 'N/A';
  }
  return `${value.toFixed(decimals)}/100`;
}

/**
 * Explicitly formats a [0, 1] unit-scale ratio as a percentage without guessing scale.
 */
export function formatUnitRatioAsPercent(
  value: number | null | undefined,
  decimals: number = 0
): string {
  if (value === null || value === undefined || typeof value !== 'number' || !Number.isFinite(value)) {
    return 'N/A';
  }
  return `${(value * 100).toFixed(decimals)}%`;
}

/**
 * Formats integer/count metrics while distinguishing zero from missing.
 */
export function formatCountValue(value: number | null | undefined): string {
  if (value === null || value === undefined || typeof value !== 'number' || !Number.isFinite(value)) {
    return 'N/A';
  }
  return Math.round(value).toLocaleString();
}
