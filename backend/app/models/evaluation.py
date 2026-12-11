"""Experimental Evaluation, Benchmarking, Ablations & Human Validation Models (Phase 9).

Seven lean additive tables persisting frozen benchmark datasets, expert ground-truth
annotations, reproducible experiments & runs, metric measurements, blinded human
evaluations, and comparative statistical/calibration summaries without mutating
Phases 1–8 records.
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from sqlalchemy import (
    String,
    Integer,
    Text,
    JSON,
    DateTime,
    ForeignKey,
    Boolean,
    Float,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.models.base import Base, generate_uuid, utc_now


class BenchmarkDataset(Base):
    """Versioned, leakage-protected multi-domain benchmark dataset."""

    __tablename__ = "benchmark_datasets"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    domain: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[str] = mapped_column(String(40), default="v1.0-frozen", nullable=False)
    dataset_source: Mapped[str] = mapped_column(
        String(60), default="curated_evaluation_corpus", nullable=False
    )  # curated_evaluation_corpus, project_snapshot, stress_fixture
    is_frozen: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    research_topic: Mapped[str] = mapped_column(String(400), nullable=False)
    research_objective: Mapped[str] = mapped_column(Text, default="", nullable=False)
    research_questions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    corpus_payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    inclusion_criteria: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    known_limitations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    source_request_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("research_requests.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    annotations: Mapped[List["BenchmarkAnnotation"]] = relationship(
        "BenchmarkAnnotation", back_populates="dataset", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_bd_domain", "domain"),
        Index("idx_bd_source", "dataset_source"),
    )


class BenchmarkAnnotation(Base):
    """Reference ground-truth annotations strictly separated from runtime model outputs."""

    __tablename__ = "benchmark_annotations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    dataset_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("benchmark_datasets.id", ondelete="CASCADE"), nullable=False
    )
    target_entity_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # paper, counterevidence, claim, gap, ranking
    target_ref: Mapped[str] = mapped_column(String(120), nullable=False)
    expected_label: Mapped[str] = mapped_column(String(100), nullable=False)
    expected_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    annotator_id: Mapped[str] = mapped_column(String(80), default="curated_reference", nullable=False)
    annotator_type: Mapped[str] = mapped_column(String(50), default="expert_curated", nullable=False)
    agreement_group: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    dataset: Mapped["BenchmarkDataset"] = relationship("BenchmarkDataset", back_populates="annotations")

    __table_args__ = (
        Index("idx_ba_dataset", "dataset_id"),
        Index("idx_ba_type", "target_entity_type"),
    )


class Experiment(Base):
    """Top-level reproducible evaluation, baseline comparison, ablation, or stress study."""

    __tablename__ = "experiments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    experiment_type: Mapped[str] = mapped_column(
        String(60), default="comparative_benchmark", nullable=False
    )  # comparative_benchmark, ablation_study, mcp_benchmark, robustness_stress, phase_wise_eval, e2e_validation
    research_question: Mapped[str] = mapped_column(String(200), default="RQ1-RQ8", nullable=False)
    dataset_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("benchmark_datasets.id", ondelete="SET NULL"), nullable=True
    )

    system_configuration: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    baseline_configurations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    ablation_configurations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    model_configuration: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    repetitions: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    random_seed: Mapped[int] = mapped_column(Integer, default=42, nullable=False)
    status: Mapped[str] = mapped_column(
        String(40), default="created", nullable=False
    )  # created, running, completed, failed, cancelled
    current_stage: Mapped[str] = mapped_column(String(80), default="initialized", nullable=False)
    known_limitations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

    runs: Mapped[List["ExperimentRun"]] = relationship(
        "ExperimentRun", back_populates="experiment", cascade="all, delete-orphan"
    )
    results: Mapped[List["EvaluationResult"]] = relationship(
        "EvaluationResult", back_populates="experiment", cascade="all, delete-orphan"
    )
    comparison_reports: Mapped[List["Phase9ComparisonReport"]] = relationship(
        "Phase9ComparisonReport", back_populates="experiment", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_exp_type", "experiment_type"),
        Index("idx_exp_status", "status"),
    )


class ExperimentRun(Base):
    """Individual execution record (baseline, ablation, or full system) preserving failures."""

    __tablename__ = "experiment_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    experiment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False
    )
    run_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    configuration_name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="completed", nullable=False)

    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    memory_mb_delta: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    db_query_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    payload_token_estimate: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    llm_tokens_used: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    llm_cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    raw_outputs: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    completed_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    experiment: Mapped["Experiment"] = relationship("Experiment", back_populates="runs")

    __table_args__ = (Index("idx_exprun_exp", "experiment_id"),)


class EvaluationResult(Base):
    """Normalized Phase 1–9 metric row linking exact configuration, sample size, CI & unavailability notes."""

    __tablename__ = "evaluation_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    experiment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False
    )
    experiment_run_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("experiment_runs.id", ondelete="CASCADE"), nullable=True
    )
    phase_scope: Mapped[str] = mapped_column(String(40), default="end_to_end", nullable=False)
    configuration_name: Mapped[str] = mapped_column(String(120), nullable=False)
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False)
    metric_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sample_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    metric_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    unavailable_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    experiment: Mapped["Experiment"] = relationship("Experiment", back_populates="results")

    __table_args__ = (
        Index("idx_evres_exp", "experiment_id"),
        Index("idx_evres_metric", "metric_name"),
    )


class HumanEvaluationRecord(Base):
    """Genuine blinded human-reviewer rubric scores (1–5 scale); never auto-fabricated."""

    __tablename__ = "human_evaluation_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    experiment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("experiments.id", ondelete="SET NULL"), nullable=True
    )
    dataset_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("benchmark_datasets.id", ondelete="SET NULL"), nullable=True
    )
    configuration_label: Mapped[str] = mapped_column(String(120), nullable=False)
    reviewer_id: Mapped[str] = mapped_column(String(100), nullable=False)
    is_blinded: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    scores: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    overall_mean: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    reviewer_comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    __table_args__ = (Index("idx_humaneval_exp", "experiment_id"),)


class Phase9ComparisonReport(Base):
    """Stored comparative statistical, calibration & experimental evaluation report summary."""

    __tablename__ = "phase9_comparison_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    experiment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False
    )
    report_title: Mapped[str] = mapped_column(String(300), nullable=False)
    statistical_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    markdown_content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    limitations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    experiment: Mapped["Experiment"] = relationship("Experiment", back_populates="comparison_reports")

    __table_args__ = (Index("idx_p9rep_exp", "experiment_id"),)


class LiveLLMPrediction(Base):
    """Per-case prediction, validation, token usage & error audit for Baseline E/F (Phase 9 Extension)."""

    __tablename__ = "live_llm_predictions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    experiment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False
    )
    experiment_run_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("experiment_runs.id", ondelete="CASCADE"), nullable=True
    )
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False)
    configuration_name: Mapped[str] = mapped_column(String(80), nullable=False)
    repetition_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    candidate_gap_id: Mapped[str] = mapped_column(String(120), nullable=False)

    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    requested_model: Mapped[str] = mapped_column(String(150), nullable=False)
    provider_reported_model: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    prompt_version: Mapped[str] = mapped_column(String(60), nullable=False)
    prompt_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    input_corpus_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    context_limited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    status: Mapped[str] = mapped_column(String(40), nullable=False)  # completed, failed, quota_limited, cancelled
    error_category: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    classification: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    prediction_payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    validation_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    input_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    retries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    from_cache: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pricing_status: Mapped[str] = mapped_column(String(60), default="unverified", nullable=False)
    cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    __table_args__ = (
        Index("idx_llmpred_exp_cfg_rep", "experiment_id", "configuration_name", "repetition_number"),
        Index("idx_llmpred_case", "experiment_id", "dataset_id", "candidate_gap_id"),
    )


class LLMResponseCache(Base):
    """Persistent development replay cache (never stores raw API keys)."""

    __tablename__ = "llm_response_cache"

    cache_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(150), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(60), nullable=False)
    prompt_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    input_corpus_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    candidate_gap_id: Mapped[str] = mapped_column(String(120), nullable=False)
    baseline_configuration: Mapped[str] = mapped_column(String(80), nullable=False)
    original_latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    response_payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
