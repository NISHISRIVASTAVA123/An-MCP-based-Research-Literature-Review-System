"""Phase 12 Track 12B (REV-L01): Deterministic Active-Runtime Budget Integrity Tests (RT-01..RT-12)."""

import asyncio
from datetime import timedelta
from pathlib import Path
from typing import Dict

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.models.base import Base, utc_now
from backend.app.models.research_request import ResearchRequest
from backend.app.services.persistence.database import init_db
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.workflow.artifact_lineage import ArtifactLineageService
from backend.app.services.workflow.budget_manager import BudgetExceededError, BudgetManager
from backend.app.services.workflow.checkpoint_manager import CheckpointManager
from backend.app.services.workflow.workflow_orchestrator import WorkflowOrchestrator
from backend.app.services.workflow.workflow_worker import WorkflowWorker


class FakeClock:
    """Deterministic monotonic + wall clock for tests without brittle time.sleep calls."""

    def __init__(self, start_s: float = 1000.0):
        self.t = start_s
        self.now = utc_now()

    def monotonic(self) -> float:
        return self.t

    def utc(self):
        return self.now

    def advance(self, seconds: float) -> None:
        self.t += seconds
        self.now = self.now + timedelta(seconds=seconds)


def _setup_isolated_db(tmp_path: Path, max_runtime: int = 30, mode: str = "autonomous"):
    db_file = tmp_path / "rt_test.db"
    eng = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    init_db(eng)
    Sess = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    db = Sess()
    req = ResearchRequest(
        topic="Clinical AI",
        objective="Test active runtime budget integrity",
        domain="Healthcare",
        start_year=2020,
        end_year=2026,
        preferred_databases=["openalex"],
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return eng, Sess, db, req


@pytest.mark.asyncio
async def test_rt01_to_rt05_cumulative_across_stages_pauses_retries_failures_and_recompute(tmp_path):
    """Covers RT-01..RT-05: cumulative multi-stage, excluded idle pauses, retries, failures, and recomputations."""
    eng, Sess, db, req = _setup_isolated_db(tmp_path, max_runtime=100)
    clock = FakeClock()
    try:
        worker = WorkflowWorker(
            bind_engine=eng,
            retry_base_delay_seconds=0.0,
            clock=clock.monotonic,
            now_fn=clock.utc,
        )
        attempts: Dict[str, int] = {}

        async def handler(_sess, _req_id, _run_id, stage):
            attempts[stage.stage_key] = attempts.get(stage.stage_key, 0) + 1
            if stage.stage_key == "plan_strategy":
                clock.advance(4.0)
                return {"artifact_ids": ["s1"], "summary": {"ok": True}}
            if stage.stage_key == "retrieve_literature":
                # Transient failure on first attempt inside retry loop
                if attempts[stage.stage_key] == 1:
                    clock.advance(3.0)
                    raise TimeoutError("transient timeout")
                clock.advance(2.0)
                return {"artifact_ids": ["s2"], "summary": {"ok": True}}
            if stage.stage_key == "screen_literature":
                # Permanent failure on first run; succeeds on second workflow resume
                if attempts[stage.stage_key] == 1:
                    clock.advance(5.0)
                    raise ValueError("hard screening error")
                clock.advance(3.5)
                return {"artifact_ids": ["s3"], "summary": {"ok": True}}
            clock.advance(1.0)
            return {"artifact_ids": [stage.stage_key], "summary": {"ok": True}}

        orch = WorkflowOrchestrator(db, worker=worker, stage_handler=handler)
        # Guided pauses cleanly after every stage via collaborative/custom checkpoint or manual pause
        run = orch.create_workflow_run(
            req.id,
            execution_mode="autonomous",
            checkpoint_policies={"gate_after_stages": ["plan_strategy"]},
            budget_config={"max_total_runtime_seconds": 100, "max_stage_retries": 1},
        )
        run = await orch.start_run(run.id, background=False)
        # RT-01 & RT-02: plan_strategy ran 4.0s and paused for approval; simulate 25 minutes idle wait
        assert run.status == "waiting_for_approval"
        clock.advance(1500.0)
        bm = BudgetManager(db, now_fn=clock.utc)
        bm.check_runtime_within_budget(run.id)
        st_status = bm.get_budget_status(run.id)
        assert st_status["elapsed_runtime_seconds"] == pytest.approx(4.0, abs=0.05)

        # Approve plan_strategy and continue -> retrieve_literature retries (3.0 + 2.0 = 5.0s),
        # then screen_literature fails after 5.0s. Total so far = 4 + 5 + 5 = 14.0s.
        cp = [c for c in WorkflowRepository(db).get_pending_checkpoints(run.id)][0]
        run = await orch.approve_checkpoint(run.id, cp.id, background=False)
        assert run.status == "failed"
        db.expire_all()
        bm = BudgetManager(db, now_fn=clock.utc)
        assert bm.get_budget_status(run.id)["elapsed_runtime_seconds"] == pytest.approx(14.0, abs=0.05)

        # RT-04: Resume failed stage -> screen_literature runs 3.5s, remaining 8 stages * 1.0s = 8.0s
        # Total = 14.0 + 3.5 + 8.0 = 25.5s (idle wait before resume ignored; failed 5.0s preserved!)
        clock.advance(600.0)
        run = await orch.resume_run(run.id, background=False)
        assert run.status == "waiting_for_approval"  # at final_approval_gate
        db.expire_all()
        repo = WorkflowRepository(db)
        screen_stage = repo.get_stage(run.id, "screen_literature")
        assert screen_stage.duration_ms == pytest.approx(3500.0, abs=50.0)
        assert screen_stage.cumulative_duration_ms == pytest.approx(8500.0, abs=50.0)
        assert BudgetManager(db, now_fn=clock.utc).get_budget_status(run.id)["elapsed_runtime_seconds"] == pytest.approx(25.5, abs=0.1)

        # RT-05: Selective recomputation from assess_gaps (3 stages: assess_gaps, generate_report, final_approval_gate) adds 2.0s -> 27.5s
        inv = ArtifactLineageService(db).invalidate_downstream_for_stages(run.id, ["assess_gaps"], reason="recompute test")
        CheckpointManager(db).supersede_checkpoints_for_stages(run.id, inv["affected_stages"])
        run = await orch.resume_run(run.id, background=False)
        assert run.status == "waiting_for_approval"
        db.expire_all()
        assert BudgetManager(db, now_fn=clock.utc).get_budget_status(run.id)["elapsed_runtime_seconds"] == pytest.approx(27.5, abs=0.1)
    finally:
        db.close()
        eng.dispose()


def test_rt12_legacy_stage_duration_floor_without_worker(tmp_path):
    """Covers RT-12: direct BudgetManager check honors manually persisted duration_ms rows as a safe lower bound."""
    eng, Sess, db, req = _setup_isolated_db(tmp_path, max_runtime=50)
    try:
        orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
        run = orch.create_workflow_run(req.id, execution_mode="autonomous", budget_config={"max_total_runtime_seconds": 30})
        repo = WorkflowRepository(db)
        st = repo.get_stage(run.id, "plan_strategy")
        st.status = "completed"
        st.duration_ms = 32000.0
        db.commit()
        with pytest.raises(BudgetExceededError) as exc_info:
            BudgetManager(db).check_runtime_within_budget(run.id)
        assert exc_info.value.resource_type == "total_runtime_seconds"
        assert BudgetManager(db).get_budget_status(run.id)["elapsed_runtime_seconds"] == pytest.approx(32.0, abs=0.1)
    finally:
        db.close()
        eng.dispose()


@pytest.mark.asyncio
async def test_rt06_crash_recovery_preserves_bounded_pre_crash_runtime(tmp_path):
    """Covers RT-06: crash recovery records bounded pre-crash active window without charging dead server downtime."""
    eng, Sess, db, req = _setup_isolated_db(tmp_path, max_runtime=50)
    try:
        orch = WorkflowOrchestrator(db, worker=WorkflowWorker(bind_engine=eng))
        run = orch.create_workflow_run(req.id, execution_mode="autonomous", budget_config={"max_total_runtime_seconds": 50})
        repo = WorkflowRepository(db)
        t0 = utc_now() - timedelta(minutes=30)
        run.status = "running"
        run.started_at = t0
        run.worker_owner = "dead-worker"
        run.worker_lease_expires_at = t0 + timedelta(seconds=12)  # worker died with 12s lease window
        st = repo.get_stage(run.id, "plan_strategy")
        st.status = "running"
        st.started_at = t0
        st.attempt_count = 1
        db.commit()

        recovered = repo.mark_interrupted_runs_on_startup()
        assert run.id in recovered
        db.expire_all()
        bm = BudgetManager(db)
        status = bm.get_budget_status(run.id)
        # Only bounded pre-crash window (12s) committed, NOT 30 minutes (1800s) downtime!
        assert status["elapsed_runtime_seconds"] == pytest.approx(12.0, abs=0.5)
        st_refreshed = repo.get_stage(run.id, "plan_strategy")
        assert st_refreshed.status == "pending"
        assert "_reconcile_since" in (st_refreshed.output_summary or {})
    finally:
        db.close()
        eng.dispose()


@pytest.mark.asyncio
async def test_rt07_to_rt12_budget_caps_retry_guard_timeout_last_stage_and_resume(tmp_path):
    """Covers RT-07..RT-12: pre-stage abort preserves prior duration, retry guard, cooperative timeout, last-stage cap, resume after increase."""
    eng, Sess, db, req = _setup_isolated_db(tmp_path, max_runtime=30)
    clock = FakeClock()
    try:
        # RT-08: retry backoff guard prevents sleeping past budget when budget exhausted mid-retry
        worker = WorkflowWorker(
            bind_engine=eng,
            retry_base_delay_seconds=5.0,
            clock=clock.monotonic,
            now_fn=clock.utc,
        )

        async def retry_handler(_sess, _req_id, _run_id, stage):
            clock.advance(4.0)
            raise TimeoutError("rate limited")

        orch = WorkflowOrchestrator(db, worker=worker, stage_handler=retry_handler)
        run = orch.create_workflow_run(
            req.id,
            execution_mode="autonomous",
            budget_config={"max_total_runtime_seconds": 6, "max_stage_retries": 2},
        )
        run = await orch.start_run(run.id, background=False)
        assert run.status == "paused_budget_limit"
        db.expire_all()
        repo = WorkflowRepository(db)
        st1 = repo.get_stage(run.id, "plan_strategy")
        # Attempt 1 ran 4.0s; retry backoff 5.0s would exceed remaining 2.0s so retry never ran!
        assert st1.attempt_count == 1
        assert st1.duration_ms == pytest.approx(4000.0, abs=50.0)
        assert BudgetManager(db, now_fn=clock.utc).get_budget_status(run.id)["elapsed_runtime_seconds"] == pytest.approx(4.0, abs=0.1)

        # RT-07: Resuming WITHOUT increasing budget (set committed >= cap) must NOT wipe st1.duration_ms=4000.0 or increment attempt_count
        pol = repo.get_budget_policy(run.id)
        pol.max_total_runtime_seconds = 3
        db.commit()
        run = await orch.resume_run(run.id, background=False)
        assert run.status == "paused_budget_limit"
        db.expire_all()
        st1_after = repo.get_stage(run.id, "plan_strategy")
        assert st1_after.attempt_count == 1
        assert st1_after.duration_ms == pytest.approx(4000.0, abs=50.0)

        # RT-11 & RT-09: Raise cap slightly above current committed (from 3 to 4 -> ~0.1s headroom) and test cooperative wait timeout on slow handler
        pol = repo.get_budget_policy(run.id)
        pol.max_total_runtime_seconds = 4
        pol.committed_active_runtime_seconds = 3.9
        pol.elapsed_runtime_seconds = 3.9
        st1_after.duration_ms = 3900.0
        st1_after.cumulative_duration_ms = 3900.0
        db.commit()

        async def slow_handler(_sess, _req_id, _run_id, stage):
            await asyncio.sleep(1.0)
            return {"artifact_ids": ["slow"], "summary": {}}

        orch_slow = WorkflowOrchestrator(
            db,
            worker=WorkflowWorker(bind_engine=eng, retry_base_delay_seconds=0.0, clock=clock.monotonic, now_fn=clock.utc),
            stage_handler=slow_handler,
        )
        run = await orch_slow.resume_run(run.id, background=False)
        assert run.status == "paused_budget_limit"
        db.expire_all()
        assert BudgetManager(db, now_fn=clock.utc).get_budget_status(run.id)["elapsed_runtime_seconds"] >= 4.0

        # RT-10 & RT-12: Raise budget to allow stages up to generate_report; let generate_report push elapsed over cap.
        # Workflow must pause at paused_budget_limit AFTER preserving generate_report, BEFORE entering final_approval_gate.
        req2 = ResearchRequest(
            topic="Clinical AI Boundary",
            objective="Test last-stage cap",
            domain="Healthcare",
            start_year=2020,
            end_year=2026,
            preferred_databases=["openalex"],
        )
        db.add(req2)
        db.commit()

        clock2 = FakeClock()

        async def fast_then_heavy_report(_sess, _req_id, _run_id, stage):
            clock2.advance(5.0 if stage.stage_key == "generate_report" else 0.5)
            return {"artifact_ids": [stage.stage_key], "summary": {"ok": True}}

        orch2 = WorkflowOrchestrator(
            db,
            worker=WorkflowWorker(bind_engine=eng, retry_base_delay_seconds=0.0, clock=clock2.monotonic, now_fn=clock2.utc),
            stage_handler=fast_then_heavy_report,
        )
        # 10 stages * 0.5s = 5.0s + generate_report 5.0s = 10.0s > cap(8s)
        run2 = orch2.create_workflow_run(req2.id, execution_mode="autonomous", budget_config={"max_total_runtime_seconds": 8})
        run2 = await orch2.start_run(run2.id, background=False)
        assert run2.status == "paused_budget_limit"
        assert run2.current_stage_key == "generate_report"
        db.expire_all()
        rep_stage = repo.get_stage(run2.id, "generate_report")
        assert rep_stage.status == "completed"
        assert BudgetManager(db, now_fn=clock2.utc).get_budget_status(run2.id)["elapsed_runtime_seconds"] == pytest.approx(10.0, abs=0.1)

        # Resume after increasing cap -> completes cleanly to final_approval_gate
        pol2 = repo.get_budget_policy(run2.id)
        pol2.max_total_runtime_seconds = 20
        db.commit()
        run2 = await orch2.resume_run(run2.id, background=False)
        assert run2.status == "waiting_for_approval"
        assert run2.current_stage_key == "final_approval_gate"
    finally:
        db.close()
        eng.dispose()
