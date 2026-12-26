"""Phase 10 Persistent Budget Governance & Atomic Reservation Models."""

from datetime import datetime
from typing import List, Optional
from sqlalchemy import String, Integer, Float, DateTime, Boolean, ForeignKey, Index, JSON, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.models.base import Base, generate_uuid, utc_now


class WorkflowBudgetPolicy(Base):
    """Persistent execution budget limits and usage counters per workflow run."""

    __tablename__ = "workflow_budget_policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_workflow_runs.id", ondelete="CASCADE"), unique=True, nullable=False
    )

    authorize_llm: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    max_llm_calls: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    used_llm_calls: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    max_llm_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    used_llm_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    max_estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    used_estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    # Logical workflow stage / query-batch counter (e.g. retrieve_literature / retrieve_counterevidence stage dispatches)
    max_provider_queries: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    used_provider_queries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Wire-level outbound HTTP attempt caps and counters (includes search, retries, 429/5xx, pagination, DOI fetches; excludes cache hits)
    max_provider_http_attempts: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, default=None)
    used_provider_http_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_pdf_http_attempts: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, default=None)
    used_pdf_http_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    provider_http_telemetry: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    max_stage_retries: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    max_total_runtime_seconds: Mapped[int] = mapped_column(Integer, default=1800, nullable=False)
    elapsed_runtime_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    committed_active_runtime_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

    workflow_run = relationship("ResearchWorkflowRun", back_populates="budget_policy")
    reservations: Mapped[List["WorkflowBudgetReservation"]] = relationship(
        "WorkflowBudgetReservation",
        back_populates="budget_policy",
        cascade="all, delete-orphan",
    )


class WorkflowBudgetReservation(Base):
    """Atomic budget reservation record preventing concurrent overspend across retries/phases."""

    __tablename__ = "workflow_budget_reservations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    budget_policy_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_budget_policies.id", ondelete="CASCADE"), nullable=False
    )
    workflow_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    stage_key: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(40), nullable=False)
    reserved_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    committed_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="reserved", nullable=False)  # reserved, committed, released

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

    budget_policy: Mapped["WorkflowBudgetPolicy"] = relationship(
        "WorkflowBudgetPolicy", back_populates="reservations"
    )

    __table_args__ = (
        Index("idx_wf_budget_res_run", "workflow_run_id", "status"),
    )


class WorkflowHttpAttemptReceipt(Base):
    """Idempotent DB receipt preventing duplicate charging for the same unique HTTP attempt key."""

    __tablename__ = "workflow_http_attempt_receipts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    attempt_key: Mapped[str] = mapped_column(String(160), nullable=False)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    result_used_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    __table_args__ = (
        UniqueConstraint("workflow_run_id", "attempt_key", name="uq_wf_http_attempt_key"),
        Index("idx_wf_http_receipt_run", "workflow_run_id"),
    )
