"""Pydantic v2 Schemas for Phase 9 Experimental Evaluation, Benchmarking & Statistical Analysis."""

from datetime import datetime
from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field, ConfigDict


class BenchmarkDatasetCreateRequest(BaseModel):
    name: str = Field(..., min_length=3, max_length=200)
    domain: str = Field(..., min_length=2, max_length=120)
    version: str = Field("v1.0-frozen")
    research_topic: str = Field(..., min_length=3, max_length=400)
    research_objective: str = Field("")
    research_questions: List[str] = Field(default_factory=list)
    corpus_payload: Dict[str, Any] = Field(default_factory=dict)
    inclusion_criteria: List[str] = Field(default_factory=list)
    known_limitations: List[str] = Field(default_factory=list)


class BenchmarkAnnotationCreateRequest(BaseModel):
    target_entity_type: str
    target_ref: str
    expected_label: str
    expected_metadata: Dict[str, Any] = Field(default_factory=dict)
    annotator_id: str = "curated_reference"
    annotator_type: str = "expert_curated"
    agreement_group: Optional[str] = None
    notes: Optional[str] = None


class LiveLLMConfigRequest(BaseModel):
    """Optional configuration for Live LLM baselines (API key is transient and never stored)."""

    provider: str = Field(..., min_length=2, max_length=40)
    model: str = Field(..., min_length=1, max_length=150)
    api_key: Optional[str] = Field(None, repr=False)
    base_url: Optional[str] = Field(None, max_length=300)
    temperature: float = Field(0.0, ge=0.0, le=1.0)
    max_output_tokens: int = Field(1200, ge=64, le=4096)
    max_requests_per_experiment: Optional[int] = Field(None, ge=1, le=500)
    max_requests_per_minute: Optional[int] = Field(None, ge=1, le=120)
    max_requests_per_day: Optional[int] = Field(None, ge=1, le=2000)
    allow_paid_usage: bool = False
    confirm_free_tier_or_authorized: bool = False
    confirm_data_sharing: bool = False
    use_cache: bool = False
    execution_mode: Literal["fresh", "replay"] = "fresh"
    execution_profile: Literal["connectivity_test", "economical_pilot", "research_evaluation", "custom"] = "economical_pilot"


class LiveLLMTestConnectionRequest(BaseModel):
    provider: str = Field(..., min_length=2, max_length=40)
    model: str = Field(..., min_length=1, max_length=150)
    api_key: Optional[str] = Field(None, repr=False)
    base_url: Optional[str] = Field(None, max_length=300)
    allow_paid_usage: bool = False


class ExperimentEstimateRequest(BaseModel):
    dataset_id: Optional[str] = None
    dataset_ids: Optional[List[str]] = None
    selected_configurations: List[str] = Field(default_factory=lambda: ["full_framework", "live_llm_single_pass", "live_llm_structured"])
    repetitions: int = Field(1, ge=1, le=20)
    execution_profile: Literal["connectivity_test", "economical_pilot", "research_evaluation", "custom"] = "economical_pilot"
    max_output_tokens: int = Field(1200, ge=64, le=4096)
    max_requests_per_experiment: Optional[int] = Field(None, ge=1, le=500)


class ExperimentRunActionRequest(BaseModel):
    api_key: Optional[str] = Field(None, repr=False)


class ExperimentCreateRequest(BaseModel):
    name: str = Field(..., min_length=3, max_length=250)
    experiment_type: str = Field("comparative_benchmark")
    research_question: str = Field("RQ1-RQ8")
    dataset_id: Optional[str] = None
    dataset_ids: Optional[List[str]] = None
    evaluation_mode: str = Field("fixed_corpus")
    execution_profile: str = Field("custom")
    selected_configurations: Optional[List[str]] = None
    include_live_llm: bool = False
    llm_config: Optional[LiveLLMConfigRequest] = None
    system_configuration: Dict[str, Any] = Field(default_factory=dict)
    baseline_configurations: List[str] = Field(
        default_factory=lambda: ["baseline_d_summary", "baseline_c_sequential", "baseline_b_single_pass"]
    )
    ablation_configurations: List[str] = Field(
        default_factory=lambda: [
            "ablation_no_counterevidence",
            "ablation_no_claim_verification",
            "ablation_no_coverage_gates",
            "ablation_no_evidence_graph",
        ]
    )
    model_configuration: Dict[str, Any] = Field(
        default_factory=lambda: {"engine": "deterministic-v1.0", "temperature": 0.0, "llm_enabled": False}
    )
    repetitions: int = Field(1, ge=1, le=20)
    random_seed: int = Field(42)


