"""Pydantic v2 Schemas for Phase 8 Research Report Generation, Validation & Export."""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class ReportCreateRequest(BaseModel):
    title: Optional[str] = Field(None, max_length=400)
    subtitle: Optional[str] = Field(None, max_length=400)
    report_scope: str = Field("complete_report")
    report_depth: str = Field("standard")
    citation_style: str = Field("APA")
    language: str = Field("en")
    included_sections: List[str] = Field(default_factory=list)
    author_metadata: Dict[str, Any] = Field(default_factory=dict)


class ReportOutlineUpdateRequest(BaseModel):
    sections_spec: List[Dict[str, Any]]
    approve: bool = False
    approved_by: Optional[str] = "researcher"


class ReportGenerateRequest(BaseModel):
    report_scope: Optional[str] = None
    report_depth: Optional[str] = None
    citation_style: Optional[str] = None
    language: Optional[str] = None
    included_sections: Optional[List[str]] = None
    title: Optional[str] = None
    subtitle: Optional[str] = None
    author_metadata: Optional[Dict[str, Any]] = None
    use_llm: bool = False


class ReportSectionEditRequest(BaseModel):
    content_markdown: str
    title: Optional[str] = None
    edited_by: str = "researcher"
    edit_reason: Optional[str] = "Manual academic refinement"


class ReportSectionRegenerateRequest(BaseModel):
    use_llm: bool = False
    report_depth: Optional[str] = None


class ReportReviewRequest(BaseModel):
    reviewer_id: str = "researcher"
    action: str  # approve_outline, approve_section, acknowledge_warning, finalize_report
    section_id: Optional[str] = None
    comment: Optional[str] = None
    acknowledged_warnings: List[str] = Field(default_factory=list)


class ReportStyleChangeRequest(BaseModel):
    citation_style: str


class ReportExportRequest(BaseModel):
    export_format: str = "markdown"  # markdown, html, pdf, docx
    citation_style: Optional[str] = None


# ==========================================
# Responses
# ==========================================

class ReportPrerequisitesResponse(BaseModel):
    research_request_id: str
    ready_for_complete_report: bool
    ready_for_strict_finalization: bool = False
    readiness_status: str = "ready_with_limitations"
    evidence_adequacy_status: str = "adequate"
    single_study_mode: bool = False
    has_research_request: bool
    papers_count: int
    total_db_paper_rows: int = 0
    counterevidence_only_papers_count: int = 0
    included_papers_count: int
    excluded_papers_count: int
    needs_review_papers_count: int = 0
    unscreened_initial_papers_count: int = 0
    fulltext_documents_count: int
    evidence_records_count: int
    evidence_passages_count: int
    graph_nodes_count: int
    synthesis_runs_count: int
    candidate_gaps_count: int
    duplicate_gaps_superseded: int = 0
    counterevidence_profiles_count: int
    claims_count: int
    claim_assessments_count: int
    coverage_assessments_count: int
    gap_assessments_count: int
    stale_gap_assessments_count: int
    missing_phases: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    actionable_recovery_steps: List[str] = Field(default_factory=list)
    checks: Dict[str, Any] = Field(default_factory=dict)
    snapshot_hash: Optional[str] = None


class ReportOutlineResponse(BaseModel):
    id: str
    report_id: str
    version: int
    sections_spec: List[Dict[str, Any]] = Field(default_factory=list)
    missing_data_warnings: List[str] = Field(default_factory=list)
    is_approved: bool
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ReportSectionVersionResponse(BaseModel):
    id: str
    section_id: str
    version_number: int
    origin: str
    edited_by: Optional[str] = None
    edit_reason: Optional[str] = None
    content_markdown: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ReportClaimResponse(BaseModel):
    id: str
    report_id: str
    section_id: str
    claim_text: str
    claim_category: str
    verification_status: str
    support_status: str
    confidence: float
    source_research_claim_ids: List[str] = Field(default_factory=list)
    source_gap_ids: List[str] = Field(default_factory=list)
    evidence_record_ids: List[str] = Field(default_factory=list)
    graph_node_ids: List[str] = Field(default_factory=list)
    paper_ids: List[str] = Field(default_factory=list)
    supporting_evidence_ids: List[str] = Field(default_factory=list)
    contradicting_evidence_ids: List[str] = Field(default_factory=list)
    qualifying_evidence_ids: List[str] = Field(default_factory=list)
    source_locations: List[Dict[str, Any]] = Field(default_factory=list)
    provenance_metadata: Dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(from_attributes=True)


