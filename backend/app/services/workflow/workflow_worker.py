"""Single-Worker Persistent Asyncio Workflow Executor (Phase 10)."""

import asyncio
import time
import uuid
from datetime import datetime
from typing import Any, Awaitable, Callable, Dict, Optional
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from backend.app.core.logging import logger
from backend.app.models.base import utc_now
from backend.app.models.workflow import ResearchWorkflowRun, WorkflowStageExecution
from backend.app.services.persistence.database import create_isolated_session
from backend.app.services.persistence.project_mutation import project_mutation
from backend.app.services.workflow.stage_fence import WorkflowLeaseLost, fence_stage_commits, lease_is_current
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.workflow.artifact_lineage import ArtifactLineageService
from backend.app.services.workflow.budget_manager import BudgetExceededError, BudgetManager
from backend.app.services.workflow.checkpoint_manager import CheckpointManager
from backend.app.services.workflow.recovery_manager import RecoveryManager
from backend.app.services.workflow.retry_policy import StageRetryPolicy
from backend.app.services.workflow.workflow_state_machine import resolve_execution_policy


StageHandler = Callable[[Session, str, str, WorkflowStageExecution], Awaitable[Dict[str, Any]]]


class WorkflowWorker:
    """Controlled single-worker coordinator ensuring serialized SQLite write safety and durable resume."""

    def __init__(
        self,
        bind_engine: Optional[Engine] = None,
        retry_base_delay_seconds: float = 0.02,
        clock: Optional[Callable[[], float]] = None,
        now_fn: Optional[Callable[[], datetime]] = None,
    ):
        self.bind_engine = bind_engine
        self.worker_id = f"worker-{uuid.uuid4().hex}"
        self.retry_policy = StageRetryPolicy(base_delay_seconds=retry_base_delay_seconds)
        self._clock = clock or time.perf_counter
        self._now_fn = now_fn or utc_now
        self._tasks: Dict[str, asyncio.Task] = {}
        self._run_locks: Dict[str, asyncio.Lock] = {}

    def _get_lock(self, run_id: str) -> asyncio.Lock:
        if run_id not in self._run_locks:
            self._run_locks[run_id] = asyncio.Lock()
        return self._run_locks[run_id]

    def is_running_in_memory(self, run_id: str) -> bool:
        task = self._tasks.get(run_id)
        return task is not None and not task.done()

    def launch_background(self, run_id: str, stage_handler: StageHandler) -> None:
        """Schedules run execution on the active event loop without double-spawning."""
        if self.is_running_in_memory(run_id):
            logger.info(f"Workflow run {run_id} already active in worker.")
            return
        task = asyncio.create_task(self.execute_run(run_id, stage_handler), name=f"wf-{run_id}")
        self._tasks[run_id] = task

        def _cleanup(done_task: asyncio.Task) -> None:
            self._tasks.pop(run_id, None)
            if not done_task.cancelled():
                exc = done_task.exception()
                if exc:
                    logger.error(f"Background workflow task {run_id} raised unhandled exception: {exc}", exc_info=exc)

        task.add_done_callback(_cleanup)

    async def execute_run(self, run_id: str, stage_handler: StageHandler) -> ResearchWorkflowRun:
        """Executes runnable workflow stages sequentially using short-lived isolated DB sessions."""
        lock = self._get_lock(run_id)
        async with lock:
            if not self._acquire_lease_and_start(run_id):
                sess = create_isolated_session(bind_engine=self.bind_engine)
                try:
                    existing = WorkflowRepository(sess).get_run(run_id)
                    if not existing:
                        raise ValueError(f"Workflow run '{run_id}' not found.")
                    return existing
                finally:
                    sess.close()

            try:
                while True:
                    next_stage_info = self._prepare_next_stage(run_id)
                    action = next_stage_info["action"]
                    if action == "stop":
                        break

                    stage_id: str = next_stage_info["stage_id"]
                    stage_key: str = next_stage_info["stage_key"]
                    request_id: str = next_stage_info["request_id"]
                    gate_after_stages: set[str] = next_stage_info["gate_after_stages"]

                    started_ms = self._clock()
                    result: Optional[Dict[str, Any]] = None
                    last_err: Optional[Exception] = None
                    timeout_exceeded_seconds: Optional[float] = None

                    # Query configured retry budget and remaining runtime headroom (pre-stage check already ran in _prepare_next_stage)
                    b_sess = create_isolated_session(bind_engine=self.bind_engine)
                    runtime_cap = 1800.0
                    committed_before_s = 0.0
                    remaining_runtime_s = 1800.0
                    try:
                        bmgr = BudgetManager(b_sess, now_fn=self._now_fn)
                        b_pol = WorkflowRepository(b_sess, now_fn=self._now_fn).get_budget_policy(run_id)
                        max_retries = int(b_pol.max_stage_retries) if b_pol else 2
                        if b_pol:
                            runtime_cap = float(b_pol.max_total_runtime_seconds)
                            committed_before_s = float(b_pol.committed_active_runtime_seconds or 0.0)
                            elapsed_now = bmgr.compute_active_runtime_seconds(run_id)
                            remaining_runtime_s = max(0.0, runtime_cap - elapsed_now)
                    finally:
                        b_sess.close()

                    for retry_idx in range(max_retries + 1):
                        spent_in_loop_s = max(0.0, self._clock() - started_ms)
                        attempt_remaining_s = remaining_runtime_s - spent_in_loop_s
                        if attempt_remaining_s <= 0.0:
                            last_err = BudgetExceededError(
                                "total_runtime_seconds", runtime_cap, round(committed_before_s + spent_in_loop_s, 2)
                            )
                            break

                        unit_sess = create_isolated_session(bind_engine=self.bind_engine)
                        try:
                            repo = WorkflowRepository(unit_sess)
                            run_obj = repo.get_run(run_id)
                            stage_obj = unit_sess.get(WorkflowStageExecution, stage_id)
                            if stage_obj is None or run_obj is None:
                                raise ValueError(f"Stage '{stage_id}' missing during execution.")
                            fence_stage_commits(
                                unit_sess, run_id, stage_id, self.worker_id,
                                next_stage_info["stage_attempt"] + retry_idx,
                            )

                            # Reconcile if crash happened right after domain persistence before checkpoint commit
                            reconciled = (
                                RecoveryManager(unit_sess).reconcile_stage_if_already_persisted(run_obj, stage_obj)
                                if retry_idx == 0 and stage_obj.attempt_count > 1
                                else None
                            )
                            if reconciled is not None:
                                result = reconciled
                            else:
                                stage_task = asyncio.create_task(
                                    stage_handler(unit_sess, request_id, run_id, stage_obj)
                                )
                                done, _ = await asyncio.wait({stage_task}, timeout=max(0.001, attempt_remaining_s))
                                if stage_task not in done:
                                    stage_task.cancel()
                                    try:
                                        await stage_task
                                    except BaseException:
                                        pass
                                    unit_sess.rollback()
                                    spent_after = max(0.0, self._clock() - started_ms)
                                    timeout_exceeded_seconds = max(spent_after, remaining_runtime_s)
                                    raise BudgetExceededError(
                                        "total_runtime_seconds",
                                        runtime_cap,
                                        round(committed_before_s + timeout_exceeded_seconds, 2),
                                    )
                                result = stage_task.result()
                            last_err = None
                            break
                        except BudgetExceededError as bex:
                            unit_sess.rollback()
                            last_err = bex
                            break
                        except WorkflowLeaseLost:
                            unit_sess.rollback()
                            return self._read_run(run_id)
                        except Exception as exc:
                            unit_sess.rollback()
                            last_err = exc
                            if self.retry_policy.is_transient_error(exc) and retry_idx < max_retries:
                                delay = self.retry_policy.compute_delay(retry_idx)
                                spent_now_s = max(0.0, self._clock() - started_ms)
                                if delay > max(0.0, remaining_runtime_s - spent_now_s):
                                    last_err = BudgetExceededError(
                                        "total_runtime_seconds",
                                        runtime_cap,
                                        round(committed_before_s + spent_now_s + delay, 2),
                                    )
                                    break
                                if delay > 0:
                                    await asyncio.sleep(delay)
                                self._record_stage_retry(run_id, stage_id, stage_key, retry_idx + 1, str(exc), delay)
                                continue
                            break
                        finally:
                            unit_sess.close()

                    elapsed_ms = max(0.0, (self._clock() - started_ms) * 1000.0)
                    if timeout_exceeded_seconds is not None:
                        elapsed_ms = max(elapsed_ms, timeout_exceeded_seconds * 1000.0)
                    if isinstance(last_err, BudgetExceededError):
                        self._pause_for_budget(run_id, stage_id, stage_key, str(last_err), elapsed_ms)
                        break
                    if last_err is not None:
                        self._handle_stage_failure(
                            run_id,
                            stage_id,
                            stage_key,
                            str(last_err),
                            elapsed_ms,
                            expected_attempt=next_stage_info["stage_attempt"],
                        )
                        break

                    should_continue = self._complete_stage_and_maybe_gate(
                        run_id=run_id,
                        stage_id=stage_id,
                        stage_key=stage_key,
                        result=result or {},
                        duration_ms=elapsed_ms,
                        gate_after_stages=gate_after_stages,
                        expected_attempt=next_stage_info["stage_attempt"],
                    )
                    if not should_continue:
                        break
            finally:
                self._release_lease(run_id)

            final_sess = create_isolated_session(bind_engine=self.bind_engine)
            try:
                run = WorkflowRepository(final_sess).get_run(run_id)
                assert run is not None
                final_sess.expunge_all()
                return run
            finally:
                final_sess.close()

    def _read_run(self, run_id: str) -> ResearchWorkflowRun:
        with create_isolated_session(bind_engine=self.bind_engine) as db:
            return db.get(ResearchWorkflowRun, run_id)

    def _acquire_lease_and_start(self, run_id: str) -> bool:
        with (
            create_isolated_session(bind_engine=self.bind_engine) as db,
            project_mutation(db, run_id=run_id) as sess,
        ):
            repo = WorkflowRepository(sess, now_fn=self._now_fn)
            run = repo.get_run(run_id)
            if not run:
                return False
            if run.status not in ("queued", "running"):
                return False
            interrupted = run.status == "running" and not self._owns_lease(run)
            prior_lease_exp = run.worker_lease_expires_at
            if not repo.acquire_worker_lease(run_id, self.worker_id):
                return False
            if interrupted:
                repo.recover_running_stages_runtime(run, self._now_fn(), lease_bound=prior_lease_exp)
                repo.append_event(
                    run_id, "run_recovered", "Recovered an interrupted stage after the previous worker lease expired."
                )
            if run.status != "running":
                repo.transition_run_status(run_id, "running")
                repo.append_event(
                    workflow_run_id=run_id,
                    event_type="run_started",
                    message=f"Workflow worker started execution (mode={run.execution_mode}, policy={run.approval_policy}).",
                )
            return True

    def _prepare_next_stage(self, run_id: str) -> Dict[str, Any]:
        with (
            create_isolated_session(bind_engine=self.bind_engine) as db,
            project_mutation(db, run_id=run_id) as sess,
        ):
            repo = WorkflowRepository(sess, now_fn=self._now_fn)
            run = repo.get_run(run_id)
            if not self._owns_lease(run):
                return {"action": "stop"}

            if run.status == "cancelling":
                repo.transition_run_status(run_id, "cancelled")
                repo.append_event(run_id, "run_cancelled", "Workflow run cancelled cleanly at stage boundary.")
                return {"action": "stop"}

            if run.status == "pausing":
                repo.transition_run_status(run_id, "paused")
                repo.append_event(
                    run_id,
                    "run_paused",
                    "Workflow paused safely before scheduling next stage.",
                    severity="warning",
                )
                return {"action": "stop"}

            if run.status != "running":
                return {"action": "stop"}

            repo.renew_worker_lease(run_id, self.worker_id)

            # Check budget limit before mutating any stage state into running
            try:
                if repo.get_budget_policy(run_id):
                    BudgetManager(sess, now_fn=self._now_fn).check_runtime_within_budget(run_id)
            except BudgetExceededError as bex:
                cur_key = run.current_stage_key or "workflow_boundary"
                repo.create_checkpoint(
                    workflow_run_id=run_id,
                    stage_key=cur_key,
                    checkpoint_type="crash_safe_checkpoint",
                    status="saved",
                    state_snapshot={"reason": "budget_limit", "message": str(bex)},
                )
                repo.transition_run_status(
                    run_id,
                    "paused_budget_limit",
                    current_stage_key=cur_key,
                    error_message=str(bex),
                )
                repo.append_event(
                    run_id,
                    "budget_exceeded",
                    f"Workflow paused at '{cur_key}': {bex}",
                    severity="warning",
                    payload={"stage_key": cur_key, "budget_message": str(bex)},
                )
                return {"action": "stop"}

            _, _, gate_after_stages = resolve_execution_policy(
                execution_mode=run.execution_mode,
                approval_policy=run.approval_policy,
                custom_checkpoint_overrides=run.checkpoint_policies,
            )

            stages = repo.get_stages(run_id)
            completed_keys = {
                s.stage_key for s in stages if s.status in ("completed", "completed_with_warnings", "skipped")
            }

            next_stage: Optional[WorkflowStageExecution] = None
            for st in stages:
                if st.status in ("pending", "stale"):
                    deps = set(st.depends_on or [])
                    if deps.issubset(completed_keys):
                        next_stage = st
                        break

            if next_stage is None:
                # Only ApprovalManager may complete a run. Even a legacy
                # "approved" checkpoint is not proof of report finalization.
                if repo.get_pending_checkpoints(run_id):
                    repo.transition_run_status(run_id, "waiting_for_approval")
                else:
                    repo.transition_run_status(run_id, "failed", error_message="No runnable workflow stage.")
                return {"action": "stop"}

            # The gate is never executed by the scientific worker.
            if next_stage.stage_key == "final_approval_gate":
                repo.update_stage_status(next_stage.id, "waiting_approval")
                cp = repo.create_checkpoint(
                    workflow_run_id=run_id,
                    stage_execution_id=next_stage.id,
                    stage_key=next_stage.stage_key,
                    checkpoint_type="approval_gate",
                    status="pending_approval",
                    state_snapshot={"awaiting": "human_final_approval"},
                )
                repo.transition_run_status(run_id, "waiting_for_approval", current_stage_key=next_stage.stage_key)
                repo.append_event(
                    run_id,
                    "approval_requested",
                    "Human final approval required before report finalization.",
                    stage_execution_id=next_stage.id,
                    payload={"checkpoint_id": cp.id, "stage_key": next_stage.stage_key},
                )
                return {"action": "stop"}

            repo.update_stage_status(next_stage.id, "running", increment_attempt=True)
            run.current_stage_key = next_stage.stage_key
            run.active_step_id = next_stage.id
            sess.commit()
            repo.append_event(
                run_id,
                "stage_started",
                f"Started stage '{next_stage.display_name}' ({next_stage.stage_key}).",
                stage_execution_id=next_stage.id,
                payload={"stage_key": next_stage.stage_key, "phase_number": next_stage.phase_number},
            )

            return {
                "action": "run_stage",
                "stage_id": next_stage.id,
                "stage_attempt": next_stage.attempt_count,
                "stage_key": next_stage.stage_key,
                "request_id": run.research_request_id,
                "gate_after_stages": gate_after_stages,
            }
    def _complete_stage_and_maybe_gate(
        self,
        run_id: str,
        stage_id: str,
        stage_key: str,
        result: Dict[str, Any],
        duration_ms: float,
        gate_after_stages: set[str],
        *,
        expected_attempt: Optional[int] = None,
    ) -> bool:
        with (
            create_isolated_session(bind_engine=self.bind_engine) as db,
            project_mutation(db, run_id=run_id) as sess,
        ):
            repo = WorkflowRepository(sess, now_fn=self._now_fn)
            run = repo.get_run(run_id)
            if not run:
                return False

            # Worker lease fencing: stale worker must never overwrite outputs or runtime after losing ownership
            if not self._owns_lease(run):
                logger.warning(
                    f"Fenced stale worker '{self.worker_id}' on run '{run_id}' (owner is '{run.worker_owner}')."
                )
                return False

            stage_obj = sess.get(WorkflowStageExecution, stage_id)
            if stage_obj is None:
                return False
            if expected_attempt is not None and int(stage_obj.attempt_count or 0) < int(expected_attempt):
                return False

            attempt_marker = max(1, int(stage_obj.attempt_count or 0))
            already_recorded_attempt = int(stage_obj.last_recorded_runtime_attempt or 0) >= attempt_marker
            if already_recorded_attempt and stage_obj.status in ("completed", "completed_with_warnings", "skipped"):
                logger.info(
                    f"Ignoring duplicate completion for stage '{stage_key}' attempt {attempt_marker}."
                )
                return False

            warnings = list(result.get("warnings") or [])
            artifact_ids = list(result.get("artifact_ids") or [])
            summary = dict(result.get("summary") or {})
            stage_status = str(result.get("stage_status") or ("completed_with_warnings" if warnings else "completed"))
            input_hash = result.get("input_snapshot_hash")

            repo.update_stage_status(
                stage_id,
                stage_status,
                output_artifact_ids=artifact_ids,
                output_summary=summary,
                warnings=warnings,
                duration_ms=duration_ms,
                input_snapshot_hash=input_hash,
            )
            bmgr = BudgetManager(sess, now_fn=self._now_fn)
            if repo.get_budget_policy(run_id) and not already_recorded_attempt:
                bmgr.record_stage_runtime(run_id, duration_ms / 1000.0, commit=False)
                sess.commit()

            # Check if budget pause or cancellation occurred concurrently during the stage
            sess.refresh(run)
            if run.status == "cancelling":
                repo.transition_run_status(run_id, "cancelled")
                repo.append_event(run_id, "run_cancelled", f"Cancelled after stage '{stage_key}'.", stage_execution_id=stage_id)
                return False

            if result.get("pause_reason") == "budget_limit":
                repo.create_checkpoint(
                    workflow_run_id=run_id,
                    stage_execution_id=stage_id,
                    stage_key=stage_key,
                    checkpoint_type="crash_safe_checkpoint",
                    status="saved",
                    state_snapshot={"reason": "budget_limit", "summary": summary},
                )
                repo.transition_run_status(
                    run_id,
                    "paused_budget_limit",
                    current_stage_key=stage_key,
                    error_message=summary.get("budget_message", "Execution budget limit reached."),
                )
                repo.append_event(
                    run_id,
                    "budget_exceeded",
                    f"Workflow paused at '{stage_key}' due to execution budget limit.",
                    severity="warning",
                    stage_execution_id=stage_id,
                    payload=summary,
                )
                return False

            # Save boundary checkpoint cleanly (enforce post-stage runtime cap BEFORE issuing pending approval)
            needs_approval = stage_key in gate_after_stages and stage_key not in (
                "generate_report",
                "final_approval_gate",
            )
            stage_obj = sess.get(WorkflowStageExecution, stage_id)
            lineage_recs = (
                ArtifactLineageService(sess).record_stage_outputs(
                    workflow_run_id=run_id,
                    research_request_id=run.research_request_id,
                    stage=stage_obj,
                    artifact_ids=artifact_ids,
                    input_hash=input_hash,
                )
                if stage_obj is not None
                else []
            )
            art_versions = {r.artifact_id: r.version for r in lineage_recs}

            runtime_exceeded_exc: Optional[BudgetExceededError] = None
            if repo.get_budget_policy(run_id):
                try:
                    bmgr.check_runtime_within_budget(run_id)
                except BudgetExceededError as bex:
                    runtime_exceeded_exc = bex

            if runtime_exceeded_exc is not None:
                CheckpointManager(sess).save_stage_checkpoint(
                    workflow_run_id=run_id,
                    stage_execution_id=stage_id,
                    stage_key=stage_key,
                    stage_status=stage_status,
                    summary={**summary, "reason": "budget_limit", "budget_message": str(runtime_exceeded_exc)},
                    artifact_versions=art_versions,
                    needs_approval=False,
                )
                repo.transition_run_status(
                    run_id,
                    "paused_budget_limit",
                    current_stage_key=stage_key,
                    error_message=str(runtime_exceeded_exc),
                )
                repo.append_event(
                    run_id,
                    "budget_exceeded",
                    f"Workflow paused after '{stage_key}': {runtime_exceeded_exc}",
                    severity="warning",
                    stage_execution_id=stage_id,
                    payload={"stage_key": stage_key, "budget_message": str(runtime_exceeded_exc)},
                )
                return False

            cp = CheckpointManager(sess).save_stage_checkpoint(
                workflow_run_id=run_id,
                stage_execution_id=stage_id,
                stage_key=stage_key,
                stage_status=stage_status,
                summary=summary,
                artifact_versions=art_versions,
                needs_approval=needs_approval,
            )
            repo.append_event(
                run_id,
                "stage_completed",
                f"Completed stage '{stage_key}' ({stage_status}) in {duration_ms:.1f}ms.",
                severity="warning" if warnings else "info",
                stage_execution_id=stage_id,
                payload={"stage_key": stage_key, "checkpoint_id": cp.id, "warnings": warnings},
            )

            if run.status == "pausing":
                repo.transition_run_status(run_id, "paused", current_stage_key=stage_key)
                repo.append_event(
                    run_id,
                    "run_paused",
                    f"Workflow safely paused at execution boundary after completing '{stage_key}'.",
                    severity="warning",
                    stage_execution_id=stage_id,
                )
                return False

            if run.status == "paused":
                return False

            if needs_approval and stage_key not in ("generate_report", "final_approval_gate"):
                repo.transition_run_status(run_id, "waiting_for_approval", current_stage_key=stage_key)
                repo.append_event(
                    run_id,
                    "approval_requested",
                    f"Approval gate reached after stage '{stage_key}'.",
                    stage_execution_id=stage_id,
                    payload={"checkpoint_id": cp.id, "stage_key": stage_key},
                )
                return False

            return True

    def _record_stage_retry(
        self,
        run_id: str,
        stage_id: str,
        stage_key: str,
        attempt: int,
        error_message: str,
        delay_seconds: float,
    ) -> None:
        with (
            create_isolated_session(bind_engine=self.bind_engine) as db,
            project_mutation(db, run_id=run_id) as sess,
        ):
            repo = WorkflowRepository(sess, now_fn=self._now_fn)
            if not self._owns_lease(repo.get_run(run_id)):
                return
            st = sess.get(WorkflowStageExecution, stage_id)
            if st:
                st.attempt_count += 1
                sess.commit()
            repo.append_event(
                run_id,
                "stage_retried",
                f"Retrying stage '{stage_key}' (attempt {attempt}) after transient error: {error_message}",
                severity="warning",
                stage_execution_id=stage_id,
                payload={"stage_key": stage_key, "attempt": attempt, "delay_seconds": round(delay_seconds, 3)},
            )

    def _pause_for_budget(
        self,
        run_id: str,
        stage_id: str,
        stage_key: str,
        budget_message: str,
        duration_ms: float,
    ) -> None:
        with (
            create_isolated_session(bind_engine=self.bind_engine) as db,
            project_mutation(db, run_id=run_id) as sess,
        ):
            repo = WorkflowRepository(sess, now_fn=self._now_fn)
            if not self._owns_lease(repo.get_run(run_id)):
                return
            st_b = sess.get(WorkflowStageExecution, stage_id)
            can_rec_b = st_b is not None and int(st_b.last_recorded_runtime_attempt or 0) < max(1, int(st_b.attempt_count or 0))
            repo.update_stage_status(
                stage_id,
                "pending",
                warnings=[budget_message],
                duration_ms=duration_ms,
            )
            if repo.get_budget_policy(run_id):
                bmgr = BudgetManager(sess, now_fn=self._now_fn)
                if duration_ms > 0.0 and can_rec_b:
                    bmgr.record_stage_runtime(run_id, duration_ms / 1000.0, commit=False)
                else:
                    try:
                        bmgr.check_runtime_within_budget(run_id)
                    except BudgetExceededError:
                        pass
                sess.commit()
            repo.create_checkpoint(
                workflow_run_id=run_id,
                stage_execution_id=stage_id,
                stage_key=stage_key,
                checkpoint_type="crash_safe_checkpoint",
                status="saved",
                state_snapshot={"reason": "budget_limit", "message": budget_message},
            )
            repo.transition_run_status(
                run_id,
                "paused_budget_limit",
                current_stage_key=stage_key,
                error_message=budget_message,
            )
            repo.append_event(
                run_id,
                "budget_exceeded",
                f"Workflow paused at '{stage_key}': {budget_message}",
                severity="warning",
                stage_execution_id=stage_id,
                payload={"stage_key": stage_key, "budget_message": budget_message},
            )

    def _handle_stage_failure(
        self,
        run_id: str,
        stage_id: str,
        stage_key: str,
        error_message: str,
        duration_ms: float,
        *,
        expected_attempt: Optional[int] = None,
    ) -> None:
        with (
            create_isolated_session(bind_engine=self.bind_engine) as db,
            project_mutation(db, run_id=run_id) as sess,
        ):
            repo = WorkflowRepository(sess, now_fn=self._now_fn)
            run = repo.get_run(run_id)
            if not self._owns_lease(run):
                return
            st_f = sess.get(WorkflowStageExecution, stage_id)
            if st_f is None or (expected_attempt is not None and int(st_f.attempt_count or 0) < int(expected_attempt)):
                return
            can_rec_f = int(st_f.last_recorded_runtime_attempt or 0) < max(1, int(st_f.attempt_count or 0))
            repo.update_stage_status(
                stage_id,
                "failed",
                error_message=error_message,
                duration_ms=duration_ms,
            )
            if repo.get_budget_policy(run_id) and duration_ms > 0.0 and can_rec_f:
                BudgetManager(sess, now_fn=self._now_fn).record_stage_runtime(
                    run_id, duration_ms / 1000.0, commit=False
                )
                sess.commit()
            if run and run.status == "cancelling":
                repo.transition_run_status(run_id, "cancelled", current_stage_key=stage_key, error_message=error_message)
                repo.append_event(run_id, "run_cancelled", "Cancelled during failing stage.", stage_execution_id=stage_id)
            elif run:
                repo.transition_run_status(
                    run_id,
                    "failed",
                    current_stage_key=stage_key,
                    error_message=error_message,
                    error_details={"failed_stage_key": stage_key},
                )
                repo.append_event(
                    run_id,
                    "stage_failed",
                    f"Stage '{stage_key}' failed: {error_message}",
                    severity="error",
                    stage_execution_id=stage_id,
                    payload={"stage_key": stage_key, "error": error_message},
                )

    def _owns_lease(self, run: Optional[ResearchWorkflowRun]) -> bool:
        return run is not None and lease_is_current(run, self.worker_id)

    def _release_lease(self, run_id: str) -> None:
        sess = create_isolated_session(bind_engine=self.bind_engine)
        try:
            WorkflowRepository(sess).release_worker_lease(run_id, self.worker_id)
        finally:
            sess.close()
