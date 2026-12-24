export type ReportScope =
  | 'complete_report'
  | 'literature_review_only'
  | 'methodology_only'
  | 'comparative_analysis_only'
  | 'gap_assessment_report'
  | 'future_directions_only'
  | 'executive_summary';

export type ReportDepth = 'concise' | 'standard' | 'detailed' | 'comprehensive';
export type CitationStyle = 'APA' | 'IEEE' | 'Harvard' | 'Vancouver';
export type ExportFormat = 'pdf' | 'docx' | 'markdown' | 'html' | 'audit_pdf' | 'audit_markdown' | 'audit_json';

export interface ReportPrerequisites {
  research_request_id: string;
  ready_for_complete_report: boolean;
  ready_for_strict_finalization?: boolean;
  readiness_status?: string;
  evidence_adequacy_status?: string;
  single_study_mode?: boolean;
  has_research_request: boolean;
  papers_count: number;
  total_db_paper_rows?: number;
  counterevidence_only_papers_count?: number;
  included_papers_count: number;
  excluded_papers_count: number;
  needs_review_papers_count?: number;
  unscreened_initial_papers_count?: number;
  fulltext_documents_count: number;
  evidence_records_count: number;
  evidence_passages_count: number;
  graph_nodes_count: number;
  synthesis_runs_count: number;
  candidate_gaps_count: number;
  duplicate_gaps_superseded?: number;
  counterevidence_profiles_count: number;
  claims_count: number;
  claim_assessments_count: number;
  coverage_assessments_count: number;
  gap_assessments_count: number;
  stale_gap_assessments_count: number;
  missing_phases: string[];
  warnings: string[];
  actionable_recovery_steps?: string[];
  snapshot_hash?: string;
}

export interface OutlineSectionSpec {
  section_key: string;
  title: string;
  order_index: number;
  description: string;
  is_mandatory: boolean;
  included: boolean;
  evidence_availability: 'complete' | 'partial' | 'missing_upstream_data';
  missing_dependencies: string[];
}

export interface ReportOutline {
  id: string;
  report_id: string;
  version: number;
  sections_spec: OutlineSectionSpec[];
  missing_data_warnings: string[];
  is_approved: boolean;
  approved_by?: string | null;
  approved_at?: string | null;
  created_at: string;
}

export interface ReportSectionVersion {
  id: string;
  section_id: string;
  version_number: number;
  origin: string;
  edited_by?: string | null;
  edit_reason?: string | null;
  content_markdown: string;
  created_at: string;
}

export interface ReportClaimSourceLocation {
  paper_id: string;
  paper_title: string;
  authors: string[];
  year?: number | null;
  doi?: string | null;
  passage: string;
  page_number?: number | null;
  section_heading?: string | null;
}

export interface ReportClaim {
  id: string;
  report_id: string;
  section_id: string;
  claim_text: string;
  claim_category: string;
  verification_status: string;
  support_status: string;
  confidence: number;
  source_research_claim_ids: string[];
  source_gap_ids: string[];
  evidence_record_ids: string[];
  graph_node_ids: string[];
  paper_ids: string[];
  source_locations: ReportClaimSourceLocation[];
}

export interface ReportSection {
  id: string;
  report_id: string;
  section_key: string;
  title: string;
  order_index: number;
  status: string;
  is_mandatory: boolean;
  current_version_number: number;
  last_origin: string;
  content_markdown: string;
  rendered_markdown?: string | null;
  evidence_summary: Record<string, any>;
  limitations_disclosed: string[];
  error_message?: string | null;
  versions: ReportSectionVersion[];
  claims: ReportClaim[];
}

export interface ReportCitation {
  id: string;
  report_id: string;
  paper_id?: string | null;
  citation_key: string;
  bibliography_number: number;
  section_keys: string[];
  in_text_count: number;
  is_resolved: boolean;
  is_cited_in_text: boolean;
  is_in_bibliography: boolean;
  has_incomplete_metadata: boolean;
  missing_metadata_fields: string[];
  in_text_labels: Record<string, string>;
  formatted_entries: Record<string, string>;
}

export interface QualityDimensionScore {
  score: number;
  status: string;
  calculation_rule: string;
  interpretation: string;
}

export interface ReportValidationResult {
  id: string;
  report_id: string;
  report_version: number;
  validation_type: string;
  passed: boolean;
  can_finalize: boolean;
  critical_failures: string[];
  warnings: string[];
  acknowledged_warnings: string[];
  quality_dimensions: Record<string, QualityDimensionScore>;
  dimension_mean_indicator?: number | null;
  validated_at: string;
}

export interface ReportExportItem {
  id: string;
  report_id: string;
  report_version: number;
  export_format: ExportFormat | string;
  citation_style: string;
  status: string;
  file_name: string;
  media_type: string;
  file_size_bytes: number;
  file_hash_sha256?: string | null;
  download_url?: string | null;
  error_message?: string | null;
  created_at: string;
}

export interface ResearchReportSummary {
  id: string;
  research_request_id: string;
  report_version: number;
  title: string;
  subtitle?: string | null;
  report_scope: ReportScope | string;
  report_depth: ReportDepth | string;
  citation_style: CitationStyle | string;
  language: string;
  status: string;
  generation_stage: string;
  is_partial: boolean;
  is_current: boolean;
  is_stale: boolean;
  stale_reason?: string | null;
  created_at: string;
  updated_at: string;
  finalized_at?: string | null;
}

export interface ResearchReportDetail extends ResearchReportSummary {
  reviewed_snapshot_hash: string;
  included_sections: string[];
  keywords: string[];
  author_metadata: Record<string, any>;
  configuration_snapshot: Record<string, any>;
  source_snapshot: Record<string, any>;
  error_details?: string | null;
  outline?: ReportOutline | null;
  sections: ReportSection[];
  citations: ReportCitation[];
  latest_validation?: ReportValidationResult | null;
  exports: ReportExportItem[];
}
