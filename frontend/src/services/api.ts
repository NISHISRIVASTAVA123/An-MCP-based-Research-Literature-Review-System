import { apiFetch } from './http';
import {
  ResearchRequest,
  ResearchRequestCreate,
  ResearchRequestUpdate,
  ResearchRequestSummary,
  ResearchRequestSummaryMetrics,
  SearchStrategy,
  StrategyQuery,
  PaperListResponse,
  Paper,
  SearchExecutionResult,
  SearchExecutionSummary,
  EvidenceLibraryBulkResponse,
} from '../types';
import {
  ReportPrerequisites,
  ResearchReportSummary,
  ResearchReportDetail,
  ReportOutline,
  ReportSection,
  ReportClaim,
  ReportValidationResult,
  ReportExportItem,
} from '../types/report';
import {
  BenchmarkDataset,
  ExperimentSummary,
  ExperimentDetail,
  HumanEvaluationSummary,
  MetricCatalogResponse,
  MetricDefinition,
  MetricDetailPayload,
} from '../types/evaluation';
import {
  ArtifactLineageRecord,
  HumanInterventionRecord,
  HumanInterventionRequestPayload,
  InterventionPreviewResponse,
  McpInvocationTrace,
  StagedPdfUploadResponse,
  WorkflowApprovalPolicy,
  WorkflowBudgetStatus,
  WorkflowEvent,
  WorkflowExecutionMode,
  WorkflowRun,
  WorkflowStartPayload,
} from '../types/workflow';

const API_BASE = '/api';

export async function createResearchRequest(payload: ResearchRequestCreate): Promise<ResearchRequest> {
  const res = await fetch(`${API_BASE}/research-requests`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to create request' }));
    throw new Error(err.detail || 'Failed to create request');
  }
  return res.json();
}

export async function listResearchRequests(): Promise<ResearchRequestSummary[]> {
  const res = await fetch(`${API_BASE}/research-requests`);
  if (!res.ok) throw new Error('Failed to fetch request history');
  return res.json();
}

export async function getResearchRequest(id: string, signal?: AbortSignal): Promise<ResearchRequest> {
  return apiFetch<ResearchRequest>(`${API_BASE}/research-requests/${encodeURIComponent(id)}`, {
    signal,
    fallbackError: 'Failed to load request',
  });
}

export async function getResearchSummaryMetrics(
  requestId: string,
  signal?: AbortSignal
): Promise<ResearchRequestSummaryMetrics> {
  return apiFetch<ResearchRequestSummaryMetrics>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/summary-metrics`,
    { signal, fallbackError: 'Failed to load request summary metrics' }
  );
}

export async function deleteResearchRequest(id: string): Promise<void> {
  const res = await fetch(`${API_BASE}/research-requests/${id}`, {
    method: 'DELETE',
  });
  if (!res.ok) throw new Error('Failed to delete request');
}

export async function generateSearchStrategy(requestId: string): Promise<SearchStrategy> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/strategy`, {
    method: 'POST',
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to generate search strategy' }));
    throw new Error(err.detail || 'Failed to generate search strategy');
  }
  return res.json();
}

export async function getSearchStrategy(requestId: string, signal?: AbortSignal): Promise<SearchStrategy | null> {
  try {
    return await apiFetch<SearchStrategy>(`${API_BASE}/research-requests/${encodeURIComponent(requestId)}/strategy`, {
      signal,
      fallbackError: 'Failed to load strategy',
    });
  } catch (err: any) {
    if (err?.status === 404) return null;
    throw err;
  }
}

export async function updateSearchStrategy(
  requestId: string,
  payload: { queries: StrategyQuery[]; concepts?: string[]; keywords?: string[] }
): Promise<SearchStrategy> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/strategy`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to update strategy');
  return res.json();
}

export async function executeSearch(
  requestId: string,
  maxPapersPerProvider?: number
): Promise<SearchExecutionResult> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/search`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ max_papers_per_provider: maxPapersPerProvider }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Search execution failed' }));
    throw new Error(err.detail || 'Search execution failed');
  }
  return res.json();
}

export async function getSearchHistory(requestId: string, signal?: AbortSignal): Promise<SearchExecutionSummary[]> {
  return apiFetch<SearchExecutionSummary[]>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/search-history`,
    { signal, fallbackError: 'Failed to fetch search history' }
  );
}

export async function listPapers(
  requestId: string,
  params: {
    query?: string;
    year_from?: number;
    year_to?: number;
    publication_year?: number;
    source_database?: string;
    paper_origin?: string;
    screening_decision?: string;
    extraction_status?: string;
    has_abstract_only?: boolean;
    has_pdf_only?: boolean;
    sort_by?: string;
    sort_order?: string;
    page?: number;
    page_size?: number;
  },
  signal?: AbortSignal
): Promise<PaperListResponse> {
  const searchParams = new URLSearchParams();
  if (params.query) searchParams.append('query', params.query);
  if (params.year_from) searchParams.append('year_from', params.year_from.toString());
  if (params.year_to) searchParams.append('year_to', params.year_to.toString());
  if (params.publication_year) searchParams.append('publication_year', params.publication_year.toString());
  if (params.source_database) searchParams.append('source_database', params.source_database);
  if (params.paper_origin) searchParams.append('paper_origin', params.paper_origin);
  if (params.screening_decision) searchParams.append('screening_decision', params.screening_decision);
  if (params.extraction_status) searchParams.append('extraction_status', params.extraction_status);
  if (params.has_abstract_only) searchParams.append('has_abstract_only', 'true');
  if (params.has_pdf_only) searchParams.append('has_pdf_only', 'true');
  if (params.sort_by) searchParams.append('sort_by', params.sort_by);
  if (params.sort_order) searchParams.append('sort_order', params.sort_order);
  if (params.page) searchParams.append('page', params.page.toString());
  if (params.page_size) searchParams.append('page_size', params.page_size.toString());

  return apiFetch<PaperListResponse>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/papers?${searchParams.toString()}`,
    { signal, fallbackError: 'Failed to fetch papers' }
  );
}

export async function getPaperDetails(paperId: string, signal?: AbortSignal): Promise<Paper> {
  return apiFetch<Paper>(`${API_BASE}/papers/${encodeURIComponent(paperId)}`, {
    signal,
    fallbackError: 'Failed to fetch paper details',
  });
}

