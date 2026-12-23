export type WorkflowExecutionMode = 'autonomous' | 'collaborative' | 'guided';
export type WorkflowApprovalPolicy =
  | 'auto_draft'
  | 'review_strategy'
  | 'collaborative'
  | 'strict_checkpoints'
  | 'guided';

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
  status: string;
  current_stage_key?: string | null;
  recovery_attempt_count: number;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
  stages: WorkflowStageExecution[];
  checkpoints: WorkflowCheckpoint[];
  budget?: WorkflowBudgetStatus | null;
}

export interface WorkflowEvent {
  id: string;
  workflow_run_id: string;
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
  tool_name: string;
  transport: string;
  correlation_id?: string | null;
  status: string;
  latency_ms: number;
  result_summary: Record<string, any>;
  error_message?: string | null;
  created_at: string;
}
