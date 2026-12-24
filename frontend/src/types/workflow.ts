export type WorkflowExecutionMode = 'autonomous' | 'collaborative' | 'guided';
export type WorkflowApprovalPolicy =
  | 'auto_draft'
  | 'review_strategy'
  | 'collaborative'
  | 'strict_checkpoints'
  | 'guided';

export type WorkflowStatus =
  | 'created'
  | 'queued'
  | 'running'
  | 'pausing'
  | 'cancelling'
  | 'paused'
  | 'paused_budget_limit'
  | 'waiting_for_approval'
  | 'waiting_for_human_input'
  | 'interrupted_by_restart'
  | 'failed'
  | 'cancelled'
  | 'completed'
  | 'completed_with_warnings'
  | 'completed_insufficient_evidence';

export type InterventionType =
  | 'edit_strategy_queries'
  | 'screening_override'
  | 'add_user_paper'
  | 'upload_paper_pdf'
  | 'edit_extracted_evidence'
  | 'edit_candidate_gap'
  | 'override_counterevidence'
  | 'override_claim_verification'
  | 'reject_claim_relationship'
  | 'reclassify_gap_assessment'
  | 'edit_report_section'
  | 'adjust_scope_or_criteria'
  | 'natural_language_instruction';

export interface WorkflowBudgetInput {
  authorize_llm: boolean;
  max_llm_calls: number;
  max_llm_tokens?: number;
  max_estimated_cost_usd?: number;
  max_provider_queries: number;
  max_stage_retries?: number;
  max_total_runtime_seconds?: number;
}

export interface WorkflowStartPayload {
  execution_mode: WorkflowExecutionMode;
  approval_policy?: WorkflowApprovalPolicy;
  checkpoint_policies?: Record<string, any>;
  budget: WorkflowBudgetInput;
  start_immediately?: boolean;
  background?: boolean;
}

export interface WorkflowStageExecution {
  id: string;
  workflow_run_id: string;
  stage_key: string;
  phase_number: number;
  display_name: string;
  status: string;
  execution_order: number;
  attempt_count: number;
  depends_on: string[];
  input_snapshot_hash?: string | null;
  output_artifact_ids: string[];
  output_summary: Record<string, any>;
  warnings: string[];
  error_message?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  duration_ms?: number | null;
}

export interface WorkflowCheckpoint {
  id: string;
  workflow_run_id: string;
  stage_execution_id?: string | null;
  stage_key: string;
  checkpoint_type: string;
  status: string;
  state_snapshot: Record<string, any>;
  artifact_versions: Record<string, any>;
  decision_by?: string | null;
  decision_notes?: string | null;
  decided_at?: string | null;
  created_at: string;
}

export interface WorkflowBudgetStatus {
  id: string;
  workflow_run_id: string;
  authorize_llm: boolean;
  max_llm_calls: number;
  used_llm_calls: number;
  max_llm_tokens: number;
  used_llm_tokens: number;
  max_estimated_cost_usd: number;
  used_estimated_cost_usd: number;
  max_provider_queries: number;
  used_provider_queries: number;
  max_stage_retries: number;
  max_total_runtime_seconds: number;
  elapsed_runtime_seconds: number;
  active_reservations_count: number;
}

export interface WorkflowRun {
  id: string;
  research_request_id: string;
  run_number: number;
  execution_mode: WorkflowExecutionMode;
  approval_policy: WorkflowApprovalPolicy;
  status: WorkflowStatus | string;
  current_stage_key?: string | null;
  active_step_id?: string | null;
  configuration_snapshot: Record<string, any>;
  checkpoint_policies: Record<string, any>;
  recovery_attempt_count: number;
  worker_owner?: string | null;
  worker_lease_expires_at?: string | null;
  started_at?: string | null;
  paused_at?: string | null;
  completed_at?: string | null;
  cancelled_at?: string | null;
  error_message?: string | null;
  error_details: Record<string, any>;
  created_at: string;
  updated_at: string;
  stages: WorkflowStageExecution[];
  checkpoints: WorkflowCheckpoint[];
  budget?: WorkflowBudgetStatus | null;
}

export interface WorkflowEvent {
  id: string;
  workflow_run_id: string;
  stage_execution_id?: string | null;
  sequence_number: number;
  event_type: string;
  severity: string;
  message: string;
  payload: Record<string, any>;
  created_at: string;
}

export interface McpInvocationTrace {
  id: string;
  workflow_run_id?: string | null;
  stage_execution_id?: string | null;
  tool_name: string;
  transport: string;
  session_id?: string | null;
  correlation_id?: string | null;
  arguments_digest: string;
  status: string;
  latency_ms: number;
  result_summary: Record<string, any>;
  error_message?: string | null;
  created_at: string;
}

export interface ArtifactLineageRecord {
  id: string;
  stage_key: string;
  artifact_type: string;
  artifact_id: string;
  version: number;
  is_current: boolean;
  parent_artifact_ids: string[];
  superseded_by_id?: string | null;
  created_at: string;
}

export interface HumanInterventionRequestPayload {
  intervention_type: InterventionType;
  target_entity_type?: string;
  target_entity_id?: string;
  raw_instruction?: string;
  structured_payload?: Record<string, any>;
  expected_version_token?: string;
  submitted_by?: string;
  auto_recompute?: boolean;
}

export interface InterventionPreviewResponse {
  is_valid: boolean;
  validation_errors: string[];
  resolved_intervention_type?: string;
  normalized_payload?: Record<string, any>;
  impact_analysis: {
    intervention_type?: string;
    root_stages?: string[];
    affected_stages?: string[];
    preserved_upstream_stages?: string[];
  };
  preview_snapshot_hash: string;
}

export interface HumanInterventionRecord {
  id: string;
  workflow_run_id: string;
  research_request_id: string;
  intervention_type: string;
  target_entity_type?: string | null;
  target_entity_id?: string | null;
  raw_instruction?: string | null;
  structured_payload: Record<string, any>;
  validation_status: string;
  validation_errors: string[];
  impact_analysis: Record<string, any>;
  status: string;
  submitted_by: string;
  applied_at?: string | null;
  created_at: string;
}

export interface StagedPdfUploadResponse {
  staged_upload_id: string;
  workflow_run_id: string;
  paper_id: string;
  filename: string;
  file_size_bytes: number;
  sha256: string;
  expires_at: string;
}
