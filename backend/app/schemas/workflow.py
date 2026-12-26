"""Phase 10 Persistent Autonomous MCP Workflow Pydantic Schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class WorkflowBudgetInput(BaseModel):
    authorize_llm: bool = False
    max_llm_calls: int = Field(default=0, ge=0)
    max_llm_tokens: int = Field(default=0, ge=0)
    max_estimated_cost_usd: float = Field(default=0.0, ge=0.0)
    max_provider_queries: int = Field(default=200, ge=0)
    max_provider_http_attempts: Optional[int] = Field(default=None, ge=0)
    max_pdf_http_attempts: Optional[int] = Field(default=None, ge=0)
    max_stage_retries: int = Field(default=2, ge=0, le=5)
    max_total_runtime_seconds: int = Field(default=1800, ge=30)


class WorkflowStartRequest(BaseModel):
    execution_mode: str = Field(default="autonomous", pattern="^(autonomous|collaborative|guided)$")
    approval_policy: Optional[str] = Field(
        default=None,
        pattern="^(auto_draft|review_strategy|collaborative|strict_checkpoints|guided)$",
    )
    checkpoint_policies: Dict[str, Any] = Field(default_factory=dict)
    budget: WorkflowBudgetInput = Field(default_factory=WorkflowBudgetInput)
    start_immediately: bool = True
    background: bool = True


class WorkflowStageExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: str
    stage_key: str
    phase_number: int
    display_name: str
    status: str
    execution_order: int
    attempt_count: int
    depends_on: List[str] = Field(default_factory=list)
    input_snapshot_hash: Optional[str] = None
    output_artifact_ids: List[str] = Field(default_factory=list)
    output_summary: Dict[str, Any] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_ms: Optional[float] = None
    cumulative_duration_ms: float = 0.0


class WorkflowCheckpointResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: str
    stage_execution_id: Optional[str] = None
    stage_key: str
    checkpoint_type: str
    status: str
    state_snapshot: Dict[str, Any] = Field(default_factory=dict)
    artifact_versions: Dict[str, Any] = Field(default_factory=dict)
    decision_by: Optional[str] = None
    decision_notes: Optional[str] = None
    decided_at: Optional[datetime] = None
    created_at: datetime


class WorkflowEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: str
    stage_execution_id: Optional[str] = None
    sequence_number: int
    event_type: str
    severity: str
    message: str
    payload: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class WorkflowBudgetStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: str
    authorize_llm: bool
    max_llm_calls: int
    used_llm_calls: int
    max_llm_tokens: int
    used_llm_tokens: int
    max_estimated_cost_usd: float
    used_estimated_cost_usd: float
    max_provider_queries: int
    used_provider_queries: int
    max_provider_http_attempts: Optional[int] = None
    used_provider_http_attempts: int = 0
    max_pdf_http_attempts: Optional[int] = None
    used_pdf_http_attempts: int = 0
    total_external_http_attempts: int = 0
    provider_http_telemetry: Dict[str, Any] = Field(default_factory=dict)
    max_stage_retries: int
    max_total_runtime_seconds: int
    elapsed_runtime_seconds: float
    committed_active_runtime_seconds: float = 0.0
    active_reservations_count: int = 0


class WorkflowRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    research_request_id: str
    run_number: int
    execution_mode: str
    approval_policy: str
    status: str
    current_stage_key: Optional[str] = None
    active_step_id: Optional[str] = None
    configuration_snapshot: Dict[str, Any] = Field(default_factory=dict)
    checkpoint_policies: Dict[str, Any] = Field(default_factory=dict)
    recovery_attempt_count: int = 0
    worker_owner: Optional[str] = None
    worker_lease_expires_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    paused_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    error_message: Optional[str] = None
    error_details: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime
    stages: List[WorkflowStageExecutionResponse] = Field(default_factory=list)
    checkpoints: List[WorkflowCheckpointResponse] = Field(default_factory=list)
    budget: Optional[WorkflowBudgetStatusResponse] = None


class WorkflowCheckpointDecisionRequest(BaseModel):
    decision_by: str = "researcher"
    notes: Optional[str] = None


class WorkflowFinalApprovalRequest(WorkflowCheckpointDecisionRequest):
    expected_report_version: int = Field(ge=1)
    expected_snapshot_hash: str = Field(min_length=1, description="Reviewed manuscript snapshot hash from report details")
    acknowledged_warnings: Optional[List[str]] = None


class HumanInterventionRequest(BaseModel):
    intervention_type: str
    target_entity_type: Optional[str] = None
    target_entity_id: Optional[str] = None
    raw_instruction: Optional[str] = None
    structured_payload: Dict[str, Any] = Field(default_factory=dict)
    expected_version_token: Optional[str] = None
    submitted_by: str = "researcher"
    auto_recompute: bool = True


class HumanInterventionDiscardRequest(BaseModel):
    intervention_id: Optional[str] = None
    raw_instruction: Optional[str] = None
    discarded_by: str = "researcher"
    reason: str = "Discarded by researcher"
    auto_resume: bool = True


class HumanInterventionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: str
    research_request_id: str
    intervention_type: str
    target_entity_type: Optional[str] = None
    target_entity_id: Optional[str] = None
    raw_instruction: Optional[str] = None
    structured_payload: Dict[str, Any] = Field(default_factory=dict)
    validation_status: str
    validation_errors: List[str] = Field(default_factory=list)
    impact_analysis: Dict[str, Any] = Field(default_factory=dict)
    status: str
    submitted_by: str
    applied_at: Optional[datetime] = None
    created_at: datetime


class McpInvocationTraceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: Optional[str] = None
    stage_execution_id: Optional[str] = None
    tool_name: str
    transport: str
    session_id: Optional[str] = None
    correlation_id: Optional[str] = None
    arguments_digest: str
    status: str
    latency_ms: float
    result_summary: Dict[str, Any] = Field(default_factory=dict)
    error_message: Optional[str] = None
    created_at: datetime
