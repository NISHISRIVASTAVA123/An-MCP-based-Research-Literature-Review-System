import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AppRoutes } from '../App';
import { ToastProvider } from '../components/ui';
import { WorkspaceProvider } from '../context/WorkspaceContext';
import {
  formatCountValue,
  formatUnitRatioAsPercent,
  formatZeroToHundredScore,
} from '../utils/metricFormatters';
import * as api from '../services/api';

function renderRoute(initialEntry: string) {
  return render(
    <ToastProvider>
      <WorkspaceProvider>
        <MemoryRouter initialEntries={[initialEntry]}>
          <AppRoutes />
        </MemoryRouter>
      </WorkspaceProvider>
    </ToastProvider>
  );
}

const SAMPLE_REQ: any = {
  id: 'req-d',
  topic: 'Large Corpus Traceability Study',
  objective: 'Verify accurate metrics, filtering, graph inspection, and reporting.',
  domain: 'AI',
  start_year: 2019,
  end_year: 2026,
  max_papers: 150,
  citation_style: 'APA',
  inclusion_criteria: [],
  exclusion_criteria: [],
  preferred_databases: ['openalex'],
  publication_types: [],
  specific_dois: [],
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
  questions: [],
  has_strategy: true,
  has_retrieved_papers: true,
  total_papers_count: 113,
};

