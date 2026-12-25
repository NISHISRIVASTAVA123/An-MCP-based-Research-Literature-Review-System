"""Persistent Execution Budget Governance & Atomic Reservations (Phase 10F)."""

from datetime import timezone
from typing import Any, Dict, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.base import utc_now
from backend.app.models.workflow_budget import WorkflowBudgetPolicy, WorkflowBudgetReservation
from backend.app.services.persistence.workflow_repository import WorkflowRepository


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

    def __init__(self, db: Session):
        self.db = db
        self.repo = WorkflowRepository(db)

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

    def check_runtime_within_budget(self, workflow_run_id: str) -> None:
        pol = self.get_policy(workflow_run_id)
        run = self.repo.get_run(workflow_run_id)
        if run and run.started_at is not None:
            # Measure active worker execution runtime (completed/failed stage durations
            # plus any currently running stage), excluding idle human pause/approval wait time.
            stages = list(run.stages or [])
            if stages:
                active_s = sum(max(0.0, float(s.duration_ms or 0.0)) / 1000.0 for s in stages if s.status != "running")
                for st in stages:
                    if st.status == "running" and st.started_at is not None:
                        st_start = st.started_at if st.started_at.tzinfo else st.started_at.replace(tzinfo=timezone.utc)
                        active_s += max(0.0, (utc_now() - st_start).total_seconds())
                elapsed = active_s
            else:
                started = run.started_at if run.started_at.tzinfo else run.started_at.replace(tzinfo=timezone.utc)
                elapsed = max(0.0, (utc_now() - started).total_seconds())
            pol.elapsed_runtime_seconds = round(elapsed, 2)
            self.db.commit()
            if elapsed > pol.max_total_runtime_seconds:
                raise BudgetExceededError("total_runtime_seconds", pol.max_total_runtime_seconds, elapsed)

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

    def get_budget_status(self, workflow_run_id: str) -> Dict[str, Any]:
        pol = self.get_policy(workflow_run_id)
        active = self.repo.count_active_reservations(workflow_run_id)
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
            "max_stage_retries": pol.max_stage_retries,
            "max_total_runtime_seconds": pol.max_total_runtime_seconds,
            "elapsed_runtime_seconds": pol.elapsed_runtime_seconds,
            "active_reservations_count": active,
        }