export function getExportUrl(requestId: string, format: 'csv' | 'json'): string {
  return `${API_BASE}/research-requests/${requestId}/export?format=${format}`;
}


// --- Phase 2: Paper Screening & Evidence Extraction API ---

import {
  ScreeningRun,
  ScreeningDecision,
  DocumentStatus,
  DocumentRetrieveResponse,
  EvidenceRecord,
  EvidencePassage,
} from '../types';

export async function createScreeningRun(requestId: string): Promise<ScreeningRun> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/screening-runs`, {
    method: 'POST',
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to execute screening run' }));
    throw new Error(err.detail || 'Failed to execute screening run');
  }
  return res.json();
}

export async function listScreeningRuns(requestId: string): Promise<ScreeningRun[]> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/screening-runs`);
  if (!res.ok) throw new Error('Failed to load screening runs');
  return res.json();
}

export async function getScreeningResults(
  requestId: string,
  runId?: string,
  decision?: string,
  signal?: AbortSignal
): Promise<ScreeningDecision[]> {
  const params = new URLSearchParams();
  if (runId) params.append('run_id', runId);
  if (decision) params.append('decision', decision);
  return apiFetch<ScreeningDecision[]>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/screening-results?${params.toString()}`,
    { signal, fallbackError: 'Failed to load screening results' }
  );
}

export async function overrideScreeningDecision(
  paperId: string,
  decision: 'included' | 'excluded' | 'needs_human_review',
  reviewerNotes: string
): Promise<ScreeningDecision> {
  const res = await fetch(`${API_BASE}/papers/${paperId}/screening-decision`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ decision, reviewer_notes: reviewerNotes }),
  });
  if (!res.ok) throw new Error('Failed to override screening decision');
  return res.json();
}

export async function retrievePaperFullText(paperId: string): Promise<DocumentRetrieveResponse> {
  const res = await fetch(`${API_BASE}/papers/${paperId}/retrieve-full-text`, {
    method: 'POST',
  });
  if (!res.ok) throw new Error('Failed to retrieve full text');
  return res.json();
}

export async function uploadPaperPdf(paperId: string, file: File): Promise<DocumentRetrieveResponse> {
  const formData = new FormData();
  formData.append('file', file);
  const res = await fetch(`${API_BASE}/papers/${paperId}/upload-pdf`, {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) throw new Error('Failed to upload PDF');
  return res.json();
}

export async function getDocumentStatus(paperId: string, signal?: AbortSignal): Promise<DocumentStatus> {
  return apiFetch<DocumentStatus>(`${API_BASE}/papers/${encodeURIComponent(paperId)}/document-status`, {
    signal,
    fallbackError: 'Failed to fetch document status',
  });
}

export async function extractPaperEvidence(paperId: string, backend?: string): Promise<EvidenceRecord> {
  const params = new URLSearchParams();
  if (backend) params.append('backend', backend);
  const res = await fetch(`${API_BASE}/papers/${paperId}/extract-evidence?${params.toString()}`, {
    method: 'POST',
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to extract evidence' }));
    throw new Error(err.detail || 'Failed to extract evidence');
  }
  return res.json();
}

export async function getPaperEvidence(paperId: string, signal?: AbortSignal): Promise<EvidenceRecord | null> {
  try {
    return await apiFetch<EvidenceRecord | null>(`${API_BASE}/papers/${encodeURIComponent(paperId)}/evidence`, {
      signal,
      fallbackError: 'Failed to fetch paper evidence',
    });
  } catch (err: any) {
    if (err?.status === 404) return null;
    throw err;
  }
}

export async function getEvidencePassages(paperId: string): Promise<EvidencePassage[]> {
  const res = await fetch(`${API_BASE}/papers/${paperId}/evidence-passages`);
  if (!res.ok) throw new Error('Failed to fetch evidence passages');
  return res.json();
}

export async function updateEvidencePassage(
  passageId: string,
  payload: {
    verification_status: string;
    statement?: string;
    verbatim_passage?: string;
    user_notes?: string;
  }
): Promise<EvidencePassage> {
  const res = await fetch(`${API_BASE}/evidence/passages/${passageId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to update evidence passage');
  return res.json();
}

// -------------------------------------------------------------
// Phase 3: Evidence Graph API Methods
// -------------------------------------------------------------

import {
  EvidenceGraphData,
  GraphStatistics,
  GraphBuildRun,
  GraphValidationRecord,
  ProvenanceChain,
} from '../types/graph';

export async function buildEvidenceGraph(requestId: string): Promise<GraphBuildRun> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/evidence-graph/build`, {
    method: 'POST',
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to build evidence graph' }));
    throw new Error(err.detail || 'Failed to build evidence graph');
  }
  return res.json();
}

export async function synchronizeEvidenceGraph(requestId: string): Promise<GraphBuildRun> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/evidence-graph/synchronize`, {
    method: 'POST',
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to synchronize evidence graph' }));
    throw new Error(err.detail || 'Failed to synchronize evidence graph');
  }
  return res.json();
}

export async function getEvidenceGraph(
  requestId: string,
  nodeType?: string,
  paperId?: string,
  signal?: AbortSignal
): Promise<EvidenceGraphData> {
  const params = new URLSearchParams();
  if (nodeType) params.append('node_type', nodeType);
  if (paperId) params.append('paper_id', paperId);
  return apiFetch<EvidenceGraphData>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/evidence-graph?${params.toString()}`,
    { signal, fallbackError: 'Failed to fetch evidence graph' }
  );
}

export async function getGraphStatistics(requestId: string): Promise<GraphStatistics> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/evidence-graph/statistics`);
  if (!res.ok) throw new Error('Failed to fetch graph statistics');
  return res.json();
}

export async function getGraphValidation(requestId: string): Promise<GraphValidationRecord> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/evidence-graph/validation`);
  if (!res.ok) throw new Error('Failed to fetch graph validation report');
  return res.json();
}

export async function getGraphBuildHistory(requestId: string): Promise<GraphBuildRun[]> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/evidence-graph/build-history`);
  if (!res.ok) throw new Error('Failed to fetch graph build history');
  return res.json();
}

