"""Strict Pydantic v2 schemas for Live LLM baseline inputs, predictions, and telemetry."""

from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field, field_validator
from backend.app.services.assessment.gap_assessment_engine import VALID_CLASSIFICATIONS

CanonicalGapClassification = Literal[
    "strong_research_opportunity",
    "promising_requires_further_investigation",
    "partially_addressed_research_gap",
    "insufficiently_supported_research_gap",
    "already_addressed_or_substantially_resolved",
    "inconclusive_due_to_insufficient_coverage",
]

# Verify compile-time alignment with Phase 7 canonical enum
assert set(VALID_CLASSIFICATIONS) == {
    "strong_research_opportunity",
    "promising_requires_further_investigation",
    "partially_addressed_research_gap",
    "insufficiently_supported_research_gap",
    "already_addressed_or_substantially_resolved",
    "inconclusive_due_to_insufficient_coverage",
}


class LiveLLMEvidenceItem(BaseModel):
    """Supporting or counterevidence citation item emitted by a live LLM."""

    paper_id: str = Field(..., min_length=1, max_length=200)
    passage_id: Optional[str] = Field(None, max_length=200)
    quote: str = Field("", max_length=2000)
    relationship: str = Field("supporting", max_length=80)
    claim: str = Field("", max_length=1000)


class LiveLLMGapPrediction(BaseModel):
    """Canonical structured output expected from Baseline E and Baseline F."""

    candidate_gap_id: str = Field(..., min_length=1, max_length=200)
    classification: CanonicalGapClassification
    confidence: float = Field(..., ge=0.0, le=1.0)
    cited_paper_ids: List[str] = Field(default_factory=list, max_length=50)
    supporting_evidence: List[LiveLLMEvidenceItem] = Field(default_factory=list, max_length=30)
    counterevidence: List[LiveLLMEvidenceItem] = Field(default_factory=list, max_length=30)
    coverage_limitations: List[str] = Field(default_factory=list, max_length=20)
    addressed_components: List[str] = Field(default_factory=list, max_length=20)
    unresolved_components: List[str] = Field(default_factory=list, max_length=20)
    reasoning: str = Field("", max_length=4000)

    @field_validator("classification", mode="before")
    @classmethod
    def _normalize_classification(cls, v: Any) -> Any:
        if isinstance(v, str):
            return v.strip().lower()
        return v


class LiveLLMConfigInput(BaseModel):
    """Non-secret configuration plus optional transient session key."""

    provider: str = Field(..., min_length=2, max_length=40)
    model: str = Field(..., min_length=1, max_length=150)
    api_key: Optional[str] = Field(None, repr=False, exclude=True)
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


class LiveLLMCallResult(BaseModel):
    """Normalized provider call outcome including telemetry, error category & cache status."""

    status: Literal["completed", "failed", "quota_limited", "cancelled"]
    provider: str
    requested_model: str
    provider_reported_model: Optional[str] = None
    raw_text: Optional[str] = None
    parsed_json: Optional[Dict[str, Any]] = None
    prediction: Optional[LiveLLMGapPrediction] = None
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    latency_ms: float = 0.0
    attempts: int = 1
    retries: int = 0
    from_cache: bool = False
    cache_lookup_ms: Optional[float] = None
    original_latency_ms: Optional[float] = None
    error_category: Optional[str] = None
    error_message: Optional[str] = None
    pricing_status: str = "unverified"
    cost_usd: Optional[float] = None