class HumanEvaluationSubmitRequest(BaseModel):
    experiment_id: Optional[str] = None
    dataset_id: Optional[str] = None
    configuration_label: str
    reviewer_id: str
    is_blinded: bool = True
    scores: Dict[str, int]
    reviewer_comments: Optional[str] = None


class BenchmarkAnnotationResponse(BaseModel):
    id: str
    dataset_id: str
    target_entity_type: str
    target_ref: str
    expected_label: str
    expected_metadata: Dict[str, Any] = Field(default_factory=dict)
    annotator_id: str
    annotator_type: str
    agreement_group: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BenchmarkDatasetResponse(BaseModel):
    id: str
    name: str
    domain: str
    version: str
    dataset_source: str
    is_frozen: bool
    research_topic: str
    research_objective: str
    research_questions: List[str] = Field(default_factory=list)
    inclusion_criteria: List[str] = Field(default_factory=list)
    known_limitations: List[str] = Field(default_factory=list)
    annotations_count: int = 0
    papers_count: int = 0
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ExperimentRunResponse(BaseModel):
    id: str
    experiment_id: str
    run_number: int
    configuration_name: str
    status: str
    duration_ms: float
    memory_mb_delta: float
    db_query_count: int
    payload_token_estimate: int
    llm_tokens_used: Optional[int] = None
    llm_cost_usd: Optional[float] = None
    raw_outputs: Dict[str, Any] = Field(default_factory=dict)
    error_message: Optional[str] = None
    started_at: datetime
    completed_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EvaluationResultResponse(BaseModel):
    id: str
    experiment_id: str
    experiment_run_id: Optional[str] = None
    phase_scope: str
    configuration_name: str
    metric_name: str
    metric_value: Optional[float] = None
    sample_size: int
    metric_metadata: Dict[str, Any] = Field(default_factory=dict)
    is_available: bool
    unavailable_reason: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HumanEvaluationResponse(BaseModel):
    id: str
    experiment_id: Optional[str] = None
    dataset_id: Optional[str] = None
    configuration_label: str
    reviewer_id: str
    is_blinded: bool
    scores: Dict[str, int] = Field(default_factory=dict)
    overall_mean: float
    reviewer_comments: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class Phase9ComparisonReportResponse(BaseModel):
    id: str
    experiment_id: str
    report_title: str
    statistical_summary: Dict[str, Any] = Field(default_factory=dict)
    markdown_content: str
    limitations: List[str] = Field(default_factory=list)
    generated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ExperimentSummaryResponse(BaseModel):
    id: str
    name: str
    experiment_type: str
    research_question: str
    dataset_id: Optional[str] = None
    repetitions: int
    random_seed: int
    status: str
    current_stage: str
    known_limitations: List[str] = Field(default_factory=list)
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ExperimentDetailResponse(ExperimentSummaryResponse):
    system_configuration: Dict[str, Any] = Field(default_factory=dict)
    baseline_configurations: List[str] = Field(default_factory=list)
    ablation_configurations: List[str] = Field(default_factory=list)
    model_configuration: Dict[str, Any] = Field(default_factory=dict)
    runs: List[ExperimentRunResponse] = Field(default_factory=list)
    results: List[EvaluationResultResponse] = Field(default_factory=list)
    comparison_reports: List[Phase9ComparisonReportResponse] = Field(default_factory=list)
