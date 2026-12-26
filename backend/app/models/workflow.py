"""Phase 10 Persistent Autonomous MCP Workflow Models."""

from datetime import datetime
from typing import List, Optional
from sqlalchemy import (
    String,
    Integer,
    Float,
    Text,
    JSON,
    DateTime,
    Boolean,
    ForeignKey,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.models.base import Base, generate_uuid, utc_now


class ResearchWorkflowRun(Base):
    """Top-level persistent state record for a Phase 10 research workflow execution."""

    __tablename__ = "research_workflow_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    research_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_requests.id", ondelete="CASCADE"), nullable=False
    )
    run_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    execution_mode: Mapped[str] = mapped_column(String(40), default="autonomous", nullable=False)
    approval_policy: Mapped[str] = mapped_column(String(50), default="auto_draft", nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="created", nullable=False)

    current_stage_key: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    active_step_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    configuration_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    checkpoint_policies: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    recovery_attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    worker_owner: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    worker_lease_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    paused_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

    stages: Mapped[List["WorkflowStageExecution"]] = relationship(
        "WorkflowStageExecution",
        back_populates="workflow_run",
        cascade="all, delete-orphan",
        order_by="WorkflowStageExecution.execution_order",
    )
    checkpoints: Mapped[List["WorkflowCheckpoint"]] = relationship(
        "WorkflowCheckpoint",
        back_populates="workflow_run",
        cascade="all, delete-orphan",
    )
    events: Mapped[List["WorkflowEvent"]] = relationship(
        "WorkflowEvent",
        back_populates="workflow_run",
        cascade="all, delete-orphan",
        order_by="WorkflowEvent.sequence_number",
    )
    interventions: Mapped[List["HumanIntervention"]] = relationship(
        "HumanIntervention",
        back_populates="workflow_run",
        cascade="all, delete-orphan",
    )
    budget_policy: Mapped[Optional["WorkflowBudgetPolicy"]] = relationship(
        "WorkflowBudgetPolicy",
        back_populates="workflow_run",
        uselist=False,
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("idx_wf_runs_request", "research_request_id"),
        Index("idx_wf_runs_status", "status"),
    )


class WorkflowStageExecution(Base):
    """Per-stage persistent execution state and dependencies inside a workflow run."""

    __tablename__ = "workflow_stage_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    stage_key: Mapped[str] = mapped_column(String(80), nullable=False)
    phase_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    display_name: Mapped[str] = mapped_column(String(150), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    execution_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_recorded_runtime_attempt: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    depends_on: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    input_snapshot_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    output_artifact_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    output_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    warnings: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    duration_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cumulative_duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

    workflow_run: Mapped["ResearchWorkflowRun"] = relationship("ResearchWorkflowRun", back_populates="stages")

    __table_args__ = (
        Index("idx_wf_stages_run", "workflow_run_id"),
        Index("idx_wf_stages_key", "workflow_run_id", "stage_key"),
    )


class WorkflowCheckpoint(Base):
    """Saved checkpoint for crash recovery, approval gates, and selective resume."""

    __tablename__ = "workflow_checkpoints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    stage_execution_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("workflow_stage_executions.id", ondelete="SET NULL"), nullable=True
    )
    stage_key: Mapped[str] = mapped_column(String(80), nullable=False)
    checkpoint_type: Mapped[str] = mapped_column(String(50), default="stage_boundary", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="saved", nullable=False)

    state_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    artifact_versions: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    decision_by: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    decision_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    workflow_run: Mapped["ResearchWorkflowRun"] = relationship("ResearchWorkflowRun", back_populates="checkpoints")

    __table_args__ = (
        Index("idx_wf_checkpoints_run", "workflow_run_id"),
        Index("idx_wf_checkpoints_status", "status"),
    )


class WorkflowEvent(Base):
    """Append-only ordered execution & audit event feed for a workflow run."""

    __tablename__ = "workflow_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    stage_execution_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("workflow_stage_executions.id", ondelete="SET NULL"), nullable=True
    )
    sequence_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="info", nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    workflow_run: Mapped["ResearchWorkflowRun"] = relationship("ResearchWorkflowRun", back_populates="events")

    __table_args__ = (
        Index("idx_wf_events_run_seq", "workflow_run_id", "sequence_number"),
    )


class HumanIntervention(Base):
    """Validated human-in-the-loop edits, uploads, overrides, and structured instructions."""

    __tablename__ = "human_interventions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    research_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_requests.id", ondelete="CASCADE"), nullable=False
    )
    intervention_type: Mapped[str] = mapped_column(String(80), nullable=False)
    target_entity_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    target_entity_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    raw_instruction: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    structured_payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    validation_errors: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    impact_analysis: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    submitted_by: Mapped[str] = mapped_column(String(120), default="researcher", nullable=False)
    applied_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    workflow_run: Mapped["ResearchWorkflowRun"] = relationship("ResearchWorkflowRun", back_populates="interventions")

    __table_args__ = (
        Index("idx_wf_interventions_run", "workflow_run_id"),
        Index("idx_wf_interventions_req", "research_request_id"),
    )


class ArtifactLineageRecord(Base):
    """Tracks scientific artifact provenance versions and upstream dependency lineage."""

    __tablename__ = "artifact_lineage_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    research_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_requests.id", ondelete="CASCADE"), nullable=False
    )
    stage_key: Mapped[str] = mapped_column(String(80), nullable=False)
    artifact_type: Mapped[str] = mapped_column(String(80), nullable=False)
    artifact_id: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    parent_artifact_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    input_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    superseded_by_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    __table_args__ = (
        Index("idx_lineage_run_stage", "workflow_run_id", "stage_key"),
        Index("idx_lineage_artifact", "artifact_type", "artifact_id"),
    )


class McpInvocationTrace(Base):
    """Persistent execution audit trail for every live MCP ClientSession tool invocation."""

    __tablename__ = "mcp_invocation_traces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_run_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("research_workflow_runs.id", ondelete="CASCADE"), nullable=True
    )
    stage_execution_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("workflow_stage_executions.id", ondelete="SET NULL"), nullable=True
    )
    tool_name: Mapped[str] = mapped_column(String(120), nullable=False)
    transport: Mapped[str] = mapped_column(String(40), default="mcp_stdio", nullable=False)
    session_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    correlation_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    arguments_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="started", nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    result_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    __table_args__ = (
        Index("idx_mcp_traces_run", "workflow_run_id"),
        Index("idx_mcp_traces_tool", "tool_name"),
    )
