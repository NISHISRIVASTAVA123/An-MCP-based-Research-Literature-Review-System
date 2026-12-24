import { WorkflowEvent, WorkflowRun } from '../types/workflow';

export type WorkflowOwnershipState = 'locked' | 'unlocked' | 'unknown';

export const WORKFLOW_LOCK_STATUSES = new Set([
  'queued',
  'running',
  'pausing',
  'cancelling',
  'paused',
  'paused_budget_limit',
  'waiting_for_approval',
  'waiting_for_human_input',
  'interrupted_by_restart',
]);

export const WORKFLOW_ACTIVE_STATUSES = new Set([
  'queued',
  'running',
  'pausing',
  'cancelling',
]);

export function isWorkflowLockActive(workflow?: WorkflowRun | null): boolean {
  if (!workflow) return false;
  return WORKFLOW_LOCK_STATUSES.has(workflow.status);
}

export function isWorkflowActiveStatus(status?: string | null): boolean {
  if (!status) return false;
  return WORKFLOW_ACTIVE_STATUSES.has(status);
}

export function getWorkflowOwnershipState(
  workflow: WorkflowRun | null | undefined,
  workflowFetchError?: string | null
): WorkflowOwnershipState {
  if (workflowFetchError && !workflow) return 'unknown';
  if (isWorkflowLockActive(workflow)) return 'locked';
  return 'unlocked';
}

export function isWorkflowMutationBlocked(
  workflow: WorkflowRun | null | undefined,
  workflowFetchError?: string | null
): boolean {
  return getWorkflowOwnershipState(workflow, workflowFetchError) !== 'unlocked';
}

export function isCheckpointPendingStatus(status?: string | null): boolean {
  return status === 'pending_approval' || status === 'pending';
}

export type ArtifactDomainKey =
  | 'global'
  | 'strategy'
  | 'literature'
  | 'screening'
  | 'documents'
  | 'evidence'
  | 'graph'
  | 'synthesis'
  | 'counterevidence'
  | 'claims'
  | 'gaps'
  | 'report';

export type ArtifactVersionMap = Record<ArtifactDomainKey, number>;

export function createInitialArtifactVersions(): ArtifactVersionMap {
  return {
    global: 0,
    strategy: 0,
    literature: 0,
    screening: 0,
    documents: 0,
    evidence: 0,
    graph: 0,
    synthesis: 0,
    counterevidence: 0,
    claims: 0,
    gaps: 0,
    report: 0,
  };
}

const STAGE_TO_DOMAINS: Record<string, ArtifactDomainKey[]> = {
  search_strategy: ['strategy', 'literature'],
  literature_retrieval: ['strategy', 'literature'],
  screening: ['literature', 'screening'],
  pdf_extraction: ['literature', 'documents', 'evidence'],
  screening_and_extraction: ['literature', 'screening', 'documents', 'evidence'],
  evidence_graph: ['evidence', 'graph'],
  literature_synthesis: ['synthesis', 'gaps'],
  counterevidence_retrieval: ['counterevidence', 'literature', 'gaps'],
  claim_verification: ['claims', 'evidence', 'gaps'],
  gap_assessment: ['gaps'],
  coverage_and_gap_assessment: ['gaps'],
  generate_report: ['report'],
  report_generation: ['report'],
  final_approval_gate: ['report'],
};

export function domainsForStageKey(stageKey?: string | null): ArtifactDomainKey[] {
  if (!stageKey) return [];
  return STAGE_TO_DOMAINS[stageKey] || [];
}

const ARTIFACT_MUTATION_EVENT_TYPES = new Set([
  'stage_completed',
  'intervention_applied',
  'intervention_recomputed',
  'checkpoint_approved',
  'checkpoint_rejected',
  'report_finalized',
  'artifact_invalidated',
]);

export function extractImpactedArtifactDomains(event: WorkflowEvent): ArtifactDomainKey[] {
  if (!ARTIFACT_MUTATION_EVENT_TYPES.has(event.event_type)) {
    return [];
  }
  const domains = new Set<ArtifactDomainKey>();
  const stageKey = typeof event.payload?.stage_key === 'string' ? event.payload.stage_key : undefined;
  for (const d of domainsForStageKey(stageKey)) {
    domains.add(d);
  }
  const stageKeys = Array.isArray(event.payload?.affected_stages) ? event.payload.affected_stages : [];
  for (const key of stageKeys) {
    if (typeof key === 'string') {
      for (const d of domainsForStageKey(key)) domains.add(d);
    }
  }
  if (event.event_type === 'report_finalized') {
    domains.add('report');
  }
  if (domains.size === 0) {
    for (const d of Object.keys(STAGE_TO_DOMAINS)) {
      if (event.message.toLowerCase().includes(d.replace(/_/g, ' '))) {
        for (const dom of domainsForStageKey(d)) domains.add(dom);
      }
    }
  }
  if (domains.size === 0) {
    domains.add('literature');
    domains.add('evidence');
    domains.add('gaps');
    domains.add('report');
  }
  return Array.from(domains);
}