export async function getClaimProvenance(claimId: string): Promise<ProvenanceChain> {
  const res = await fetch(`${API_BASE}/evidence-graph/claims/${claimId}/provenance`);
  if (!res.ok) throw new Error('Failed to fetch claim provenance trace');
  return res.json();
}

// ==============================================================================
// PHASE 4: LITERATURE SYNTHESIS & CANDIDATE RESEARCH-GAP APIS
// ==============================================================================

import {
  SynthesisRun,
  LiteratureTheme,
  LiteraturePattern,
  CandidateResearchGap,
  PaperComparisonMatrix,
  SynthesisOverviewStats,
} from '../types/synthesis';

export async function createSynthesisRun(
  requestId: string,
  payload?: { selected_paper_ids?: string[]; synthesis_configuration?: Record<string, any> }
): Promise<SynthesisRun> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/synthesis/runs`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload || {}),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Failed to start synthesis run');
  }
  return res.json();
}

export async function getSynthesisRuns(requestId: string, signal?: AbortSignal): Promise<SynthesisRun[]> {
  return apiFetch<SynthesisRun[]>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/synthesis/runs`,
    { signal, fallbackError: 'Failed to fetch synthesis runs' }
  );
}

export async function getSynthesisRun(requestId: string, runId: string): Promise<SynthesisRun> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/synthesis/runs/${runId}`);
  if (!res.ok) throw new Error('Failed to fetch synthesis run details');
  return res.json();
}

export async function getSynthesisOverview(requestId: string): Promise<SynthesisOverviewStats> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/synthesis/overview`);
  if (!res.ok) throw new Error('Failed to fetch synthesis overview stats');
  return res.json();
}

export async function getPaperComparison(
  requestId: string,
  params?: {
    method?: string;
    dataset?: string;
    model?: string;
    year?: number;
    sort_by?: string;
  }
): Promise<PaperComparisonMatrix> {
  const q = new URLSearchParams();
  if (params?.method) q.append('method', params.method);
  if (params?.dataset) q.append('dataset', params.dataset);
  if (params?.model) q.append('model', params.model);
  if (params?.year) q.append('year', String(params.year));
  if (params?.sort_by) q.append('sort_by', params.sort_by);
  q.append('export_format', 'json');

  const res = await fetch(`${API_BASE}/research-requests/${requestId}/synthesis/comparison?${q.toString()}`);
  if (!res.ok) throw new Error('Failed to fetch comparison matrix');
  return res.json();
}

export function getPaperComparisonExportUrl(
  requestId: string,
  format: 'csv' | 'markdown'
): string {
  return `${API_BASE}/research-requests/${requestId}/synthesis/comparison?export_format=${format}`;
}

export async function getRunThemes(requestId: string, runId: string, signal?: AbortSignal): Promise<LiteratureTheme[]> {
  return apiFetch<LiteratureTheme[]>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/synthesis/runs/${encodeURIComponent(runId)}/themes`,
    { signal, fallbackError: 'Failed to fetch research themes' }
  );
}

export async function getRunPatterns(requestId: string, runId: string): Promise<LiteraturePattern[]> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/synthesis/runs/${runId}/patterns`);
  if (!res.ok) throw new Error('Failed to fetch empirical patterns');
  return res.json();
}

export async function getCandidateGaps(
  requestId: string,
  runId: string,
  category?: string,
  status?: string,
  signal?: AbortSignal
): Promise<CandidateResearchGap[]> {
  const q = new URLSearchParams();
  if (category) q.append('category', category);
  if (status) q.append('status', status);

  return apiFetch<CandidateResearchGap[]>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/synthesis/runs/${encodeURIComponent(runId)}/candidate-gaps?${q.toString()}`,
    { signal, fallbackError: 'Failed to fetch candidate research gaps' }
  );
}

export async function getCandidateGap(
  requestId: string,
  gapId: string,
  signal?: AbortSignal
): Promise<CandidateResearchGap> {
  return apiFetch<CandidateResearchGap>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/synthesis/candidate-gaps/${encodeURIComponent(gapId)}`,
    { signal, fallbackError: 'Failed to fetch candidate gap details' }
  );
}

export async function reviewCandidateGap(
  requestId: string,
  gapId: string,
  payload: {
    reviewer_reference: string;
    review_action: string;
    revised_title?: string;
    revised_description?: string;
    revised_category?: string;
    reviewer_comment?: string;
  }
): Promise<CandidateResearchGap> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/synthesis/candidate-gaps/${gapId}/review`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to submit gap review');
  return res.json();
}

export async function compareRunsHistory(
  requestId: string,
  runAId: string,
  runBId: string
): Promise<any> {
  const q = new URLSearchParams({ run_a_id: runAId, run_b_id: runBId });
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/synthesis/history?${q.toString()}`);
  if (!res.ok) throw new Error('Failed to compare synthesis runs');
  return res.json();
}

// ---------------------------------------------------------------------------
// PHASE 5: Counterevidence Retrieval API
// ---------------------------------------------------------------------------

import {
  CounterevidenceClaim,
  CounterevidenceQuery,
  CounterevidencePublication,
  CounterevidenceAssessment,
  CounterevidenceEvidenceItem,
  CounterevidenceProfile,
  CounterevidenceSearchRun,
  CounterevidenceRelevance,
} from '../types/counterevidence';

export async function searchCounterevidenceForGap(
  gapId: string,
  payload?: { max_queries?: number; max_results_per_query?: number; download_fulltext?: boolean }
): Promise<CounterevidenceProfile> {
  const res = await fetch(`${API_BASE}/counterevidence/gaps/${gapId}/search`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload || {}),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Counterevidence search failed' }));
    throw new Error(err.detail || 'Counterevidence search failed');
  }
  return res.json();
}

export async function searchCounterevidenceForAllGaps(
  payload?: { gap_ids?: string[]; scope_description?: string; max_queries_per_gap?: number; max_results_per_query?: number }
): Promise<CounterevidenceSearchRun> {
  const res = await fetch(`${API_BASE}/counterevidence/runs/batch`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload || {}),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Batch counterevidence search failed' }));
    throw new Error(err.detail || 'Batch counterevidence search failed');
  }
  return res.json();
}

export async function getCounterevidenceRuns(): Promise<CounterevidenceSearchRun[]> {
  const res = await fetch(`${API_BASE}/counterevidence/runs`);
  if (!res.ok) throw new Error('Failed to load counterevidence runs');
  return res.json();
}

