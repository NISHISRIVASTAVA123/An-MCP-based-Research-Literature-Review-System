import React, { useEffect, useMemo, useState } from 'react';
import { Cpu, RefreshCw, Search, ShieldCheck } from 'lucide-react';
import { listMcpTools } from '../services/api';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorState,
  LoadingState,
  MetricCard,
} from '../components/ui';

interface CatalogTool {
  name: string;
  category?: string;
  phase?: string;
  description?: string;
  parameters?: Record<string, unknown>;
}

export const McpExplorerPage: React.FC = () => {
  const [serverName, setServerName] = useState('ResearchMind MCP');
  const [protocolVersion, setProtocolVersion] = useState('2024-11-05');
  const [liveCount, setLiveCount] = useState<number | null>(null);
  const [tools, setTools] = useState<CatalogTool[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('all');

  const fetchTools = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listMcpTools();
      setServerName(res.mcp_server || 'ResearchMind MCP');
      setProtocolVersion(res.protocol_version || 'MCP');
      setLiveCount(res.live_registered_count ?? res.tool_count ?? res.tools.length);
      setTools((res.tools || []) as CatalogTool[]);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to fetch live MCP tool registry.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void fetchTools();
  }, []);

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

  if (loading && tools.length === 0) return <LoadingState label="Querying registered MCP tools..." />;
  if (error) return <ErrorState title="MCP Registry Error" message={error} onRetry={fetchTools} />;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1 style={{ fontSize: 'var(--text-2xl)', fontWeight: 800 }}>MCP Tool Explorer</h1>
          <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)' }}>
            Live protocol inventory exposed by <strong>{serverName}</strong> and invoked during
            autonomous research orchestration.
          </p>
        </div>
        <Button variant="secondary" size="sm" leftIcon={<RefreshCw size={14} />} onClick={fetchTools}>
          Refresh Registry
        </Button>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 'var(--space-4)' }}>
        <MetricCard label="Cataloged Tools" value={tools.length} />
        <MetricCard label="Live FastMCP Registered" value={liveCount ?? tools.length} accentColor="var(--color-success)" />
        <MetricCard label="Protocol" value={protocolVersion} accentColor="var(--color-info)" />
      </div>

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
                <Badge tone="neutral">{tool.category || tool.phase || 'Tool'}</Badge>
              </div>
              <p style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)', lineHeight: 1.5 }}>
                {tool.description || 'Registered MCP protocol operation.'}
              </p>
              <div style={{ marginTop: 'auto', display: 'flex', alignItems: 'center', gap: 4, fontSize: '0.7rem', color: 'var(--color-text-muted)' }}>
                <ShieldCheck size={12} style={{ color: 'var(--color-success)' }} /> Ownership-guard aware
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

export default McpExplorerPage;