describe('Milestone 11R-D Metric Formatters, Large Corpus, Graph Subsets & Report Restoration', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(api, 'listResearchRequests').mockResolvedValue([]);
  });

  it('DEF-11-21: formats 0-100 scores and [0,1] ratios deterministically without magnitude guessing', () => {
    expect(formatZeroToHundredScore(0)).toBe('0.0/100');
    expect(formatZeroToHundredScore(0.5)).toBe('0.5/100');
    expect(formatZeroToHundredScore(1)).toBe('1.0/100');
    expect(formatZeroToHundredScore(50)).toBe('50.0/100');
    expect(formatZeroToHundredScore(100)).toBe('100.0/100');
    expect(formatZeroToHundredScore(null)).toBe('N/A');

    expect(formatUnitRatioAsPercent(0)).toBe('0%');
    expect(formatUnitRatioAsPercent(0.5)).toBe('50%');
    expect(formatUnitRatioAsPercent(1)).toBe('100%');
    expect(formatUnitRatioAsPercent(null)).toBe('N/A');

    expect(formatCountValue(0)).toBe('0');
    expect(formatCountValue(null)).toBe('N/A');
  });

  it('DEF-11-12 & DEF-11-13: Overview uses authoritative counts (>100) and Literature sends pre-pagination filters', async () => {
    vi.spyOn(api, 'getResearchRequest').mockResolvedValue(SAMPLE_REQ);
    vi.spyOn(api, 'listRequestWorkflows').mockResolvedValue([]);
    vi.spyOn(api, 'getResearchSummaryMetrics').mockResolvedValue({
      request_id: 'req-d',
      total_canonical_papers: 113,
      initial_retrieval_papers: 105,
      counterevidence_papers: 8,
      manual_papers: 0,
      included_papers: 60,
      excluded_papers: 45,
      needs_review_papers: 8,
      unscreened_papers: 0,
      fulltext_documents: 12,
      extracted_evidence_records: 12,
      evidence_passages: 24,
      graph_nodes: 75,
      graph_edges: 90,
      candidate_gaps: 4,
      assessed_gaps: 4,
      claims_count: 10,
      current_reports_count: 1,
    });
    vi.spyOn(api, 'getRequestEvidenceLibrary').mockResolvedValue({ records: [], document_statuses: {} });
    vi.spyOn(api, 'getPhase7Results').mockResolvedValue(null as any);
    vi.spyOn(api, 'listResearchReports').mockResolvedValue([]);

    const ov = renderRoute('/projects/req-d');
    await waitFor(() => expect(screen.getByText('105')).toBeInTheDocument());
    expect(screen.getByText(/\+ 8 counterevidence/i)).toBeInTheDocument();
    ov.unmount();

    const listPapersSpy = vi.spyOn(api, 'listPapers').mockResolvedValue({
      total: 8,
      page: 1,
      page_size: 25,
      total_pages: 1,
      items: [],
    });
    vi.spyOn(api, 'getSearchStrategy').mockResolvedValue(null);
    vi.spyOn(api, 'getSearchHistory').mockResolvedValue([]);
    vi.spyOn(api, 'getScreeningResults').mockResolvedValue([]);

    renderRoute('/projects/req-d/literature');
    await waitFor(() => expect(listPapersSpy).toHaveBeenCalledTimes(1));

    fireEvent.change(screen.getByLabelText(/Filter by paper role/i), {
      target: { value: 'counterevidence' },
    });

    await waitFor(() =>
      expect(listPapersSpy).toHaveBeenLastCalledWith(
        'req-d',
        expect.objectContaining({ paper_origin: 'counterevidence', page: 1, page_size: 25 }),
        expect.any(AbortSignal)
      )
    );
  });

  it('DEF-11-22: displays explicit graph subset count with expansion and shows all claim links on demand', async () => {
    vi.spyOn(api, 'getResearchRequest').mockResolvedValue(SAMPLE_REQ);
    vi.spyOn(api, 'listRequestWorkflows').mockResolvedValue([]);
    vi.spyOn(api, 'getRequestEvidenceLibrary').mockResolvedValue({ records: [], document_statuses: {} });

    const manyNodes = Array.from({ length: 75 }, (_, i) => ({
      id: `n-${i}`,
      node_type: 'Concept',
      label: `Node ${i}`,
      properties: {},
      created_at: '2026-01-01T00:00:00Z',
    }));
    vi.spyOn(api, 'getEvidenceGraph').mockResolvedValue({
      request_id: 'req-d',
      nodes: manyNodes as any,
      edges: [],
      statistics: { total_nodes: 75, total_edges: 0, claims_with_evidence_percentage: 100 } as any,
    });
    vi.spyOn(api, 'getRequestVerificationReport').mockResolvedValue({
      research_request_id: 'req-d',
      total_claims: 1,
      reports: [
        {
          gap_id: 'g-1',
          claims: [
            {
              claim: { id: 'cl-1', claim_text: 'Claim with 6 evidence links' },
              current_assessment: { verification_outcome: 'supported', highest_evidence_level: 'level_1_fulltext_verified', explanation: 'Verified' },
              evidence_relationships: Array.from({ length: 6 }, (_, i) => ({
                id: `rel-${i}`,
                evidence_classification: 'supporting',
                paper_id: `p-${i}`,
                paper_title: `Paper ${i}`,
                evidence_summary: `Passage ${i}`,
                is_rejected_by_reviewer: false,
              })),
              contradictions: [],
            },
          ],
        },
      ],
    } as any);

    renderRoute('/projects/req-d/evidence');
    const graphTab = await screen.findByRole('tab', { name: /Evidence Knowledge Graph/i });
    fireEvent.click(graphTab);
    await waitFor(() => expect(screen.getByText(/Showing/i)).toBeInTheDocument());
    expect(screen.getByRole('button', { name: /Show All \(75\)/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Show All \(75\)/i }));
    expect(screen.queryByRole('button', { name: /Show All \(75\)/i })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: /Atomic Claims & Contradictions/i }));
    await waitFor(() => expect(screen.getByRole('button', { name: /Show all 6 evidence links/i })).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: /Show all 6 evidence links/i }));
    expect(screen.getByText(/Passage 5/i)).toBeInTheDocument();
  });

  it('Restores GFM tables, Outline approval, Provenance, and Warning Acknowledgment in ReportWorkspacePage', async () => {
    vi.spyOn(api, 'getResearchRequest').mockResolvedValue(SAMPLE_REQ);
    vi.spyOn(api, 'listRequestWorkflows').mockResolvedValue([]);
    vi.spyOn(api, 'getReportPrerequisites').mockResolvedValue({
      research_request_id: 'req-d',
      ready_for_complete_report: true,
      has_research_request: true,
      papers_count: 10,
      included_papers_count: 6,
      excluded_papers_count: 4,
      fulltext_documents_count: 4,
      evidence_records_count: 4,
      evidence_passages_count: 12,
      graph_nodes_count: 20,
      synthesis_runs_count: 1,
      candidate_gaps_count: 2,
      counterevidence_profiles_count: 2,
      claims_count: 4,
      claim_assessments_count: 4,
      coverage_assessments_count: 1,
      gap_assessments_count: 2,
      stale_gap_assessments_count: 0,
      missing_phases: [],
      warnings: [],
    });
    const detail: any = {
      id: 'rep-d',
      research_request_id: 'req-d',
      report_version: 1,
      title: 'Structured Manuscript',
      report_scope: 'complete_report',
      report_depth: 'standard',
      citation_style: 'APA',
      language: 'en',
      status: 'draft',
      generation_stage: 'completed',
      is_partial: false,
      is_current: true,
      is_stale: false,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
      included_sections: ['summary'],
      keywords: [],
      author_metadata: {},
      configuration_snapshot: {},
      source_snapshot: {},
      reviewed_snapshot_hash: 'report-reviewed-snapshot',
      outline: {
        id: 'out-1',
        report_id: 'rep-d',
        version: 1,
        is_approved: false,
        missing_data_warnings: [],
        created_at: '2026-01-01T00:00:00Z',
        sections_spec: [
          {
            section_key: 'summary',
            title: 'Executive Summary',
            order_index: 1,
            description: 'High-level findings table',
            is_mandatory: true,
            included: true,
            evidence_availability: 'complete',
            missing_dependencies: [],
          },
        ],
      },
      sections: [
        {
          id: 'sec-1',
          report_id: 'rep-d',
          section_key: 'summary',
          title: 'Executive Summary',
          order_index: 1,
          status: 'draft',
          is_mandatory: true,
          current_version_number: 1,
          last_origin: 'generated',
          content_markdown: '| Metric | Score |\n| --- | --- |\n| Coverage | 72.0/100 |',
          evidence_summary: {},
          limitations_disclosed: [],
          versions: [
            {
              id: 'sv-1',
              section_id: 'sec-1',
              version_number: 1,
              origin: 'generated',
              content_markdown: '...',
              created_at: '2026-01-01T00:00:00Z',
            },
          ],
          claims: [
            {
              id: 'rc-1',
              report_id: 'rep-d',
              section_id: 'sec-1',
              claim_text: 'Coverage remained limited across multi-center cohorts.',
              claim_category: 'coverage',
              verification_status: 'verified',
              support_status: 'supported',
              confidence: 0.85,
              source_research_claim_ids: [],
              source_gap_ids: [],
              evidence_record_ids: [],
              graph_node_ids: [],
              paper_ids: ['p-1'],
              source_locations: [
                {
                  paper_id: 'p-1',
                  paper_title: 'Cohort Shift Audit',
                  authors: ['Dr. Rao'],
                  year: 2025,
                  passage: 'Multi-center transfer degradation was observed.',
                  page_number: 4,
                },
              ],
            },
          ],
        },
      ],
      citations: [],
      latest_validation: {
        id: 'val-1',
        report_id: 'rep-d',
        report_version: 1,
        validation_type: 'full',
        passed: true,
        can_finalize: true,
        critical_failures: [],
        warnings: ['Small sample warning'],
        acknowledged_warnings: [],
        quality_dimensions: { grounding: { score: 90, status: 'strong', calculation_rule: '0–100', interpretation: 'Grounded' } },
        validated_at: '2026-01-01T00:00:00Z',
      },
      exports: [],
    };
    vi.spyOn(api, 'listResearchReports').mockResolvedValue([detail]);
    vi.spyOn(api, 'getResearchReport').mockResolvedValue(detail);

    renderRoute('/projects/req-d/report');

    await waitFor(() => expect(screen.getByRole('table')).toBeInTheDocument());
    expect(screen.getByText('72.0/100')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Claim Provenance \(1\)/i }));
    expect(screen.getByText(/Cohort Shift Audit/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: /Outline/i }));
    expect(screen.getByRole('button', { name: /Save & Approve Outline/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: /Validation & Quality/i }));
    expect(screen.getByText(/Acknowledge these scientific warnings/i)).toBeInTheDocument();
  });
});
