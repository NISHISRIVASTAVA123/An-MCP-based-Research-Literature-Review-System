import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  Search,
  Download,
  FileText,
  Upload,
  CheckCircle2,
  XCircle,
  HelpCircle,
  RefreshCw,
  Edit3,
  Plus,
} from 'lucide-react';
import {
  createScreeningRun,
  executeSearch,
  generateSearchStrategy,
  getExportUrl,
  getRequestEvidenceLibrary,
  getScreeningResults,
  getSearchHistory,
  getSearchStrategy,
  listPapers,
  overrideScreeningDecision,
  retrievePaperFullText,
  uploadPaperPdf,
} from '../services/api';
import { useProjectWorkspace } from '../components/workspace/ProjectWorkspaceLayout';
import { HumanInterventionModal } from '../components/workflow/HumanInterventionModal';
import { isWorkflowLockActive, isWorkflowMutationBlocked } from '../utils/workflowLocks';
import { isAbortError, isNotFoundError, toErrorMessage } from '../types/state';
import {
  Alert,
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  EvidenceLevelBadge,
  LoadingState,
  Pagination,
  Tabs,
  useToast,
} from '../components/ui';
import {
  DocumentStatus,
  EvidenceRecord,
  Paper,
  ScreeningDecision,
  SearchExecutionSummary,
  SearchStrategy,
} from '../types';
import { InterventionType } from '../types/workflow';

type LitTab = 'publications' | 'strategy' | 'screening' | 'documents';