export async function getGapCounterevidenceClaims(gapId: string): Promise<CounterevidenceClaim[]> {
  const res = await fetch(`${API_BASE}/counterevidence/gaps/${gapId}/claims`);
  if (!res.ok) throw new Error('Failed to load gap claims');
  return res.json();
}

export async function getGapCounterevidenceQueries(gapId: string, signal?: AbortSignal): Promise<CounterevidenceQuery[]> {
  return apiFetch<CounterevidenceQuery[]>(
    `${API_BASE}/counterevidence/gaps/${encodeURIComponent(gapId)}/queries`,
    { signal, fallbackError: 'Failed to load counterevidence queries' }
  );
}

export async function getGapCounterevidencePublications(
  gapId: string,
  relevance?: string
): Promise<CounterevidencePublication[]> {
  const q = new URLSearchParams();
  if (relevance) q.append('relevance', relevance);
  const res = await fetch(`${API_BASE}/counterevidence/gaps/${gapId}/publications?${q.toString()}`);
  if (!res.ok) throw new Error('Failed to load counterevidence publications');
  return res.json();
}

export async function getGapCounterevidenceAssessments(gapId: string, signal?: AbortSignal): Promise<CounterevidenceAssessment[]> {
  return apiFetch<CounterevidenceAssessment[]>(
    `${API_BASE}/counterevidence/gaps/${encodeURIComponent(gapId)}/assessments`,
    { signal, fallbackError: 'Failed to load assessments' }
  );
}

export async function reviewCounterevidenceAssessment(
  assessmentId: string,
  payload: { reviewer_notes?: string; override_relevance?: CounterevidenceRelevance }
): Promise<CounterevidenceAssessment> {
  const res = await fetch(`${API_BASE}/counterevidence/assessments/${assessmentId}/review`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to submit assessment review');
  return res.json();
}

export async function getGapCounterevidenceEvidence(gapId: string): Promise<CounterevidenceEvidenceItem[]> {
  const res = await fetch(`${API_BASE}/counterevidence/gaps/${gapId}/evidence`);
  if (!res.ok) throw new Error('Failed to load evidence passages');
  return res.json();
}

export async function getGapCounterevidenceProfile(gapId: string, signal?: AbortSignal): Promise<CounterevidenceProfile | null> {
  try {
    return await apiFetch<CounterevidenceProfile>(
      `${API_BASE}/counterevidence/gaps/${encodeURIComponent(gapId)}/profile`,
      { signal, fallbackError: 'Failed to load counterevidence profile' }
    );
  } catch (err: any) {
    if (err?.status === 404) return null;
    throw err;
  }
}

export async function rebuildGapCounterevidenceProfile(gapId: string): Promise<CounterevidenceProfile> {
  const res = await fetch(`${API_BASE}/counterevidence/gaps/${gapId}/profile/rebuild`, {
    method: 'POST',
  });
  if (!res.ok) throw new Error('Failed to rebuild counterevidence profile');
  return res.json();
}

// ---------------------------------------------------------------------------
// PHASE 6: Evidence-Graph-Based Claim Verification API
// ---------------------------------------------------------------------------

import {
  ClaimVerificationRun,
  ResearchClaim,
  ClaimWithVerification,
  ClaimEvidenceRelationship,
  ClaimSubgraph,
  EvidenceContradiction,
  ClaimVerificationAssessment,
  ClaimVerificationReport,
  RequestVerificationSummary,
} from '../types/claimVerification';

export async function generateAtomicClaimsForGap(
  requestId: string,
  gapId: string
): Promise<ResearchClaim[]> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/gaps/${gapId}/claims/generate`, {
    method: 'POST',
  });
  if (!res.ok) throw new Error('Failed to decompose gap into atomic claims');
  return res.json();
}

export async function getGapClaims(gapId: string): Promise<ClaimWithVerification[]> {
  const res = await fetch(`${API_BASE}/gaps/${gapId}/claims`);
  if (!res.ok) throw new Error('Failed to load gap claims');
  return res.json();
}

export async function startRequestClaimVerification(
  requestId: string,
  payload?: { initiated_by?: string; max_traversal_depth?: number; use_llm?: boolean }
): Promise<ClaimVerificationRun> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/claim-verification/start`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload || {}),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Claim verification failed' }));
    throw new Error(err.detail || 'Claim verification failed');
  }
  return res.json();
}

export async function startGapClaimVerification(
  gapId: string,
  payload?: { initiated_by?: string; max_traversal_depth?: number; use_llm?: boolean }
): Promise<ClaimVerificationRun> {
  const res = await fetch(`${API_BASE}/gaps/${gapId}/claim-verification/start`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload || {}),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Gap claim verification failed' }));
    throw new Error(err.detail || 'Gap claim verification failed');
  }
  return res.json();
}

export async function getClaimVerificationRuns(requestId: string): Promise<ClaimVerificationRun[]> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/claim-verification/runs`);
  if (!res.ok) throw new Error('Failed to load claim verification runs');
  return res.json();
}

export async function getClaimDetails(claimId: string): Promise<ClaimWithVerification> {
  const res = await fetch(`${API_BASE}/claims/${claimId}`);
  if (!res.ok) throw new Error('Failed to load claim details');
  return res.json();
}

export async function getClaimEvidenceSubgraph(claimId: string): Promise<ClaimSubgraph> {
  const res = await fetch(`${API_BASE}/claims/${claimId}/evidence-graph`);
  if (!res.ok) throw new Error('Failed to load claim evidence subgraph');
  return res.json();
}

export async function getClaimContradictions(claimId: string): Promise<EvidenceContradiction[]> {
  const res = await fetch(`${API_BASE}/claims/${claimId}/contradictions`);
  if (!res.ok) throw new Error('Failed to load claim contradictions');
  return res.json();
}

export async function reassessClaim(
  claimId: string,
  payload?: { revised_claim_text?: string; revised_claim_type?: string; max_traversal_depth?: number }
): Promise<ClaimVerificationAssessment> {
  const res = await fetch(`${API_BASE}/claims/${claimId}/verification/reassess`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload || {}),
  });
  if (!res.ok) throw new Error('Failed to reassess claim');
  return res.json();
}

export async function reviewClaimAssessment(
  assessmentId: string,
  payload: {
    reviewer_id?: string;
    action: string;
    revised_outcome?: string;
    reviewer_comment?: string;
    rejected_relationship_id?: string;
    revised_claim_text?: string;
  }
): Promise<ClaimVerificationAssessment> {
  const res = await fetch(`${API_BASE}/claim-verification/assessments/${assessmentId}/review`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to save verification review');
  return res.json();
}

export async function reviewClaimEvidenceRelationship(
  relationshipId: string,
  payload: { reviewer_id?: string; reject: boolean; reviewer_notes?: string }
): Promise<ClaimEvidenceRelationship> {
  const res = await fetch(`${API_BASE}/claim-verification/relationships/${relationshipId}/review`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to update evidence relationship status');
  return res.json();
}

export async function getGapVerificationReport(gapId: string): Promise<ClaimVerificationReport | null> {
  const res = await fetch(`${API_BASE}/gaps/${gapId}/claim-verification/report`);
  if (res.status === 404) return null;
  if (!res.ok) throw new Error('Failed to load gap verification report');
  return res.json();
}

export async function getRequestVerificationReport(
  requestId: string,
  signal?: AbortSignal
): Promise<RequestVerificationSummary> {
  return apiFetch<RequestVerificationSummary>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/claim-verification/report`,
    { signal, fallbackError: 'Failed to load request verification report' }
  );
}

