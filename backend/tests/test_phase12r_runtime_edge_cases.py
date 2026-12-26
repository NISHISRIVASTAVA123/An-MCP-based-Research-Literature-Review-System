"""Phase 12R Stage D (P12-R04): Runtime Accounting Idempotency, Lease Transfer & Recovery Edge Cases."""

from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.models.base import utc_now
from backend.app.models.research_request import ResearchRequest
from backend.app.models.search_strategy import SearchStrategy, StrategyQuery
from backend.app.services.persistence.database import init_db
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.workflow.artifact_lineage import ArtifactLineageService
from backend.app.services.workflow.budget_manager import BudgetManager
from backend.app.services.workflow.checkpoint_manager import CheckpointManager
from backend.app.services.workflow.workflow_orchestrator import WorkflowOrchestrator
from backend.app.services.workflow.workflow_worker import WorkflowWorker


class _Clock:
    def __init__(self):
        self.t = 100.0
        self.now = utc_now()

    def mono(self) -> float:
        return self.t

    def utc(self):
        return self.now

    def step(self, s: float) -> None:
        self.t += s
        self.now = self.now + timedelta(seconds=s)


def _setup(tmp_path: Path, name: str = "r04.db"):
    eng = create_engine(f"sqlite:///{(tmp_path / name).as_posix()}", connect_args={"check_same_thread": False})
    init_db(eng)
    db = sessionmaker(autocommit=False, autoflush=False, bind=eng)()
    req = ResearchRequest(
        topic="Runtime Edge Cases",
        objective="Verify P12-R04 idempotency and lease recovery bounds",
        domain="Computer Science",
        start_year=2020,
        end_year=2026,
        preferred_databases=["openalex"],
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return eng, db, req


def test_p12_r04_duplicate_completion_stale_worker_and_double_recovery_idempotency(tmp_path: Path):
    """Covers scenarios 1, 2, 4, 5: duplicate completion, stale worker fence, repeated recovery, and expired-lease bound BEFORE new lease."""
    eng, db, req = _setup(tmp_path, "r04_idem.db")
    try:
        orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
        run = orch.create_workflow_run(req.id, execution_mode="autonomous", budget_config={"max_total_runtime_seconds": 100})
        repo = WorkflowRepository(db)
        repo.transition_run_status(run.id, "running")
        repo.acquire_worker_lease(run.id, "worker-A")
        st = repo.get_stage(run.id, "plan_strategy")
        repo.update_stage_status(st.id, "running", increment_attempt=True)

        # Scenario 1: Duplicate completion of the SAME attempt charges runtime ONLY ONCE
        worker_a = WorkflowWorker(bind_engine=eng)
        worker_a.worker_id = "worker-A"
        worker_a._complete_stage_and_maybe_gate(
            run.id, st.id, st.stage_key, {"artifact_ids": ["s1"], "summary": {}}, 5000.0, {"generate_report"}, expected_attempt=1
        )
        worker_a._complete_stage_and_maybe_gate(
            run.id, st.id, st.stage_key, {"artifact_ids": ["s1"], "summary": {}}, 5000.0, {"generate_report"}, expected_attempt=1
        )
        db.expire_all()
        st_after = repo.get_stage(run.id, "plan_strategy")
        assert st_after.cumulative_duration_ms == pytest.approx(5000.0, abs=10.0)
        assert BudgetManager(db).get_budget_status(run.id)["elapsed_runtime_seconds"] == pytest.approx(5.0, abs=0.05)

        # Scenario 2: Stale worker B holding outdated ID cannot modify runtime after worker-A owns lease
        st2 = repo.get_stage(run.id, "retrieve_literature")
        repo.update_stage_status(st2.id, "running", increment_attempt=True)
        stale_worker = WorkflowWorker(bind_engine=eng)
        stale_worker.worker_id = "worker-STALE"
        ok = stale_worker._complete_stage_and_maybe_gate(
            run.id, st2.id, st2.stage_key, {"artifact_ids": [], "summary": {}}, 9000.0, {"generate_report"}, expected_attempt=1
        )
        assert ok is False
        db.expire_all()
        assert BudgetManager(db).get_budget_status(run.id)["elapsed_runtime_seconds"] == pytest.approx(5.0, abs=0.05)

        # Scenario 5: Lease transfer after lengthy crash downtime uses OLD expired lease bound, NOT newly acquired +120s lease!
        t_crash_start = utc_now() - timedelta(minutes=45)
        run_db = repo.get_run(run.id)
        run_db.worker_owner = "dead-worker"
        run_db.worker_lease_expires_at = t_crash_start + timedelta(seconds=10)  # expired long ago after 10s
        st2_db = repo.get_stage(run.id, "retrieve_literature")
        st2_db.status = "running"
        st2_db.started_at = t_crash_start
        st2_db.attempt_count = 1
        st2_db.last_recorded_runtime_attempt = 0
        db.commit()

        recovery_worker = WorkflowWorker(bind_engine=eng)
        assert recovery_worker._acquire_lease_and_start(run.id) is True
        db.expire_all()
        # Total = 5.0s (stage 1) + 10.0s (bounded pre-crash window) = 15.0s, NOT 45 minutes (2700s)!
        assert BudgetManager(db).get_budget_status(run.id)["elapsed_runtime_seconds"] == pytest.approx(15.0, abs=0.5)

        # Scenario 4: Second recovery pass on same attempt never double-charges 10.0s
        run_db2 = repo.get_run(run.id)
        st2_db2 = repo.get_stage(run.id, "retrieve_literature")
        st2_db2.status = "running"
        db.commit()
        repo.recover_running_stages_runtime(run_db2, lease_bound=t_crash_start + timedelta(seconds=10))
        db.commit()
        assert BudgetManager(db).get_budget_status(run.id)["elapsed_runtime_seconds"] == pytest.approx(15.0, abs=0.5)
    finally:
        db.close()
        eng.dispose()


@pytest.mark.asyncio
async def test_p12_r04_approval_boundary_exhaustion_reconcile_and_monotonic_restart(tmp_path: Path):
    """Covers scenarios 3, 6, 7, 8, 9, 10, 11: approval gate runtime check, artifact reconcile preservation, idle wait exclusion, restart resume."""
    eng, db, req = _setup(tmp_path, "r04_edge.db")
    clock = _Clock()
    try:
        # 1) Approval-boundary test: collaborative mode with max_total_runtime_seconds=3.
        # plan_strategy takes 4s -> even though collaborative gates after plan_strategy, run MUST enter paused_budget_limit, NOT waiting_for_approval!
        async def collab_handler(_sess, _req_id, _run_id, stage):
            clock.step(4.0)
            return {"artifact_ids": [stage.stage_key], "summary": {"ok": True}}

        w1 = WorkflowWorker(bind_engine=eng, retry_base_delay_seconds=0.0, clock=clock.mono, now_fn=clock.utc)
        orch = WorkflowOrchestrator(db, worker=w1, stage_handler=collab_handler)
        run = orch.create_workflow_run(
            req.id,
            execution_mode="collaborative",
            budget_config={"max_total_runtime_seconds": 3},
        )
        run = await orch.start_run(run.id, background=False)
        assert run.status == "paused_budget_limit"
        assert run.current_stage_key == "plan_strategy"
        repo = WorkflowRepository(db, now_fn=clock.utc)
        assert repo.get_stage(run.id, "plan_strategy").status == "completed"
        assert len(repo.get_pending_checkpoints(run.id)) == 0
        assert BudgetManager(db, now_fn=clock.utc).get_budget_status(run.id)["elapsed_runtime_seconds"] == pytest.approx(4.0, abs=0.1)

        # Scenario 8 & 7: Attempt resume without raising budget stays paused_budget_limit; idle pause wait (600s) ignored
        clock.step(600.0)
        run = await orch.resume_run(run.id, background=False)
        assert run.status == "paused_budget_limit"
        assert BudgetManager(db, now_fn=clock.utc).get_budget_status(run.id)["elapsed_runtime_seconds"] == pytest.approx(4.0, abs=0.1)

        # Scenario 6 & 11: Crash recovery preserves previously consumed 4.0s and reconciles persisted domain SearchStrategy cleanly
        pol = repo.get_budget_policy(run.id)
        pol.max_total_runtime_seconds = 30
        strat = SearchStrategy(request_id=req.id, concepts=["c1"], keywords=["k1"], synonyms={}, query_combinations=[])
        db.add(strat)
        db.flush()
        db.add(StrategyQuery(strategy_id=strat.id, target_database="openalex", query_text="q", is_enabled=True))
        # Simulate crash during retrieve_literature recovery after plan_strategy
        run.status = "running"
        run.worker_lease_expires_at = clock.utc() - timedelta(seconds=1)
        st_ret = repo.get_stage(run.id, "retrieve_literature")
        st_ret.status = "running"
        st_ret.started_at = clock.utc() - timedelta(seconds=3)
        st_ret.attempt_count = 1
        db.commit()

        rec_ids = repo.mark_interrupted_runs_on_startup()
        assert run.id in rec_ids
        db.expire_all()
        assert BudgetManager(db, now_fn=clock.utc).get_budget_status(run.id)["elapsed_runtime_seconds"] >= 6.0

        # Scenario 3: Recompute adds runtime monotonically, never decreases
        prev_el = BudgetManager(db, now_fn=clock.utc).get_budget_status(run.id)["elapsed_runtime_seconds"]
        clock.step(1.0)
        inv = ArtifactLineageService(db).invalidate_downstream_for_stages(run.id, ["plan_strategy"], reason="monotonic check")
        CheckpointManager(db).supersede_checkpoints_for_stages(run.id, inv["affected_stages"])
        async def fast_handler(_sess, _req_id, _run_id, stage):
            clock.step(0.5)
            return {"artifact_ids": [stage.stage_key], "summary": {}}
        orch_fast = WorkflowOrchestrator(
            db,
            worker=WorkflowWorker(bind_engine=eng, retry_base_delay_seconds=0.0, clock=clock.mono, now_fn=clock.utc),
            stage_handler=fast_handler,
        )
        run = await orch_fast.resume_run(run.id, background=False)
        assert BudgetManager(db, now_fn=clock.utc).get_budget_status(run.id)["elapsed_runtime_seconds"] > prev_el
    finally:
        db.close()
        eng.dispose()
