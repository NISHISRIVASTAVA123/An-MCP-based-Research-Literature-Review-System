"""Research Report Generation, Provenance & Export Database Models (Phase 8).

Stores versioned academic research reports, structured outlines, section bodies
with immutable revision history (separating system_generated vs user_edited),
claim-level provenance links into Phases 2/3/6/7 evidence, citation & reference
records with multi-style pre-renders, quality/validation assessments, human
reviews, and multi-format export tracking (PDF, DOCX, Markdown, HTML).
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


class ResearchReport(Base):
    """Top-level versioned research report linked to a ResearchRequest."""

    __tablename__ = "research_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    research_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_requests.id", ondelete="CASCADE"), nullable=False
    )
    report_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    title: Mapped[str] = mapped_column(String(400), nullable=False)
    subtitle: Mapped[Optional[str]] = mapped_column(String(400), nullable=True)
    report_scope: Mapped[str] = mapped_column(
        String(60), default="complete_report", nullable=False
    )  # complete_report, literature_review_only, methodology_only, comparative_analysis_only, gap_assessment_report, future_directions_only, executive_summary
    report_depth: Mapped[str] = mapped_column(
        String(40), default="standard", nullable=False
    )  # concise, standard, detailed, comprehensive
    citation_style: Mapped[str] = mapped_column(
        String(40), default="APA", nullable=False
    )  # APA, IEEE, Harvard, Vancouver
    language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)

    included_sections: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    keywords: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    author_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    configuration_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    source_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    status: Mapped[str] = mapped_column(
        String(50), default="draft", nullable=False
    )  # draft, outline_generated, outline_approved, generating_sections, partially_generated, validating, validated, needs_review, finalized, failed, cancelled
    generation_stage: Mapped[str] = mapped_column(String(80), default="initialized", nullable=False)
    is_partial: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    stale_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    generation_method: Mapped[str] = mapped_column(String(60), default="deterministic_ast_v1", nullable=False)
    model_version: Mapped[str] = mapped_column(String(80), default="deterministic-report-v1.0", nullable=False)
    readiness_status: Mapped[str] = mapped_column(String(60), default="ready_with_limitations", nullable=False)
    evidence_adequacy_status: Mapped[str] = mapped_column(String(60), default="adequate", nullable=False)
    snapshot_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    finalized_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

    # Relationships
    outlines: Mapped[List["ReportOutline"]] = relationship(
        "ReportOutline", back_populates="report", cascade="all, delete-orphan"
    )
    sections: Mapped[List["ReportSection"]] = relationship(
        "ReportSection", back_populates="report", cascade="all, delete-orphan", order_by="ReportSection.order_index"
    )
    claims: Mapped[List["ReportClaim"]] = relationship(
        "ReportClaim", back_populates="report", cascade="all, delete-orphan"
    )
    citations: Mapped[List["ReportCitation"]] = relationship(
        "ReportCitation", back_populates="report", cascade="all, delete-orphan"
    )
    validations: Mapped[List["ReportValidationResult"]] = relationship(
        "ReportValidationResult", back_populates="report", cascade="all, delete-orphan"
    )
    reviews: Mapped[List["ReportReview"]] = relationship(
        "ReportReview", back_populates="report", cascade="all, delete-orphan"
    )
    exports: Mapped[List["ReportExport"]] = relationship(
        "ReportExport", back_populates="report", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_rr_request", "research_request_id"),
        Index("idx_rr_status", "status"),
        Index("idx_rr_current", "is_current"),
    )


class ReportOutline(Base):
    """Structured outline generated before full section writing; editable & approvable."""

    __tablename__ = "report_outlines"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_reports.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    sections_spec: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    missing_data_warnings: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    report: Mapped["ResearchReport"] = relationship("ResearchReport", back_populates="outlines")

    __table_args__ = (Index("idx_ro_report", "report_id"),)


class ReportSection(Base):
    """Current materialized academic section holding structured AST blocks & canonical citations."""

    __tablename__ = "report_sections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_reports.id", ondelete="CASCADE"), nullable=False
    )
    section_key: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    status: Mapped[str] = mapped_column(
        String(40), default="pending", nullable=False
    )  # pending, generated, failed, edited, approved
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    current_version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    last_origin: Mapped[str] = mapped_column(String(40), default="system_generated", nullable=False)

    # Canonical body using [CITE:<paper_id>] placeholders + AST blocks for lossless format exports
    content_markdown: Mapped[str] = mapped_column(Text, default="", nullable=False)
    content_blocks: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    evidence_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    limitations_disclosed: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

    report: Mapped["ResearchReport"] = relationship("ResearchReport", back_populates="sections")
    versions: Mapped[List["ReportSectionVersion"]] = relationship(
        "ReportSectionVersion", back_populates="section", cascade="all, delete-orphan", order_by="ReportSectionVersion.version_number"
    )
    claims: Mapped[List["ReportClaim"]] = relationship(
        "ReportClaim", back_populates="section", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_rs_report_key", "report_id", "section_key"),
    )


class ReportSectionVersion(Base):
    """Immutable historical snapshot for every generated, edited, or regenerated section revision."""

    __tablename__ = "report_section_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    section_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("report_sections.id", ondelete="CASCADE"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    origin: Mapped[str] = mapped_column(
        String(40), default="system_generated", nullable=False
    )  # system_generated, user_edited, regenerated
    edited_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    edit_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    content_markdown: Mapped[str] = mapped_column(Text, default="", nullable=False)
    content_blocks: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    validation_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    section: Mapped["ReportSection"] = relationship("ReportSection", back_populates="versions")

    __table_args__ = (Index("idx_rsv_section", "section_id"),)


class ReportClaim(Base):
    """Claim-level provenance record tracing report prose directly to Phases 2–7 evidence."""

    __tablename__ = "report_claims"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_reports.id", ondelete="CASCADE"), nullable=False
    )
    section_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("report_sections.id", ondelete="CASCADE"), nullable=False
    )
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    claim_category: Mapped[str] = mapped_column(String(80), default="synthesis_finding", nullable=False)
    verification_status: Mapped[str] = mapped_column(String(60), default="supported", nullable=False)
    support_status: Mapped[str] = mapped_column(
        String(50), default="verified", nullable=False
    )  # verified, qualified_with_counterevidence, uncertain_preserved, unsupported_flagged, downgraded_or_removed
    confidence: Mapped[float] = mapped_column(Float, default=0.8, nullable=False)

    source_research_claim_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    source_gap_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    evidence_record_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    graph_node_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    paper_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    supporting_evidence_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    contradicting_evidence_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    qualifying_evidence_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    source_locations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    provenance_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    report: Mapped["ResearchReport"] = relationship("ResearchReport", back_populates="claims")
    section: Mapped["ReportSection"] = relationship("ReportSection", back_populates="claims")

    __table_args__ = (
        Index("idx_rc8_report", "report_id"),
        Index("idx_rc8_section", "section_id"),
        Index("idx_rc8_status", "support_status"),
    )


class ReportCitation(Base):
    """Canonical style-independent citation mapping prose tags to Paper metadata & multi-style strings."""

    __tablename__ = "report_citations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_reports.id", ondelete="CASCADE"), nullable=False
    )
    paper_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("papers.id", ondelete="SET NULL"), nullable=True
    )
    citation_key: Mapped[str] = mapped_column(String(120), nullable=False)  # e.g. paper ID in [CITE:<key>]
    bibliography_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    section_keys: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    in_text_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    is_resolved: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_cited_in_text: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_in_bibliography: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    has_incomplete_metadata: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    missing_metadata_fields: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    in_text_labels: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # {APA: "(Smith, 2024)", IEEE: "[1]", ...}
    formatted_entries: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # {APA: "...", IEEE: "...", Harvard: "...", Vancouver: "..."}

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    report: Mapped["ResearchReport"] = relationship("ResearchReport", back_populates="citations")

    __table_args__ = (
        Index("idx_rcit_report", "report_id"),
        Index("idx_rcit_paper", "paper_id"),
    )


class ReportValidationResult(Base):
    """Stores citation validation, evidence grounding, reference checks, and 12-dim quality assessment."""

    __tablename__ = "report_validation_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_reports.id", ondelete="CASCADE"), nullable=False
    )
    report_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    validation_type: Mapped[str] = mapped_column(
        String(50), default="full_suite", nullable=False
    )  # citations, evidence_grounding, references, quality_assessment, full_suite

    passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    can_finalize: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    critical_failures: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    warnings: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    acknowledged_warnings: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    quality_dimensions: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    dimension_mean_indicator: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    validated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    report: Mapped["ResearchReport"] = relationship("ResearchReport", back_populates="validations")

    __table_args__ = (Index("idx_rvr_report", "report_id"),)


class ReportReview(Base):
    """Immutable human review audit trail for outlines, section edits, acknowledgements & finalization."""

    __tablename__ = "report_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_reports.id", ondelete="CASCADE"), nullable=False
    )
    section_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    reviewer_id: Mapped[str] = mapped_column(String(100), default="researcher", nullable=False)
    action: Mapped[str] = mapped_column(
        String(60), nullable=False
    )  # approve_outline, edit_outline, edit_section, approve_section, request_regeneration, acknowledge_warning, finalize_report
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    report: Mapped["ResearchReport"] = relationship("ResearchReport", back_populates="reviews")

    __table_args__ = (Index("idx_rrev_report", "report_id"),)


class ReportExport(Base):
    """Export job record linking generated PDF, DOCX, Markdown, or HTML file to exact report version."""

    __tablename__ = "report_exports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_reports.id", ondelete="CASCADE"), nullable=False
    )
    report_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    export_format: Mapped[str] = mapped_column(String(30), nullable=False)  # pdf, docx, markdown, html
    citation_style: Mapped[str] = mapped_column(String(40), default="APA", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="completed", nullable=False)  # completed, failed
    file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    media_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    file_hash_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    report: Mapped["ResearchReport"] = relationship("ResearchReport", back_populates="exports")

    __table_args__ = (
        Index("idx_rexp_report", "report_id"),
        Index("idx_rexp_format", "export_format"),
    )


class ReportDataSnapshot(Base):
    """Immutable, hash-verified canonical data & readiness snapshot for a ResearchReport."""

    __tablename__ = "report_data_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    research_request_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_requests.id", ondelete="CASCADE"), nullable=False
    )
    report_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("research_reports.id", ondelete="SET NULL"), nullable=True
    )
    snapshot_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    readiness_status: Mapped[str] = mapped_column(String(60), nullable=False)
    evidence_adequacy_status: Mapped[str] = mapped_column(String(60), nullable=False)
    population_counts: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    upstream_versions: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    readiness_payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    snapshot_payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    __table_args__ = (
        Index("idx_rds_request", "research_request_id"),
        Index("idx_rds_hash", "snapshot_hash"),
    )
