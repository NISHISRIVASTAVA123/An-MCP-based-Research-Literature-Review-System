import React, { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Search,
  Plus,
  Edit3,
  Trash2,
  ArrowRight,
  FolderKanban,
  FileText,
  BookOpen,
} from 'lucide-react';
import { deleteResearchRequest, updateResearchRequest } from '../services/api';
import { ApiError } from '../services/http';
import { useWorkspace } from '../context/WorkspaceContext';
import { ResearchRequestSummary } from '../types';
import {
  Alert,
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  Input,
  Modal,
  SkeletonCard,
  Tabs,
  Textarea,
  WorkflowStatusBadge,
  useToast,
} from '../components/ui';

type FilterTab =
  | 'all'
  | 'running'
  | 'awaiting'
  | 'paused'
  | 'completed'
  | 'attention'
  | 'stopped';

function matchesFilter(proj: ResearchRequestSummary, tab: FilterTab): boolean {
  const st = (proj.latest_workflow_status || '').toLowerCase();
  if (tab === 'all') return true;
  if (tab === 'running') return st === 'running' || st === 'queued' || st === 'cancelling';
  if (tab === 'awaiting') return st === 'waiting_for_approval' || st === 'waiting_for_human_input';
  if (tab === 'paused') return st === 'paused' || st === 'paused_budget_limit';
  if (tab === 'completed') return st === 'completed' || st === 'completed_with_warnings' || st === 'completed_insufficient_evidence';
  if (tab === 'attention') return st === 'interrupted_by_restart' || st === 'paused_budget_limit' || st === 'waiting_for_human_input';
  if (tab === 'stopped') return st === 'failed' || st === 'cancelled';
  return true;
}

