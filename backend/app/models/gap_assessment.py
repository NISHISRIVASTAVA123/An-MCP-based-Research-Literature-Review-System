"""Coverage-Aware Research-Gap Assessment & Opportunity Prioritization Models (Phase 7).

Stores multi-dimensional literature coverage assessments, per-gap coverage-aware
final gap assessments, dimension breakdowns, residual research gap refinements,
versioned research opportunity rankings, grounded research direction recommendations,
and immutable human review history.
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


class LiteratureCoverageAssessment(Base):
    """Stores multi-dimensional literature coverage completeness & confidence for a request or candidate gap."""

    __tablename__ = "literature_coverage_assessments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    research_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_requests.id", ondelete="CASCADE"), nullable=False
    )
    candidate_gap_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("candidate_research_gaps.id", ondelete="CASCADE"), nullable=True
    )

    coverage_status: Mapped[str] = mapped_column(
        String(60), default="not_assessable", nullable=False
    )  # high_coverage, moderate_coverage, low_coverage, insufficient_coverage, not_assessable
    overall_coverage_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # 0-100 if assessable
    coverage_confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)  # 0-1 separate from completeness
    coverage_confidence_label: Mapped[str] = mapped_column(String(30), default="moderate", nullable=False)

    assessment_method: Mapped[str] = mapped_column(String(60), default="rule_based_audit", nullable=False)
    methodology_version: Mapped[str] = mapped_column(String(50), default="cov-v1.0", nullable=False)
    assessable_dimensions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    missing_dimensions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    limitations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    source_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    # Relationships
    dimensions: Mapped[List["CoverageDimension"]] = relationship(
        "CoverageDimension", back_populates="coverage_assessment", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_lca_req", "research_request_id"),
        Index("idx_lca_gap", "candidate_gap_id"),
        Index("idx_lca_current", "is_current"),
    )


class CoverageDimension(Base):
    """Per-dimension transparent coverage observation, score, and missing-data audit."""

    __tablename__ = "coverage_dimensions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    coverage_assessment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("literature_coverage_assessments.id", ondelete="CASCADE"), nullable=False
    )

    dimension_name: Mapped[str] = mapped_column(
        String(80), nullable=False
    )  # database_coverage, search_query_coverage, temporal_coverage, publication_type_coverage, methodological_coverage, application_domain_coverage, evidence_coverage, claim_coverage

    observed_data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    expected_scope: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    dimension_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # None when not_assessable
    dimension_status: Mapped[str] = mapped_column(
        String(50), default="not_assessable", nullable=False
    )  # high_coverage, moderate_coverage, low_coverage, insufficient_coverage, not_assessable
    confidence_level: Mapped[str] = mapped_column(String(30), default="moderate", nullable=False)  # high, moderate, low

    data_source: Mapped[str] = mapped_column(String(200), default="database_records", nullable=False)
    inferred_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    missing_information: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    calculation_method: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    limitations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    assessed_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    # Relationships
    coverage_assessment: Mapped["LiteratureCoverageAssessment"] = relationship(
        "LiteratureCoverageAssessment", back_populates="dimensions"
    )

    __table_args__ = (
        Index("idx_cd_assess", "coverage_assessment_id"),
        Index("idx_cd_name", "dimension_name"),
    )


class ResearchGapAssessment(Base):
    """Coverage-aware assessment and final 6-way classification for a CandidateResearchGap."""

    __tablename__ = "research_gap_assessments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    research_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_requests.id", ondelete="CASCADE"), nullable=False
    )
    candidate_gap_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("candidate_research_gaps.id", ondelete="CASCADE"), nullable=False
    )
    coverage_assessment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("literature_coverage_assessments.id", ondelete="CASCADE"), nullable=False
    )

    assessment_status: Mapped[str] = mapped_column(
        String(60), default="completed", nullable=False
    )  # completed, outdated_reassessment_recommended, under_review
    final_classification: Mapped[str] = mapped_column(
        String(80), nullable=False
    )  # strong_research_opportunity, promising_requires_further_investigation, partially_addressed_research_gap, insufficiently_supported_research_gap, already_addressed_or_substantially_resolved, inconclusive_due_to_insufficient_coverage
    original_automated_classification: Mapped[str] = mapped_column(String(80), nullable=False)

    classification_confidence: Mapped[float] = mapped_column(Float, default=0.7, nullable=False)
    composite_decision_indicator: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    coverage_gate_applied: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    residual_gap_description: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_support_summary: Mapped[str] = mapped_column(Text, nullable=False)
    counterevidence_summary: Mapped[str] = mapped_column(Text, nullable=False)
    claim_consistency_summary: Mapped[str] = mapped_column(Text, nullable=False)
    research_significance: Mapped[str] = mapped_column(Text, nullable=False)
    research_feasibility: Mapped[str] = mapped_column(Text, nullable=False)
    research_contribution_potential: Mapped[str] = mapped_column(Text, default="", nullable=False)
    assessment_explanation: Mapped[str] = mapped_column(Text, nullable=False)

    decision_rule_trace: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    missing_information: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    unresolved_contradictions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unverified_evidence_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    known_retrieval_failures: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    limitations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    stale_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    human_review_status: Mapped[str] = mapped_column(
        String(50), default="pending_review", nullable=False
    )  # pending_review, confirmed, reclassified, flagged, approved_refined_gap, rejected_unsupported, reassessment_requested

    model_version: Mapped[str] = mapped_column(String(80), default="deterministic-phase7-v1.0", nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(80), default="v1.0-gap-assess", nullable=False)
    methodology_version: Mapped[str] = mapped_column(String(50), default="p7-v1.0", nullable=False)

    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

    # Relationships
    coverage_assessment: Mapped["LiteratureCoverageAssessment"] = relationship("LiteratureCoverageAssessment")
    dimensions: Mapped[List["GapAssessmentDimension"]] = relationship(
        "GapAssessmentDimension", back_populates="gap_assessment", cascade="all, delete-orphan"
    )
    residual_gaps: Mapped[List["ResidualResearchGap"]] = relationship(
        "ResidualResearchGap", back_populates="assessment", cascade="all, delete-orphan"
    )
    recommendations: Mapped[List["ResearchDirectionRecommendation"]] = relationship(
        "ResearchDirectionRecommendation", back_populates="assessment", cascade="all, delete-orphan"
    )
    reviews: Mapped[List["GapAssessmentReview"]] = relationship(
        "GapAssessmentReview", back_populates="assessment", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_rga_req", "research_request_id"),
        Index("idx_rga_gap", "candidate_gap_id"),
        Index("idx_rga_class", "final_classification"),
        Index("idx_rga_current", "is_current"),
    )


class GapAssessmentDimension(Base):
    """Individual dimension score (0-100), evidence refs, and transparent rule justification."""

    __tablename__ = "gap_assessment_dimensions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    gap_assessment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_gap_assessments.id", ondelete="CASCADE"), nullable=False
    )

    dimension_name: Mapped[str] = mapped_column(
        String(80), nullable=False
    )  # evidence_support, novelty_potential, counterevidence_resistance, literature_coverage, research_significance, research_feasibility, claim_consistency
    dimension_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    dimension_status: Mapped[str] = mapped_column(String(40), default="moderate", nullable=False)  # strong, moderate, weak, insufficient, not_assessable
    weight: Mapped[float] = mapped_column(Float, default=0.14, nullable=False)

    input_evidence: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    evidence_references: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    missing_data_handling: Mapped[str] = mapped_column(Text, default="", nullable=False)
    calculation_rule: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str] = mapped_column(String(40), default="p7-dim-v1.0", nullable=False)

    # Relationships
    gap_assessment: Mapped["ResearchGapAssessment"] = relationship(
        "ResearchGapAssessment", back_populates="dimensions"
    )

    __table_args__ = (
        Index("idx_gad_assess", "gap_assessment_id"),
        Index("idx_gad_name", "dimension_name"),
    )


class ResidualResearchGap(Base):
    """Identifies what genuinely remains unresolved after counterevidence and claim verification."""

    __tablename__ = "residual_research_gaps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    research_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_requests.id", ondelete="CASCADE"), nullable=False
    )
    candidate_gap_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("candidate_research_gaps.id", ondelete="CASCADE"), nullable=False
    )
    assessment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_gap_assessments.id", ondelete="CASCADE"), nullable=False
    )

    original_gap_title: Mapped[str] = mapped_column(String(300), nullable=False)
    original_gap_description: Mapped[Text] = mapped_column(Text, nullable=False)
    refined_gap_description: Mapped[str] = mapped_column(Text, nullable=False)
    refinement_justification: Mapped[str] = mapped_column(Text, nullable=False)

    original_supporting_claims: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    contradicted_claims: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    qualified_claims: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    remaining_supported_claims: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    unresolved_claims: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    addressed_components: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    remaining_unexplored_components: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    relevant_counterevidence: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    coverage_limitations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    residual_opportunity: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_evidence_references: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    # Relationships
    assessment: Mapped["ResearchGapAssessment"] = relationship(
        "ResearchGapAssessment", back_populates="residual_gaps"
    )

    __table_args__ = (
        Index("idx_rrg_gap", "candidate_gap_id"),
        Index("idx_rrg_assess", "assessment_id"),
    )


class ResearchOpportunityRanking(Base):
    """Versioned prioritization ranking across assessed candidate gaps for a research request."""

    __tablename__ = "research_opportunity_rankings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    ranking_run_id: Mapped[str] = mapped_column(String(36), default=generate_uuid, nullable=False)
    research_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_requests.id", ondelete="CASCADE"), nullable=False
    )
    candidate_gap_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("candidate_research_gaps.id", ondelete="CASCADE"), nullable=False
    )
    assessment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_gap_assessments.id", ondelete="CASCADE"), nullable=False
    )

    ranking_position: Mapped[int] = mapped_column(Integer, nullable=False)
    ranking_score: Mapped[float] = mapped_column(Float, nullable=False)
    final_classification: Mapped[str] = mapped_column(String(80), nullable=False)
    dimension_scores_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    ranking_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    ranking_methodology_version: Mapped[str] = mapped_column(String(50), default="rank-v1.0", nullable=False)

    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    __table_args__ = (
        Index("idx_ror_req", "research_request_id"),
        Index("idx_ror_gap", "candidate_gap_id"),
        Index("idx_ror_current", "is_current"),
    )


class ResearchDirectionRecommendation(Base):
    """Evidence-grounded actionable research direction for promising/partially addressed gaps."""

    __tablename__ = "research_direction_recommendations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    research_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_requests.id", ondelete="CASCADE"), nullable=False
    )
    candidate_gap_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("candidate_research_gaps.id", ondelete="CASCADE"), nullable=False
    )
    assessment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_gap_assessments.id", ondelete="CASCADE"), nullable=False
    )

    research_problem: Mapped[str] = mapped_column(Text, nullable=False)
    accomplished_in_existing_work: Mapped[str] = mapped_column(Text, nullable=False)
    remaining_unresolved: Mapped[str] = mapped_column(Text, nullable=False)
    why_it_matters: Mapped[str] = mapped_column(Text, nullable=False)

    proposed_methodology: Mapped[str] = mapped_column(Text, nullable=False)
    potential_techniques: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    evaluation_strategy: Mapped[str] = mapped_column(Text, nullable=False)
    potential_datasets: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    expected_contribution: Mapped[str] = mapped_column(Text, nullable=False)
    feasibility_notes: Mapped[str] = mapped_column(Text, nullable=False)

    supporting_evidence: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    evidence_supported_points: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    model_generated_suggestions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    validation_needed_points: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    further_literature_to_investigate: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    limitations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    is_eligible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    eligibility_status: Mapped[str] = mapped_column(String(60), default="eligible", nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    generated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    # Relationships
    assessment: Mapped["ResearchGapAssessment"] = relationship(
        "ResearchGapAssessment", back_populates="recommendations"
    )

    __table_args__ = (
        Index("idx_rdr_gap", "candidate_gap_id"),
        Index("idx_rdr_assess", "assessment_id"),
    )


class GapAssessmentReview(Base):
    """Immutable human-in-the-loop review audit log for Phase 7 classifications & refinements."""

    __tablename__ = "gap_assessment_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    assessment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_gap_assessments.id", ondelete="CASCADE"), nullable=False
    )
    candidate_gap_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("candidate_research_gaps.id", ondelete="CASCADE"), nullable=False
    )
    reviewer_id: Mapped[str] = mapped_column(String(100), default="researcher", nullable=False)

    original_classification: Mapped[str] = mapped_column(String(80), nullable=False)
    revised_classification: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    action: Mapped[str] = mapped_column(
        String(60), default="confirm", nullable=False
    )  # confirm, reclassify, edit_description, flag_for_investigation, approve_refined_gap, reject_unsupported, request_reassessment
    revised_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewer_comment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    review_status: Mapped[str] = mapped_column(String(50), default="confirmed", nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    # Relationships
    assessment: Mapped["ResearchGapAssessment"] = relationship(
        "ResearchGapAssessment", back_populates="reviews"
    )

    __table_args__ = (
        Index("idx_gar_assess", "assessment_id"),
        Index("idx_gar_gap", "candidate_gap_id"),
    )
