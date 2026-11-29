"""Pydantic v2 Schemas for Coverage-Aware Research-Gap Assessment & Prioritization (Phase 7)."""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class CoverageAssessmentStartRequest(BaseModel):
    """Trigger parameters for literature coverage assessment."""

    methodology_version: str = "cov-v1.0"
    include_counterevidence: bool = True
    include_claim_verification: bool = True


class GapAssessmentStartRequest(BaseModel):
    """Trigger parameters for coverage-aware gap assessment."""

    initiated_by: str = "researcher"
    use_llm: bool = False
    model_version: str = "deterministic-phase7-v1.0"
    prompt_version: str = "v1.0-gap-assess"
    methodology_version: str = "p7-v1.0"
    generate_directions: bool = True
    reassess_coverage: bool = True


class GapRankingRequest(BaseModel):
    """Trigger parameters for opportunity prioritization & ranking."""

    sort_by: Optional[str] = Field(
        default=None,
        description="Optional single dimension sort: evidence_support, novelty_potential, counterevidence_resistance, literature_coverage, research_significance, research_feasibility, claim_consistency, composite",
    )
    ranking_methodology_version: str = "rank-v1.0"


class GapAssessmentReviewRequest(BaseModel):
    """Human-in-the-loop review update preserving original automated classification."""

    reviewer_id: str = "researcher"
    action: str = Field(
        default="confirm",
        description="confirm, reclassify, edit_description, flag_for_investigation, approve_refined_gap, reject_unsupported, request_reassessment",
    )
    revised_classification: Optional[str] = None
    revised_description: Optional[str] = None
    reviewer_comment: str = ""


class CoverageDimensionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    coverage_assessment_id: str
    dimension_name: str
    observed_data: Dict[str, Any] = Field(default_factory=dict)
    expected_scope: Optional[str] = None
    dimension_score: Optional[float] = None
    dimension_status: str
    confidence_level: str
    data_source: str
    inferred_notes: Optional[str] = None
    missing_information: List[str] = Field(default_factory=list)
    calculation_method: str
    explanation: str
    limitations: List[str] = Field(default_factory=list)
    assessed_at: datetime


class LiteratureCoverageAssessmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    research_request_id: str
    candidate_gap_id: Optional[str] = None
    coverage_status: str
    overall_coverage_score: Optional[float] = None
    coverage_confidence: float
    coverage_confidence_label: str
    assessment_method: str
    methodology_version: str
    assessable_dimensions_count: int
    missing_dimensions_count: int
    limitations: List[str] = Field(default_factory=list)
    source_snapshot: Dict[str, Any] = Field(default_factory=dict)
    is_current: bool
    generated_at: datetime
    dimensions: List[CoverageDimensionResponse] = Field(default_factory=list)


class GapAssessmentDimensionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    gap_assessment_id: str
    dimension_name: str
    dimension_score: Optional[float] = None
    dimension_status: str
    weight: float
    input_evidence: Dict[str, Any] = Field(default_factory=dict)
    evidence_references: List[str] = Field(default_factory=list)
    missing_data_handling: str
    calculation_rule: str
    explanation: str
    version: str


class ResidualResearchGapResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    research_request_id: str
    candidate_gap_id: str
    assessment_id: str
    original_gap_title: str
    original_gap_description: str
    refined_gap_description: str
    refinement_justification: str
    original_supporting_claims: List[str] = Field(default_factory=list)
    contradicted_claims: List[str] = Field(default_factory=list)
    qualified_claims: List[str] = Field(default_factory=list)
    remaining_supported_claims: List[str] = Field(default_factory=list)
    unresolved_claims: List[str] = Field(default_factory=list)
    addressed_components: List[str] = Field(default_factory=list)
    remaining_unexplored_components: List[str] = Field(default_factory=list)
    relevant_counterevidence: List[str] = Field(default_factory=list)
    coverage_limitations: List[str] = Field(default_factory=list)
    residual_opportunity: str
    supporting_evidence_references: List[str] = Field(default_factory=list)
    version: int
    created_at: datetime


class ResearchDirectionRecommendationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    research_request_id: str
    candidate_gap_id: str
    assessment_id: str
    research_problem: str
    accomplished_in_existing_work: str
    remaining_unresolved: str
    why_it_matters: str
    proposed_methodology: str
    potential_techniques: List[str] = Field(default_factory=list)
    evaluation_strategy: str
    potential_datasets: List[str] = Field(default_factory=list)
    expected_contribution: str
    feasibility_notes: str
    supporting_evidence: List[str] = Field(default_factory=list)
    evidence_supported_points: List[str] = Field(default_factory=list)
    model_generated_suggestions: List[str] = Field(default_factory=list)
    validation_needed_points: List[str] = Field(default_factory=list)
    further_literature_to_investigate: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    generated_at: datetime


class GapAssessmentReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    assessment_id: str
    candidate_gap_id: str
    reviewer_id: str
    original_classification: str
    revised_classification: Optional[str] = None
    action: str
    revised_description: Optional[str] = None
    reviewer_comment: str
    review_status: str
    created_at: datetime


class ResearchGapAssessmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    research_request_id: str
    candidate_gap_id: str
    gap_title: Optional[str] = None
    original_gap_description: Optional[str] = None
    coverage_assessment_id: str
    assessment_status: str
    final_classification: str
    original_automated_classification: str
    classification_confidence: float
    composite_decision_indicator: Optional[float] = None
    coverage_gate_applied: Optional[str] = None
    residual_gap_description: str
    evidence_support_summary: str
    counterevidence_summary: str
    claim_consistency_summary: str
    research_significance: str
    research_feasibility: str
    research_contribution_potential: str
    assessment_explanation: str
    decision_rule_trace: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    unresolved_contradictions_count: int
    unverified_evidence_count: int
    known_retrieval_failures: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    is_stale: bool
    stale_reason: Optional[str] = None
    human_review_status: str
    model_version: str
    prompt_version: str
    methodology_version: str
    is_current: bool
    generated_at: datetime
    updated_at: datetime
    coverage_assessment: Optional[LiteratureCoverageAssessmentResponse] = None
    dimensions: List[GapAssessmentDimensionResponse] = Field(default_factory=list)
    residual_gap: Optional[ResidualResearchGapResponse] = None
    recommendation: Optional[ResearchDirectionRecommendationResponse] = None
    reviews: List[GapAssessmentReviewResponse] = Field(default_factory=list)


class ResearchOpportunityRankingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    ranking_run_id: str
    research_request_id: str
    candidate_gap_id: str
    gap_title: Optional[str] = None
    original_description: Optional[str] = None
    refined_description: Optional[str] = None
    assessment_id: str
    ranking_position: int
    ranking_score: float
    final_classification: str
    dimension_scores_snapshot: Dict[str, Any] = Field(default_factory=dict)
    ranking_explanation: str
    ranking_methodology_version: str
    supporting_evidence_count: int = 0
    contradicting_evidence_count: int = 0
    remaining_uncertainties: List[str] = Field(default_factory=list)
    recommended_direction_summary: Optional[str] = None
    is_current: bool
    generated_at: datetime


class Phase7ResultsSummaryResponse(BaseModel):
    research_request_id: str
    total_candidate_gaps: int
    assessed_gaps_count: int
    unassessed_gaps_count: int
    stale_assessments_count: int
    classification_counts: Dict[str, int] = Field(default_factory=dict)
    coverage_counts: Dict[str, int] = Field(default_factory=dict)
    request_coverage: Optional[LiteratureCoverageAssessmentResponse] = None
    assessments: List[ResearchGapAssessmentResponse] = Field(default_factory=list)
    rankings: List[ResearchOpportunityRankingResponse] = Field(default_factory=list)
