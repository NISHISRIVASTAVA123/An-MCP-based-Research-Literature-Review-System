export type VerificationOutcome =
  | 'supported'
  | 'contradicted'
  | 'partially_supported'
  | 'qualified'
  | 'insufficient_evidence'
  | 'conflicting_evidence';

export type EvidenceClassification =
  | 'supporting'
  | 'contradicting'
  | 'qualifying'
  | 'partially_supporting'
  | 'partially_contradicting'
  | 'neutral_or_related'
  | 'insufficient';

export type EvidenceStrength = 'strong' | 'moderate' | 'weak' | 'insufficient';

export type EvidenceHierarchyLevel =
  | 'level_1_fulltext_verified'
  | 'level_2_fulltext_unverified'
  | 'level_3_abstract_supported'
  | 'level_4_metadata_only'
  | 'level_5_model_inference';

export interface ClaimVerificationRun {
  id: string;
  research_request_id: string;
  candidate_gap_id?: string | null;
  run_number: number;
  status: string;
  initiated_by: string;
  configuration_snapshot: Record<string, any>;
  total_gaps_processed: number;
  total_claims_verified: number;
  contradictions_detected: number;
  started_at?: string | null;
  completed_at?: string | null;
  error_message?: string | null;
  created_at: string;
}

export interface ResearchClaim {
  id: string;
  research_request_id: string;
  candidate_gap_id: string;
  parent_claim_id?: string | null;
  graph_node_id?: string | null;
  claim_text: string;
  normalized_claim: string;
  atomic_claim_description: string;
  claim_type: string;
  research_domain: string;
  related_methodologies: string[];
  related_techniques: string[];
  relevant_timeframe?: string | null;
  supporting_paper_ids: string[];
  supporting_evidence_ids: string[];
  counterevidence_ids: string[];
  scope: string;
  version: number;
  order_index: number;
  created_at: string;
  updated_at: string;
}

export interface ClaimEvidenceRelationship {
  id: string;
  claim_id: string;
  paper_id: string;
  paper_title?: string | null;
  paper_doi?: string | null;
  paper_year?: number | null;
  evidence_passage_id?: string | null;
  counterevidence_evidence_id?: string | null;
  evidence_record_id?: string | null;
  source_document_id?: string | null;
  graph_node_id?: string | null;
  graph_edge_id?: string | null;
  graph_relationship_type: string;
  evidence_classification: EvidenceClassification;
  evidence_strength: EvidenceStrength;
  strength_explanation: string;
  model_confidence: number;
  evidence_level: EvidenceHierarchyLevel;
  source_quotation?: string | null;
  evidence_summary: string;
  model_interpretation?: string | null;
  explanation: string;
  page_number?: number | null;
  section_heading?: string | null;
  evidence_category: string;
  source_database?: string | null;
  extraction_method?: string | null;
  verification_status: string;
  is_rejected_by_reviewer: boolean;
  reviewer_notes?: string | null;
  traversal_hop: number;
  created_at: string;
}

export interface EvidenceContradiction {
  id: string;
  claim_id: string;
  verification_run_id?: string | null;
  publication_a_id: string;
  publication_b_id: string;
  publication_a_title?: string | null;
  publication_b_title?: string | null;
  evidence_a_id?: string | null;
  evidence_b_id?: string | null;
  passage_a?: string | null;
  passage_b?: string | null;
  contradiction_type: string;
  nature_of_disagreement: string;
  methodological_differences: string[];
  dataset_differences: string[];
  evaluation_differences: string[];
  potential_explanation?: string | null;
  explanation: string;
  verification_status: string;
  created_at: string;
}

export interface ClaimVerificationReview {
  id: string;
  assessment_id: string;
  claim_id: string;
  reviewer_id: string;
  original_outcome: string;
  revised_outcome?: string | null;
  action: string;
  reviewer_comment: string;
  review_status: string;
  created_at: string;
}

export interface ClaimVerificationAssessment {
  id: string;
  claim_id: string;
  candidate_gap_id: string;
  verification_run_id: string;
  verification_outcome: VerificationOutcome;
  original_automated_outcome: VerificationOutcome;
  explanation: string;
  supporting_evidence_count: number;
  contradicting_evidence_count: number;
  qualifying_evidence_count: number;
  neutral_evidence_count: number;
  supporting_evidence_ids: string[];
  contradicting_evidence_ids: string[];
  qualifying_evidence_ids: string[];
  neutral_evidence_ids: string[];
  evidence_strength: EvidenceStrength;
  highest_evidence_level: EvidenceHierarchyLevel;
  source_verification_status: string;
  traversal_strategy: string;
  traversal_summary: Record<string, any>;
  related_publication_ids: string[];
  unresolved_questions: string[];
  known_limitations: string[];
  uncertainty_notes?: string | null;
  model_version: string;
  prompt_version: string;
  human_review_status: string;
  is_current: boolean;
  created_at: string;
  updated_at: string;
  reviews: ClaimVerificationReview[];
}

export interface ClaimWithVerification {
  claim: ResearchClaim;
  current_assessment?: ClaimVerificationAssessment | null;
  evidence_relationships: ClaimEvidenceRelationship[];
  contradictions: EvidenceContradiction[];
  assessment_history: ClaimVerificationAssessment[];
}

export interface ClaimSubgraph {
  claim_id: string;
  nodes: Array<{
    id: string;
    node_type: string;
    label: string;
    [key: string]: any;
  }>;
  edges: Array<{
    id: string;
    source_node_id: string;
    target_node_id: string;
    relationship_type: string;
    evidence_classification?: string;
    evidence_strength?: string;
    evidence_level?: string;
    is_rejected?: boolean;
  }>;
  traversal_strategy: string;
}

export interface ClaimVerificationReport {
  id: string;
  research_request_id: string;
  candidate_gap_id: string;
  gap_title?: string | null;
  gap_description?: string | null;
  verification_run_id: string;
  total_claims: number;
  supported_claims: number;
  contradicted_claims: number;
  partially_supported_claims: number;
  qualified_claims: number;
  insufficient_evidence_claims: number;
  conflicting_evidence_claims: number;
  contradictions_count: number;
  summary: string;
  limitations: string[];
  generated_at: string;
  claims: ClaimWithVerification[];
}

export interface RequestVerificationSummary {
  research_request_id: string;
  total_gaps: number;
  verified_gaps: number;
  total_claims: number;
  outcome_counts: Record<string, number>;
  total_contradictions: number;
  reports: ClaimVerificationReport[];
}