// ---------------------------------------------------------------------------
// PHASE 7: Coverage-Aware Research-Gap Assessment & Prioritization API
// ---------------------------------------------------------------------------

import {
  LiteratureCoverageAssessment,
  ResearchGapAssessment,
  ResidualResearchGap,
  ResearchOpportunityRanking,
  ResearchDirectionRecommendation,
  Phase7ResultsSummary,
} from '../types/gapAssessment';

export async function startRequestCoverageAssessment(
  requestId: string
): Promise<LiteratureCoverageAssessment> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/coverage-assessment/start`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({}),
  });
  if (!res.ok) throw new Error('Failed to start coverage assessment');
  return res.json();
}

export async function startRequestGapAssessment(
  requestId: string,
  payload?: { use_llm?: boolean; generate_directions?: boolean; reassess_coverage?: boolean }
): Promise<ResearchGapAssessment[]> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/gap-assessment/start`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload || {}),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Gap assessment failed' }));
    throw new Error(err.detail || 'Gap assessment failed');
  }
  return res.json();
}

export async function startSingleGapAssessment(gapId: string): Promise<ResearchGapAssessment> {
  const res = await fetch(`${API_BASE}/gaps/${gapId}/gap-assessment/start`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({}),
  });
  if (!res.ok) throw new Error('Failed to assess candidate gap');
  return res.json();
}

export async function reassessGap(gapId: string): Promise<ResearchGapAssessment> {
  const res = await fetch(`${API_BASE}/gaps/${gapId}/assessment/reassess`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({}),
  });
  if (!res.ok) throw new Error('Failed to reassess candidate gap');
  return res.json();
}

export async function getPhase7Results(requestId: string, signal?: AbortSignal): Promise<Phase7ResultsSummary> {
  return apiFetch<Phase7ResultsSummary>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/phase7-results`,
    { signal, fallbackError: 'Failed to load Phase 7 results' }
  );
}

export async function generateGapRankings(
  requestId: string,
  sortBy?: string
): Promise<ResearchOpportunityRanking[]> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/gap-ranking/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sort_by: sortBy || null }),
  });
  if (!res.ok) throw new Error('Failed to generate gap rankings');
  return res.json();
}

export async function getGapRankings(
  requestId: string,
  sortBy?: string
): Promise<ResearchOpportunityRanking[]> {
  const q = sortBy ? `?sort_by=${encodeURIComponent(sortBy)}` : '';
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/gap-ranking${q}`);
  if (!res.ok) throw new Error('Failed to load rankings');
  return res.json();
}

export async function getResidualGap(gapId: string): Promise<ResidualResearchGap> {
  const res = await fetch(`${API_BASE}/gaps/${gapId}/residual-gap`);
  if (!res.ok) throw new Error('Failed to load residual gap');
  return res.json();
}

export async function generateResearchDirection(gapId: string): Promise<ResearchDirectionRecommendation> {
  const res = await fetch(`${API_BASE}/gaps/${gapId}/research-direction/generate`, {
    method: 'POST',
  });
  if (!res.ok) throw new Error('Failed to generate research direction');
  return res.json();
}

export async function reviewGapAssessment(
  assessmentId: string,
  payload: {
    reviewer_id?: string;
    action: string;
    revised_classification?: string;
    revised_description?: string;
    reviewer_comment?: string;
  }
): Promise<ResearchGapAssessment> {
  const res = await fetch(`${API_BASE}/gap-assessments/${assessmentId}/review`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to submit gap assessment review');
  return res.json();
}

// ==========================================
// Phase 8: Research Report Generation & Export
// ==========================================

export async function getReportPrerequisites(requestId: string, signal?: AbortSignal): Promise<ReportPrerequisites> {
  return apiFetch<ReportPrerequisites>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/report-prerequisites`,
    { signal, fallbackError: 'Failed to load report prerequisites' }
  );
}

export async function listResearchReports(requestId: string, signal?: AbortSignal): Promise<ResearchReportSummary[]> {
  return apiFetch<ResearchReportSummary[]>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/reports`,
    { signal, fallbackError: 'Failed to list research reports' }
  );
}

export async function createResearchReport(
  requestId: string,
  payload: Record<string, any> = {}
): Promise<ResearchReportDetail> {
  const res = await fetch(`${API_BASE}/research-requests/${requestId}/reports`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to create report');
  return res.json();
}

export async function getResearchReport(reportId: string, signal?: AbortSignal): Promise<ResearchReportDetail> {
  return apiFetch<ResearchReportDetail>(`${API_BASE}/reports/${encodeURIComponent(reportId)}`, {
    signal,
    fallbackError: 'Failed to fetch research report',
  });
}

export async function generateReportOutline(reportId: string): Promise<ReportOutline> {
  return apiFetch<ReportOutline>(`${API_BASE}/reports/${encodeURIComponent(reportId)}/outline/generate`, {
    method: 'POST',
    fallbackError: 'Failed to generate report outline',
  });
}

export async function updateReportOutline(
  reportId: string,
  sectionsSpec: any[],
  approve = false
): Promise<ReportOutline> {
  const res = await fetch(`${API_BASE}/reports/${reportId}/outline`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sections_spec: sectionsSpec, approve }),
  });
  if (!res.ok) throw new Error('Failed to update outline');
  return res.json();
}

