import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Search,
  ZoomIn,
  ZoomOut,
  Maximize2,
  Network,
  Table as TableIcon,
  CheckCircle2,
  XCircle,
  RefreshCw,
} from 'lucide-react';
import {
  buildEvidenceGraph,
  getEvidenceGraph,
  getRequestEvidenceLibrary,
  getRequestVerificationReport,
  reviewClaimEvidenceRelationship,
  startRequestClaimVerification,
  updateEvidencePassage,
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
  Drawer,
  EmptyState,
  EvidenceLevelBadge,
  ExecutionSourceBadge,
  LoadingState,
  MetricCard,
  Table,
  Tabs,
  useToast,
} from '../components/ui';
import { EvidenceRecord } from '../types';
import { EvidenceGraphData, GraphNode } from '../types/graph';
import { RequestVerificationSummary } from '../types/claimVerification';
import { InterventionType } from '../types/workflow';

type EvTab = 'library' | 'graph' | 'claims';

const NODE_COLORS: Record<string, string> = {
  Paper: '#4f46e5',
  Concept: '#0284c7',
  Method: '#059669',
  Dataset: '#7c3aed',
  Metric: '#d97706',
  Finding: '#0d9488',
  Limitation: '#dc2626',
  GapCandidate: '#be123c',
};

