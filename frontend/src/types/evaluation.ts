export interface BenchmarkDataset {
  id: string;
  name: string;
  domain: string;
  version: string;
  dataset_source: string;
  is_frozen: boolean;
  research_topic: string;
  research_objective: string;
  research_questions: string[];
  inclusion_criteria: string[];
  known_limitations: string[];
  annotations_count: number;
  papers_count: number;
  created_at: string;
}

export interface ExperimentRun {
  id: string;
  experiment_id: string;
  run_number: number;
  configuration_name: string;
  status: string;
  duration_ms: number;
  memory_mb_delta: number;
  db_query_count: number;
  payload_token_estimate: number;
  llm_tokens_used?: number | null;
  llm_cost_usd?: number | null;
  error_message?: string | null;
}

export interface EvaluationResultItem {
  id: string;
  experiment_id: string;
  phase_scope: string;
  configuration_name: string;
  metric_name: string;
  metric_value?: number | null;
  sample_size: number;
  metric_metadata: Record<string, any>;
  is_available: boolean;
  unavailable_reason?: string | null;
}

export interface Phase9ComparisonReport {
  id: string;
  experiment_id: string;
  report_title: string;
  statistical_summary: Record<string, any>;
  markdown_content: string;
  limitations: string[];
  generated_at: string;
}

