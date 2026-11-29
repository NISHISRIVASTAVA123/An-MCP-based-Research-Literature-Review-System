export type CoverageStatus =
  | 'high_coverage'
  | 'moderate_coverage'
  | 'low_coverage'
  | 'insufficient_coverage'
  | 'not_assessable';

export type FinalGapClassification =
  | 'strong_research_opportunity'
  | 'promising_requires_further_investigation'
  | 'partially_addressed_research_gap'
  | 'insufficiently_supported_research_gap'
  | 'already_addressed_or_substantially_resolved'
  | 'inconclusive_due_to_insufficient_coverage';

export interface CoverageDimension {
  id: string;
  coverage_assessment_id: string;
  dimension_name: string;
  observed_data: Record<string, any>;
  expected_scope?: string | null;
  dimension_score?: number | null;
  dimension_status: CoverageStatus;
  confidence_level: string;
  data_source: string;
  inferred_notes?: string | null;
  missing_information: string[];
  calculation_method: string;
  explanation: string;
  limitations: string[];
  assessed_at: string;
}

export interface LiteratureCoverageAssessment {
  id: string;
  research_request_id: string;
  candidate_gap_id?: string | null;
  coverage_status: CoverageStatus;
  overall_coverage_score?: number | null;
  coverage_confidence: number;
  coverage_confidence_label: string;
  assessment_method: string;
  methodology_version: string;
  assessable_dimensions_count: number;
  missing_dimensions_count: number;
  limitations: string[];
  source_snapshot: Record<string, any>;
  is_current: boolean;
  generated_at: string;
  dimensions: CoverageDimension[];
}

export interface GapAssessmentDimension {
  id: string;
  gap_assessment_id: string;
  dimension_name: string;
  dimension_score?: number | null;
  dimension_status: string;
  weight: number;
  input_evidence: Record<string, any>;
  evidence_references: string[];
  missing_data_handling: string;
  calculation_rule: string;
  explanation: string;
  version: string;
}

export interface ResidualResearchGap {
  id: string;
  research_request_id: string;
  candidate_gap_id: string;
  assessment_id: string;
  original_gap_title: string;
  original_gap_description: string;
  refined_gap_description: string;
  refinement_justification: string;
  original_supporting_claims: string[];
  contradicted_claims: string[];
  qualified_claims: string[];
  remaining_supported_claims: string[];
  unresolved_claims: string[];
  addressed_components: string[];
  remaining_unexplored_components: string[];
  relevant_counterevidence: string[];
  coverage_limitations: string[];
  residual_opportunity: string;
  supporting_evidence_references: string[];
  version: number;
  created_at: string;
}

export interface ResearchDirectionRecommendation {
  id: string;
  research_request_id: string;
  candidate_gap_id: string;
  assessment_id: string;
  research_problem: string;
  accomplished_in_existing_work: string;
  remaining_unresolved: string;
  why_it_matters: string;
  proposed_methodology: string;
  potential_techniques: string[];
  evaluation_strategy: string;
  potential_datasets: string[];
  expected_contribution: string;
  feasibility_notes: string;
  supporting_evidence: string[];
  evidence_supported_points: string[];
  model_generated_suggestions: string[];
  validation_needed_points: string[];
  further_literature_to_investigate: string[];
  limitations: string[];
  generated_at: string;
}

export interface GapAssessmentReview {
  id: string;
  assessment_id: string;
  candidate_gap_id: string;
  reviewer_id: string;
  original_classification: string;
  revised_classification?: string | null;
  action: string;
  revised_description?: string | null;
  reviewer_comment: string;
  review_status: string;
  created_at: string;
}

export interface ResearchGapAssessment {
  id: string;
  research_request_id: string;
  candidate_gap_id: string;
  gap_title?: string | null;
  original_gap_description?: string | null;
  coverage_assessment_id: string;
  assessment_status: string;
  final_classification: FinalGapClassification;
  original_automated_classification: FinalGapClassification;
  classification_confidence: number;
  composite_decision_indicator?: number | null;
  coverage_gate_applied?: string | null;
  residual_gap_description: string;
  evidence_support_summary: string;
  counterevidence_summary: string;
  claim_consistency_summary: string;
  research_significance: string;
  research_feasibility: string;
  research_contribution_potential: string;
  assessment_explanation: string;
  decision_rule_trace: string[];
  missing_information: string[];
  unresolved_contradictions_count: number;
  unverified_evidence_count: number;
  known_retrieval_failures: string[];
  limitations: string[];
  is_stale: boolean;
  stale_reason?: string | null;
  human_review_status: string;
  model_version: string;
  prompt_version: string;
  methodology_version: string;
  is_current: boolean;
  generated_at: string;
  updated_at: string;
  coverage_assessment?: LiteratureCoverageAssessment | null;
  dimensions: GapAssessmentDimension[];
  residual_gap?: ResidualResearchGap | null;
  recommendation?: ResearchDirectionRecommendation | null;
  reviews: GapAssessmentReview[];
}

export interface ResearchOpportunityRanking {
  id: string;
  ranking_run_id: string;
  research_request_id: string;
  candidate_gap_id: string;
  gap_title?: string | null;
  original_description?: string | null;
  refined_description?: string | null;
  assessment_id: string;
  ranking_position: number;
  ranking_score: number;
  final_classification: FinalGapClassification;
  dimension_scores_snapshot: Record<string, number>;
  ranking_explanation: string;
  ranking_methodology_version: string;
  supporting_evidence_count: number;
  contradicting_evidence_count: number;
  remaining_uncertainties: string[];
  recommended_direction_summary?: string | null;
  is_current: boolean;
  generated_at: string;
}

export interface Phase7ResultsSummary {
  research_request_id: string;
  total_candidate_gaps: number;
  assessed_gaps_count: number;
  unassessed_gaps_count: number;
  stale_assessments_count: number;
  classification_counts: Record<string, number>;
  coverage_counts: Record<string, number>;
  request_coverage?: LiteratureCoverageAssessment | null;
  assessments: ResearchGapAssessment[];
  rankings: ResearchOpportunityRanking[];
}