export const LiteratureWorkspacePage: React.FC = () => {
  const { project, workflow, workflowFetchError, artifactVersions, reloadProject } = useProjectWorkspace();
  const { pushToast } = useToast();
  const locked = isWorkflowLockActive(workflow);
  const mutationBlocked = isWorkflowMutationBlocked(workflow, workflowFetchError);
  const [searchParams, setSearchParams] = useSearchParams();

  const [tab, setTab] = useState<LitTab>('publications');
  const [papers, setPapers] = useState<Paper[]>([]);
  const [totalPapers, setTotalPapers] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(() => Number(searchParams.get('page')) || 1);
  const [queryInput, setQueryInput] = useState(() => searchParams.get('q') || '');
  const [debouncedQuery, setDebouncedQuery] = useState(() => searchParams.get('q') || '');
  const [originFilter, setOriginFilter] = useState<string>(() => searchParams.get('origin') || 'all');
  const [sourceFilter, setSourceFilter] = useState<string>(() => searchParams.get('source') || '');
  const [screeningFilter, setScreeningFilter] = useState<string>(() => searchParams.get('screening') || '');
  const [extractionFilter, setExtractionFilter] = useState<string>(() => searchParams.get('extraction') || '');
  const [yearFilter, setYearFilter] = useState<string>(() => searchParams.get('year') || '');

  // Debounce text search before triggering backend query & reset to page 1 when typing
  useEffect(() => {
    const t = window.setTimeout(() => {
      setDebouncedQuery(queryInput.trim());
    }, 220);
    return () => window.clearTimeout(t);
  }, [queryInput]);

  // Synchronize active filters into URL query params
  useEffect(() => {
    const next = new URLSearchParams();
    if (debouncedQuery) next.set('q', debouncedQuery);
    if (originFilter !== 'all') next.set('origin', originFilter);
    if (sourceFilter) next.set('source', sourceFilter);
    if (screeningFilter) next.set('screening', screeningFilter);
    if (extractionFilter) next.set('extraction', extractionFilter);
    if (yearFilter) next.set('year', yearFilter);
    if (page > 1) next.set('page', String(page));
    setSearchParams(next, { replace: true });
  }, [debouncedQuery, originFilter, sourceFilter, screeningFilter, extractionFilter, yearFilter, page, setSearchParams]);

  const [strategy, setStrategy] = useState<SearchStrategy | null>(null);
  const [executions, setExecutions] = useState<SearchExecutionSummary[]>([]);
  const [screening, setScreening] = useState<ScreeningDecision[]>([]);
  const [evidenceByPaper, setEvidenceByPaper] = useState<Record<string, EvidenceRecord>>({});
  const [docsByPaper, setDocsByPaper] = useState<Record<string, DocumentStatus>>({});

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);

  // Intervention modal state when workflow owns the project
  const [interventionState, setInterventionState] = useState<{
    open: boolean;
    type: InterventionType;
    targetType?: string;
    targetId?: string;
    targetLabel?: string;
    payload?: Record<string, any>;
    fileToStage?: File | null;
  }>({ open: false, type: 'natural_language_instruction', fileToStage: null });

  const loadData = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setLoadError(null);
    try {
      const results = await Promise.allSettled([
        listPapers(
          project.id,
          {
            query: debouncedQuery || undefined,
            source_database: sourceFilter || undefined,
            paper_origin: originFilter !== 'all' ? originFilter : undefined,
            screening_decision: screeningFilter || undefined,
            extraction_status: extractionFilter || undefined,
            publication_year: yearFilter ? Number(yearFilter) : undefined,
            page,
            page_size: 25,
          },
          signal
        ),
        getRequestEvidenceLibrary(project.id, signal),
        getSearchStrategy(project.id, signal),
        getSearchHistory(project.id, signal),
        getScreeningResults(project.id, undefined, undefined, signal),
      ]);
      if (signal?.aborted) return;

      const [paperRes, bulkEv, stratRes, execRes, screenRes] = results;
      const errs: string[] = [];

      if (paperRes.status === 'fulfilled') {
        setPapers(paperRes.value.items);
        setTotalPapers(paperRes.value.total);
        setTotalPages(paperRes.value.total_pages);
      } else if (!isNotFoundError(paperRes.reason)) {
        errs.push('literature records');
      }

      if (bulkEv.status === 'fulfilled') {
        const evMap: Record<string, EvidenceRecord> = {};
        bulkEv.value.records.forEach((rec) => {
          evMap[rec.paper_id] = rec;
        });
        setEvidenceByPaper(evMap);
        setDocsByPaper(bulkEv.value.document_statuses || {});
      } else if (!isNotFoundError(bulkEv.reason)) {
        errs.push('evidence statuses');
      }

      if (stratRes.status === 'fulfilled') {
        setStrategy(stratRes.value);
      } else if (!isNotFoundError(stratRes.reason)) {
        errs.push('search strategy');
      }

      if (execRes.status === 'fulfilled') {
        setExecutions(execRes.value);
      } else if (!isNotFoundError(execRes.reason)) {
        errs.push('search history');
      }

      if (screenRes.status === 'fulfilled') {
        setScreening(screenRes.value);
      } else if (!isNotFoundError(screenRes.reason)) {
        errs.push('screening results');
      }

      if (errs.length > 0) {
        setLoadError(
          `Unable to refresh ${errs.join(', ')}. Showing last verified workspace data where available.`
        );
      }
    } catch (err: unknown) {
      if (isAbortError(err)) return;
      setLoadError(toErrorMessage(err, 'Unable to load literature workspace.'));
    } finally {
      if (!signal?.aborted) {
        setLoading(false);
      }
    }
  }, [project.id, debouncedQuery, sourceFilter, originFilter, screeningFilter, extractionFilter, yearFilter, page]);

  useEffect(() => {
    const controller = new AbortController();
    void loadData(controller.signal);
    return () => controller.abort();
  }, [
    loadData,
    artifactVersions.literature,
    artifactVersions.strategy,
    artifactVersions.screening,
    artifactVersions.documents,
  ]);

  const filteredPapers = papers;

  const screeningByPaper = useMemo(() => {
    const map: Record<string, ScreeningDecision> = {};
    screening.forEach((s) => {
      map[s.paper_id] = s;
    });
    return map;
  }, [screening]);

  const runDirectAction = async (key: string, fn: () => Promise<void>, successMsg: string) => {
    setBusyAction(key);
    try {
      await fn();
      await loadData();
      pushToast(successMsg, 'success');
    } catch (err: unknown) {
      pushToast(err instanceof Error ? err.message : 'Operation failed.', 'danger');
    } finally {
      setBusyAction(null);
    }
  };

  const handleScreeningOverride = async (
    paper: Paper,
    decision: 'included' | 'excluded' | 'needs_human_review'
  ) => {
    if (mutationBlocked && !locked) {
      pushToast('Workflow ownership status is unverified; retry before editing.', 'danger');
      return;
    }
    if (locked && workflow) {
      setInterventionState({
        open: true,
        type: 'screening_override',
        targetType: 'paper',
        targetId: paper.id,
        targetLabel: paper.title,
        payload: { paper_id: paper.id, decision, reviewer_notes: 'Human review adjustment' },
      });
      return;
    }
    await runDirectAction(
      `screen-${paper.id}`,
      async () => {
        await overrideScreeningDecision(paper.id, decision, 'Updated from Literature workspace');
      },
      `Screening updated to "${decision}".`
    );
  };

  const handlePdfUpload = async (paper: Paper, file: File) => {
    if (mutationBlocked && !locked) {
      pushToast('Workflow ownership status is unverified; retry before uploading.', 'danger');
      return;
    }
    if (locked && workflow) {
      setInterventionState({
        open: true,
        type: 'upload_paper_pdf',
        targetType: 'paper',
        targetId: paper.id,
        targetLabel: paper.title,
        payload: { paper_id: paper.id, staged_upload_id: '' },
        fileToStage: file,
      });
      return;
    }
    await runDirectAction(
      `upload-${paper.id}`,
      async () => {
        await uploadPaperPdf(paper.id, file);
      },
      `Uploaded and parsed PDF for "${paper.title}".`
    );
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
      {loadError && (
        <Alert
          tone="warning"
          title="Workspace refresh incomplete"
          actions={
            <Button size="sm" variant="secondary" onClick={() => void loadData()}>
              Retry
            </Button>
          }
        >
          {loadError}
        </Alert>
      )}
      {locked && workflow && (
        <Alert
          tone="info"
          title={`Workflow Ownership Active (${workflow.status})`}
          actions={
            <Button
              size="sm"
              variant="secondary"
              leftIcon={<Plus size={14} />}
              onClick={() =>
                setInterventionState({
                  open: true,
                  type: 'add_user_paper',
                  targetLabel: 'Add Paper via Intervention',
                  payload: { title: '', abstract: '', authors: [], publication_year: 2025 },
                })
              }
            >
              Add Paper via Intervention
            </Button>
          }
        >
          Direct mutations and PDF uploads are locked while workflow Run #{workflow.run_number} owns
          this request. Screening, search strategy, and corpus additions route cleanly through the
          intervention preview workflow.
        </Alert>
      )}

      <Tabs
        activeId={tab}
        onChange={(id) => setTab(id as LitTab)}
        ariaLabel="Literature workspace subsections"
        items={[
          { id: 'publications', label: 'Publications', badge: totalPapers },
          { id: 'strategy', label: 'Search Strategy', badge: strategy?.queries.length || 0 },
          { id: 'screening', label: 'Screening', badge: screening.length },
          { id: 'documents', label: 'Documents & Full Text', badge: Object.keys(docsByPaper).length },
        ]}
      />

      {loading && papers.length === 0 ? (
        <LoadingState label="Loading literature corpus..." />
      ) : (
        <>
          {tab === 'publications' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
              <Card padding="sm" style={{ padding: 'var(--space-4)', display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
                <div style={{ position: 'relative', flex: '1 1 240px' }}>
                  <Search size={14} style={{ position: 'absolute', left: 10, top: '50%', transform: 'translateY(-50%)', color: 'var(--color-text-muted)' }} />
                  <input
                    type="search"
                    aria-label="Search corpus"
                    className="rm-input"
                    style={{ paddingLeft: 32 }}
                    placeholder="Filter titles, authors, DOI..."
                    value={queryInput}
                    onChange={(e) => {
                      setPage(1);
                      setQueryInput(e.target.value);
                    }}
                  />
                </div>
                <select
                  aria-label="Filter by paper role"
                  className="rm-input"
                  style={{ width: 'auto' }}
                  value={originFilter}
                  onChange={(e) => {
                    setPage(1);
                    setOriginFilter(e.target.value);
                  }}
                >
                  <option value="all">All Corpus Roles</option>
                  <option value="initial_search">Core Retrieval Only</option>
                  <option value="counterevidence">Counterevidence Retrieval</option>
                  <option value="manual">Manual Additions</option>
                </select>
                <select
                  aria-label="Filter by academic provider"
                  className="rm-input"
                  style={{ width: 'auto' }}
                  value={sourceFilter}
                  onChange={(e) => {
                    setPage(1);
                    setSourceFilter(e.target.value);
                  }}
                >
                  <option value="">All Providers</option>
                  <option value="openalex">OpenAlex</option>
                  <option value="semantic_scholar">Semantic Scholar</option>
                  <option value="crossref">Crossref</option>
                  <option value="arxiv">arXiv</option>
                </select>
                <select
                  aria-label="Filter by screening decision"
                  className="rm-input"
                  style={{ width: 'auto' }}
                  value={screeningFilter}
                  onChange={(e) => {
                    setPage(1);
                    setScreeningFilter(e.target.value);
                  }}
                >
                  <option value="">All Screening States</option>
                  <option value="included">Included</option>
                  <option value="excluded">Excluded</option>
                  <option value="needs_human_review">Needs Human Review</option>
                  <option value="unscreened">Unscreened</option>
                </select>
                <select
                  aria-label="Filter by full-text extraction"
                  className="rm-input"
                  style={{ width: 'auto' }}
                  value={extractionFilter}
                  onChange={(e) => {
                    setPage(1);
                    setExtractionFilter(e.target.value);
                  }}
                >
                  <option value="">All Document States</option>
                  <option value="success">Full-Text Parsed</option>
                  <option value="partial">Partial Extraction</option>
                  <option value="no_access">No Access</option>
                  <option value="scanned_ocr_required">Scanned / OCR Required</option>
                </select>
                <input
                  type="number"
                  aria-label="Filter by publication year"
                  className="rm-input"
                  style={{ width: 92 }}
                  placeholder="Year"
                  value={yearFilter}
                  onChange={(e) => {
                    setPage(1);
                    setYearFilter(e.target.value);
                  }}
                />
                <a href={getExportUrl(project.id, 'csv')} className="rm-btn rm-btn-secondary rm-btn-sm">
                  <Download size={13} /> CSV
                </a>
                <a href={getExportUrl(project.id, 'json')} className="rm-btn rm-btn-secondary rm-btn-sm">
                  <Download size={13} /> JSON
                </a>
              </Card>

              {filteredPapers.length === 0 ? (
                <EmptyState
                  icon={<FileText size={20} />}
                  title="No publications match current filters"
                  description="Run search execution or clear your filters to view retrieved works."
                />
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
                  {filteredPapers.map((p) => {
                    const ev = evidenceByPaper[p.id];
                    const screen = screeningByPaper[p.id];
                    const doc = docsByPaper[p.id];
                    const origin = p.paper_origin || 'initial_search';
                    return (
                      <Card key={p.id} interactive style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12, flexWrap: 'wrap' }}>
                          <div style={{ flex: 1, minWidth: 250 }}>
                            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 6 }}>
                              <Badge tone={origin === 'counterevidence' ? 'warning' : origin === 'manual' ? 'success' : 'info'}>
                                {origin === 'counterevidence'
                                  ? 'Counterevidence'
                                  : origin === 'manual'
                                    ? 'User Added'
                                    : 'Core Retrieval'}
                              </Badge>
                              {p.in_timeframe === false && (
                                <Badge tone="warning" title={p.publication_scope_note || undefined}>
                                  Out of Timeframe ({p.publication_year ?? 'N/A'})
                                </Badge>
                              )}
                              {screen && (
                                <Badge
                                  tone={
                                    screen.decision === 'included'
                                      ? 'success'
                                      : screen.decision === 'excluded'
                                        ? 'neutral'
                                        : 'warning'
                                  }
                                >
                                  Screening: {screen.decision.replace(/_/g, ' ')}
                                </Badge>
                              )}
                              {ev && <EvidenceLevelBadge level={ev.source_scope} />}
                              {doc && <Badge tone="neutral">PDF: {doc.extraction_status}</Badge>}
                            </div>
                            <Link
                              to={p.id}
                              style={{
                                fontSize: 'var(--text-base)',
                                fontWeight: 700,
                                color: 'var(--color-text-primary)',
                                textDecoration: 'none',
                              }}
                            >
                              {p.title}
                            </Link>
                            <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)', marginTop: 4 }}>
                              {p.authors.slice(0, 4).join(', ')}
                              {p.authors.length > 4 ? ' et al.' : ''} · {p.publication_year ?? 'Year N/A'}
                              {p.venue ? ` · ${p.venue}` : ''}
                              {p.doi ? ` · DOI: ${p.doi}` : ''}
                            </div>
                          </div>

                          <Link to={p.id} className="rm-btn rm-btn-secondary rm-btn-sm">
                            Inspect Details →
                          </Link>
                        </div>
                        {p.abstract && (
                          <p className="line-clamp-2" style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>
                            {p.abstract}
                          </p>
                        )}
                      </Card>
                    );
                  })}
                </div>
              )}

              <Pagination
                page={page}
                totalPages={totalPages}
                totalItems={totalPapers}
                onPageChange={setPage}
              />
            </div>
          )}

          {tab === 'strategy' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
              <Card>
                <CardHeader
                  title="Search Strategy & Queries"
                  subtitle={strategy ? `Versioned query matrix across ${project.preferred_databases?.join(', ') || 'configured providers'}` : 'Generate search strategy to query providers'}
                  actions={
                    locked && workflow ? (
                      <Button
                        size="sm"
                        variant="secondary"
                        leftIcon={<Edit3 size={14} />}
                        onClick={() =>
                          setInterventionState({
                            open: true,
                            type: 'edit_strategy_queries',
                            targetLabel: 'Search Strategy Queries',
                            payload: { queries: strategy?.queries || [] },
                          })
                        }
                      >
                        Edit Strategy via Intervention
                      </Button>
                    ) : (
                      <div style={{ display: 'flex', gap: 8 }}>
                        <Button
                          size="sm"
                          variant="secondary"
                          loading={busyAction === 'gen-strat'}
                          onClick={() =>
                            runDirectAction(
                              'gen-strat',
                              async () => {
                                await generateSearchStrategy(project.id);
                              },
                              'Search strategy generated.'
                            )
                          }
                        >
                          {strategy ? 'Regenerate Strategy' : 'Generate Strategy'}
                        </Button>
                        {strategy && (
                          <Button
                            size="sm"
                            variant="primary"
                            loading={busyAction === 'exec-search'}
                            onClick={() =>
                              runDirectAction(
                                'exec-search',
                                async () => {
                                  await executeSearch(project.id, project.max_papers);
                                },
                                'Literature search executed.'
                              )
                            }
                          >
                            Execute Search
                          </Button>
                        )}
                      </div>
                    )
                  }
                />

                {!strategy ? (
                  <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-muted)' }}>
                    No search strategy persisted yet.
                  </p>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    {strategy.queries.map((q, idx) => (
                      <div
                        key={idx}
                        style={{
                          padding: 'var(--space-3)',
                          borderRadius: 'var(--radius-md)',
                          border: '1px solid var(--color-border)',
                          background: 'var(--color-surface-subtle)',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, marginBottom: 4 }}>
                          <Badge tone="primary">{q.target_database}</Badge>
                          <span style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)' }}>
                            {q.is_enabled ? 'Enabled' : 'Disabled'}
                          </span>
                        </div>
                        <code style={{ fontSize: 'var(--text-xs)', wordBreak: 'break-word' }}>{q.query_text}</code>
                      </div>
                    ))}
                  </div>
                )}
              </Card>

              {executions.length > 0 && (
                <Card>
                  <CardHeader title="Provider Execution Audit" />
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                    {executions.map((ex) => (
                      <div key={ex.id} style={{ fontSize: 'var(--text-xs)', padding: 10, border: '1px solid var(--color-border)', borderRadius: 'var(--radius-md)' }}>
                        <div style={{ fontWeight: 600 }}>
                          {new Date(ex.executed_at).toLocaleString()} · Status: {ex.status} · Unique saved: {ex.total_unique_papers} (Duplicates merged: {ex.total_duplicates_removed})
                        </div>
                        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 6 }}>
                          {Object.entries(ex.provider_statuses || {}).map(([prov, info]) => (
                            <Badge key={prov} tone={info.status === 'success' ? 'success' : 'warning'}>
                              {prov}: {info.status} ({info.retrieved_count})
                            </Badge>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </Card>
              )}
            </div>
          )}

          {tab === 'screening' && (
            <Card>
              <CardHeader
                title="PRISMA Screening Decisions"
                subtitle="Audit automated screening rationales and override inclusion status."
                actions={
                  !locked ? (
                    <Button
                      size="sm"
                      variant="primary"
                      loading={busyAction === 'run-screen'}
                      onClick={() =>
                        runDirectAction(
                          'run-screen',
                          async () => {
                            await createScreeningRun(project.id);
                          },
                          'Screening run completed.'
                        )
                      }
                    >
                      Run Automated Screening
                    </Button>
                  ) : undefined
                }
              />
              {screening.length === 0 ? (
                <EmptyState
                  title="No screening decisions yet"
                  description="Run automated screening once literature retrieval has collected candidate papers."
                />
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                  {screening.map((dec) => {
                    const matchedPaper = papers.find((p) => p.id === dec.paper_id) || {
                      id: dec.paper_id,
                      title: dec.paper_title || dec.paper_id,
                    } as Paper;
                    return (
                      <div
                        key={dec.id}
                        style={{
                          padding: 'var(--space-3)',
                          border: '1px solid var(--color-border)',
                          borderRadius: 'var(--radius-md)',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'flex-start',
                          gap: 12,
                          flexWrap: 'wrap',
                        }}
                      >
                        <div style={{ flex: 1, minWidth: 240 }}>
                          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 4 }}>
                            <Badge
                              tone={
                                dec.decision === 'included'
                                  ? 'success'
                                  : dec.decision === 'excluded'
                                    ? 'danger'
                                    : 'warning'
                              }
                            >
                              {dec.decision.replace(/_/g, ' ')}
                            </Badge>
                            {dec.is_human_override && <Badge tone="primary">Human Override</Badge>}
                          </div>
                          <Link to={dec.paper_id} style={{ fontWeight: 600, fontSize: 'var(--text-sm)', color: 'var(--color-text-primary)', textDecoration: 'none' }}>
                            {dec.paper_title || dec.paper_id}
                          </Link>
                          <p style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)', marginTop: 4 }}>
                            {dec.reason}
                          </p>
                        </div>
                        <div style={{ display: 'flex', gap: 6 }}>
                          <Button
                            size="sm"
                            variant={dec.decision === 'included' ? 'success' : 'secondary'}
                            leftIcon={<CheckCircle2 size={13} />}
                            onClick={() => void handleScreeningOverride(matchedPaper, 'included')}
                          >
                            Include
                          </Button>
                          <Button
                            size="sm"
                            variant={dec.decision === 'excluded' ? 'danger' : 'secondary'}
                            leftIcon={<XCircle size={13} />}
                            onClick={() => void handleScreeningOverride(matchedPaper, 'excluded')}
                          >
                            Exclude
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            leftIcon={<HelpCircle size={13} />}
                            onClick={() => void handleScreeningOverride(matchedPaper, 'needs_human_review')}
                          >
                            Review
                          </Button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </Card>
          )}

          {tab === 'documents' && (
            <Card>
              <CardHeader
                title="Full-Text Acquisition & PDF Parsing"
                subtitle="Distinguishes retrieved PDF full text from abstract-only or blocked papers."
              />
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {papers.map((p) => {
                  const doc = docsByPaper[p.id];
                  return (
                    <div
                      key={p.id}
                      style={{
                        padding: 'var(--space-3)',
                        border: '1px solid var(--color-border)',
                        borderRadius: 'var(--radius-md)',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        gap: 12,
                        flexWrap: 'wrap',
                      }}
                    >
                      <div style={{ flex: 1, minWidth: 240 }}>
                        <div style={{ fontWeight: 600, fontSize: 'var(--text-sm)' }}>{p.title}</div>
                        <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)', marginTop: 2 }}>
                          Status: <strong>{doc?.extraction_status || 'not retrieved'}</strong>
                          {doc?.page_count ? ` · ${doc.page_count} pages` : ''}
                          {doc?.error_details ? ` · ${doc.error_details}` : ''}
                        </div>
                      </div>

                      {!locked || workflow ? (
                        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                          {!locked && (
                            <Button
                              size="sm"
                              variant="secondary"
                              loading={busyAction === `ret-${p.id}`}
                              leftIcon={<RefreshCw size={13} />}
                              onClick={() =>
                                runDirectAction(
                                  `ret-${p.id}`,
                                  async () => {
                                    await retrievePaperFullText(p.id);
                                  },
                                  'Full-text retrieval completed.'
                                )
                              }
                            >
                              Fetch PDF
                            </Button>
                          )}
                          <label className="rm-btn rm-btn-secondary rm-btn-sm" style={{ margin: 0, cursor: 'pointer' }}>
                            <Upload size={13} aria-hidden="true" />
                            {locked ? 'Upload PDF via Intervention' : 'Upload PDF'}
                             <input
                               type="file"
                               accept="application/pdf"
                               aria-label={`Upload PDF for ${p.title}`}
                              className="sr-only"
                              disabled={mutationBlocked && !locked}
                              onChange={(e) => {
                                const file = e.target.files?.[0];
                                if (file) void handlePdfUpload(p, file);
                                e.target.value = '';
                              }}
                            />
                          </label>
                        </div>
                      ) : (
                        <Badge tone="neutral">Locked by workflow</Badge>
                      )}
                    </div>
                  );
                })}
              </div>
            </Card>
          )}
        </>
      )}

      {workflow && (
        <HumanInterventionModal
          isOpen={interventionState.open}
          onClose={() => setInterventionState((s) => ({ ...s, open: false }))}
          workflow={workflow}
          initialType={interventionState.type}
          targetEntityType={interventionState.targetType}
          targetEntityId={interventionState.targetId}
          targetLabel={interventionState.targetLabel}
          initialStructuredPayload={interventionState.payload}
          initialFileToStage={interventionState.fileToStage}
          onApplied={async () => {
            await reloadProject();
            await loadData();
          }}
        />
      )}
    </div>
  );
};
