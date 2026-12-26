"""Repository for Phase 10 Persistent Workflow Runs, Stages, Checkpoints, Events, Budgets & Traces."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import desc, func, select, update
from sqlalchemy.orm import Session

from backend.app.models.base import utc_now
from backend.app.models.workflow import (
    ArtifactLineageRecord,
    HumanIntervention,
    McpInvocationTrace,
    ResearchWorkflowRun,
    WorkflowCheckpoint,
    WorkflowEvent,
    WorkflowStageExecution,
)
from backend.app.models.workflow_budget import WorkflowBudgetPolicy, WorkflowBudgetReservation
from backend.app.services.workflow.workflow_state_machine import (
    RUN_ACTIVE_STATES,
    RUN_LOCK_STATES,
    WORKFLOW_STAGES,
    validate_run_transition,
)


class WorkflowRepository:
    """Handles persistence and concurrency-safe lease operations for Phase 10 workflows."""

    def __init__(self, db: Session, now_fn: Any = None):
        self.db = db
        self._now_fn = now_fn or utc_now

    # ==========================================
    # Workflow Runs & Single-Active-Run Lock
    # ==========================================

    def get_run(self, run_id: str) -> Optional[ResearchWorkflowRun]:
        return self.db.get(ResearchWorkflowRun, run_id)

    def list_runs_for_request(self, research_request_id: str) -> List[ResearchWorkflowRun]:
        stmt = (
            select(ResearchWorkflowRun)
            .where(ResearchWorkflowRun.research_request_id == research_request_id)
            .order_by(desc(ResearchWorkflowRun.run_number), desc(ResearchWorkflowRun.created_at))
        )
        return list(self.db.scalars(stmt).all())

    def get_latest_run_for_request(self, research_request_id: str) -> Optional[ResearchWorkflowRun]:
        stmt = (
            select(ResearchWorkflowRun)
            .where(ResearchWorkflowRun.research_request_id == research_request_id)
            .order_by(desc(ResearchWorkflowRun.run_number), desc(ResearchWorkflowRun.created_at))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def get_active_run_for_request(self, research_request_id: str) -> Optional[ResearchWorkflowRun]:
        stmt = (
            select(ResearchWorkflowRun)
            .where(
                ResearchWorkflowRun.research_request_id == research_request_id,
                ResearchWorkflowRun.status.in_(list(RUN_ACTIVE_STATES)),
            )
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def get_blocking_run_for_request(self, research_request_id: str) -> Optional[ResearchWorkflowRun]:
        """Returns any active, paused, waiting, or restart-interrupted workflow owning `research_request_id`."""
        stmt = (
            select(ResearchWorkflowRun)
            .where(
                ResearchWorkflowRun.research_request_id == research_request_id,
                ResearchWorkflowRun.status.in_(list(RUN_LOCK_STATES)),
            )
            .order_by(desc(ResearchWorkflowRun.run_number))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def create_run(
        self,
        research_request_id: str,
        execution_mode: str,
        approval_policy: str,
        checkpoint_policies: Dict[str, Any],
        configuration_snapshot: Dict[str, Any],
        budget_config: Optional[Dict[str, Any]] = None,
    ) -> ResearchWorkflowRun:
        existing_max = self.db.execute(
            select(func.max(ResearchWorkflowRun.run_number)).where(
                ResearchWorkflowRun.research_request_id == research_request_id
            )
        ).scalar()
        next_num = int(existing_max or 0) + 1

        run = ResearchWorkflowRun(
            research_request_id=research_request_id,
            run_number=next_num,
            execution_mode=execution_mode,
            approval_policy=approval_policy,
            status="created",
            checkpoint_policies=checkpoint_policies or {},
            configuration_snapshot=configuration_snapshot or {},
        )
        self.db.add(run)
        self.db.flush()

        for stage_def in WORKFLOW_STAGES:
            stage = WorkflowStageExecution(
                workflow_run_id=run.id,
                stage_key=str(stage_def["stage_key"]),
                phase_number=int(stage_def["phase_number"]),
                display_name=str(stage_def["display_name"]),
                status="pending",
                execution_order=int(stage_def["execution_order"]),
                depends_on=list(stage_def["depends_on"]),
            )
            self.db.add(stage)

        bcfg = budget_config or {}
        budget = WorkflowBudgetPolicy(
            workflow_run_id=run.id,
            authorize_llm=bool(bcfg.get("authorize_llm", False)),
            max_llm_calls=int(bcfg.get("max_llm_calls", 0)),
            max_llm_tokens=int(bcfg.get("max_llm_tokens", 0)),
            max_estimated_cost_usd=float(bcfg.get("max_estimated_cost_usd", 0.0)),
            max_provider_queries=int(bcfg.get("max_provider_queries", 200)),
            max_provider_http_attempts=(
                int(bcfg["max_provider_http_attempts"])
                if bcfg.get("max_provider_http_attempts") is not None
                else None
            ),
            max_pdf_http_attempts=(
                int(bcfg["max_pdf_http_attempts"])
                if bcfg.get("max_pdf_http_attempts") is not None
                else None
            ),
            max_stage_retries=int(bcfg.get("max_stage_retries", 2)),
            max_total_runtime_seconds=int(bcfg.get("max_total_runtime_seconds", 1800)),
        )
        self.db.add(budget)
        self.db.commit()
        self.db.refresh(run)
        return run

    def transition_run_status(
        self,
        run_id: str,
        target_status: str,
        current_stage_key: Optional[str] = None,
        error_message: Optional[str] = None,
        error_details: Optional[Dict[str, Any]] = None,
    ) -> ResearchWorkflowRun:
        run = self.get_run(run_id)
        if not run:
            raise ValueError(f"Workflow run '{run_id}' not found.")
        validate_run_transition(run.status, target_status)
        now = self._now_fn()
        run.status = target_status
        if current_stage_key is not None:
            run.current_stage_key = current_stage_key
        if target_status == "running" and run.started_at is None:
            run.started_at = now
        if target_status in ("paused", "paused_budget_limit"):
            run.paused_at = now
        if target_status == "cancelled":
            run.cancelled_at = now
            run.worker_owner = None
            run.worker_lease_expires_at = None
        if target_status in ("completed", "completed_with_warnings", "completed_insufficient_evidence"):
            run.completed_at = now
            run.worker_owner = None
            run.worker_lease_expires_at = None
        if error_message is not None:
            run.error_message = error_message
        if error_details is not None:
            run.error_details = error_details
        run.updated_at = now
        self.db.commit()
        self.db.refresh(run)
        return run

    # ==========================================
    # Worker Lease Locking & Restart Recovery
    # ==========================================

    def acquire_worker_lease(
        self,
        run_id: str,
        worker_owner: str,
        lease_seconds: int = 120,
    ) -> bool:
        now = self._now_fn()
        expires = now + timedelta(seconds=lease_seconds)
        result = self.db.execute(
            update(ResearchWorkflowRun)
            .where(
                ResearchWorkflowRun.id == run_id,
                (
                    ResearchWorkflowRun.worker_owner.is_(None)
                    | (ResearchWorkflowRun.worker_owner == worker_owner)
                    | (ResearchWorkflowRun.worker_lease_expires_at < now)
                ),
            )
            .values(
                worker_owner=worker_owner,
                worker_lease_expires_at=expires,
                updated_at=now,
            )
            .execution_options(synchronize_session="fetch")
        )
        self.db.commit()
        return (result.rowcount or 0) > 0

    def renew_worker_lease(self, run_id: str, worker_owner: str, lease_seconds: int = 120) -> None:
        now = self._now_fn()
        self.db.execute(
            update(ResearchWorkflowRun)
            .where(
                ResearchWorkflowRun.id == run_id,
                ResearchWorkflowRun.worker_owner == worker_owner,
            )
            .values(
                worker_lease_expires_at=now + timedelta(seconds=lease_seconds),
                updated_at=now,
            )
        )
        self.db.commit()

    def release_worker_lease(self, run_id: str, worker_owner: Optional[str] = None) -> None:
        now = self._now_fn()
        stmt = update(ResearchWorkflowRun).where(ResearchWorkflowRun.id == run_id)
        if worker_owner is not None:
            stmt = stmt.where(ResearchWorkflowRun.worker_owner == worker_owner)
        self.db.execute(
            stmt.values(
                worker_owner=None,
                worker_lease_expires_at=None,
                updated_at=now,
            )
        )
        self.db.commit()

    def mark_interrupted_runs_on_startup(self) -> List[str]:
        """Detects active/running runs left behind by process termination and marks them cleanly."""
        stmt = select(ResearchWorkflowRun).where(
            ResearchWorkflowRun.status.in_(["queued", "running", "pausing", "cancelling"])
        )
        interrupted_ids: List[str] = []
        now = self._now_fn()
        for run in self.db.scalars(stmt).all():
            prior_status = run.status
            self.recover_running_stages_runtime(run, now)
            if prior_status == "cancelling":
                run.status = "cancelled"
                run.cancelled_at = now
            else:
                run.status = "interrupted_by_restart"
                run.recovery_attempt_count += 1
            run.worker_owner = None
            run.worker_lease_expires_at = None
            run.updated_at = now

            self.append_event(
                workflow_run_id=run.id,
                event_type="run_recovered",
                severity="warning",
                message=(
                    f"Recovered workflow run from unexpected restart (previous status: {prior_status}). "
                    "Completed checkpoints preserved; ready to resume."
                ),
                payload={"previous_status": prior_status, "new_status": run.status},
                commit=False,
            )
            interrupted_ids.append(run.id)

        if interrupted_ids:
            self.db.commit()
        return interrupted_ids

    # ==========================================
    # Stage Execution Helpers
    # ==========================================

    def recover_running_stages_runtime(
        self,
        run: ResearchWorkflowRun,
        now: Optional[datetime] = None,
        *,
        lease_bound: Optional[datetime] = None,
    ) -> None:
        """Captures bounded pre-recovery active runtime once per attempt without charging downtime."""
        cur = now or self._now_fn()
        now_utc = cur if cur.tzinfo else cur.replace(tzinfo=timezone.utc)
        raw_lease = lease_bound if lease_bound is not None else run.worker_lease_expires_at
        for st in run.stages:
            if st.status != "running":
                continue
            attempt_marker = max(1, int(st.attempt_count or 0))
            if st.started_at is not None and int(st.last_recorded_runtime_attempt or 0) < attempt_marker:
                st_start = st.started_at if st.started_at.tzinfo else st.started_at.replace(tzinfo=timezone.utc)
                if raw_lease is not None:
                    lease_exp = (
                        raw_lease
                        if raw_lease.tzinfo
                        else raw_lease.replace(tzinfo=timezone.utc)
                    )
                    bound = min(now_utc, lease_exp)
                else:
                    bound = now_utc
                active_ms = round(max(0.0, (bound - st_start).total_seconds() * 1000.0), 2)
                st.last_recorded_runtime_attempt = attempt_marker
                if active_ms > 0.0:
                    st.duration_ms = active_ms
                    st.cumulative_duration_ms = round(float(st.cumulative_duration_ms or 0.0) + active_ms, 2)
                    if run.budget_policy is not None:
                        prev_committed = float(run.budget_policy.committed_active_runtime_seconds or 0.0)
                        new_committed = round(prev_committed + (active_ms / 1000.0), 4)
                        run.budget_policy.committed_active_runtime_seconds = new_committed
                        run.budget_policy.elapsed_runtime_seconds = round(
                            max(float(run.budget_policy.elapsed_runtime_seconds or 0.0), new_committed), 2
                        )
                summary = dict(st.output_summary or {})
                summary.setdefault("_reconcile_since", st.started_at.isoformat())
                st.output_summary = summary
            st.status = "pending"
            st.updated_at = cur

    def get_stages(self, run_id: str) -> List[WorkflowStageExecution]:
        stmt = (
            select(WorkflowStageExecution)
            .where(WorkflowStageExecution.workflow_run_id == run_id)
            .order_by(WorkflowStageExecution.execution_order.asc())
        )
        return list(self.db.scalars(stmt).all())

    def get_stage(self, run_id: str, stage_key: str) -> Optional[WorkflowStageExecution]:
        stmt = (
            select(WorkflowStageExecution)
            .where(
                WorkflowStageExecution.workflow_run_id == run_id,
                WorkflowStageExecution.stage_key == stage_key,
            )
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def update_stage_status(
        self,
        stage_id: str,
        status: str,
        output_artifact_ids: Optional[List[str]] = None,
        output_summary: Optional[Dict[str, Any]] = None,
        warnings: Optional[List[str]] = None,
        error_message: Optional[str] = None,
        duration_ms: Optional[float] = None,
        input_snapshot_hash: Optional[str] = None,
        increment_attempt: bool = False,
    ) -> WorkflowStageExecution:
        st = self.db.get(WorkflowStageExecution, stage_id)
        if not st:
            raise ValueError(f"WorkflowStageExecution '{stage_id}' not found.")
        now = self._now_fn()
        st.status = status
        if increment_attempt:
            st.attempt_count += 1
        if status == "running" and st.started_at is None:
            st.started_at = now
        elif status == "running" and isinstance(st.output_summary, dict) and "_reconcile_since" in st.output_summary:
            # Fresh resumed attempt starts its own live-runtime clock while _reconcile_since stays available until completion
            st.started_at = now
        if status == "running":
            st.error_message = None
        if status in ("pending", "stale"):
            if not (isinstance(st.output_summary, dict) and "_reconcile_since" in st.output_summary):
                st.started_at = None
        if status in ("completed", "completed_with_warnings", "skipped", "failed", "cancelled"):
            st.completed_at = now
        if output_artifact_ids is not None:
            st.output_artifact_ids = output_artifact_ids
        if output_summary is not None:
            st.output_summary = output_summary
        elif status in ("completed", "completed_with_warnings", "skipped", "failed", "cancelled") and isinstance(st.output_summary, dict) and "_reconcile_since" in st.output_summary:
            cleaned = dict(st.output_summary)
            cleaned.pop("_reconcile_since", None)
            st.output_summary = cleaned
        if warnings is not None:
            st.warnings = warnings
        if error_message is not None:
            st.error_message = error_message
        if duration_ms is not None:
            dur_val = max(0.0, round(float(duration_ms), 2))
            attempt_marker = max(1, int(st.attempt_count or 0))
            can_accumulate = int(st.last_recorded_runtime_attempt or 0) < attempt_marker
            if (dur_val > 0.0 or st.duration_ms is None) and can_accumulate:
                st.duration_ms = dur_val
            if dur_val > 0.0 and can_accumulate:
                st.cumulative_duration_ms = round(float(st.cumulative_duration_ms or 0.0) + dur_val, 2)
                st.last_recorded_runtime_attempt = attempt_marker
        if input_snapshot_hash is not None:
            st.input_snapshot_hash = input_snapshot_hash
        st.updated_at = now
        self.db.commit()
        self.db.refresh(st)
        return st

    # ==========================================
    # Checkpoints & Events
    # ==========================================

    def create_checkpoint(
        self,
        workflow_run_id: str,
        stage_key: str,
        checkpoint_type: str = "stage_boundary",
        status: str = "saved",
        stage_execution_id: Optional[str] = None,
        state_snapshot: Optional[Dict[str, Any]] = None,
        artifact_versions: Optional[Dict[str, Any]] = None,
    ) -> WorkflowCheckpoint:
        cp = WorkflowCheckpoint(
            workflow_run_id=workflow_run_id,
            stage_execution_id=stage_execution_id,
            stage_key=stage_key,
            checkpoint_type=checkpoint_type,
            status=status,
            state_snapshot=state_snapshot or {},
            artifact_versions=artifact_versions or {},
        )
        self.db.add(cp)
        self.db.commit()
        self.db.refresh(cp)
        return cp

    def get_checkpoint(self, checkpoint_id: str) -> Optional[WorkflowCheckpoint]:
        return self.db.get(WorkflowCheckpoint, checkpoint_id)

    def get_pending_checkpoints(self, run_id: str) -> List[WorkflowCheckpoint]:
        stmt = (
            select(WorkflowCheckpoint)
            .where(
                WorkflowCheckpoint.workflow_run_id == run_id,
                WorkflowCheckpoint.status == "pending_approval",
            )
            .order_by(WorkflowCheckpoint.created_at.asc())
        )
        return list(self.db.scalars(stmt).all())

    def resolve_checkpoint(
        self,
        checkpoint_id: str,
        status: str,
        decision_by: str,
        notes: Optional[str] = None,
    ) -> WorkflowCheckpoint:
        cp = self.get_checkpoint(checkpoint_id)
        if not cp:
            raise ValueError(f"Checkpoint '{checkpoint_id}' not found.")
        cp.status = status
        cp.decision_by = decision_by
        cp.decision_notes = notes
        cp.decided_at = utc_now()
        self.db.commit()
        self.db.refresh(cp)
        return cp

    def append_event(
        self,
        workflow_run_id: str,
        event_type: str,
        message: str,
        severity: str = "info",
        stage_execution_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
        commit: bool = True,
    ) -> WorkflowEvent:
        max_seq = self.db.execute(
            select(func.max(WorkflowEvent.sequence_number)).where(
                WorkflowEvent.workflow_run_id == workflow_run_id
            )
        ).scalar()
        ev = WorkflowEvent(
            workflow_run_id=workflow_run_id,
            stage_execution_id=stage_execution_id,
            sequence_number=int(max_seq or 0) + 1,
            event_type=event_type,
            severity=severity,
            message=message,
            payload=payload or {},
        )
        self.db.add(ev)
        if commit:
            self.db.commit()
            self.db.refresh(ev)
        return ev

    def list_events(
        self,
        run_id: str,
        after_seq: int = 0,
        limit: int = 200,
        before_seq: Optional[int] = None,
        severity: Optional[str] = None,
        event_type: Optional[str] = None,
    ) -> List[WorkflowEvent]:
        stmt = select(WorkflowEvent).where(WorkflowEvent.workflow_run_id == run_id)
        if severity:
            stmt = stmt.where(WorkflowEvent.severity == severity)
        if event_type:
            stmt = stmt.where(WorkflowEvent.event_type == event_type)

        if before_seq is not None:
            stmt = stmt.where(WorkflowEvent.sequence_number < before_seq).order_by(
                WorkflowEvent.sequence_number.desc()
            ).limit(limit)
            rows = list(self.db.scalars(stmt).all())
            rows.reverse()
            return rows

        stmt = (
            stmt.where(WorkflowEvent.sequence_number > after_seq)
            .order_by(WorkflowEvent.sequence_number.asc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    # ==========================================
    # Budgets, Interventions, Lineage & MCP Traces
    # ==========================================

    def get_budget_policy(self, run_id: str) -> Optional[WorkflowBudgetPolicy]:
        stmt = select(WorkflowBudgetPolicy).where(WorkflowBudgetPolicy.workflow_run_id == run_id).limit(1)
        return self.db.scalars(stmt).first()

    def count_active_reservations(self, run_id: str) -> int:
        val = self.db.execute(
            select(func.count(WorkflowBudgetReservation.id)).where(
                WorkflowBudgetReservation.workflow_run_id == run_id,
                WorkflowBudgetReservation.status == "reserved",
            )
        ).scalar()
        return int(val or 0)

    def create_intervention(self, **kwargs) -> HumanIntervention:
        hi = HumanIntervention(**kwargs)
        self.db.add(hi)
        self.db.commit()
        self.db.refresh(hi)
        return hi

    def list_interventions(self, run_id: str) -> List[HumanIntervention]:
        stmt = (
            select(HumanIntervention)
            .where(HumanIntervention.workflow_run_id == run_id)
            .order_by(desc(HumanIntervention.created_at))
        )
        return list(self.db.scalars(stmt).all())

    def record_artifact_lineage(self, **kwargs) -> ArtifactLineageRecord:
        rec = ArtifactLineageRecord(**kwargs)
        self.db.add(rec)
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def list_artifact_lineage(self, run_id: str, stage_key: Optional[str] = None) -> List[ArtifactLineageRecord]:
        stmt = select(ArtifactLineageRecord).where(ArtifactLineageRecord.workflow_run_id == run_id)
        if stage_key:
            stmt = stmt.where(ArtifactLineageRecord.stage_key == stage_key)
        stmt = stmt.order_by(ArtifactLineageRecord.created_at.asc())
        return list(self.db.scalars(stmt).all())

    def create_mcp_trace(self, **kwargs) -> McpInvocationTrace:
        tr = McpInvocationTrace(**kwargs)
        self.db.add(tr)
        self.db.commit()
        self.db.refresh(tr)
        return tr

    def list_mcp_traces(self, run_id: str, limit: int = 200) -> List[McpInvocationTrace]:
        stmt = (
            select(McpInvocationTrace)
            .where(McpInvocationTrace.workflow_run_id == run_id)
            .order_by(McpInvocationTrace.created_at.asc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())
