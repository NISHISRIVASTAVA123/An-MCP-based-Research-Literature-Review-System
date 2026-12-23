import React, { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import {
  Plus,
  FolderKanban,
  FlaskConical,
  Cpu,
  Settings,
  HelpCircle,
  PanelLeftClose,
  PanelLeftOpen,
  Menu,
  Microscope,
  Activity,
} from 'lucide-react';
import { useWorkspace } from '../../context/WorkspaceContext';
import { Button, Drawer, WorkflowStatusBadge, Tooltip } from '../ui';

interface NavEntry {
  to: string;
  label: string;
  icon: React.ElementType;
  matchPrefix?: string;
}

const PRIMARY_NAV: NavEntry[] = [
  { to: '/research/new', label: 'New Research', icon: Plus },
  { to: '/projects', label: 'My Research', icon: FolderKanban, matchPrefix: '/projects' },
  { to: '/evaluation', label: 'Evaluation Lab', icon: FlaskConical, matchPrefix: '/evaluation' },
  { to: '/mcp', label: 'MCP Explorer', icon: Cpu, matchPrefix: '/mcp' },
];

const SECONDARY_NAV: NavEntry[] = [
  { to: '/settings', label: 'Settings', icon: Settings },
  { to: '/help', label: 'Help & Guide', icon: HelpCircle },
];

const SIDEBAR_STORAGE_KEY = 'rm.sidebar.collapsed';

export const AppShell: React.FC = () => {
  const { recentProjects, activeProject, activeWorkflow, setActivityDrawerOpen } = useWorkspace();
  const location = useLocation();
  const [collapsed, setCollapsed] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true';
    } catch {
      return false;
    }
  });
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    setMobileMenuOpen(false);
  }, [location.pathname]);

  const toggleCollapsed = () => {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(next));
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  const renderNavContent = (isMobileDrawer = false) => {
    const isNarrow = !isMobileDrawer && collapsed;
    return (
      <div style={{ display: 'flex', flexDirection: 'column', height: '100%', padding: 'var(--space-3)' }}>
        {/* Brand row */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: isNarrow ? 'center' : 'space-between',
            padding: '0.45rem 0.35rem var(--space-4)',
            borderBottom: '1px solid var(--color-border)',
            marginBottom: 'var(--space-3)',
          }}
        >
          <Link
            to="/research/new"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.6rem',
              textDecoration: 'none',
              color: 'var(--color-text-primary)',
            }}
            aria-label="ResearchMind Home"
          >
            <div
              style={{
                width: 32,
                height: 32,
                borderRadius: 'var(--radius-md)',
                background: 'var(--color-primary)',
                color: '#ffffff',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
              }}
            >
              <Microscope size={17} aria-hidden="true" />
            </div>
            {!isNarrow && (
              <div>
                <div
                  style={{
                    fontFamily: 'var(--font-heading)',
                    fontWeight: 700,
                    fontSize: '0.95rem',
                    lineHeight: 1.15,
                  }}
                >
                  ResearchMind
                </div>
                <div style={{ fontSize: '0.68rem', color: 'var(--color-text-muted)' }}>
                  Autonomous Literature Lab
                </div>
              </div>
            )}
          </Link>
        </div>

        {/* Primary nav */}
        <nav aria-label="Primary" style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          {PRIMARY_NAV.map((item) => {
            const Icon = item.icon;
            const linkEl = (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/research/new'}
                style={({ isActive }) => {
                  const active =
                    isActive ||
                    (item.to === '/research/new' && location.pathname === '/') ||
                    Boolean(item.matchPrefix && location.pathname.startsWith(item.matchPrefix));
                  return {
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: isNarrow ? 'center' : 'flex-start',
                    gap: '0.6rem',
                    padding: isNarrow ? '0.6rem' : '0.55rem 0.75rem',
                    borderRadius: 'var(--radius-md)',
                    textDecoration: 'none',
                    fontSize: 'var(--text-sm)',
                    fontWeight: active ? 600 : 500,
                    color: active ? 'var(--color-primary)' : 'var(--color-text-secondary)',
                    background: active ? 'var(--color-primary-soft)' : 'transparent',
                  };
                }}
              >
                <Icon size={17} aria-hidden="true" style={{ flexShrink: 0 }} />
                {!isNarrow && <span>{item.label}</span>}
              </NavLink>
            );
            return isNarrow ? (
              <Tooltip key={item.to} content={item.label}>
                {linkEl}
              </Tooltip>
            ) : (
              linkEl
            );
          })}
        </nav>

        {/* Recent projects shortcut list */}
        {!isNarrow && recentProjects.length > 0 && (
          <div style={{ marginTop: 'var(--space-6)', flex: 1, minHeight: 0, overflowY: 'auto' }}>
            <div
              style={{
                fontSize: '0.68rem',
                fontWeight: 700,
                textTransform: 'uppercase',
                letterSpacing: '0.07em',
                color: 'var(--color-text-muted)',
                padding: '0 0.75rem var(--space-2)',
              }}
            >
              Recent Projects
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
              {recentProjects.slice(0, 5).map((proj) => {
                const active = location.pathname.startsWith(`/projects/${proj.id}`);
                return (
                  <Link
                    key={proj.id}
                    to={`/projects/${proj.id}`}
                    style={{
                      display: 'flex',
                      flexDirection: 'column',
                      gap: 2,
                      padding: '0.45rem 0.75rem',
                      borderRadius: 'var(--radius-md)',
                      textDecoration: 'none',
                      background: active ? 'var(--color-surface-muted)' : 'transparent',
                      color: active ? 'var(--color-text-primary)' : 'var(--color-text-secondary)',
                    }}
                  >
                    <span className="truncate" style={{ fontSize: 'var(--text-xs)', fontWeight: 600 }}>
                      {proj.topic}
                    </span>
                    <span style={{ fontSize: '0.68rem', color: 'var(--color-text-muted)' }}>
                      {proj.domain} · {proj.total_papers} papers
                    </span>
                  </Link>
                );
              })}
            </div>
          </div>
        )}

        <div style={{ marginTop: 'auto', paddingTop: 'var(--space-3)', borderTop: '1px solid var(--color-border)' }}>
          <nav aria-label="Secondary" style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            {SECONDARY_NAV.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  style={({ isActive }) => ({
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: isNarrow ? 'center' : 'flex-start',
                    gap: '0.6rem',
                    padding: isNarrow ? '0.55rem' : '0.5rem 0.75rem',
                    borderRadius: 'var(--radius-md)',
                    textDecoration: 'none',
                    fontSize: 'var(--text-sm)',
                    fontWeight: isActive ? 600 : 500,
                    color: isActive ? 'var(--color-primary)' : 'var(--color-text-secondary)',
                    background: isActive ? 'var(--color-primary-soft)' : 'transparent',
                  })}
                >
                  <Icon size={16} aria-hidden="true" />
                  {!isNarrow && <span>{item.label}</span>}
                </NavLink>
              );
            })}
          </nav>

          {!isMobileDrawer && (
            <div style={{ marginTop: 'var(--space-2)', display: 'flex', justifyContent: isNarrow ? 'center' : 'flex-end' }}>
              <Button
                variant="ghost"
                size="sm"
                onClick={toggleCollapsed}
                aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
                title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              >
                {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
              </Button>
            </div>
          )}
        </div>
      </div>
    );
  };

  return (
    <div className="rm-shell">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      {/* Desktop persistent sidebar */}
      <aside
        className={`rm-sidebar desktop-only ${collapsed ? 'is-collapsed' : ''}`}
        aria-label="Workspace Navigation"
      >
        {renderNavContent(false)}
      </aside>

      {/* Mobile slide-over drawer */}
      <Drawer
        isOpen={mobileMenuOpen}
        onClose={() => setMobileMenuOpen(false)}
        title="Navigation"
        side="left"
        width="280px"
      >
        {renderNavContent(true)}
      </Drawer>

      <div className="rm-main-wrap">
        <header className="rm-topbar">
          <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-3)', minWidth: 0 }}>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
              className="mobile-nav-trigger"
              style={{ display: 'inline-flex' }}
            >
              <Menu size={18} aria-hidden="true" />
            </Button>
            {activeProject && location.pathname.startsWith(`/projects/${activeProject.id}`) ? (
              <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', minWidth: 0 }}>
                <span
                  className="truncate"
                  style={{
                    fontFamily: 'var(--font-heading)',
                    fontWeight: 700,
                    fontSize: 'var(--text-sm)',
                    maxWidth: 'min(42vw, 480px)',
                  }}
                >
                  {activeProject.topic}
                </span>
                {activeWorkflow && <WorkflowStatusBadge status={activeWorkflow.status} />}
              </div>
            ) : (
              <span style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)', fontWeight: 500 }}>
                Scientific Literature Review &amp; Research Gap Assessment
              </span>
            )}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
            {activeProject && location.pathname.startsWith(`/projects/${activeProject.id}`) && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setActivityDrawerOpen(true)}
                leftIcon={<Activity size={14} />}
              >
                Workflow Activity
              </Button>
            )}
            <Link to="/research/new" className="rm-btn rm-btn-primary rm-btn-sm">
              <Plus size={14} aria-hidden="true" />
              New Research
            </Link>
          </div>
        </header>

        <main id="main-content" className="rm-main-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