class ReportSectionResponse(BaseModel):
    id: str
    report_id: str
    section_key: str
    title: str
    order_index: int
    status: str
    is_mandatory: bool
    current_version_number: int
    last_origin: str
    content_markdown: str
    rendered_markdown: Optional[str] = None
    content_blocks: List[Dict[str, Any]] = Field(default_factory=list)
    evidence_summary: Dict[str, Any] = Field(default_factory=dict)
    limitations_disclosed: List[str] = Field(default_factory=list)
    error_message: Optional[str] = None
    versions: List[ReportSectionVersionResponse] = Field(default_factory=list)
    claims: List[ReportClaimResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ReportCitationResponse(BaseModel):
    id: str
    report_id: str
    paper_id: Optional[str] = None
    citation_key: str
    bibliography_number: int
    section_keys: List[str] = Field(default_factory=list)
    in_text_count: int
    is_resolved: bool
    is_cited_in_text: bool
    is_in_bibliography: bool
    has_incomplete_metadata: bool
    missing_metadata_fields: List[str] = Field(default_factory=list)
    in_text_labels: Dict[str, str] = Field(default_factory=dict)
    formatted_entries: Dict[str, str] = Field(default_factory=dict)

    model_config = ConfigDict(from_attributes=True)


class ReportValidationResultResponse(BaseModel):
    id: str
    report_id: str
    report_version: int
    validation_type: str
    passed: bool
    can_finalize: bool
    critical_failures: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    acknowledged_warnings: List[str] = Field(default_factory=list)
    quality_dimensions: Dict[str, Any] = Field(default_factory=dict)
    dimension_mean_indicator: Optional[float] = None
    validated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ReportExportResponse(BaseModel):
    id: str
    report_id: str
    report_version: int
    export_format: str
    citation_style: str
    status: str
    file_name: str
    media_type: str
    file_size_bytes: int
    file_hash_sha256: Optional[str] = None
    download_url: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ReportReviewResponse(BaseModel):
    id: str
    report_id: str
    section_id: Optional[str] = None
    reviewer_id: str
    action: str
    comment: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ResearchReportSummaryResponse(BaseModel):
    id: str
    research_request_id: str
    report_version: int
    title: str
    subtitle: Optional[str] = None
    report_scope: str
    report_depth: str
    citation_style: str
    language: str
    status: str
    generation_stage: str
    is_partial: bool
    is_current: bool
    is_stale: bool
    stale_reason: Optional[str] = None
    readiness_status: str = "ready_with_limitations"
    evidence_adequacy_status: str = "adequate"
    snapshot_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    finalized_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ResearchReportDetailResponse(ResearchReportSummaryResponse):
    reviewed_snapshot_hash: str
    included_sections: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    author_metadata: Dict[str, Any] = Field(default_factory=dict)
    configuration_snapshot: Dict[str, Any] = Field(default_factory=dict)
    source_snapshot: Dict[str, Any] = Field(default_factory=dict)
    error_details: Optional[str] = None
    outline: Optional[ReportOutlineResponse] = None
    sections: List[ReportSectionResponse] = Field(default_factory=list)
    citations: List[ReportCitationResponse] = Field(default_factory=list)
    latest_validation: Optional[ReportValidationResultResponse] = None
    exports: List[ReportExportResponse] = Field(default_factory=list)
    reviews: List[ReportReviewResponse] = Field(default_factory=list)
