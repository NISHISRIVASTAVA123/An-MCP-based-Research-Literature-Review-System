"""Claim Verification & Contradiction Analysis Database Models (Phase 6).

Stores claim verification runs, atomic decomposed research claims,
evidence-graph claim relationships, historical verification assessments,
cross-paper contradiction analyses, human verification reviews, and verification reports.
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
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.models.base import Base, generate_uuid, utc_now


class ClaimVerificationRun(Base):
    """Tracks an execution run of the evidence-graph-based claim verification pipeline."""

    __tablename__ = "claim_verification_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    research_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_requests.id", ondelete="CASCADE"), nullable=False
    )
    candidate_gap_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("candidate_research_gaps.id", ondelete="CASCADE"), nullable=True
    )
    run_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), default="pending", nullable=False
    )  # pending, decomposing_claims, traversing_graph, classifying_evidence, analyzing_contradictions, verifying_claims, generating_report, completed, failed

    initiated_by: Mapped[str] = mapped_column(String(80), default="researcher", nullable=False)
    configuration_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    total_gaps_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_claims_verified: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    contradictions_detected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, default=utc_now, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

    # Relationships
    assessments: Mapped[List["ClaimVerificationAssessment"]] = relationship(
        "ClaimVerificationAssessment", back_populates="verification_run", cascade="all, delete-orphan"
    )
    reports: Mapped[List["ClaimVerificationReport"]] = relationship(
        "ClaimVerificationReport", back_populates="verification_run", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_cv_runs_request", "research_request_id"),
        Index("idx_cv_runs_gap", "candidate_gap_id"),
        Index("idx_cv_runs_status", "status"),
    )


class ResearchClaim(Base):
    """Represents an atomic, independently verifiable scientific claim decomposed from a candidate gap."""

    __tablename__ = "research_claims"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    research_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_requests.id", ondelete="CASCADE"), nullable=False
    )
    candidate_gap_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("candidate_research_gaps.id", ondelete="CASCADE"), nullable=False
    )
    parent_claim_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("research_claims.id", ondelete="SET NULL"), nullable=True
    )
    graph_node_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("graph_nodes.id", ondelete="SET NULL"), nullable=True
    )

    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_claim: Mapped[str] = mapped_column(Text, nullable=False)
    atomic_claim_description: Mapped[str] = mapped_column(Text, nullable=False)
    claim_type: Mapped[str] = mapped_column(
        String(80), default="research_problem", nullable=False
    )  # research_novelty, methodological_limitation, research_coverage, performance_limitation, dataset_limitation, application_domain_limitation, evaluation_limitation, unexplored_combination, research_problem

    research_domain: Mapped[str] = mapped_column(String(150), default="Computer Science", nullable=False)
    related_methodologies: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    related_techniques: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    relevant_timeframe: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)

    supporting_paper_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    supporting_evidence_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    counterevidence_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    scope: Mapped[str] = mapped_column(String(200), default="retrieved_literature", nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

    # Relationships
    evidence_relationships: Mapped[List["ClaimEvidenceRelationship"]] = relationship(
        "ClaimEvidenceRelationship", back_populates="claim", cascade="all, delete-orphan"
    )
    assessments: Mapped[List["ClaimVerificationAssessment"]] = relationship(
        "ClaimVerificationAssessment", back_populates="claim", cascade="all, delete-orphan"
    )
    contradictions: Mapped[List["EvidenceContradiction"]] = relationship(
        "EvidenceContradiction", back_populates="claim", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_rc_request", "research_request_id"),
        Index("idx_rc_gap", "candidate_gap_id"),
        Index("idx_rc_type", "claim_type"),
    )


class ClaimEvidenceRelationship(Base):
    """Maps an evidence source item & passage to an atomic claim with classification, strength, and provenance."""

    __tablename__ = "claim_evidence_relationships"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    claim_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_claims.id", ondelete="CASCADE"), nullable=False
    )
    paper_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("papers.id", ondelete="CASCADE"), nullable=False
    )
    evidence_passage_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("evidence_passages.id", ondelete="SET NULL"), nullable=True
    )
    counterevidence_evidence_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("counterevidence_evidence_items.id", ondelete="SET NULL"), nullable=True
    )
    evidence_record_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("evidence_records.id", ondelete="SET NULL"), nullable=True
    )
    source_document_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("fulltext_documents.id", ondelete="SET NULL"), nullable=True
    )
    graph_node_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("graph_nodes.id", ondelete="SET NULL"), nullable=True
    )
    graph_edge_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("graph_edges.id", ondelete="SET NULL"), nullable=True
    )

    graph_relationship_type: Mapped[str] = mapped_column(
        String(60), default="RELATED_TO", nullable=False
    )  # SUPPORTS, CONTRADICTS, QUALIFIES, EXTENDS, PARTIALLY_SUPPORTS, PARTIALLY_CONTRADICTS, RELATED_TO, USES_METHODOLOGY, EVALUATES, REPORTS_LIMITATION, ADDRESSES_PROBLEM, CITES, DERIVED_FROM

    evidence_classification: Mapped[str] = mapped_column(
        String(60), default="insufficient", nullable=False
    )  # supporting, contradicting, qualifying, partially_supporting, partially_contradicting, neutral_or_related, insufficient

    evidence_strength: Mapped[str] = mapped_column(
        String(40), default="insufficient", nullable=False
    )  # strong, moderate, weak, insufficient
    strength_explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    model_confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)

    evidence_level: Mapped[str] = mapped_column(
        String(60), default="level_4_metadata_only", nullable=False
    )  # level_1_fulltext_verified, level_2_fulltext_unverified, level_3_abstract_supported, level_4_metadata_only, level_5_model_inference

    # Clear separation of exact source quote vs summaries & interpretations
    source_quotation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evidence_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    model_interpretation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)

    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    section_heading: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    evidence_category: Mapped[str] = mapped_column(String(60), default="general", nullable=False)
    source_database: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    extraction_method: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)

    verification_status: Mapped[str] = mapped_column(
        String(50), default="machine_extracted", nullable=False
    )  # fulltext_verified, abstract_supported, metadata_only, machine_extracted, human_confirmed, rejected_by_reviewer, flagged_for_investigation
    is_rejected_by_reviewer: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reviewer_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    traversal_hop: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    # Relationships
    claim: Mapped["ResearchClaim"] = relationship("ResearchClaim", back_populates="evidence_relationships")
    paper: Mapped["Paper"] = relationship("Paper")

    __table_args__ = (
        Index("idx_cer_claim", "claim_id"),
        Index("idx_cer_paper", "paper_id"),
        Index("idx_cer_class", "evidence_classification"),
        Index("idx_cer_level", "evidence_level"),
    )


class ClaimVerificationAssessment(Base):
    """Stores verifiable claim-level verification verdicts while preserving historical runs and machine originals."""

    __tablename__ = "claim_verification_assessments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    claim_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_claims.id", ondelete="CASCADE"), nullable=False
    )
    candidate_gap_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("candidate_research_gaps.id", ondelete="CASCADE"), nullable=False
    )
    verification_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("claim_verification_runs.id", ondelete="CASCADE"), nullable=False
    )

    verification_outcome: Mapped[str] = mapped_column(
        String(60), default="insufficient_evidence", nullable=False
    )  # supported, contradicted, partially_supported, qualified, insufficient_evidence, conflicting_evidence
    original_automated_outcome: Mapped[str] = mapped_column(
        String(60), default="insufficient_evidence", nullable=False
    )
    explanation: Mapped[str] = mapped_column(Text, nullable=False)

    supporting_evidence_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    contradicting_evidence_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    qualifying_evidence_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    neutral_evidence_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    supporting_evidence_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    contradicting_evidence_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    qualifying_evidence_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    neutral_evidence_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    evidence_strength: Mapped[str] = mapped_column(String(40), default="insufficient", nullable=False)
    highest_evidence_level: Mapped[str] = mapped_column(String(60), default="level_4_metadata_only", nullable=False)
    source_verification_status: Mapped[str] = mapped_column(String(60), default="needs_review", nullable=False)

    traversal_strategy: Mapped[str] = mapped_column(String(100), default="bounded_2hop_relevance_filtered", nullable=False)
    traversal_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    related_publication_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    unresolved_questions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    known_limitations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    uncertainty_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    model_version: Mapped[str] = mapped_column(String(80), default="deterministic-verifier-v1.0", nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(80), default="v1.0-claim-verify", nullable=False)

    human_review_status: Mapped[str] = mapped_column(
        String(50), default="pending_review", nullable=False
    )  # pending_review, confirmed, overridden, needs_reassessment, flagged
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

    # Relationships
    claim: Mapped["ResearchClaim"] = relationship("ResearchClaim", back_populates="assessments")
    verification_run: Mapped["ClaimVerificationRun"] = relationship("ClaimVerificationRun", back_populates="assessments")
    reviews: Mapped[List["ClaimVerificationReview"]] = relationship(
        "ClaimVerificationReview", back_populates="assessment", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_cva_claim", "claim_id"),
        Index("idx_cva_gap", "candidate_gap_id"),
        Index("idx_cva_run", "verification_run_id"),
        Index("idx_cva_outcome", "verification_outcome"),
        Index("idx_cva_current", "is_current"),
    )


class EvidenceContradiction(Base):
    """Documents pairwise cross-paper contradictions or context-dependent disagreements for a claim."""

    __tablename__ = "evidence_contradictions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    claim_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_claims.id", ondelete="CASCADE"), nullable=False
    )
    verification_run_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("claim_verification_runs.id", ondelete="SET NULL"), nullable=True
    )
    publication_a_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("papers.id", ondelete="CASCADE"), nullable=False
    )
    publication_b_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("papers.id", ondelete="CASCADE"), nullable=False
    )
    evidence_a_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("claim_evidence_relationships.id", ondelete="SET NULL"), nullable=True
    )
    evidence_b_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("claim_evidence_relationships.id", ondelete="SET NULL"), nullable=True
    )

    passage_a: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    passage_b: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    contradiction_type: Mapped[str] = mapped_column(
        String(80), default="apparent_contradiction_requiring_review", nullable=False
    )  # direct_methodological_contradiction, contradictory_empirical_findings, conflicting_interpretations, different_research_scopes, context_dependent_disagreement, apparent_contradiction_requiring_review

    nature_of_disagreement: Mapped[str] = mapped_column(Text, nullable=False)
    methodological_differences: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    dataset_differences: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    evaluation_differences: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    potential_explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)

    verification_status: Mapped[str] = mapped_column(
        String(50), default="unresolved", nullable=False
    )  # unresolved, confirmed_contradiction, context_resolved, dismissed

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    # Relationships
    claim: Mapped["ResearchClaim"] = relationship("ResearchClaim", back_populates="contradictions")
    publication_a: Mapped["Paper"] = relationship("Paper", foreign_keys=[publication_a_id])
    publication_b: Mapped["Paper"] = relationship("Paper", foreign_keys=[publication_b_id])

    __table_args__ = (
        Index("idx_ec_claim", "claim_id"),
        Index("idx_ec_type", "contradiction_type"),
    )


class ClaimVerificationReview(Base):
    """Immutable audit log of human-in-the-loop verification confirmations, overrides, and corrections."""

    __tablename__ = "claim_verification_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    assessment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("claim_verification_assessments.id", ondelete="CASCADE"), nullable=False
    )
    claim_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_claims.id", ondelete="CASCADE"), nullable=False
    )
    reviewer_id: Mapped[str] = mapped_column(String(100), default="researcher", nullable=False)

    original_outcome: Mapped[str] = mapped_column(String(60), nullable=False)
    revised_outcome: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    action: Mapped[str] = mapped_column(
        String(60), default="confirm", nullable=False
    )  # confirm, override_outcome, reject_evidence, flag_for_investigation, edit_claim
    reviewer_comment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    review_status: Mapped[str] = mapped_column(String(50), default="confirmed", nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    # Relationships
    assessment: Mapped["ClaimVerificationAssessment"] = relationship(
        "ClaimVerificationAssessment", back_populates="reviews"
    )

    __table_args__ = (
        Index("idx_cvr_assessment", "assessment_id"),
        Index("idx_cvr_claim", "claim_id"),
    )


class ClaimVerificationReport(Base):
    """Aggregates atomic claim verification outcomes for a candidate gap (strictly pre-Phase 7 reporting)."""

    __tablename__ = "claim_verification_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    research_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_requests.id", ondelete="CASCADE"), nullable=False
    )
    candidate_gap_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("candidate_research_gaps.id", ondelete="CASCADE"), nullable=False
    )
    verification_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("claim_verification_runs.id", ondelete="CASCADE"), nullable=False
    )

    total_claims: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    supported_claims: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    contradicted_claims: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    partially_supported_claims: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    qualified_claims: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    insufficient_evidence_claims: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    conflicting_evidence_claims: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    contradictions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    limitations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    generated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    # Relationships
    verification_run: Mapped["ClaimVerificationRun"] = relationship("ClaimVerificationRun", back_populates="reports")
    candidate_gap: Mapped["CandidateResearchGap"] = relationship("CandidateResearchGap")

    __table_args__ = (
        Index("idx_cvrep_gap", "candidate_gap_id"),
        Index("idx_cvrep_request", "research_request_id"),
        Index("idx_cvrep_run", "verification_run_id"),
    )
