"""Persistent Execution Budget Governance & Atomic Reservations (Phase 10F)."""

import asyncio
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional, Tuple
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from backend.app.models.base import utc_now
from backend.app.models.workflow import ResearchWorkflowRun, WorkflowStageExecution
from backend.app.models.workflow_budget import (
    WorkflowBudgetPolicy,
    WorkflowBudgetReservation,
    WorkflowHttpAttemptReceipt,
)
from backend.app.services.persistence.database import create_isolated_session
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.workflow.stage_fence import WorkflowLeaseLost


_HTTP_ACCOUNTING_LOCKS: Dict[Tuple[int, str], asyncio.Lock] = {}


def _get_http_lock(run_id: str) -> asyncio.Lock:
    loop_id = id(asyncio.get_running_loop())
    key = (loop_id, run_id)
    lock = _HTTP_ACCOUNTING_LOCKS.get(key)
    if lock is None:
        lock = asyncio.Lock()
        _HTTP_ACCOUNTING_LOCKS[key] = lock
    return lock


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class BudgetExceededError(RuntimeError):
    """Raised when a workflow execution unit would exceed configured resource caps."""

    def __init__(self, resource_type: str, limit: float, used_plus_reserved: float):
        super().__init__(
            f"Execution budget exceeded for '{resource_type}': requested/in-flight ({used_plus_reserved}) > cap ({limit})."
        )
        self.resource_type = resource_type
        self.limit = limit
        self.used_plus_reserved = used_plus_reserved


