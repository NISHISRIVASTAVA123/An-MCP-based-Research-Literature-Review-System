import { WorkflowRun } from '../types/workflow';

export const WORKFLOW_LOCK_STATUSES = new Set([
  'queued',
  'running',
  'cancelling',
  'paused',
  'paused_budget_limit',
  'waiting_for_approval',
  'waiting_for_human_input',
  'interrupted_by_restart',
]);

export function isWorkflowLockActive(workflow?: WorkflowRun | null): boolean {
  if (!workflow) return false;
  return WORKFLOW_LOCK_STATUSES.has(workflow.status);
}