export async function generateCompleteReport(
  reportId: string,
  payload: Record<string, any> = {}
): Promise<ResearchReportDetail> {
  const res = await fetch(`${API_BASE}/reports/${reportId}/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to generate report');
  return res.json();
}

export async function regenerateReportSection(
  reportId: string,
  sectionKey: string
): Promise<ReportSection> {
  const res = await fetch(`${API_BASE}/reports/${reportId}/sections/${sectionKey}/regenerate`, {
    method: 'POST',
  });
  if (!res.ok) throw new Error('Failed to regenerate section');
  return res.json();
}

export async function editReportSection(
  reportId: string,
  sectionId: string,
  payload: { content_markdown: string; edit_reason?: string }
): Promise<ReportSection> {
  const res = await fetch(`${API_BASE}/reports/${reportId}/sections/${sectionId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to save section edit');
  return res.json();
}

export async function changeReportCitationStyle(
  reportId: string,
  citationStyle: string
): Promise<ResearchReportDetail> {
  const res = await fetch(`${API_BASE}/reports/${reportId}/citation-style`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ citation_style: citationStyle }),
  });
  if (!res.ok) throw new Error('Failed to switch citation style');
  return res.json();
}

export async function validateResearchReport(reportId: string): Promise<ReportValidationResult> {
  const res = await fetch(`${API_BASE}/reports/${reportId}/validate`, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to validate report');
  return res.json();
}

export async function finalizeResearchReport(
  reportId: string,
  payload?: { acknowledged_warnings?: string[]; finalized_by?: string; notes?: string }
): Promise<ResearchReportDetail> {
  return apiFetch<ResearchReportDetail>(`${API_BASE}/reports/${encodeURIComponent(reportId)}/finalize`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      action: 'finalize_report',
      reviewer_id: payload?.finalized_by || 'researcher',
      comment: payload?.notes,
      acknowledged_warnings: payload?.acknowledged_warnings || [],
    }),
    fallbackError: 'Cannot finalize report',
  });
}

export async function exportResearchReport(
  reportId: string,
  exportFormat: string,
  citationStyle?: string
): Promise<ReportExportItem> {
  const res = await fetch(`${API_BASE}/reports/${reportId}/export`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ export_format: exportFormat, citation_style: citationStyle }),
  });
  if (!res.ok) throw new Error('Failed to export report');
  return res.json();
}







// ==========================================
// Phase 9: Experimental Evaluation & Benchmarking
// ==========================================

export async function listEvaluationDatasets(): Promise<BenchmarkDataset[]> {
  const res = await fetch(`${API_BASE}/evaluation/datasets`);
  if (!res.ok) throw new Error('Failed to load benchmark datasets');
  return res.json();
}

export async function snapshotRequestToDataset(requestId: string): Promise<BenchmarkDataset> {
  const res = await fetch(`${API_BASE}/evaluation/datasets/snapshot/${requestId}`, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to snapshot project dataset');
  return res.json();
}

export async function listExperiments(): Promise<ExperimentSummary[]> {
  const res = await fetch(`${API_BASE}/evaluation/experiments`);
  if (!res.ok) throw new Error('Failed to list experiments');
  return res.json();
}

export async function createExperiment(payload: Record<string, any>): Promise<ExperimentDetail> {
  const res = await fetch(`${API_BASE}/evaluation/experiments`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to create experiment');
  return res.json();
}

export async function runExperiment(experimentId: string, apiKey?: string): Promise<ExperimentDetail> {
  const res = await fetch(`${API_BASE}/evaluation/experiments/${experimentId}/run`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(apiKey ? { api_key: apiKey } : {}),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to execute experiment' }));
    throw new Error(typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail));
  }
  return res.json();
}

export async function resumeExperiment(experimentId: string, apiKey?: string): Promise<ExperimentDetail> {
  const res = await fetch(`${API_BASE}/evaluation/experiments/${experimentId}/resume`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(apiKey ? { api_key: apiKey } : {}),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to resume experiment' }));
    throw new Error(typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail));
  }
  return res.json();
}

export async function cancelExperiment(experimentId: string): Promise<ExperimentSummary> {
  const res = await fetch(`${API_BASE}/evaluation/experiments/${experimentId}/cancel`, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to cancel experiment');
  return res.json();
}

export async function getLiveLlmStatus(): Promise<any> {
  const res = await fetch(`${API_BASE}/evaluation/llm-status`);
  if (!res.ok) throw new Error('Failed to fetch Live LLM status');
  return res.json();
}

export async function testLiveLlmConnection(payload: {
  provider: string;
  model: string;
  api_key?: string;
  base_url?: string;
  allow_paid_usage?: boolean;
}): Promise<any> {
  const res = await fetch(`${API_BASE}/evaluation/llm/test-connection`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = data?.detail?.message || data?.detail || 'Connection test failed';
    throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
  }
  return data;
}

export async function estimateLiveLlmExperiment(payload: Record<string, any>): Promise<any> {
  const res = await fetch(`${API_BASE}/evaluation/experiments/estimate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to estimate experiment budget');
  return res.json();
}

export async function getExperimentDetail(experimentId: string): Promise<ExperimentDetail> {
  const res = await fetch(`${API_BASE}/evaluation/experiments/${experimentId}`);
  if (!res.ok) throw new Error('Failed to fetch experiment details');
  return res.json();
}

export async function runMcpBenchmark(): Promise<Record<string, any>> {
  const res = await fetch(`${API_BASE}/evaluation/mcp-benchmark`, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to run MCP benchmark');
  return res.json();
}

export async function runRobustnessStress(): Promise<Record<string, any>> {
  const res = await fetch(`${API_BASE}/evaluation/robustness-stress`, { method: 'POST' });
  if (!res.ok) throw new Error('Failed to run robustness suite');
  return res.json();
}

export async function submitHumanEvaluation(payload: Record<string, any>): Promise<any> {
  const res = await fetch(`${API_BASE}/evaluation/human-evaluations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to submit human evaluation');
  return res.json();
}

export async function getHumanEvaluationSummary(experimentId?: string): Promise<HumanEvaluationSummary> {
  const q = experimentId ? `?experiment_id=${encodeURIComponent(experimentId)}` : '';
  const res = await fetch(`${API_BASE}/evaluation/human-evaluations/summary${q}`);
  if (!res.ok) throw new Error('Failed to fetch human evaluation summary');
  return res.json();
}

export async function getMetricDefinitions(): Promise<MetricCatalogResponse> {
  const res = await fetch(`${API_BASE}/evaluation/metrics/definitions`);
  if (!res.ok) throw new Error('Failed to load metric metadata registry');
  return res.json();
}

export async function getMetricDefinition(metricIdOrSlug: string): Promise<MetricDefinition> {
  const res = await fetch(`${API_BASE}/evaluation/metrics/definitions/${encodeURIComponent(metricIdOrSlug)}`);
  if (!res.ok) throw new Error(`Metric definition '${metricIdOrSlug}' not found`);
  return res.json();
}

export async function getExperimentMetricDetail(
  experimentId: string,
  metricIdOrSlug: string,
  opts?: { config?: string | null; runId?: string | null; domain?: string | null }
): Promise<MetricDetailPayload> {
  const params = new URLSearchParams();
  if (opts?.config) params.append('config', opts.config);
  if (opts?.runId) params.append('run_id', opts.runId);
  if (opts?.domain) params.append('domain', opts.domain);
  const qs = params.toString() ? `?${params.toString()}` : '';
  const res = await fetch(
    `${API_BASE}/evaluation/experiments/${encodeURIComponent(experimentId)}/metrics/${encodeURIComponent(metricIdOrSlug)}${qs}`
  );
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to load metric detail' }));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Failed to load metric detail');
  }
  return res.json();
}

