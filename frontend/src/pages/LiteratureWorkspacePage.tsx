import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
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
import { isWorkflowLockActive } from '../utils/workflowLocks';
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
  const { project, workflow, reloadProject } = useProjectWorkspace();
  const { pushToast } = useToast();
  const locked = isWorkflowLockActive(workflow);

  const [tab, setTab] = useState<LitTab>('publications');
  const [papers, setPapers] = useState<Paper[]>([]);
  const [totalPapers, setTotalPapers] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState('');
  const [originFilter, setOriginFilter] = useState<'all' | 'initial_search' | 'counterevidence'>('all');
  const [sourceFilter, setSourceFilter] = useState('');

  const [strategy, setStrategy] = useState<SearchStrategy | null>(null);
  const [executions, setExecutions] = useState<SearchExecutionSummary[]>([]);
  const [screening, setScreening] = useState<ScreeningDecision[]>([]);
  const [evidenceByPaper, setEvidenceByPaper] = useState<Record<string, EvidenceRecord>>({});
  const [docsByPaper, setDocsByPaper] = useState<Record<string, DocumentStatus>>({});

  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState<string | null>(null);

  // Intervention modal state when workflow owns the project
  const [interventionState, setInterventionState] = useState<{
    open: boolean;
    type: InterventionType;
    targetType?: string;
    targetId?: string;
    targetLabel?: string;
    payload?: Record<string, any>;
  }>({ open: false, type: 'natural_language_instruction' });

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [paperRes, bulkEv, stratRes, execRes, screenRes] = await Promise.all([
        listPapers(project.id, {
          query: query || undefined,
          source_database: sourceFilter || undefined,
          page,
          page_size: 25,
        }),
        getRequestEvidenceLibrary(project.id).catch(() => ({ records: [], document_statuses: {} })),
        getSearchStrategy(project.id).catch(() => null),
        getSearchHistory(project.id).catch(() => []),
        getScreeningResults(project.id).catch(() => []),
      ]);
      setPapers(paperRes.items);
      setTotalPapers(paperRes.total);
      setTotalPages(paperRes.total_pages);
      const evMap: Record<string, EvidenceRecord> = {};
      bulkEv.records.forEach((rec) => {
        evMap[rec.paper_id] = rec;
      });
      setEvidenceByPaper(evMap);
      setDocsByPaper(bulkEv.document_statuses || {});
      setStrategy(stratRes);
      setExecutions(execRes);
      setScreening(screenRes);
    } finally {
      setLoading(false);
    }
  }, [project.id, query, sourceFilter, page]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const filteredPapers = useMemo(() => {
    if (originFilter === 'all') return papers;
    return papers.filter((p) => (p.paper_origin || 'initial_search') === originFilter);
  }, [papers, originFilter]);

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
                    value={query}
                    onChange={(e) => {
                      setPage(1);
                      setQuery(e.target.value);
                    }}
                  />
                </div>
                <select
                  aria-label="Filter by paper role"
                  className="rm-input"
                  style={{ width: 'auto' }}
                  value={originFilter}
                  onChange={(e) => setOriginFilter(e.target.value as any)}
                >
                  <option value="all">All Corpus Roles</option>
                  <option value="initial_search">Core Retrieval Only</option>
                  <option value="counterevidence">Counterevidence Retrieval</option>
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

                      {!locked ? (
                        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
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
                          <label className="rm-btn rm-btn-secondary rm-btn-sm" style={{ margin: 0 }}>
                            <Upload size={13} aria-hidden="true" />
                            Upload PDF
                            <input
                              type="file"
                              accept="application/pdf"
                              className="sr-only"
                              onChange={(e) => {
                                const file = e.target.files?.[0];
                                if (file) void handlePdfUpload(p, file);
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
          onApplied={async () => {
            await reloadProject();
            await loadData();
          }}
        />
      )}
    </div>
  );
};