class BudgetManager:
    """Enforces unified persistent limits & atomic reservations across LLM calls, tokens, cost, queries & runtime."""

    _USAGE_MAP = {
        "llm_calls": ("max_llm_calls", "used_llm_calls"),
        "llm_tokens": ("max_llm_tokens", "used_llm_tokens"),
        "estimated_cost_usd": ("max_estimated_cost_usd", "used_estimated_cost_usd"),
        "provider_queries": ("max_provider_queries", "used_provider_queries"),
    }

    def __init__(self, db: Session, now_fn: Optional[Callable[[], datetime]] = None):
        self.db = db
        self.repo = WorkflowRepository(db)
        self.now_fn = now_fn or utc_now

    def get_policy(self, workflow_run_id: str) -> WorkflowBudgetPolicy:
        pol = self.repo.get_budget_policy(workflow_run_id)
        if not pol:
            raise ValueError(f"Budget policy not found for workflow run '{workflow_run_id}'.")
        return pol

    def _active_reserved_amount(self, workflow_run_id: str, resource_type: str) -> float:
        stmt = select(WorkflowBudgetReservation).where(
            WorkflowBudgetReservation.workflow_run_id == workflow_run_id,
            WorkflowBudgetReservation.resource_type == resource_type,
            WorkflowBudgetReservation.status == "reserved",
        )
        return sum(float(r.reserved_amount) for r in self.db.scalars(stmt).all())

    def compute_active_runtime_seconds(self, workflow_run_id: str) -> float:
        """Returns cumulative active execution seconds across all attempts/recomputations, excluding idle pauses."""
        pol = self.get_policy(workflow_run_id)
        run = self.repo.get_run(workflow_run_id)
        committed = max(0.0, float(pol.committed_active_runtime_seconds or 0.0))
        if not run:
            return round(committed, 4)

        stages = list(run.stages or [])
        if not stages:
            if run.started_at is not None and run.status == "running":
                elapsed = max(0.0, (_ensure_utc(self.now_fn()) - _ensure_utc(run.started_at)).total_seconds())
                return round(max(committed, elapsed), 4)
            return round(committed, 4)

        stage_cum_s = sum(max(0.0, float(s.cumulative_duration_ms or 0.0)) for s in stages) / 1000.0
        stage_dur_s = sum(max(0.0, float(s.duration_ms or 0.0)) for s in stages if s.status != "running") / 1000.0
        base_s = max(committed, stage_cum_s, stage_dur_s)

        live_s = 0.0
        if run.status in ("running", "pausing", "cancelling"):
            now_utc = _ensure_utc(self.now_fn())
            for st in stages:
                if st.status == "running" and st.started_at is not None:
                    live_s += max(0.0, (now_utc - _ensure_utc(st.started_at)).total_seconds())
        return round(base_s + live_s, 4)

    def record_stage_runtime(
        self,
        workflow_run_id: str,
        duration_seconds: float,
        *,
        commit: bool = True,
    ) -> float:
        """Monotonically accumulates active execution runtime and refreshes elapsed_runtime_seconds."""
        pol = self.get_policy(workflow_run_id)
        delta = max(0.0, float(duration_seconds or 0.0))
        prev_committed = max(0.0, float(pol.committed_active_runtime_seconds or 0.0))
        run = self.repo.get_run(workflow_run_id)
        stage_cum_s = (
            sum(max(0.0, float(s.cumulative_duration_ms or 0.0)) for s in (run.stages or [])) / 1000.0
            if run and run.stages
            else 0.0
        )
        new_committed = round(max(prev_committed + delta, stage_cum_s), 4)
        pol.committed_active_runtime_seconds = new_committed
        pol.elapsed_runtime_seconds = round(max(float(pol.elapsed_runtime_seconds or 0.0), new_committed), 2)
        if commit:
            self.db.commit()
        return pol.elapsed_runtime_seconds

    def get_remaining_runtime_seconds(self, workflow_run_id: str) -> float:
        pol = self.get_policy(workflow_run_id)
        elapsed = self.compute_active_runtime_seconds(workflow_run_id)
        return max(0.0, float(pol.max_total_runtime_seconds) - elapsed)

    def check_runtime_within_budget(self, workflow_run_id: str) -> float:
        pol = self.get_policy(workflow_run_id)
        elapsed = self.compute_active_runtime_seconds(workflow_run_id)
        pol.elapsed_runtime_seconds = round(max(float(pol.elapsed_runtime_seconds or 0.0), elapsed), 2)
        self.db.commit()
        if elapsed > pol.max_total_runtime_seconds:
            raise BudgetExceededError("total_runtime_seconds", pol.max_total_runtime_seconds, round(elapsed, 2))
        return elapsed

    def reserve_budget(
        self,
        workflow_run_id: str,
        stage_key: str,
        resource_type: str,
        amount: float,
    ) -> WorkflowBudgetReservation:
        """Atomically reserves capacity preventing concurrent or retry-driven overspend."""
        if resource_type not in self._USAGE_MAP:
            raise ValueError(f"Unsupported budget resource type '{resource_type}'.")
        if amount < 0:
            raise ValueError("Reservation amount must be non-negative.")

        pol = self.get_policy(workflow_run_id)
        if resource_type in ("llm_calls", "llm_tokens", "estimated_cost_usd") and not pol.authorize_llm and amount > 0:
            raise BudgetExceededError(resource_type, 0, amount)

        max_field, used_field = self._USAGE_MAP[resource_type]
        cap = float(getattr(pol, max_field))
        used = float(getattr(pol, used_field))
        in_flight = self._active_reserved_amount(workflow_run_id, resource_type)

        if used + in_flight + amount > cap:
            raise BudgetExceededError(resource_type, cap, used + in_flight + amount)

        res = WorkflowBudgetReservation(
            budget_policy_id=pol.id,
            workflow_run_id=workflow_run_id,
            stage_key=stage_key,
            resource_type=resource_type,
            reserved_amount=float(amount),
            committed_amount=0.0,
            status="reserved",
        )
        self.db.add(res)
        self.db.commit()
        self.db.refresh(res)
        return res

    def commit_reservation(
        self,
        reservation_id: str,
        actual_amount: Optional[float] = None,
    ) -> WorkflowBudgetReservation:
        res = self.db.get(WorkflowBudgetReservation, reservation_id)
        if not res:
            raise ValueError(f"Reservation '{reservation_id}' not found.")
        if res.status != "reserved":
            return res

        committed_val = float(res.reserved_amount if actual_amount is None else actual_amount)
        pol = self.db.get(WorkflowBudgetPolicy, res.budget_policy_id)
        if pol and res.resource_type in self._USAGE_MAP:
            _, used_field = self._USAGE_MAP[res.resource_type]
            curr = float(getattr(pol, used_field))
            new_val = curr + committed_val
            if isinstance(getattr(pol, used_field), int):
                setattr(pol, used_field, int(round(new_val)))
            else:
                setattr(pol, used_field, round(new_val, 6))

        res.committed_amount = committed_val
        res.status = "committed"
        res.updated_at = utc_now()
        self.db.commit()
        self.db.refresh(res)
        return res

    def release_reservation(self, reservation_id: str) -> WorkflowBudgetReservation:
        res = self.db.get(WorkflowBudgetReservation, reservation_id)
        if not res:
            raise ValueError(f"Reservation '{reservation_id}' not found.")
        if res.status == "reserved":
            res.status = "released"
            res.updated_at = utc_now()
            self.db.commit()
            self.db.refresh(res)
        return res

    def _acquire_policy_write_lock(self, workflow_run_id: str) -> bool:
        """Acquires DB-level writer lock BEFORE reading budget state across sessions/processes."""
        now = utc_now()
        dialect = self.db.get_bind().dialect.name if self.db.get_bind() is not None else "sqlite"
        if dialect == "sqlite":
            # Write-first UPDATE acquires SQLite RESERVED writer lock immediately before any snapshot SELECT
            res = self.db.execute(
                update(WorkflowBudgetPolicy)
                .where(WorkflowBudgetPolicy.workflow_run_id == workflow_run_id)
                .values(updated_at=now)
            )
            return (res.rowcount or 0) > 0
        # Row lock on PostgreSQL / other RDBMS
        row = self.db.scalars(
            select(WorkflowBudgetPolicy)
            .where(WorkflowBudgetPolicy.workflow_run_id == workflow_run_id)
            .with_for_update()
        ).first()
        return row is not None

    def _verify_worker_fence(self, workflow_run_id: str, worker_fence: Optional[Dict[str, Any]]) -> None:
        """Ensures a stale/superseded worker cannot reserve external HTTP work after lease transfer."""
        if not worker_fence:
            return
        owner = worker_fence.get("worker_owner")
        attempt = worker_fence.get("stage_attempt")
        if not owner:
            raise WorkflowLeaseLost(f"Missing worker owner for workflow '{workflow_run_id}'.")
        stmt = select(ResearchWorkflowRun.id).where(
            ResearchWorkflowRun.id == workflow_run_id,
            ResearchWorkflowRun.worker_owner == owner,
            ResearchWorkflowRun.worker_lease_expires_at > utc_now(),
            ResearchWorkflowRun.status.in_(["running", "pausing", "cancelling"]),
        )
        if attempt is not None:
            active_stage = select(WorkflowStageExecution.id).where(
                WorkflowStageExecution.workflow_run_id == workflow_run_id,
                WorkflowStageExecution.status == "running",
                WorkflowStageExecution.attempt_count == int(attempt),
            )
            stmt = stmt.where(active_stage.exists())
        matched = self.db.scalars(stmt).first()
        if matched is None:
            raise WorkflowLeaseLost(f"Workflow '{workflow_run_id}' lease lost for worker '{owner}'.")

    def consume_provider_http_attempt(
        self,
        workflow_run_id: str,
        provider_name: str,
        kind: str = "provider_search",
        attempt_key: Optional[str] = None,
        worker_fence: Optional[Dict[str, Any]] = None,
    ) -> int:
        """Atomically verifies worker fence, checks capacity, increments wire counter, and updates telemetry."""
        try:
            exists = self._acquire_policy_write_lock(workflow_run_id)
            if not exists:
                raise ValueError(f"Budget policy not found for workflow run '{workflow_run_id}'.")

            self._verify_worker_fence(workflow_run_id, worker_fence)

            clean_key = str(attempt_key).strip()[:160] if attempt_key else None
            if clean_key:
                existing_receipt = self.db.scalars(
                    select(WorkflowHttpAttemptReceipt).where(
                        WorkflowHttpAttemptReceipt.workflow_run_id == workflow_run_id,
                        WorkflowHttpAttemptReceipt.attempt_key == clean_key,
                    )
                ).first()
                if existing_receipt is not None:
                    self.db.rollback()
                    return int(existing_receipt.result_used_count)

            now = utc_now()
            safe_provider = str(provider_name or "unknown").strip().lower()[:60]
            if kind == "pdf_download":
                cond_res = self.db.execute(
                    update(WorkflowBudgetPolicy)
                    .where(
                        WorkflowBudgetPolicy.workflow_run_id == workflow_run_id,
                        (
                            WorkflowBudgetPolicy.max_pdf_http_attempts.is_(None)
                            | (WorkflowBudgetPolicy.used_pdf_http_attempts < WorkflowBudgetPolicy.max_pdf_http_attempts)
                        ),
                    )
                    .values(
                        used_pdf_http_attempts=WorkflowBudgetPolicy.used_pdf_http_attempts + 1,
                        updated_at=now,
                    )
                )
                counter_key = "pdf_attempts"
                resource_name = "pdf_http_attempts"
                max_attr, used_attr = "max_pdf_http_attempts", "used_pdf_http_attempts"
            else:
                cond_res = self.db.execute(
                    update(WorkflowBudgetPolicy)
                    .where(
                        WorkflowBudgetPolicy.workflow_run_id == workflow_run_id,
                        (
                            WorkflowBudgetPolicy.max_provider_http_attempts.is_(None)
                            | (WorkflowBudgetPolicy.used_provider_http_attempts < WorkflowBudgetPolicy.max_provider_http_attempts)
                        ),
                    )
                    .values(
                        used_provider_http_attempts=WorkflowBudgetPolicy.used_provider_http_attempts + 1,
                        updated_at=now,
                    )
                )
                counter_key = "attempts"
                resource_name = "provider_http_attempts"
                max_attr, used_attr = "max_provider_http_attempts", "used_provider_http_attempts"

            self.db.expire_all()
            pol = self.get_policy(workflow_run_id)
            if (cond_res.rowcount or 0) == 0:
                cap_val = int(getattr(pol, max_attr) or 0)
                used_val = int(getattr(pol, used_attr) or 0)
                self.db.rollback()
                raise BudgetExceededError(resource_name, cap_val, used_val + 1)

            new_used = int(getattr(pol, used_attr) or 0)
            tel = dict(pol.provider_http_telemetry or {})
            entry = dict(tel.get(safe_provider) or {})
            entry[counter_key] = int(entry.get(counter_key, 0)) + 1
            tel[safe_provider] = entry
            pol.provider_http_telemetry = tel

            if clean_key:
                self.db.add(
                    WorkflowHttpAttemptReceipt(
                        workflow_run_id=workflow_run_id,
                        attempt_key=clean_key,
                        kind=kind,
                        result_used_count=new_used,
                    )
                )

            self.db.commit()
            return new_used
        except Exception:
            self.db.rollback()
            raise

    def record_provider_http_outcome(
        self,
        workflow_run_id: str,
        provider_name: str,
        metric_key: str,
    ) -> None:
        """Atomically updates sanitized per-provider HTTP outcome counters without losing concurrent writes."""
        allowed = {
            "success", "retries", "rate_limited", "timeouts",
            "server_errors", "cache_hits", "redirects", "pdf_success", "pdf_blocked",
        }
        if metric_key not in allowed:
            return
        try:
            if not self._acquire_policy_write_lock(workflow_run_id):
                return
            self.db.expire_all()
            pol = self.get_policy(workflow_run_id)
            safe_provider = str(provider_name or "unknown").strip().lower()[:60]
            tel = dict(pol.provider_http_telemetry or {})
            entry = dict(tel.get(safe_provider) or {})
            entry[metric_key] = int(entry.get(metric_key, 0)) + 1
            tel[safe_provider] = entry
            pol.provider_http_telemetry = tel
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    def get_budget_status(self, workflow_run_id: str) -> Dict[str, Any]:
        pol = self.get_policy(workflow_run_id)
        active = self.repo.count_active_reservations(workflow_run_id)
        computed = self.compute_active_runtime_seconds(workflow_run_id)
        used_http = int(pol.used_provider_http_attempts or 0)
        used_pdf = int(pol.used_pdf_http_attempts or 0)
        return {
            "id": pol.id,
            "workflow_run_id": pol.workflow_run_id,
            "authorize_llm": pol.authorize_llm,
            "max_llm_calls": pol.max_llm_calls,
            "used_llm_calls": pol.used_llm_calls,
            "max_llm_tokens": pol.max_llm_tokens,
            "used_llm_tokens": pol.used_llm_tokens,
            "max_estimated_cost_usd": pol.max_estimated_cost_usd,
            "used_estimated_cost_usd": pol.used_estimated_cost_usd,
            "max_provider_queries": pol.max_provider_queries,
            "used_provider_queries": pol.used_provider_queries,
            "max_provider_http_attempts": pol.max_provider_http_attempts,
            "used_provider_http_attempts": used_http,
            "max_pdf_http_attempts": pol.max_pdf_http_attempts,
            "used_pdf_http_attempts": used_pdf,
            "total_external_http_attempts": used_http + used_pdf,
            "provider_http_telemetry": dict(pol.provider_http_telemetry or {}),
            "max_stage_retries": pol.max_stage_retries,
            "max_total_runtime_seconds": pol.max_total_runtime_seconds,
            "elapsed_runtime_seconds": round(max(float(pol.elapsed_runtime_seconds or 0.0), computed), 2),
            "committed_active_runtime_seconds": round(float(pol.committed_active_runtime_seconds or 0.0), 4),
            "active_reservations_count": active,
        }