export const EvidenceWorkspacePage: React.FC = () => {
  const { project, workflow, workflowFetchError, artifactVersions, reloadProject } = useProjectWorkspace();
  const { pushToast } = useToast();
  const locked = isWorkflowLockActive(workflow);
  const mutationBlocked = isWorkflowMutationBlocked(workflow, workflowFetchError);

  const [tab, setTab] = useState<EvTab>('library');
  const [records, setRecords] = useState<EvidenceRecord[]>([]);
  const [graph, setGraph] = useState<EvidenceGraphData | null>(null);
  const [verification, setVerification] = useState<RequestVerificationSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Graph viewer controls
  const [nodeTypeFilter, setNodeTypeFilter] = useState('');
  const [nodeSearch, setNodeSearch] = useState('');
  const [graphLimit, setGraphLimit] = useState(60);
  const [zoom, setZoom] = useState(1);
  const [graphViewMode, setGraphViewMode] = useState<'canvas' | 'table'>('canvas');
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [expandedClaims, setExpandedClaims] = useState<Record<string, boolean>>({});

  const [intervention, setIntervention] = useState<{
    open: boolean;
    type: InterventionType;
    targetType?: string;
    targetId?: string;
    targetLabel?: string;
    payload?: Record<string, any>;
  }>({ open: false, type: 'edit_extracted_evidence' });

  const loadAll = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setLoadError(null);
    try {
      const results = await Promise.allSettled([
        getRequestEvidenceLibrary(project.id, signal),
        getEvidenceGraph(project.id, undefined, undefined, signal),
        getRequestVerificationReport(project.id, signal),
      ]);
      if (signal?.aborted) return;

      const [evRes, graphRes, verRes] = results;
      const errs: string[] = [];

      if (evRes.status === 'fulfilled') {
        setRecords(evRes.value.records || []);
      } else if (isNotFoundError(evRes.reason)) {
        setRecords([]);
      } else {
        errs.push('evidence library');
      }

      if (graphRes.status === 'fulfilled') {
        setGraph(graphRes.value);
      } else if (isNotFoundError(graphRes.reason)) {
        setGraph(null);
      } else {
        errs.push('evidence graph');
      }

      if (verRes.status === 'fulfilled') {
        setVerification(verRes.value);
      } else if (isNotFoundError(verRes.reason)) {
        setVerification(null);
      } else {
        errs.push('claim verification');
      }

      if (errs.length > 0) {
        setLoadError(
          `Unable to refresh ${errs.join(', ')}. Showing last verified workspace snapshot where available.`
        );
      }
    } catch (err: unknown) {
      if (isAbortError(err)) return;
      setLoadError(toErrorMessage(err, 'Unable to load evidence workspace.'));
    } finally {
      if (!signal?.aborted) {
        setLoading(false);
      }
    }
  }, [project.id]);

  useEffect(() => {
    const controller = new AbortController();
    void loadAll(controller.signal);
    return () => controller.abort();
  }, [loadAll, artifactVersions.evidence, artifactVersions.graph, artifactVersions.claims]);

  // Compute non-overlapping layered circular coordinates with explicit subset count transparency
  const visibleGraph = useMemo(() => {
    if (!graph) {
      return {
        nodes: [] as GraphNode[],
        totalMatching: 0,
        edges: [] as EvidenceGraphData['edges'],
        coords: {} as Record<string, { x: number; y: number }>,
      };
    }
    const q = nodeSearch.trim().toLowerCase();
    const matchingNodes = graph.nodes.filter((n) => {
      if (nodeTypeFilter && n.node_type !== nodeTypeFilter) return false;
      if (q && !n.label.toLowerCase().includes(q) && !n.node_type.toLowerCase().includes(q)) return false;
      return true;
    });
    const nodes = matchingNodes.slice(0, graphLimit);
    const ids = new Set(nodes.map((n) => n.id));
    const edges = graph.edges.filter((e) => ids.has(e.source_node_id) && ids.has(e.target_node_id));

    // Group by node_type along evenly spaced angular sectors so nodes never pile on (0,0)
    const coords: Record<string, { x: number; y: number }> = {};
    const centerX = 460;
    const centerY = 260;
    nodes.forEach((n, idx) => {
      const ring = idx < 12 ? 120 : idx < 32 ? 205 : 275;
      const angle = (idx / Math.max(1, nodes.length)) * Math.PI * 2;
      coords[n.id] = {
        x: centerX + Math.cos(angle) * (ring * 1.35),
        y: centerY + Math.sin(angle) * (ring * 0.85),
      };
    });
    return { nodes, totalMatching: matchingNodes.length, edges, coords };
  }, [graph, nodeTypeFilter, nodeSearch, graphLimit]);

  const handlePassageVerify = async (passageId: string, status: 'user_verified' | 'flagged_incorrect') => {
    if (mutationBlocked && !locked) {
      pushToast('Workflow ownership status is unverified; retry before editing.', 'danger');
      return;
    }
    if (locked && workflow) {
      setIntervention({
        open: true,
        type: 'edit_extracted_evidence',
        targetType: 'evidence_passage',
        targetId: passageId,
        targetLabel: `Passage ${passageId}`,
        payload: { passage_id: passageId, verification_status: status },
      });
      return;
    }
    setBusy(true);
    try {
      await updateEvidencePassage(passageId, { verification_status: status });
      await loadAll();
      pushToast(`Passage marked ${status}.`, 'success');
    } catch (err: unknown) {
      pushToast(err instanceof Error ? err.message : 'Unable to update passage.', 'danger');
    } finally {
      setBusy(false);
    }
  };

  const handleRejectRelationship = async (relId: string, reject: boolean) => {
    if (mutationBlocked && !locked) {
      pushToast('Workflow ownership status is unverified; retry before editing.', 'danger');
      return;
    }
    if (locked && workflow) {
      setIntervention({
        open: true,
        type: 'reject_claim_relationship',
        targetType: 'claim_relationship',
        targetId: relId,
        targetLabel: `Relationship ${relId}`,
        payload: { relationship_id: relId, reject, reviewer_notes: 'Reviewer decision' },
      });
      return;
    }
    setBusy(true);
    try {
      await reviewClaimEvidenceRelationship(relId, { reject, reviewer_notes: 'Updated from Evidence workspace' });
      await loadAll();
      pushToast(reject ? 'Relationship rejected.' : 'Relationship restored.', 'info');
    } catch (err: unknown) {
      pushToast(err instanceof Error ? err.message : 'Failed to update relationship.', 'danger');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
      {loadError && (
        <Alert
          tone="warning"
          title="Evidence workspace refresh incomplete"
          actions={
            <Button size="sm" variant="secondary" onClick={() => void loadAll()}>
              Retry
            </Button>
          }
        >
          {loadError}
        </Alert>
      )}
      <Tabs
        activeId={tab}
        onChange={(id) => setTab(id as EvTab)}
        ariaLabel="Evidence workspace views"
        items={[
          { id: 'library', label: 'Evidence Library', badge: records.length },
          { id: 'graph', label: 'Evidence Knowledge Graph', badge: graph?.statistics.total_nodes || 0 },
          { id: 'claims', label: 'Atomic Claims & Contradictions', badge: verification?.total_claims || 0 },
        ]}
      />

      {loading && records.length === 0 && !graph ? (
        <LoadingState label="Loading structured evidence & knowledge graph..." />
      ) : (
        <>
          {tab === 'library' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
              <Alert tone="info" title="Passage-Level Scientific Provenance">
                Abstract-only and metadata-only extractions remain explicitly labeled and are never
                promoted to full-text verified evidence without direct parsed PDF passages.
              </Alert>

              {records.length === 0 ? (
                <EmptyState
                  title="No structured evidence extracted yet"
                  description="Run evidence extraction in the Literature tab or launch an autonomous workflow."
                />
              ) : (
                records.map((rec) => (
                  <Card key={rec.id} style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
                      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                        <EvidenceLevelBadge level={rec.source_scope} />
                        <ExecutionSourceBadge source={rec.extractor_backend} />
                        {rec.is_human_edited && <Badge tone="primary">Human Edited</Badge>}
                      </div>
                      <span className="mono" style={{ fontSize: '0.7rem', color: 'var(--color-text-muted)' }}>
                        Run: {rec.extraction_run_id.slice(0, 8)} · Paper: {rec.paper_id.slice(0, 8)}
                      </span>
                    </div>

                    {rec.research_objective?.problem_statement && (
                      <div style={{ fontSize: 'var(--text-sm)' }}>
                        <strong>Objective:</strong> {rec.research_objective.problem_statement}
                      </div>
                    )}

                    {rec.passages.length > 0 && (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                        <div className="section-label">Source Passages ({rec.passages.length})</div>
                        {rec.passages.map((pas) => (
                          <div
                            key={pas.id}
                            style={{
                              padding: 'var(--space-3)',
                              borderRadius: 'var(--radius-md)',
                              border: '1px solid var(--color-border)',
                              background: 'var(--color-surface-subtle)',
                              display: 'flex',
                              justifyContent: 'space-between',
                              alignItems: 'flex-start',
                              gap: 12,
                              flexWrap: 'wrap',
                            }}
                          >
                            <div style={{ flex: 1, minWidth: 240 }}>
                              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 4 }}>
                                <Badge tone="neutral">{pas.category}</Badge>
                                <Badge
                                  tone={
                                    pas.verification_status === 'user_verified'
                                      ? 'success'
                                      : pas.verification_status === 'flagged_incorrect'
                                        ? 'danger'
                                        : 'neutral'
                                  }
                                >
                                  {pas.verification_status.replace(/_/g, ' ')}
                                </Badge>
                                {pas.section_heading && (
                                  <span style={{ fontSize: '0.7rem', color: 'var(--color-text-muted)' }}>
                                    {pas.section_heading}
                                    {pas.page_number ? ` · p.${pas.page_number}` : ''}
                                  </span>
                                )}
                              </div>
                              <p style={{ fontSize: 'var(--text-xs)', fontWeight: 600 }}>{pas.statement}</p>
                              {pas.verbatim_passage && (
                                <blockquote
                                  style={{
                                    marginTop: 4,
                                    paddingLeft: 8,
                                    borderLeft: '2px solid var(--color-border-strong)',
                                    fontSize: '0.75rem',
                                    color: 'var(--color-text-secondary)',
                                  }}
                                >
                                  “{pas.verbatim_passage}”
                                </blockquote>
                              )}
                            </div>
                            <div style={{ display: 'flex', gap: 6 }}>
                              <Button
                                size="sm"
                                variant={pas.verification_status === 'user_verified' ? 'success' : 'secondary'}
                                disabled={busy}
                                leftIcon={<CheckCircle2 size={13} />}
                                onClick={() => void handlePassageVerify(pas.id, 'user_verified')}
                              >
                                Verify
                              </Button>
                              <Button
                                size="sm"
                                variant={pas.verification_status === 'flagged_incorrect' ? 'danger' : 'ghost'}
                                disabled={busy}
                                leftIcon={<XCircle size={13} />}
                                onClick={() => void handlePassageVerify(pas.id, 'flagged_incorrect')}
                              >
                                Flag
                              </Button>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </Card>
                ))
              )}
            </div>
          )}

          {tab === 'graph' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
              {graph && (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: 'var(--space-3)' }}>
                  <MetricCard label="Graph Nodes" value={graph.statistics.total_nodes} />
                  <MetricCard label="Typed Edges" value={graph.statistics.total_edges} accentColor="var(--color-info)" />
                  <MetricCard label="Evidence Grounding" value={`${Math.round(graph.statistics.claims_with_evidence_percentage)}%`} accentColor="var(--color-success)" />
                </div>
              )}

              <Card>
                <CardHeader
                  title="Interactive Evidence Graph"
                  subtitle="Click any node to inspect linked provenance, or toggle the accessible table view."
                  actions={
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      {!locked && (
                        <Button
                          size="sm"
                          variant="secondary"
                          leftIcon={<RefreshCw size={13} />}
                          disabled={busy}
                          onClick={async () => {
                            setBusy(true);
                            try {
                              await buildEvidenceGraph(project.id);
                              await loadAll();
                              pushToast('Evidence knowledge graph rebuilt.', 'success');
                            } catch (e: unknown) {
                              pushToast(e instanceof Error ? e.message : 'Graph build failed.', 'danger');
                            } finally {
                              setBusy(false);
                            }
                          }}
                        >
                          Rebuild Graph
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant={graphViewMode === 'canvas' ? 'primary' : 'secondary'}
                        leftIcon={<Network size={13} />}
                        onClick={() => setGraphViewMode('canvas')}
                      >
                        Graph
                      </Button>
                      <Button
                        size="sm"
                        variant={graphViewMode === 'table' ? 'primary' : 'secondary'}
                        leftIcon={<TableIcon size={13} />}
                        onClick={() => setGraphViewMode('table')}
                      >
                        Table
                      </Button>
                    </div>
                  }
                />

                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center', marginBottom: 'var(--space-3)' }}>
                  <div style={{ position: 'relative', flex: '1 1 220px' }}>
                    <Search size={14} style={{ position: 'absolute', left: 10, top: '50%', transform: 'translateY(-50%)', color: 'var(--color-text-muted)' }} />
                    <input
                      type="search"
                      aria-label="Filter graph nodes"
                      className="rm-input"
                      style={{ paddingLeft: 32 }}
                      placeholder="Filter nodes by label or entity type..."
                      value={nodeSearch}
                      onChange={(e) => setNodeSearch(e.target.value)}
                    />
                  </div>
                  <select
                    aria-label="Filter node type"
                    className="rm-input"
                    style={{ width: 'auto' }}
                    value={nodeTypeFilter}
                    onChange={(e) => setNodeTypeFilter(e.target.value)}
                  >
                    <option value="">All Node Types</option>
                    {Object.keys(NODE_COLORS).map((nt) => (
                      <option key={nt} value={nt}>{nt}</option>
                    ))}
                  </select>
                  {graphViewMode === 'canvas' && (
                    <div style={{ display: 'flex', gap: 4 }}>
                      <Button size="sm" variant="secondary" aria-label="Zoom out graph" onClick={() => setZoom((z) => Math.max(0.6, z - 0.2))}>
                        <ZoomOut size={14} />
                      </Button>
                      <Button size="sm" variant="secondary" aria-label="Fit graph" onClick={() => setZoom(1)}>
                        <Maximize2 size={14} />
                      </Button>
                      <Button size="sm" variant="secondary" aria-label="Zoom in graph" onClick={() => setZoom((z) => Math.min(2.0, z + 0.2))}>
                        <ZoomIn size={14} />
                      </Button>
                    </div>
                  )}
                </div>

                {/* Responsive Legend */}
                <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 'var(--space-3)' }}>
                  {Object.entries(NODE_COLORS).map(([type, color]) => (
                    <span key={type} style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: '0.72rem', color: 'var(--color-text-secondary)' }}>
                      <span style={{ width: 9, height: 9, borderRadius: '50%', background: color }} />
                      {type}
                    </span>
                  ))}
                </div>

                {/* Explicit Node Subset / Paging Indicator (DEF-11-22) */}
                {graph && visibleGraph.totalMatching > 0 && (
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 8,
                      flexWrap: 'wrap',
                      marginBottom: 'var(--space-3)',
                      fontSize: 'var(--text-xs)',
                      color: 'var(--color-text-secondary)',
                    }}
                  >
                    <span>
                      Showing <strong>{visibleGraph.nodes.length}</strong> of{' '}
                      <strong>{visibleGraph.totalMatching}</strong> matching nodes
                      {graph.statistics.total_nodes !== visibleGraph.totalMatching
                        ? ` (filtered from ${graph.statistics.total_nodes} total graph nodes)`
                        : ''}
                      {' · '}
                      <strong>{visibleGraph.edges.length}</strong> visible edges
                    </span>
                    {visibleGraph.nodes.length < visibleGraph.totalMatching && (
                      <div style={{ display: 'flex', gap: 6 }}>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => setGraphLimit((l) => l + 60)}
                        >
                          Show +60 Nodes
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => setGraphLimit(visibleGraph.totalMatching)}
                        >
                          Show All ({visibleGraph.totalMatching})
                        </Button>
                      </div>
                    )}
                  </div>
                )}

                {!graph || visibleGraph.nodes.length === 0 ? (
                  <EmptyState
                    icon={<Network size={20} />}
                    title="No evidence graph nodes available"
                    description="Build the evidence knowledge graph after structured evidence extraction completes."
                  />
                ) : graphViewMode === 'table' ? (
                  <Table
                    caption="Evidence graph entities"
                    rows={visibleGraph.nodes}
                    rowKey={(n) => n.id}
                    columns={[
                      { key: 'type', header: 'Entity Type', render: (n) => <Badge tone="neutral">{n.node_type}</Badge> },
                      { key: 'label', header: 'Label', render: (n) => <strong>{n.label}</strong> },
                      {
                        key: 'action',
                        header: 'Inspect',
                        render: (n) => (
                          <Button size="sm" variant="ghost" onClick={() => setSelectedNode(n)}>
                            Provenance →
                          </Button>
                        ),
                      },
                    ]}
                  />
                ) : (
                  <div
                    style={{
                      border: '1px solid var(--color-border)',
                      borderRadius: 'var(--radius-lg)',
                      background: 'var(--color-surface-subtle)',
                      overflow: 'auto',
                    }}
                  >
                    <svg
                      width="920"
                      height="520"
                      viewBox="0 0 920 520"
                      role="img"
                      aria-label="Evidence knowledge graph visualization"
                      style={{
                        display: 'block',
                        margin: '0 auto',
                        transform: `scale(${zoom})`,
                        transformOrigin: 'center center',
                        transition: 'transform 150ms ease',
                      }}
                    >
                      {visibleGraph.edges.map((edge) => {
                        const a = visibleGraph.coords[edge.source_node_id];
                        const b = visibleGraph.coords[edge.target_node_id];
                        if (!a || !b) return null;
                        return (
                          <line
                            key={edge.id}
                            x1={a.x}
                            y1={a.y}
                            x2={b.x}
                            y2={b.y}
                            stroke="#cbd5e1"
                            strokeWidth={1.3}
                          />
                        );
                      })}
                      {visibleGraph.nodes.map((node) => {
                        const pt = visibleGraph.coords[node.id];
                        const color = NODE_COLORS[node.node_type] || '#475569';
                        const isSelected = selectedNode?.id === node.id;
                        return (
                          <g
                            key={node.id}
                            transform={`translate(${pt.x}, ${pt.y})`}
                            style={{ cursor: 'pointer' }}
                            onClick={() => setSelectedNode(node)}
                          >
                            <circle
                              r={isSelected ? 11 : 8}
                              fill={color}
                              stroke={isSelected ? '#0f172a' : '#ffffff'}
                              strokeWidth={2}
                            />
                            <text
                              y={-12}
                              textAnchor="middle"
                              fontSize="10"
                              fontWeight="600"
                              fill="#0f172a"
                            >
                              {node.label.slice(0, 22)}
                              {node.label.length > 22 ? '…' : ''}
                            </text>
                          </g>
                        );
                      })}
                    </svg>
                  </div>
                )}
              </Card>
            </div>
          )}

          {tab === 'claims' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
              <Card>
                <CardHeader
                  title="Atomic Claim Decomposition & Graph Verification"
                  subtitle="Inspect claim outcomes, supporting/contradicting evidence passages, and reviewer relationship overrides."
                  actions={
                    !locked ? (
                      <Button
                        size="sm"
                        variant="primary"
                        disabled={busy}
                        onClick={async () => {
                          setBusy(true);
                          try {
                            await startRequestClaimVerification(project.id, { use_llm: false });
                            await loadAll();
                            pushToast('Claim verification completed.', 'success');
                          } catch (e: unknown) {
                            pushToast(e instanceof Error ? e.message : 'Claim verification failed.', 'danger');
                          } finally {
                            setBusy(false);
                          }
                        }}
                      >
                        Verify Claims
                      </Button>
                    ) : undefined
                  }
                />

                {!verification || verification.reports.length === 0 ? (
                  <EmptyState
                    title="No verified atomic claims yet"
                    description="Run claim verification once candidate gaps and the evidence knowledge graph are built."
                  />
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
                    {verification.reports.map((rep) =>
                      rep.claims.map((c) => {
                        const outcome = c.current_assessment?.verification_outcome || 'pending';
                        return (
                          <Card key={c.claim.id} padding="sm" style={{ padding: 'var(--space-4)', display: 'flex', flexDirection: 'column', gap: 10 }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8, flexWrap: 'wrap' }}>
                              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                                <Badge
                                  tone={
                                    outcome === 'supported'
                                      ? 'success'
                                      : outcome === 'contradicted' || outcome === 'conflicting_evidence'
                                        ? 'danger'
                                        : 'info'
                                  }
                                >
                                  {outcome.replace(/_/g, ' ')}
                                </Badge>
                                {c.current_assessment?.highest_evidence_level && (
                                  <EvidenceLevelBadge level={c.current_assessment.highest_evidence_level} />
                                )}
                              </div>
                              <span style={{ fontSize: '0.72rem', color: 'var(--color-text-muted)' }}>
                                {c.evidence_relationships.length} evidence link(s) · {c.contradictions.length} contradiction(s)
                              </span>
                            </div>
                            <div style={{ fontWeight: 700, fontSize: 'var(--text-sm)' }}>{c.claim.claim_text}</div>
                            {c.current_assessment?.explanation && (
                              <p style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>
                                {c.current_assessment.explanation}
                              </p>
                            )}

                            {(expandedClaims[c.claim.id]
                              ? c.evidence_relationships
                              : c.evidence_relationships.slice(0, 4)
                            ).map((rel) => (
                              <div
                                key={rel.id}
                                style={{
                                  padding: 8,
                                  borderRadius: 'var(--radius-sm)',
                                  background: 'var(--color-surface-muted)',
                                  display: 'flex',
                                  justifyContent: 'space-between',
                                  alignItems: 'center',
                                  gap: 8,
                                  flexWrap: 'wrap',
                                  fontSize: 'var(--text-xs)',
                                }}
                              >
                                <div style={{ flex: 1 }}>
                                  <strong>{rel.evidence_classification}</strong> · {rel.paper_title || rel.paper_id}: {rel.evidence_summary}
                                  {rel.is_rejected_by_reviewer && (
                                    <Badge tone="danger" style={{ marginLeft: 6 }}>Rejected by Reviewer</Badge>
                                  )}
                                </div>
                                <Button
                                  size="sm"
                                  variant={rel.is_rejected_by_reviewer ? 'secondary' : 'ghost'}
                                  disabled={busy}
                                  onClick={() => void handleRejectRelationship(rel.id, !rel.is_rejected_by_reviewer)}
                                >
                                  {rel.is_rejected_by_reviewer ? 'Restore Link' : 'Reject Link'}
                                </Button>
                              </div>
                            ))}
                            {c.evidence_relationships.length > 4 && (
                              <div>
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  onClick={() =>
                                    setExpandedClaims((prev) => ({
                                      ...prev,
                                      [c.claim.id]: !prev[c.claim.id],
                                    }))
                                  }
                                >
                                  {expandedClaims[c.claim.id]
                                    ? 'Show fewer evidence links'
                                    : `Show all ${c.evidence_relationships.length} evidence links`}
                                </Button>
                              </div>
                            )}
                          </Card>
                        );
                      })
                    )}
                  </div>
                )}
              </Card>
            </div>
          )}
        </>
      )}

      <Drawer
        isOpen={Boolean(selectedNode)}
        onClose={() => setSelectedNode(null)}
        title={selectedNode ? `${selectedNode.node_type}: ${selectedNode.label}` : 'Node Provenance'}
      >
        {selectedNode && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)', fontSize: 'var(--text-sm)' }}>
            <div>
              <strong>Entity Type:</strong> <Badge tone="primary">{selectedNode.node_type}</Badge>
            </div>
            <div>
              <strong>Normalized Key:</strong> <code className="mono">{selectedNode.entity_key}</code>
            </div>
            {selectedNode.source_paper_id && (
              <div>
                <strong>Source Paper ID:</strong> <code className="mono">{selectedNode.source_paper_id}</code>
              </div>
            )}
            <div>
              <strong>Properties:</strong>
              <pre
                className="mono"
                style={{
                  marginTop: 6,
                  padding: 10,
                  borderRadius: 'var(--radius-md)',
                  background: 'var(--color-surface-muted)',
                  fontSize: '0.72rem',
                  overflowX: 'auto',
                }}
              >
                {JSON.stringify(selectedNode.properties, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </Drawer>

      {workflow && (
        <HumanInterventionModal
          isOpen={intervention.open}
          onClose={() => setIntervention((s) => ({ ...s, open: false }))}
          workflow={workflow}
          initialType={intervention.type}
          targetEntityType={intervention.targetType}
          targetEntityId={intervention.targetId}
          targetLabel={intervention.targetLabel}
          initialStructuredPayload={intervention.payload}
          onApplied={async () => {
            await reloadProject();
            await loadAll();
          }}
        />
      )}
    </div>
  );
};
