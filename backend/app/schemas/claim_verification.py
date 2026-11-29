"""Pydantic v2 Schemas for Evidence-Graph-Based Claim Verification (Phase 6)."""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class ClaimVerificationStartRequest(BaseModel):
    """Request parameters to launch a claim verification run."""

    initiated_by: str = "researcher"
    max_traversal_depth: int = Field(default=2, ge=1, le=3)
    use_llm: bool = False
    model_version: str = "deterministic-verifier-v1.0"
    prompt_version: str = "v1.0-claim-verify"


class ClaimReassessRequest(BaseModel):
    """Request parameters for reassessing an individual claim."""

    initiated_by: str = "researcher"
    revised_claim_text: Optional[str] = None
    revised_claim_type: Optional[str] = None
    max_traversal_depth: int = Field(default=2, ge=1, le=3)


class ClaimVerificationReviewRequest(BaseModel):
    """Human-in-the-loop review update for a claim verification assessment."""

    reviewer_id: str = "researcher"
    action: str = Field(
        default="confirm",
        description="confirm, override_outcome, reject_evidence, flag_for_investigation, edit_claim",
    )
    revised_outcome: Optional[str] = None
    reviewer_comment: str = ""
    rejected_relationship_id: Optional[str] = None
    revised_claim_text: Optional[str] = None


class EvidenceRelationshipRejectRequest(BaseModel):
    """Human review request to reject or flag a specific evidence relationship."""

    reviewer_id: str = "researcher"
    reject: bool = True
    reviewer_notes: str = ""


class ClaimVerificationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    research_request_id: str
    candidate_gap_id: Optional[str] = None
    run_number: int
    status: str
    initiated_by: str
    configuration_snapshot: Dict[str, Any] = Field(default_factory=dict)
    total_gaps_processed: int
    total_claims_verified: int
    contradictions_detected: int
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    created_at: datetime


class ResearchClaimResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    research_request_id: str
    candidate_gap_id: str
    parent_claim_id: Optional[str] = None
    graph_node_id: Optional[str] = None
    claim_text: str
    normalized_claim: str
    atomic_claim_description: str
    claim_type: str
    research_domain: str
    related_methodologies: List[str] = Field(default_factory=list)
    related_techniques: List[str] = Field(default_factory=list)
    relevant_timeframe: Optional[str] = None
    supporting_paper_ids: List[str] = Field(default_factory=list)
    supporting_evidence_ids: List[str] = Field(default_factory=list)
    counterevidence_ids: List[str] = Field(default_factory=list)
    scope: str
    version: int
    order_index: int
    created_at: datetime
    updated_at: datetime


class ClaimEvidenceRelationshipResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    claim_id: str
    paper_id: str
    paper_title: Optional[str] = None
    paper_doi: Optional[str] = None
    paper_year: Optional[int] = None
    evidence_passage_id: Optional[str] = None
    counterevidence_evidence_id: Optional[str] = None
    evidence_record_id: Optional[str] = None
    source_document_id: Optional[str] = None
    graph_node_id: Optional[str] = None
    graph_edge_id: Optional[str] = None
    graph_relationship_type: str
    evidence_classification: str
    evidence_strength: str
    strength_explanation: str
    model_confidence: float
    evidence_level: str
    source_quotation: Optional[str] = None
    evidence_summary: str
    model_interpretation: Optional[str] = None
    explanation: str
    page_number: Optional[int] = None
    section_heading: Optional[str] = None
    evidence_category: str
    source_database: Optional[str] = None
    extraction_method: Optional[str] = None
    verification_status: str
    is_rejected_by_reviewer: bool
    reviewer_notes: Optional[str] = None
    traversal_hop: int
    created_at: datetime


class EvidenceContradictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    claim_id: str
    verification_run_id: Optional[str] = None
    publication_a_id: str
    publication_b_id: str
    publication_a_title: Optional[str] = None
    publication_b_title: Optional[str] = None
    evidence_a_id: Optional[str] = None
    evidence_b_id: Optional[str] = None
    passage_a: Optional[str] = None
    passage_b: Optional[str] = None
    contradiction_type: str
    nature_of_disagreement: str
    methodological_differences: List[str] = Field(default_factory=list)
    dataset_differences: List[str] = Field(default_factory=list)
    evaluation_differences: List[str] = Field(default_factory=list)
    potential_explanation: Optional[str] = None
    explanation: str
    verification_status: str
    created_at: datetime


class ClaimVerificationReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    assessment_id: str
    claim_id: str
    reviewer_id: str
    original_outcome: str
    revised_outcome: Optional[str] = None
    action: str
    reviewer_comment: str
    review_status: str
    created_at: datetime


class ClaimVerificationAssessmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    claim_id: str
    candidate_gap_id: str
    verification_run_id: str
    verification_outcome: str
    original_automated_outcome: str
    explanation: str
    supporting_evidence_count: int
    contradicting_evidence_count: int
    qualifying_evidence_count: int
    neutral_evidence_count: int
    supporting_evidence_ids: List[str] = Field(default_factory=list)
    contradicting_evidence_ids: List[str] = Field(default_factory=list)
    qualifying_evidence_ids: List[str] = Field(default_factory=list)
    neutral_evidence_ids: List[str] = Field(default_factory=list)
    evidence_strength: str
    highest_evidence_level: str
    source_verification_status: str
    traversal_strategy: str
    traversal_summary: Dict[str, Any] = Field(default_factory=dict)
    related_publication_ids: List[str] = Field(default_factory=list)
    unresolved_questions: List[str] = Field(default_factory=list)
    known_limitations: List[str] = Field(default_factory=list)
    uncertainty_notes: Optional[str] = None
    model_version: str
    prompt_version: str
    human_review_status: str
    is_current: bool
    created_at: datetime
    updated_at: datetime
    reviews: List[ClaimVerificationReviewResponse] = Field(default_factory=list)


class ClaimWithVerificationResponse(BaseModel):
    claim: ResearchClaimResponse
    current_assessment: Optional[ClaimVerificationAssessmentResponse] = None
    evidence_relationships: List[ClaimEvidenceRelationshipResponse] = Field(default_factory=list)
    contradictions: List[EvidenceContradictionResponse] = Field(default_factory=list)
    assessment_history: List[ClaimVerificationAssessmentResponse] = Field(default_factory=list)


class ClaimSubgraphResponse(BaseModel):
    claim_id: str
    nodes: List[Dict[str, Any]] = Field(default_factory=list)
    edges: List[Dict[str, Any]] = Field(default_factory=list)
    traversal_strategy: str = "bounded_2hop_relevance_filtered"


class ClaimVerificationReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    research_request_id: str
    candidate_gap_id: str
    gap_title: Optional[str] = None
    gap_description: Optional[str] = None
    verification_run_id: str
    total_claims: int
    supported_claims: int
    contradicted_claims: int
    partially_supported_claims: int
    qualified_claims: int
    insufficient_evidence_claims: int
    conflicting_evidence_claims: int
    contradictions_count: int
    summary: str
    limitations: List[str] = Field(default_factory=list)
    generated_at: datetime
    claims: List[ClaimWithVerificationResponse] = Field(default_factory=list)


class RequestVerificationSummaryResponse(BaseModel):
    research_request_id: str
    total_gaps: int
    verified_gaps: int
    total_claims: int
    outcome_counts: Dict[str, int] = Field(default_factory=dict)
    total_contradictions: int
    reports: List[ClaimVerificationReportResponse] = Field(default_factory=list)