async def acquire_provider_http_slot(
    provider_name: str,
    kind: str = "provider_search",
    attempt_key: Optional[str] = None,
) -> Optional[int]:
    """Acquires a durable DB-atomic wire-level HTTP attempt slot when inside a tracked workflow context."""
    from backend.app.services.workflow.llm_gateway import active_workflow_db, active_workflow_run_id

    run_id = active_workflow_run_id.get()
    wf_db = active_workflow_db.get()
    if not run_id or wf_db is None:
        return None
    worker_fence = wf_db.info.get("workflow_fence") if isinstance(getattr(wf_db, "info", None), dict) else None
    async with _get_http_lock(run_id):
        sess = create_isolated_session(bind_engine=wf_db.get_bind(), enforce_foreign_keys=False)
        try:
            bm = BudgetManager(sess)
            return bm.consume_provider_http_attempt(
                run_id,
                provider_name,
                kind=kind,
                attempt_key=attempt_key,
                worker_fence=worker_fence,
            )
        finally:
            sess.close()


async def record_provider_http_outcome(provider_name: str, metric_key: str) -> None:
    """Records sanitized HTTP outcome counter in the active workflow budget ledger, if any."""
    from backend.app.services.workflow.llm_gateway import active_workflow_db, active_workflow_run_id

    run_id = active_workflow_run_id.get()
    wf_db = active_workflow_db.get()
    if not run_id or wf_db is None:
        return
    async with _get_http_lock(run_id):
        sess = create_isolated_session(bind_engine=wf_db.get_bind(), enforce_foreign_keys=False)
        try:
            bm = BudgetManager(sess)
            if bm.repo.get_budget_policy(run_id) is not None:
                bm.record_provider_http_outcome(run_id, provider_name, metric_key)
        finally:
            sess.close()