// --- Phase 10 Autonomous MCP Workflow & HITL Control Plane APIs ---

export async function updateResearchRequest(
  requestId: string,
  payload: ResearchRequestUpdate
): Promise<ResearchRequest> {
  return apiFetch<ResearchRequest>(`${API_BASE}/research-requests/${encodeURIComponent(requestId)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    fallbackError: 'Failed to update research request',
  });
}

export async function getRequestEvidenceLibrary(
  requestId: string,
  signal?: AbortSignal
): Promise<EvidenceLibraryBulkResponse> {
  return apiFetch<EvidenceLibraryBulkResponse>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/evidence-library`,
    { signal, fallbackError: 'Failed to load evidence library' }
  );
}

export async function listMcpTools(signal?: AbortSignal): Promise<{
  mcp_server: string;
  protocol_version: string;
  tool_count: number;
  live_registered_count: number;
  tools: Array<{
    name: string;
    description: string;
    parameters: Record<string, any>;
    inputSchema?: Record<string, any>;
    registered_live?: boolean;
  }>;
}> {
  return apiFetch(`${API_BASE}/mcp/tools`, { signal, fallbackError: 'Failed to load MCP tools catalog' });
}

export async function startAutonomousWorkflow(
  requestId: string,
  payload: {
    execution_mode: WorkflowExecutionMode;
    approval_policy?: WorkflowApprovalPolicy;
    checkpoint_policies?: Record<string, any>;
    start_immediately?: boolean;
    background?: boolean;
    budget?: {
      authorize_llm: boolean;
      max_llm_calls: number;
      max_llm_tokens?: number;
      max_estimated_cost_usd?: number;
      max_provider_queries: number;
      max_stage_retries?: number;
      max_total_runtime_seconds?: number;
    };
  }
): Promise<WorkflowRun> {
  const body: WorkflowStartPayload = {
    execution_mode: payload.execution_mode,
    approval_policy: payload.approval_policy,
    checkpoint_policies: payload.checkpoint_policies ?? {},
    start_immediately: payload.start_immediately ?? true,
    background: payload.background ?? true,
    budget: {
      authorize_llm: payload.budget?.authorize_llm ?? false,
      max_llm_calls: payload.budget?.max_llm_calls ?? 0,
      max_llm_tokens: payload.budget?.max_llm_tokens ?? 0,
      max_estimated_cost_usd: payload.budget?.max_estimated_cost_usd ?? 0,
      max_provider_queries: payload.budget?.max_provider_queries ?? 200,
      max_stage_retries: payload.budget?.max_stage_retries ?? 2,
      max_total_runtime_seconds: payload.budget?.max_total_runtime_seconds ?? 1800,
    },
  };
  return apiFetch<WorkflowRun>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/workflows`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      fallbackError: 'Failed to start workflow',
    }
  );
}

export async function startWorkflowRun(runId: string, background: boolean = true): Promise<WorkflowRun> {
  return apiFetch<WorkflowRun>(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/start?background=${background ? 'true' : 'false'}`,
    { method: 'POST', fallbackError: 'Failed to start workflow run' }
  );
}

export async function listRequestWorkflows(requestId: string, signal?: AbortSignal): Promise<WorkflowRun[]> {
  return apiFetch<WorkflowRun[]>(
    `${API_BASE}/research-requests/${encodeURIComponent(requestId)}/workflows`,
    { signal, fallbackError: 'Failed to load workflows' }
  );
}

export async function getWorkflowRun(runId: string, signal?: AbortSignal): Promise<WorkflowRun> {
  return apiFetch<WorkflowRun>(`${API_BASE}/workflows/${encodeURIComponent(runId)}`, {
    signal,
    fallbackError: 'Failed to load workflow status',
  });
}

export async function pauseWorkflowRun(runId: string, reason: string = 'Paused by user'): Promise<WorkflowRun> {
  return apiFetch<WorkflowRun>(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/pause?reason=${encodeURIComponent(reason)}`,
    { method: 'POST', fallbackError: 'Failed to pause workflow' }
  );
}

export async function resumeWorkflowRun(runId: string, background: boolean = true): Promise<WorkflowRun> {
  return apiFetch<WorkflowRun>(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/resume?background=${background ? 'true' : 'false'}`,
    { method: 'POST', fallbackError: 'Failed to resume workflow' }
  );
}

