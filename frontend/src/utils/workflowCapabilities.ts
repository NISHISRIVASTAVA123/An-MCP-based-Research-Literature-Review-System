import { WorkflowRun } from '../types/workflow';
import { isWorkflowLockActive } from './workflowLocks';

type ReportFinalApprovalReadiness =
  | { runId: string | null; blockedReason?: never }
  | { blockedReason: string; runId?: never };

export function getReportFinalApprovalReadiness(
  runs: WorkflowRun[],
  reportId: string,
): ReportFinalApprovalReadiness {
  const ownsProject = runs.find(isWorkflowLockActive);
  const producedReport = runs.find((run) => run.stages.some(
    (stage) => stage.stage_key === 'generate_report' && stage.output_artifact_ids.includes(reportId),
  ));
  const run = ownsProject ?? producedReport;
  if (!run) return { runId: null };

  if (run.status !== 'waiting_for_approval' || run.worker_owner != null ||
      run.stages.some((stage) => stage.status === 'running')) {
    return {
      blockedReason: ownsProject
        ? 'Waiting for the workflow to reach final approval and release its worker.'
        : 'Workflow-owned reports require workflow final approval. This run is no longer awaiting approval.',
    };
  }

  const generation = run.stages.find((stage) => stage.stage_key === 'generate_report');
  if (!generation || !['completed', 'completed_with_warnings'].includes(generation.status) ||
      generation.output_artifact_ids.length !== 1 || generation.output_artifact_ids[0] !== reportId) {
    return { blockedReason: 'Review the current report produced by this workflow before finalizing.' };
  }

  const finalStage = run.stages.find((stage) => stage.stage_key === 'final_approval_gate');
  const pending = run.checkpoints.filter((checkpoint) =>
    checkpoint.stage_key === 'final_approval_gate' &&
    checkpoint.stage_execution_id === finalStage?.id &&
    checkpoint.status === 'pending_approval',
  );
  if (finalStage?.status !== 'waiting_approval' || pending.length !== 1) {
    return { blockedReason: 'Waiting for the workflow’s pending final approval checkpoint.' };
  }
  return { runId: run.id };
}

export interface WorkflowStateCapabilities {
  status: string;
  isTerminal: boolean;
  isActive: boolean;
  canStartRun: boolean;
  canPause: boolean;
  canResume: boolean;
  canCancel: boolean;
  canApproveCheckpoint: boolean;
  canOpenIntervention: boolean;
  canLaunchFollowUpRun: boolean;
  guidanceTitle?: string;
  guidanceMessage?: string;
  guidanceTone: 'info' | 'warning' | 'danger' | 'success';
}

export const ALL_WORKFLOW_STATUSES = [
  'created',
  'queued',
  'running',
  'pausing',
  'paused',
  'paused_budget_limit',
  'waiting_for_approval',
  'waiting_for_human_input',
  'interrupted_by_restart',
  'failed',
  'cancelled',
  'cancelling',
  'completed',
  'completed_with_warnings',
  'completed_insufficient_evidence',
] as const;

export function getWorkflowCapabilities(workflow?: WorkflowRun | null): WorkflowStateCapabilities {
  const status = (workflow?.status || 'created').toLowerCase();

  const isTerminal =
    status === 'completed' ||
    status === 'completed_with_warnings' ||
    status === 'completed_insufficient_evidence' ||
    status === 'cancelled' ||
    status === 'failed';

  const isActive =
    status === 'queued' ||
    status === 'running' ||
    status === 'pausing' ||
    status === 'cancelling';

  const canStartRun = status === 'created';
  const canPause = status === 'queued' || status === 'running';
  const canResume =
    status === 'paused' ||
    status === 'interrupted_by_restart' ||
    status === 'waiting_for_human_input';
  const canCancel = !isTerminal && status !== 'cancelling';
  const canApproveCheckpoint = status === 'waiting_for_approval';
  const canOpenIntervention =
    status === 'running' ||
    status === 'pausing' ||
    status === 'paused' ||
    status === 'waiting_for_approval' ||
    status === 'waiting_for_human_input';
  const canLaunchFollowUpRun = isTerminal || status === 'paused_budget_limit';

  let guidanceTitle: string | undefined;
  let guidanceMessage: string | undefined;
  let guidanceTone: 'info' | 'warning' | 'danger' | 'success' = 'info';

  switch (status) {
    case 'created':
      guidanceTitle = 'Configured — Not Started';
      guidanceMessage = 'Start the workflow run to execute literature retrieval and downstream MCP stages.';
      break;
    case 'pausing':
      guidanceTitle = 'Safe Pause Requested';
      guidanceMessage =
        'Waiting for the currently executing scientific stage to reach a safe boundary before allowing edits or resume.';
      guidanceTone = 'warning';
      break;
    case 'paused_budget_limit':
      guidanceTitle = 'Paused — Budget Limit Reached';
      guidanceMessage =
        'Completed stages remain safely persisted. Inspect Budget counters or launch a follow-up workflow run with increased caps.';
      guidanceTone = 'warning';
      break;
    case 'interrupted_by_restart':
      guidanceTitle = 'Recoverable Restart Interruption';
      guidanceMessage =
        'The backend server restarted mid-run. Persisted upstream artifacts remain intact; click Resume Run to continue cleanly.';
      guidanceTone = 'warning';
      break;
    case 'waiting_for_human_input':
      guidanceTitle = 'Waiting for Human Correction';
      guidanceMessage =
        'A previous stage or checkpoint rejection requested researcher input. Apply an intervention or resume execution.';
      guidanceTone = 'info';
      break;
    case 'cancelling':
      guidanceTitle = 'Cancellation Requested';
      guidanceMessage = 'Waiting for active worker shutdown; completed stage outputs remain preserved.';
      guidanceTone = 'warning';
      break;
    case 'completed_with_warnings':
      guidanceTitle = 'Completed with Scientific Warnings';
      guidanceMessage =
        'End-to-end execution finished, though validation or retrieval flagged warnings. Review report validation notes and exports.';
      guidanceTone = 'warning';
      break;
    case 'completed_insufficient_evidence':
      guidanceTitle = 'Completed (Insufficient Evidence)';
      guidanceMessage =
        'Pipeline finished transparently without sufficient full-text or cross-study coverage to confirm strong research opportunities.';
      guidanceTone = 'warning';
      break;
    case 'failed':
      guidanceTitle = 'Workflow Execution Failed';
      guidanceMessage =
        workflow?.error_message ||
        'A critical stage failure halted execution. Inspect error logs or launch a new follow-up run.';
      guidanceTone = 'danger';
      break;
    default:
      break;
  }

  return {
    status,
    isTerminal,
    isActive,
    canStartRun,
    canPause,
    canResume,
    canCancel,
    canApproveCheckpoint,
    canOpenIntervention,
    canLaunchFollowUpRun,
    guidanceTitle,
    guidanceMessage,
    guidanceTone,
  };
}