export const MyResearchPage: React.FC = () => {
  const navigate = useNavigate();
  const { recentProjects, loadingProjects, projectsError, refreshProjects } = useWorkspace();
  const { pushToast } = useToast();

  const [query, setQuery] = useState('');
  const [filterTab, setFilterTab] = useState<FilterTab>('all');

  const [editingProj, setEditingProj] = useState<ResearchRequestSummary | null>(null);
  const [editTopic, setEditTopic] = useState('');
  const [editObjective, setEditObjective] = useState('');
  const [editDomain, setEditDomain] = useState('');
  const [savingEdit, setSavingEdit] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);

  const [deletingProj, setDeletingProj] = useState<ResearchRequestSummary | null>(null);
  const [deletingBusy, setDeletingBusy] = useState(false);
  const [lockNotice, setLockNotice] = useState<string | null>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return recentProjects.filter((proj) => {
      if (!matchesFilter(proj, filterTab)) return false;
      if (!q) return true;
      return (
        proj.topic.toLowerCase().includes(q) ||
        proj.domain.toLowerCase().includes(q)
      );
    });
  }, [recentProjects, filterTab, query]);

  const openEdit = (proj: ResearchRequestSummary) => {
    setEditingProj(proj);
    setEditTopic(proj.topic);
    setEditObjective('');
    setEditDomain(proj.domain);
    setEditError(null);
  };

  const handleSaveEdit = async () => {
    if (!editingProj) return;
    setSavingEdit(true);
    setEditError(null);
    try {
      await updateResearchRequest(editingProj.id, {
        topic: editTopic.trim(),
        domain: editDomain.trim(),
        ...(editObjective.trim().length >= 10 ? { objective: editObjective.trim() } : {}),
      });
      await refreshProjects();
      pushToast('Project details updated.', 'success');
      setEditingProj(null);
    } catch (err: unknown) {
      if (err instanceof ApiError && err.kind === 'workflow_lock_conflict') {
        setEditError(
          `${err.message} Open the project and pause or use Human Intervention instead of direct edits.`
        );
      } else {
        setEditError(err instanceof Error ? err.message : 'Unable to update project.');
      }
    } finally {
      setSavingEdit(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deletingProj) return;
    setDeletingBusy(true);
    setLockNotice(null);
    try {
      await deleteResearchRequest(deletingProj.id);
      await refreshProjects();
      pushToast(`Deleted project "${deletingProj.topic}".`, 'info');
      setDeletingProj(null);
    } catch (err: unknown) {
      if (err instanceof ApiError && err.kind === 'workflow_lock_conflict') {
        setLockNotice(err.message);
      } else {
        pushToast(err instanceof Error ? err.message : 'Failed to delete project.', 'danger');
      }
      setDeletingProj(null);
    } finally {
      setDeletingBusy(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
      <div
        style={{
          display: 'flex',
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          gap: 'var(--space-4)',
          flexWrap: 'wrap',
        }}
      >
        <div>
          <h1 style={{ fontSize: 'var(--text-2xl)', fontWeight: 800 }}>My Research Projects</h1>
          <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)' }}>
            Resume active autonomous workflows, review pending approval gates, or inspect finalized
            scientific reports.
          </p>
        </div>
        <Link to="/research/new" className="rm-btn rm-btn-primary">
          <Plus size={15} aria-hidden="true" />
          New Research
        </Link>
      </div>

      {lockNotice && (
        <Alert tone="warning" title="Deletion Blocked by Active Workflow Ownership" onDismiss={() => setLockNotice(null)}>
          {lockNotice} Cancel or complete the owning workflow run before deleting the project.
        </Alert>
      )}

      {/* Search & Status Filters */}
      <Card padding="sm" style={{ padding: 'var(--space-4)', display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
        <div style={{ position: 'relative', maxWidth: 460 }}>
          <Search
            size={15}
            aria-hidden="true"
            style={{
              position: 'absolute',
              left: 12,
              top: '50%',
              transform: 'translateY(-50%)',
              color: 'var(--color-text-muted)',
            }}
          />
          <input
            type="search"
            aria-label="Search research projects"
            className="rm-input"
            style={{ paddingLeft: 36 }}
            placeholder="Filter by topic or domain..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>

        <Tabs
          activeId={filterTab}
          onChange={(id) => setFilterTab(id as FilterTab)}
          ariaLabel="Project status filter"
          items={[
            { id: 'all', label: 'All', badge: recentProjects.length },
            { id: 'running', label: 'Running' },
            { id: 'awaiting', label: 'Awaiting Review' },
            { id: 'paused', label: 'Paused' },
            { id: 'completed', label: 'Completed' },
            { id: 'attention', label: 'Needs Attention' },
            { id: 'stopped', label: 'Failed / Cancelled' },
          ]}
        />
      </Card>

      {projectsError && (
        <ErrorState
          title="Could not load research directory"
          message={projectsError}
          onRetry={() => void refreshProjects()}
        />
      )}

      {loadingProjects && recentProjects.length === 0 ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: 'var(--space-4)' }}>
          <SkeletonCard />
          <SkeletonCard />
          <SkeletonCard />
        </div>
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={<FolderKanban size={22} />}
          title={recentProjects.length === 0 ? 'No research projects yet' : 'No projects match this filter'}
          description={
            recentProjects.length === 0
              ? 'Create your first literature review project to search multi-provider papers and assess research gaps.'
              : 'Try clearing your search term or switching status tabs.'
          }
          action={
            <Link to="/research/new" className="rm-btn rm-btn-primary rm-btn-sm">
              Start New Research
            </Link>
          }
        />
      ) : (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(330px, 1fr))',
            gap: 'var(--space-4)',
          }}
        >
          {filtered.map((proj) => {
            const initCount = proj.initial_papers_count ?? proj.total_papers;
            const ceCount = proj.counterevidence_papers_count ?? 0;
            return (
              <Card key={proj.id} interactive style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap' }}>
                  <Badge tone="neutral">{proj.domain}</Badge>
                  {proj.latest_workflow_status ? (
                    <WorkflowStatusBadge status={proj.latest_workflow_status} />
                  ) : (
                    <Badge tone="neutral">Manual / Unstarted</Badge>
                  )}
                </div>

                <div>
                  <h2 style={{ fontSize: 'var(--text-base)', fontWeight: 700, lineHeight: 1.35 }}>
                    {proj.topic}
                  </h2>
                  <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)', marginTop: 4 }}>
                    {proj.start_year}–{proj.end_year} · {proj.total_questions} question(s)
                    {proj.latest_execution_mode ? ` · Mode: ${proj.latest_execution_mode}` : ''}
                  </div>
                </div>

                <div
                  style={{
                    display: 'flex',
                    flexWrap: 'wrap',
                    gap: 'var(--space-3)',
                    fontSize: 'var(--text-xs)',
                    color: 'var(--color-text-secondary)',
                    padding: 'var(--space-2) 0',
                    borderTop: '1px solid var(--color-border)',
                    borderBottom: '1px solid var(--color-border)',
                  }}
                >
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                    <BookOpen size={13} aria-hidden="true" />
                    {initCount} core papers
                    {ceCount > 0 ? ` + ${ceCount} counterevidence` : ''}
                  </span>
                  {proj.has_report && (
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: 'var(--color-success)', fontWeight: 600 }}>
                      <FileText size={13} aria-hidden="true" /> Report ready
                    </span>
                  )}
                </div>

                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, marginTop: 'auto' }}>
                  <div style={{ display: 'flex', gap: 4 }}>
                    <Button
                      size="sm"
                      variant="ghost"
                      aria-label={`Edit ${proj.topic}`}
                      onClick={() => openEdit(proj)}
                    >
                      <Edit3 size={14} aria-hidden="true" />
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      aria-label={`Delete ${proj.topic}`}
                      onClick={() => setDeletingProj(proj)}
                    >
                      <Trash2 size={14} aria-hidden="true" />
                    </Button>
                  </div>
                  <Button
                    size="sm"
                    variant="primary"
                    rightIcon={<ArrowRight size={14} />}
                    onClick={() => navigate(`/projects/${proj.id}`)}
                  >
                    Open Workspace
                  </Button>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {/* Rename / Edit Modal */}
      <Modal
        isOpen={Boolean(editingProj)}
        onClose={() => setEditingProj(null)}
        title="Edit Research Project"
        footer={
          <>
            <Button variant="secondary" size="sm" onClick={() => setEditingProj(null)}>
              Cancel
            </Button>
            <Button variant="primary" size="sm" loading={savingEdit} onClick={handleSaveEdit}>
              Save Changes
            </Button>
          </>
        }
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
          {editError && <Alert tone="danger">{editError}</Alert>}
          <Input
            label="Topic"
            value={editTopic}
            onChange={(e) => setEditTopic(e.target.value)}
          />
          <Input
            label="Domain"
            value={editDomain}
            onChange={(e) => setEditDomain(e.target.value)}
          />
          <Textarea
            label="Updated Objective (leave blank to keep existing)"
            rows={3}
            value={editObjective}
            onChange={(e) => setEditObjective(e.target.value)}
          />
        </div>
      </Modal>

      <ConfirmDialog
        isOpen={Boolean(deletingProj)}
        onCancel={() => setDeletingProj(null)}
        onConfirm={() => void handleConfirmDelete()}
        title="Delete research project?"
        message={`This permanently removes "${deletingProj?.topic}" and all persisted screening, evidence, gaps, and draft reports. Projects with active workflows must be paused or cancelled first.`}
        confirmLabel="Delete Project"
        destructive
        loading={deletingBusy}
      />
    </div>
  );
};