export interface ExperimentSummary {
  id: string;
  name: string;
  experiment_type: string;
  research_question: string;
  dataset_id?: string | null;
  repetitions: number;
  random_seed: number;
  status: string;
  current_stage: string;
  known_limitations: string[];
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ExperimentDetail extends ExperimentSummary {
  system_configuration: Record<string, any>;
  baseline_configurations: string[];
  ablation_configurations: string[];
  model_configuration: Record<string, any>;
  runs: ExperimentRun[];
  results: EvaluationResultItem[];
  comparison_reports: Phase9ComparisonReport[];
}

export interface HumanEvaluationItem {
  id: string;
  experiment_id?: string | null;
  dataset_id?: string | null;
  configuration_label: string;
  reviewer_id: string;
  is_blinded: boolean;
  scores: Record<string, number>;
  overall_mean: number;
  reviewer_comments?: string | null;
  created_at: string;
}

export interface HumanEvaluationSummary {
  summary: {
    status: string;
    submissions_count: number;
    reviewers: string[];
    cohens_kappa?: number | null;
    fleiss_kappa?: number | null;
    mean_scores_by_config: Record<string, number>;
    note?: string;
  };
  records: HumanEvaluationItem[];
}

export interface LiveLLMProviderInfo {
  id: string;
  label: string;
  requires_api_key: boolean;
  is_local: boolean;
  note: string;
}

export interface LiveLLMStatus {
  llm_enabled: boolean;
  default_credentials_configured: boolean;
  configured_provider: string;
  configured_model: string;
  local_inference_configured: boolean;
  allow_paid_usage: boolean;
  supported_providers: LiveLLMProviderInfo[];
  quota_limits: Record<string, number>;
  quota_usage: Record<string, any>;
  billing_notice: string;
}

export interface LiveLLMBudgetEstimate {
  num_gaps: number;
  num_live_baselines: number;
  repetitions: number;
  nominal_requests: number;
  worst_case_requests_with_retries: number;
  estimated_input_tokens_per_request: number;
  estimated_total_input_tokens: number;
  configured_max_output_tokens_per_request: number;
  estimated_max_total_tokens: number;
  configured_max_requests_per_experiment: number;
  remaining_daily_application_budget: number;
  configured_max_total_tokens_per_experiment: number;
  within_application_budget: boolean;
  budget_warnings: string[];
  billing_warning: string;
}

export interface MetricFormulaVariable {
  symbol: string;
  definition: string;
  unit: string;
  interpretation: string;
}

export interface MetricRange {
  min: number | null;
  max: number | null;
}

export interface MetricExample {
  label: string;
  scenario: string;
  steps: string[];
  result: string;
}

export interface MetricReference {
  title: string;
  ref: string;
}

export interface MetricDefinition {
  id: string;
  slug: string;
  aliases: string[];
  displayName: string;
  shortName: string;
  abbreviation: string;
  category: string;
  summary: string;
  detailedDescription: string;
  purpose: string;
  formula: string;
  formulaLatex?: string;
  formulaVariables: MetricFormulaVariable[];
  calculationMethodology: string;
  unit: string;
  valueType: string;
  validRange?: MetricRange | null;
  preferredDirection: 'higher' | 'lower' | 'target' | 'context_dependent';
  interpretationGuidelines: string[];
  calculationExample?: MetricExample;
  researchQuestionIds: string[];
  limitations: string[];
  relatedMetricIds: string[];
  sourceReferences: MetricReference[];
  availabilityConditions: string[];
  backendSource: string;
  existingFrontendLocations?: string[];
  existingExportLocations?: string[];
  methodologyVersion?: string;
}

export interface MetricCatalogResponse {
  metrics: MetricDefinition[];
  by_id: Record<string, MetricDefinition>;
  aliases: Record<string, string>;
  slugs: Record<string, string>;
  categories: string[];
  configurations: Record<string, {
    id: string;
    display_name: string;
    short_name: string;
    category: string;
    is_live_llm: boolean;
    component_removed?: string | null;
    description: string;
  }>;
}

export interface MetricComparisonRow {
  configuration_id: string;
  display_name: string;
  category: string;
  is_live_llm: boolean;
  component_removed?: string | null;
  value?: number | null;
  ci95_low?: number | null;
  ci95_high?: number | null;
  sample_size?: number;
  is_available: boolean;
  unavailable_reason?: string | null;
  is_selected: boolean;
  absolute_diff?: number | null;
  percentage_point_diff?: number | null;
  relative_change_pct?: number | null;
}

export interface MetricDetailPayload {
  definition: MetricDefinition;
  context: {
    experiment_id: string;
    experiment_name: string;
    experiment_type: string;
    experiment_status: string;
    research_question: string;
    random_seed: number;
    repetitions: number;
    execution_profile: string;
    evaluation_mode: string;
    total_gap_instances: number;
    datasets_evaluated: string[];
    domains_evaluated: string[];
    domain_filter?: string | null;
    selected_configuration: string;
    selected_configuration_meta: Record<string, any>;
    available_configurations: Array<{ id: string; display_name: string; category: string }>;
    selected_run_id?: string | null;
    selected_run_number?: number | null;
    runs: Array<{ id: string; run_number: number; configuration_name: string; display_name: string; status: string }>;
    is_aggregated: boolean;
    result_timestamp?: string | null;
  };
  observed: {
    value?: number | null;
    median?: number | null;
    std?: number | null;
    min?: number | null;
    max?: number | null;
    ci95_low?: number | null;
    ci95_high?: number | null;
    sample_size: number;
    aggregation_method: string;
    is_available: boolean;
    unavailable_reason?: string | null;
    comparator_config?: string;
  };
  breakdown: {
    numerator?: number | null;
    denominator?: number | null;
    numerator_label?: string | null;
    denominator_label?: string | null;
    confusion_matrix?: { labels: string[]; matrix: Record<string, Record<string, number>> } | null;
    calibration_bins?: Array<{ bin: string; count: number; avg_conf?: number | null; accuracy?: number | null }> | null;
    stress_scenarios?: Array<{ name: string; passed: boolean; detail: string }> | null;
    mcp_details?: Record<string, any> | null;
    human_details?: Record<string, any> | null;
  };
  comparisons: {
    all_configurations: MetricComparisonRow[];
    baselines: MetricComparisonRow[];
    ablations: MetricComparisonRow[];
  };
  domain_breakdown: Array<{
    dataset_id: string;
    domain: string;
    mean_value: number;
    observations: number;
  }>;
  statistical_reliability: {
    available: boolean;
    applies_directly_to_metric: boolean;
    significance_level: number;
    repetitions: number;
    total_gap_instances: number;
    note: string;
    comparisons: Array<{
      comparator_id: string;
      comparator_name: string;
      mcnemar_p_value?: number | null;
      mcnemar_p_value_bonferroni?: number | null;
      discordant_pairs?: number;
      b_full_only_correct?: number;
      c_baseline_only_correct?: number;
      n_paired?: number;
      low_power_warning: boolean;
      permutation_mean_diff?: number | null;
      permutation_p_value?: number | null;
      cohens_d?: number | null;
    }>;
  };
  interpretation: {
    summary: string;
    what_can_conclude: string[];
    what_cannot_conclude: string[];
    study_limitations_context: {
      is_fixed_corpus: boolean;
      total_gap_instances: number;
      repetitions: number;
      low_statistical_power: boolean;
    };
  };
  related_metrics: Array<{
    id: string;
    slug: string;
    displayName: string;
    abbreviation: string;
    category: string;
    preferredDirection: string;
  }>;
}