export async function cancelWorkflowRun(runId: string, reason: string = 'Cancelled by user'): Promise<WorkflowRun> {
  return apiFetch<WorkflowRun>(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/cancel?reason=${encodeURIComponent(reason)}`,
    { method: 'POST', fallbackError: 'Failed to cancel workflow' }
  );
}

export async function approveWorkflowCheckpoint(
  runId: string,
  checkpointId: string,
  notes?: string,
  autoResume: boolean = true,
  background: boolean = true
): Promise<WorkflowRun> {
  return apiFetch<WorkflowRun>(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/checkpoints/${encodeURIComponent(checkpointId)}/approve?auto_resume=${autoResume ? 'true' : 'false'}&background=${background ? 'true' : 'false'}`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ decision_by: 'researcher', notes }),
      fallbackError: 'Failed to approve checkpoint',
    }
  );
}

export async function rejectWorkflowCheckpoint(
  runId: string,
  checkpointId: string,
  notes?: string
): Promise<WorkflowRun> {
  return apiFetch<WorkflowRun>(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/checkpoints/${encodeURIComponent(checkpointId)}/reject`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ decision_by: 'researcher', notes }),
      fallbackError: 'Failed to reject checkpoint',
    }
  );
}

export async function listWorkflowEvents(
  runId: string,
  afterSeq: number = 0,
  limit: number = 200,
  signal?: AbortSignal,
  opts?: { beforeSeq?: number; severity?: string; eventType?: string }
): Promise<WorkflowEvent[]> {
  const params = new URLSearchParams();
  params.set('limit', String(limit));
  if (opts?.beforeSeq !== undefined) {
    params.set('before_seq', String(opts.beforeSeq));
  } else {
    params.set('after_seq', String(afterSeq));
  }
  if (opts?.severity) params.set('severity', opts.severity);
  if (opts?.eventType) params.set('event_type', opts.eventType);

  return apiFetch<WorkflowEvent[]>(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/events?${params.toString()}`,
    { signal, fallbackError: 'Failed to load workflow events' }
  );
}

export async function getWorkflowBudget(runId: string, signal?: AbortSignal): Promise<WorkflowBudgetStatus> {
  return apiFetch<WorkflowBudgetStatus>(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/budget`,
    { signal, fallbackError: 'Failed to load workflow budget' }
  );
}

export async function listWorkflowMcpTraces(
  runId: string,
  limit: number = 200,
  signal?: AbortSignal
): Promise<McpInvocationTrace[]> {
  return apiFetch<McpInvocationTrace[]>(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/mcp-traces?limit=${limit}`,
    { signal, fallbackError: 'Failed to load MCP traces' }
  );
}

export async function getWorkflowLineage(
  runId: string,
  stageKey?: string,
  signal?: AbortSignal
): Promise<ArtifactLineageRecord[]> {
  const qs = stageKey ? `?stage_key=${encodeURIComponent(stageKey)}` : '';
  return apiFetch<ArtifactLineageRecord[]>(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/lineage${qs}`,
    { signal, fallbackError: 'Failed to load artifact lineage' }
  );
}

export async function stageWorkflowPdfUpload(
  runId: string,
  paperId: string,
  file: File
): Promise<StagedPdfUploadResponse> {
  const formData = new FormData();
  formData.append('file', file);
  return apiFetch<StagedPdfUploadResponse>(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/interventions/stage-pdf?paper_id=${encodeURIComponent(paperId)}`,
    {
      method: 'POST',
      body: formData,
      fallbackError: 'Failed to stage PDF for workflow intervention',
    }
  );
}

export async function previewWorkflowInterventionPayload(
  runId: string,
  payload: HumanInterventionRequestPayload
): Promise<InterventionPreviewResponse> {
  return apiFetch<InterventionPreviewResponse>(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/interventions/preview`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      fallbackError: 'Failed to preview intervention',
    }
  );
}

export async function applyWorkflowInterventionPayload(
  runId: string,
  payload: HumanInterventionRequestPayload,
  background: boolean = true
): Promise<HumanInterventionRecord> {
  return apiFetch<HumanInterventionRecord>(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/interventions?background=${background ? 'true' : 'false'}`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      fallbackError: 'Intervention rejected',
    }
  );
}

export async function discardWorkflowIntervention(
  runId: string,
  payload: {
    intervention_id?: string;
    raw_instruction?: string;
    discarded_by?: string;
    reason?: string;
    auto_resume?: boolean;
  },
  background: boolean = true
): Promise<HumanInterventionRecord> {
  return apiFetch<HumanInterventionRecord>(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/interventions/discard?background=${background ? 'true' : 'false'}`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      fallbackError: 'Failed to discard intervention',
    }
  );
}

export async function listWorkflowInterventions(
  runId: string,
  signal?: AbortSignal
): Promise<HumanInterventionRecord[]> {
  return apiFetch<HumanInterventionRecord[]>(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/interventions`,
    { signal, fallbackError: 'Failed to load workflow interventions' }
  );
}

export async function finalizeWorkflowReport(
  runId: string,
  reportId: string,
  payload: {
    decision_by?: string;
    notes?: string;
    expected_report_version?: number;
    expected_snapshot_hash?: string;
    acknowledged_warnings?: string[];
  } = { decision_by: 'researcher' }
): Promise<{
  report_id: string;
  report_version?: number;
  status: string;
  finalized_at: string;
  workflow_run_id: string;
  workflow_status?: string;
}> {
  return apiFetch(
    `${API_BASE}/workflows/${encodeURIComponent(runId)}/reports/${encodeURIComponent(reportId)}/finalize`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      fallbackError: 'Failed to finalize workflow report',
    }
  );
}

export async function previewWorkflowIntervention(
  runId: string,
  rawInstruction: string
): Promise<InterventionPreviewResponse> {
  return previewWorkflowInterventionPayload(runId, {
    intervention_type: 'natural_language_instruction',
    raw_instruction: rawInstruction,
  });
}

export async function applyWorkflowIntervention(
  runId: string,
  rawInstruction: string,
  autoRecompute: boolean = true,
  expectedVersionToken?: string
): Promise<HumanInterventionRecord> {
  return applyWorkflowInterventionPayload(runId, {
    intervention_type: 'natural_language_instruction',
    raw_instruction: rawInstruction,
    auto_recompute: autoRecompute,
    expected_version_token: expectedVersionToken,
  });
}
