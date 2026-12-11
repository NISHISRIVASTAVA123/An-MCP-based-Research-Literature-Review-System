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
