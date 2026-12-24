import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Activity, Cpu, RefreshCw, Search, ShieldCheck } from 'lucide-react';
import {
  listMcpTools,
  listRequestWorkflows,
  listResearchRequests,
  listWorkflowMcpTraces,
} from '../services/api';
import { ResearchRequestSummary } from '../types';
import { McpInvocationTrace, WorkflowRun } from '../types/workflow';
import {
  Alert,
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorState,
  LoadingState,
  MetricCard,
  Table,
  Tabs,
} from '../components/ui';

interface CatalogTool {
  name: string;
  category?: string;
  phase?: string;
  description?: string;
  parameters?: Record<string, unknown>;
  inputSchema?: Record<string, unknown>;
  registered_live?: boolean;
}

export const McpExplorerPage: React.FC = () => {
  const [tab, setTab] = useState<'catalog' | 'traces'>('catalog');
  const [serverName, setServerName] = useState('ResearchMind MCP');
  const [protocolVersion, setProtocolVersion] = useState('2024-11-05');
  const [liveCount, setLiveCount] = useState<number | null>(null);
  const [tools, setTools] = useState<CatalogTool[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('all');

  // Workflow execution trace audit state (DEF-11-23)
  const [projects, setProjects] = useState<ResearchRequestSummary[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState('');
  const [runs, setRuns] = useState<WorkflowRun[]>([]);
  const [selectedRunId, setSelectedRunId] = useState('');
  const [traces, setTraces] = useState<McpInvocationTrace[]>([]);
  const [traceFilterStatus, setTraceFilterStatus] = useState('all');
  const [traceSearch, setTraceSearch] = useState('');
  const [tracesLoading, setTracesLoading] = useState(false);

  const fetchTools = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [res, reqs] = await Promise.all([
        listMcpTools(),
        listResearchRequests().catch(() => []),
      ]);
      setServerName(res.mcp_server || 'ResearchMind MCP');
      setProtocolVersion(res.protocol_version || 'MCP');
      setLiveCount(res.live_registered_count ?? res.tool_count ?? res.tools.length);
      setTools((res.tools || []) as CatalogTool[]);
      setProjects(reqs);
      if (reqs.length > 0 && !selectedProjectId) {
        setSelectedProjectId(reqs[0].id);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to fetch live MCP tool registry.');
    } finally {
      setLoading(false);
    }
  }, [selectedProjectId]);

  useEffect(() => {
    void fetchTools();
  }, [fetchTools]);

  useEffect(() => {
    if (!selectedProjectId) {
      setRuns([]);
      setSelectedRunId('');
      setTraces([]);
      return;
    }
    const controller = new AbortController();
    listRequestWorkflows(selectedProjectId, controller.signal)
      .then((wfRuns) => {
        if (controller.signal.aborted) return;
        setRuns(wfRuns);
        setSelectedRunId(wfRuns[0]?.id || '');
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setRuns([]);
          setSelectedRunId('');
        }
      });
    return () => controller.abort();
  }, [selectedProjectId]);

  useEffect(() => {
    if (!selectedRunId) {
      setTraces([]);
      return;
    }
    const controller = new AbortController();
    setTracesLoading(true);
    listWorkflowMcpTraces(selectedRunId, 200, controller.signal)
      .then((rows) => {
        if (!controller.signal.aborted) setTraces(rows);
      })
      .catch(() => {
        if (!controller.signal.aborted) setTraces([]);
      })
      .finally(() => {
        if (!controller.signal.aborted) setTracesLoading(false);
      });
    return () => controller.abort();
  }, [selectedRunId]);

  const categories = useMemo(() => {
    const set = new Set<string>();
    tools.forEach((t) => set.add(t.category || t.phase || 'General'));
    return ['all', ...Array.from(set).sort()];
  }, [tools]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return tools.filter((t) => {
      const cat = t.category || t.phase || 'General';
      if (categoryFilter !== 'all' && cat !== categoryFilter) return false;
      if (!q) return true;
      return (
        t.name.toLowerCase().includes(q) ||
        (t.description || '').toLowerCase().includes(q) ||
        cat.toLowerCase().includes(q)
      );
    });
  }, [tools, query, categoryFilter]);

  const filteredTraces = useMemo(() => {
    const q = traceSearch.trim().toLowerCase();
    return traces.filter((tr) => {
      if (traceFilterStatus !== 'all' && tr.status !== traceFilterStatus) return false;
      if (!q) return true;
      return (
        tr.tool_name.toLowerCase().includes(q) ||
        tr.transport.toLowerCase().includes(q) ||
        (tr.error_message || '').toLowerCase().includes(q)
      );
    });
  }, [traces, traceFilterStatus, traceSearch]);

  if (loading && tools.length === 0) return <LoadingState label="Querying registered MCP tools..." />;
  if (error) return <ErrorState title="MCP Registry Error" message={error} onRetry={fetchTools} />;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1 style={{ fontSize: 'var(--text-2xl)', fontWeight: 800 }}>MCP Registry &amp; Execution Audit</h1>
          <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)' }}>
            Inspect registered tools on <strong>{serverName}</strong> and audit persisted per-run
            MCP stdio invocation traces.
          </p>
        </div>
        <Button variant="secondary" size="sm" leftIcon={<RefreshCw size={14} />} onClick={() => void fetchTools()}>
          Refresh Registry
        </Button>
      </div>

      <Alert tone="info" title="On-Demand Stdio Protocol Architecture">
        ResearchMind spawns an isolated FastMCP stdio process during active workflow stage execution
        and records immutable call traces (latency, transport, arguments digest, status) in SQLite.
      </Alert>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 'var(--space-4)' }}>
        <MetricCard label="Cataloged Tools" value={tools.length} />
        <MetricCard label="Live FastMCP Registered" value={liveCount ?? tools.length} accentColor="var(--color-success)" />
        <MetricCard label="Protocol Version" value={protocolVersion} accentColor="var(--color-info)" />
        <MetricCard label="Loaded Run Traces" value={traces.length} accentColor="var(--color-primary)" />
      </div>

      <Tabs
        activeId={tab}
        onChange={(id) => setTab(id as 'catalog' | 'traces')}
        ariaLabel="MCP Explorer sections"
        items={[
          { id: 'catalog', label: 'Registered Tool Catalog', badge: tools.length },
          { id: 'traces', label: 'Execution Traces Audit', badge: traces.length },
        ]}
      />

      {tab === 'catalog' && (
        <>
          <Card padding="sm" style={{ padding: 'var(--space-4)', display: 'flex', gap: 'var(--space-3)', flexWrap: 'wrap', alignItems: 'center' }}>
            <div style={{ position: 'relative', flex: '1 1 280px' }}>
              <Search size={15} style={{ position: 'absolute', left: 12, top: '50%', transform: 'translateY(-50%)', color: 'var(--color-text-muted)' }} />
              <input
                type="search"
                aria-label="Filter MCP tools"
                className="rm-input"
                style={{ paddingLeft: 36 }}
                placeholder="Search tool name or description..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </div>
            <select
              aria-label="Filter by category"
              className="rm-input"
              style={{ width: 'auto', minWidth: 180 }}
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
            >
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat === 'all' ? 'All Categories' : cat}
                </option>
              ))}
            </select>
          </Card>

          {filtered.length === 0 ? (
            <EmptyState
              icon={<Cpu size={22} />}
              title="No matching MCP tools"
              description="Clear the search filter to inspect the complete protocol tool catalog."
            />
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(310px, 1fr))', gap: 'var(--space-3)' }}>
              {filtered.map((tool) => (
                <Card key={tool.name} padding="sm" style={{ padding: 'var(--space-4)', display: 'flex', flexDirection: 'column', gap: 8 }}>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                    <span className="mono" style={{ fontWeight: 700, fontSize: 'var(--text-xs)', color: 'var(--color-primary)' }}>
                      {tool.name}
                    </span>
                    <Badge tone={tool.registered_live === false ? 'warning' : 'neutral'}>
                      {tool.category || tool.phase || 'Tool'}
                    </Badge>
                  </div>
                  <p style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)', lineHeight: 1.5 }}>
                    {tool.description || 'Registered MCP protocol operation.'}
                  </p>
                  <div style={{ marginTop: 'auto', display: 'flex', alignItems: 'center', gap: 4, fontSize: '0.7rem', color: 'var(--color-text-muted)' }}>
                    <ShieldCheck size={12} style={{ color: 'var(--color-success)' }} />
                    {tool.registered_live === false ? 'Static Catalog Only' : 'Live Registered & Ownership-Guarded'}
                  </div>
                </Card>
              ))}
            </div>
          )}
        </>
      )}

      {tab === 'traces' && (
        <Card>
          <CardHeader
            title="Persisted MCP Workflow Invocation Traces"
            subtitle="Inspect actual tool executions, stdio session latency, digests, and errors across any workflow run."
          />
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 'var(--space-4)' }}>
            <select
              aria-label="Select research project"
              className="rm-input"
              style={{ width: 'auto', minWidth: 220 }}
              value={selectedProjectId}
              onChange={(e) => setSelectedProjectId(e.target.value)}
            >
              {projects.length === 0 ? (
                <option value="">No saved projects</option>
              ) : (
                projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.topic}
                  </option>
                ))
              )}
            </select>
            <select
              aria-label="Select workflow run"
              className="rm-input"
              style={{ width: 'auto', minWidth: 180 }}
              value={selectedRunId}
              onChange={(e) => setSelectedRunId(e.target.value)}
            >
              {runs.length === 0 ? (
                <option value="">No workflow runs</option>
              ) : (
                runs.map((r) => (
                  <option key={r.id} value={r.id}>
                    Run #{r.run_number} ({r.status})
                  </option>
                ))
              )}
            </select>
            <input
              type="search"
              aria-label="Search MCP execution traces"
              className="rm-input"
              style={{ flex: '1 1 200px' }}
              placeholder="Filter traces by tool or transport..."
              value={traceSearch}
              onChange={(e) => setTraceSearch(e.target.value)}
            />
            <select
              aria-label="Filter trace status"
              className="rm-input"
              style={{ width: 'auto' }}
              value={traceFilterStatus}
              onChange={(e) => setTraceFilterStatus(e.target.value)}
            >
              <option value="all">All Statuses</option>
              <option value="success">Success</option>
              <option value="failed">Failed</option>
              <option value="rejected">Rejected</option>
            </select>
          </div>

          {tracesLoading ? (
            <LoadingState label="Loading MCP invocation traces..." />
          ) : filteredTraces.length === 0 ? (
            <EmptyState
              icon={<Activity size={20} />}
              title="No MCP invocation traces recorded for this run"
              description="Execute an autonomous or collaborative workflow run to inspect persisted stdio tool invocations."
            />
          ) : (
            <Table
              caption="Persisted MCP tool invocation audit trail"
              rows={filteredTraces}
              rowKey={(tr) => tr.id}
              columns={[
                {
                  key: 'tool',
                  header: 'Tool',
                  render: (tr) => <span className="mono" style={{ fontWeight: 700, fontSize: 'var(--text-xs)' }}>{tr.tool_name}</span>,
                },
                {
                  key: 'transport',
                  header: 'Transport',
                  render: (tr) => <Badge tone="neutral">{tr.transport}</Badge>,
                },
                {
                  key: 'status',
                  header: 'Status',
                  render: (tr) => <Badge tone={tr.status === 'success' ? 'success' : 'danger'}>{tr.status}</Badge>,
                },
                {
                  key: 'latency',
                  header: 'Latency',
                  render: (tr) => <span className="mono">{tr.latency_ms.toFixed(1)} ms</span>,
                },
                {
                  key: 'digest',
                  header: 'Args Digest',
                  render: (tr) => <code className="mono" style={{ fontSize: '0.72rem' }}>{tr.arguments_digest.slice(0, 14)}...</code>,
                },
                {
                  key: 'detail',
                  header: 'Details',
                  render: (tr) =>
                    tr.error_message ? (
                      <span style={{ color: 'var(--color-danger)', fontSize: 'var(--text-xs)' }}>{tr.error_message}</span>
                    ) : (
                      <span style={{ color: 'var(--color-text-secondary)', fontSize: 'var(--text-xs)' }}>
                        {Object.keys(tr.result_summary || {}).length > 0
                          ? JSON.stringify(tr.result_summary).slice(0, 90)
                          : 'Completed cleanly'}
                      </span>
                    ),
                },
              ]}
            />
          )}
        </Card>
      )}
    </div>
  );
};

export default McpExplorerPage;
