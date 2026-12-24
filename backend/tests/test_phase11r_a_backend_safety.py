"""Phase 11R-A Critical Backend Safety Regression Suite (DEF-11-07, DEF-11-08, DEF-11-09, DEF-11-10).

Tests cooperative safe pause boundaries, worker lease fencing, mandatory mutation-bound version tokens
across all mutable scientific artifacts, cross-project & historical workflow ownership enforcement,
and the single authoritative report-finalization gate against isolated temporary SQLite DBs.
"""

import asyncio
import json
import os
import tempfile
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Barrier, Event

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.app.main import app
from backend.app.models.claim_verification import (
    ClaimEvidenceRelationship,
    ClaimVerificationAssessment,
    ClaimVerificationReview,
    ClaimVerificationRun,
    ResearchClaim,
)
from backend.app.models.counterevidence import (
    CounterevidenceAssessment,
    CounterevidencePublication,
    CounterevidenceSearchRun,
)
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import EvidencePassage, EvidenceRecord, ExtractionRun
from backend.app.models.gap_assessment import (
    LiteratureCoverageAssessment,
    GapAssessmentReview,
    ResearchGapAssessment,
)
from backend.app.models.paper import Paper
from backend.app.models.report import ReportSection, ResearchReport
from backend.app.models.research_request import ResearchRequest
from backend.app.models.screening import ScreeningDecision, ScreeningRun
from backend.app.models.search_strategy import SearchStrategy, StrategyQuery
from backend.app.models.synthesis import CandidateResearchGap, SynthesisRun
from backend.app.models.workflow import ArtifactLineageRecord, HumanIntervention, ResearchWorkflowRun
from backend.app.services.mcp.tools import tool_execute_workflow_stage_mcp
from backend.app.services.extraction.extraction_service import EvidenceExtractionService
from backend.app.services.persistence.database import create_isolated_session, get_db, init_db
from backend.app.services.persistence.document_repository import DocumentRepository
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
from backend.app.services.workflow.approval_manager import ApprovalManager
from backend.app.services.workflow.artifact_lineage import ArtifactLineageService
from backend.app.services.workflow.checkpoint_manager import CheckpointManager
from backend.app.services.workflow import pdf_staging
from backend.app.services.workflow.intervention_manager import (
    CrossProjectOwnershipError,
    InterventionManager,
    VersionConflictError,
    WorkflowBoundaryError,
)
from backend.app.services.workflow.workflow_orchestrator import WorkflowOrchestrator
from backend.app.services.workflow.workflow_worker import WorkflowWorker
from backend.tests.workflow_support import report_confirmation
from frontend.e2e.synthetic_pdf import KNOWN_PASSAGE, synthetic_pdf_bytes


def _new_temp_engine(tmpdir: str, name: str):
    eng = create_engine(
        f"sqlite:///{os.path.join(tmpdir, name)}",
        connect_args={"check_same_thread": False},
    )
    init_db(target_engine=eng)
    return eng


def _override_app_db(eng):
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=eng)

    def _get():
        s = SessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _get


@pytest.mark.asyncio
async def test_def_11_07_cooperative_safe_pause_blocks_inflight_intervention_and_fences_stale_worker():
    """Synchronization barrier test verifying pause_requested -> paused boundary & stale worker fencing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = _new_temp_engine(tmpdir, "def_11_07.db")
        db = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(
                topic="Synchronized Pause Safety",
                objective="Verify safe intervention execution boundaries.",
                domain="Computer Science",
                start_year=2021,
                end_year=2026,
            )
            db.add(req)
            db.commit()

            entered_stage = asyncio.Event()
            release_stage = asyncio.Event()

            async def barrier_handler(unit_sess, request_id, run_id, stage_obj):
                if stage_obj.stage_key == "plan_strategy":
                    return {"stage_status": "completed", "artifact_ids": ["strat-1"], "summary": {}}
                if stage_obj.stage_key == "retrieve_literature":
                    entered_stage.set()
                    await release_stage.wait()
                    return {"stage_status": "completed", "artifact_ids": ["paper-1"], "summary": {}}
                return {"stage_status": "completed", "artifact_ids": [], "summary": {}}

            worker = WorkflowWorker(bind_engine=eng)
            orch = WorkflowOrchestrator(db, worker=worker, stage_handler=barrier_handler)
            run = orch.create_workflow_run(req.id, execution_mode="autonomous")

            await orch.start_run(run.id, background=True)
            await asyncio.wait_for(entered_stage.wait(), timeout=5.0)

            # Separate session observes running state and requests pause mid-stage
            ctrl_db = create_isolated_session(bind_engine=eng)
            try:
                ctrl_orch = WorkflowOrchestrator(ctrl_db, worker=worker, stage_handler=barrier_handler)
                pausing_run = ctrl_orch.pause_run(run.id, reason="Need mid-run year adjustment")
                assert pausing_run.status == "pausing"

                # Direct API / InterventionManager call MUST fail with 409 WorkflowBoundaryError while stage active
                imgr = InterventionManager(ctrl_db)
                prev = imgr.validate_and_analyze_impact(
                    run.id, "adjust_scope_or_criteria", None, None, None, {"start_year": 2022, "end_year": 2026}
                )
                assert prev["is_valid"] is True
                with pytest.raises(WorkflowBoundaryError, match="not at a safe intervention boundary"):
                    imgr.apply_intervention(
                        workflow_run_id=run.id,
                        intervention_type="adjust_scope_or_criteria",
                        structured_payload={"start_year": 2022, "end_year": 2026},
                        expected_version_token=prev["preview_snapshot_hash"],
                    )

                # Confirm HTTP route enforces 409 too
                _override_app_db(eng)
                client = TestClient(app)
                http_res = client.post(
                    f"/api/workflows/{run.id}/interventions",
                    json={
                        "intervention_type": "adjust_scope_or_criteria",
                        "structured_payload": {"start_year": 2022, "end_year": 2026},
                        "expected_version_token": prev["preview_snapshot_hash"],
                    },
                )
                assert http_res.status_code == 409

                # Release synchronization barrier -> worker finishes retrieve_literature & transitions safely to paused
                release_stage.set()
                bg_task = worker._tasks.get(run.id)
                if bg_task is not None:
                    await asyncio.wait_for(bg_task, timeout=5.0)

                ctrl_db.expire_all()
                paused_run = WorkflowRepository(ctrl_db).get_run(run.id)
                assert paused_run.status == "paused"
                assert paused_run.worker_owner is None
                assert WorkflowRepository(ctrl_db).get_stage(run.id, "retrieve_literature").status == "completed"
                assert WorkflowRepository(ctrl_db).get_stage(run.id, "screen_literature").status == "pending"

                # Verify stale evicted worker is fenced out from mutating stages after losing ownership
                stale_worker = WorkflowWorker(bind_engine=eng)
                WorkflowRepository(ctrl_db).acquire_worker_lease(run.id, "newer-worker-xyz")
                ctrl_db.refresh(paused_run)
                assert stale_worker._complete_stage_and_maybe_gate(
                    run_id=run.id,
                    stage_id=WorkflowRepository(ctrl_db).get_stage(run.id, "screen_literature").id,
                    stage_key="screen_literature",
                    result={"stage_status": "completed"},
                    duration_ms=10.0,
                    gate_after_stages=set(),
                ) is False
                WorkflowRepository(ctrl_db).release_worker_lease(run.id, "newer-worker-xyz")

                # Now at safe paused boundary: refresh preview & apply mutation cleanly
                fresh_prev = imgr.validate_and_analyze_impact(
                    run.id, "adjust_scope_or_criteria", None, None, None, {"start_year": 2022, "end_year": 2026}
                )
                applied = imgr.apply_intervention(
                    workflow_run_id=run.id,
                    intervention_type="adjust_scope_or_criteria",
                    structured_payload={"start_year": 2022, "end_year": 2026},
                    expected_version_token=fresh_prev["preview_snapshot_hash"],
                )
                assert applied.status == "applied"
                updated_req = ctrl_db.get(ResearchRequest, req.id)
                assert updated_req.start_year == 2022
            finally:
                ctrl_db.close()
        finally:
            app.dependency_overrides.clear()
            db.close()
            eng.dispose()


def _seed_full_project_artifacts(db, prefix: str):
    """Creates a project + workflow + every mutable scientific artifact type for DEF-11-08 & DEF-11-09."""
    req = ResearchRequest(
        topic=f"Topic {prefix}",
        objective=f"Objective {prefix}",
        domain="AI",
        start_year=2020,
        end_year=2026,
        inclusion_criteria=["Empirical study"],
    )
    db.add(req)
    db.flush()

    strat = SearchStrategy(request_id=req.id, concepts=["xai"], keywords=["xai"], synonyms={}, query_combinations=[])
    db.add(strat)
    db.flush()
    sq = StrategyQuery(strategy_id=strat.id, target_database="openalex", query_text="explainable ai", is_enabled=True, order_index=0)
    db.add(sq)

    p = Paper(request_id=req.id, title=f"Paper {prefix}", normalized_title=f"paper {prefix}", authors=["A"], publication_year=2024)
    db.add(p)
    db.flush()

    sr = ScreeningRun(request_id=req.id, run_number=1, criteria_snapshot={}, total_papers=1)
    db.add(sr)
    db.flush()
    sdec = ScreeningDecision(run_id=sr.id, paper_id=p.id, decision="included", stage="abstract", reason="fits", screening_method="rule")
    db.add(sdec)

    doc = FulltextDocument(paper_id=p.id, source_type="user_upload", extraction_status="success", page_count=3)
    db.add(doc)
    db.flush()

    er = ExtractionRun(paper_id=p.id, document_id=doc.id, source_scope="full_text", extractor_backend="rule_based")
    db.add(er)
    db.flush()
    ev = EvidenceRecord(paper_id=p.id, extraction_run_id=er.id)
    db.add(ev)
    db.flush()
    pas = EvidencePassage(evidence_record_id=ev.id, paper_id=p.id, category="finding", statement="Metric finding", verification_status="machine_extracted")
    db.add(pas)

    syn = SynthesisRun(research_request_id=req.id, run_number=1, status="completed", selected_paper_ids=[p.id])
    db.add(syn)
    db.flush()
    gap = CandidateResearchGap(
        synthesis_run_id=syn.id,
        research_request_id=req.id,
        title=f"Gap {prefix}",
        description="Orig desc",
        category="empirical_gap",
        research_domain="AI",
        rationale="r",
        observed_pattern="p",
        scope="s",
        preliminary_confidence=0.8,
        confidence_explanation="c",
    )
    db.add(gap)
    db.flush()

    cerun = CounterevidenceSearchRun(research_request_id=req.id, candidate_gap_id=gap.id, status="completed")
    db.add(cerun)
    db.flush()
    cepub = CounterevidencePublication(candidate_gap_id=gap.id, search_run_id=cerun.id, paper_id=p.id, discovery_source="openalex")
    db.add(cepub)
    cea = CounterevidenceAssessment(
        candidate_gap_id=gap.id,
        paper_id=p.id,
        search_run_id=cerun.id,
        relevance_classification="not_relevant",
        impact_classification="no_counterevidence_retrieved",
        explanation="e",
        actual_contribution_identified="a",
        research_problem_addressed="p",
    )
    db.add(cea)

    cvrun = ClaimVerificationRun(research_request_id=req.id, candidate_gap_id=gap.id, status="completed")
    db.add(cvrun)
    db.flush()
    rc = ResearchClaim(research_request_id=req.id, candidate_gap_id=gap.id, claim_text="Claim text", normalized_claim="claim text", atomic_claim_description="desc", claim_type="empirical", research_domain="AI")
    db.add(rc)
    db.flush()
    rel = ClaimEvidenceRelationship(
        claim_id=rc.id,
        paper_id=p.id,
        evidence_passage_id=pas.id,
        evidence_record_id=ev.id,
        graph_relationship_type="SUPPORTS",
        evidence_classification="supporting",
        evidence_strength="moderate",
        strength_explanation="s",
        evidence_summary="sum",
        explanation="exp",
        evidence_category="empirical",
    )
    db.add(rel)
    cva = ClaimVerificationAssessment(
        claim_id=rc.id,
        candidate_gap_id=gap.id,
        verification_run_id=cvrun.id,
        verification_outcome="supported",
        original_automated_outcome="supported",
        explanation="exp",
        evidence_strength="moderate",
        highest_evidence_level="level_1_fulltext_verified",
        source_verification_status="verified",
        traversal_strategy="1hop",
    )
    db.add(cva)

    cov = LiteratureCoverageAssessment(research_request_id=req.id, coverage_status="moderate_coverage")
    db.add(cov)
    db.flush()
    ga = ResearchGapAssessment(
        research_request_id=req.id,
        candidate_gap_id=gap.id,
        coverage_assessment_id=cov.id,
        final_classification="strong_research_opportunity",
        original_automated_classification="strong_research_opportunity",
        classification_confidence=0.8,
        residual_gap_description="r",
        evidence_support_summary="e",
        counterevidence_summary="c",
        claim_consistency_summary="cs",
        research_significance="h",
        research_feasibility="m",
        research_contribution_potential="h",
        assessment_explanation="ae",
    )
    db.add(ga)

    rep = ResearchReport(research_request_id=req.id, report_version=1, title=f"Report {prefix}", status="draft")
    db.add(rep)
    db.flush()
    sec = ReportSection(report_id=rep.id, section_key="abstract", title="Abstract", order_index=1, content_markdown="Initial abstract.")
    db.add(sec)
    db.commit()

    orch = WorkflowOrchestrator(db)
    wf = orch.create_workflow_run(req.id, execution_mode="collaborative")
    WorkflowRepository(db).transition_run_status(wf.id, "running")
    WorkflowRepository(db).transition_run_status(wf.id, "paused")
    lin = WorkflowRepository(db).record_artifact_lineage(
        workflow_run_id=wf.id,
        research_request_id=req.id,
        stage_key="plan_strategy",
        artifact_type="strategy",
        artifact_id=strat.id,
        version=1,
    )
    db.commit()
    return {
        "req": req,
        "wf": wf,
        "paper": p,
        "screening_decision": sdec,
        "search_strategy": strat,
        "strategy_query": sq,
        "fulltext_document": doc,
        "extraction_run": er,
        "evidence_record": ev,
        "evidence_passage": pas,
        "candidate_gap": gap,
        "counterevidence_publication": cepub,
        "counterevidence_assessment": cea,
        "research_claim": rc,
        "claim_relationship": rel,
        "claim_verification_assessment": cva,
        "gap_assessment": ga,
        "research_report": rep,
        "report_section": sec,
        "artifact_lineage": lin,
    }


@pytest.fixture
def gap_confirmation(tmp_path):
    engine = _new_temp_engine(str(tmp_path), "confirmation.db")
    try:
        with create_isolated_session(bind_engine=engine) as db:
            project = _seed_full_project_artifacts(db, "confirmation")
            run_id = project["wf"].id
            gap_id = project["candidate_gap"].id
            repo = WorkflowRepository(db)
            stage = repo.get_stage(run_id, "retrieve_counterevidence")
            repo.update_stage_status(stage.id, "completed")
            checkpoint = repo.create_checkpoint(
                run_id, stage.stage_key, stage_execution_id=stage.id, status="pending_approval"
            )
            lineage = repo.record_artifact_lineage(
                workflow_run_id=run_id,
                research_request_id=project["req"].id,
                stage_key=stage.stage_key,
                artifact_type="counterevidence_search_run",
                artifact_id="prior-search",
                version=1,
            )
            yield engine, run_id, gap_id, stage.id, checkpoint.id, lineage.id
    finally:
        engine.dispose()


def _gap_edit(db, run_id, gap_id, title):
    args = (run_id, "edit_candidate_gap", "candidate_gap", gap_id)
    payload = {"gap_id": gap_id, "title": title, "description": "Updated review scope."}
    preview = InterventionManager(db).validate_and_analyze_impact(*args, None, payload)
    assert preview["is_valid"]
    return args, {"structured_payload": payload, "expected_version_token": preview["preview_snapshot_hash"]}


@pytest.mark.parametrize("same_preview", [True, False])
def test_competing_intervention_confirmations(gap_confirmation, monkeypatch, same_preview):
    engine, run_id, gap_id, stage_id, checkpoint_id, lineage_id = gap_confirmation
    with create_isolated_session(bind_engine=engine) as db:
        first = _gap_edit(db, run_id, gap_id, "First review")
        second = first if same_preview else _gap_edit(db, run_id, gap_id, "Conflicting review")

    started = Barrier(2, timeout=5)
    first_reached_mutation = Event()
    second_reached_mutation = Event()
    apply_change = InterventionManager._apply_domain_change

    def overlap(self, *args):
        if args[-1] == "first reviewer":
            first_reached_mutation.set()
            # With atomic confirmation a competing writer cannot reach this boundary.
            second_reached_mutation.wait(timeout=1)
        else:
            second_reached_mutation.set()
        return apply_change(self, *args)

    monkeypatch.setattr(InterventionManager, "_apply_domain_change", overlap)

    def confirm(edit, reviewer):
        args, kwargs = edit
        with create_isolated_session(bind_engine=engine) as db:
            started.wait()
            if reviewer == "second reviewer":
                assert first_reached_mutation.wait(timeout=5)
            try:
                return InterventionManager(db).apply_intervention(*args, **kwargs, submitted_by=reviewer).status
            except VersionConflictError:
                return "conflict"

    with ThreadPoolExecutor(2) as pool:
        attempts = [
            pool.submit(confirm, first, "first reviewer"),
            pool.submit(confirm, second, "second reviewer"),
        ]
        assert sorted(attempt.result(timeout=10) for attempt in attempts) == ["applied", "conflict"]

    with create_isolated_session(bind_engine=engine) as db:
        audits = list(db.scalars(select(HumanIntervention).where(HumanIntervention.status == "applied")))
        assert len(audits) == 1
        assert list(db.scalars(select(CandidateResearchGap.id))) == [gap_id]
        gap = db.get(CandidateResearchGap, gap_id)
        assert gap.title == audits[0].structured_payload["title"]
        assert gap.description == "Updated review scope."
        assert WorkflowRepository(db).get_checkpoint(checkpoint_id).status == "superseded"
        assert WorkflowRepository(db).get_stage(run_id, "retrieve_counterevidence").status == "stale"
        lineage = db.get(ArtifactLineageRecord, lineage_id)
        assert lineage.artifact_id == "prior-search" and lineage.version == 1 and not lineage.is_current


@pytest.mark.parametrize(
    "owner, method",
    [
        (InterventionManager, "_apply_domain_change"),
        (ArtifactLineageService, "invalidate_downstream_for_stages"),
        (CheckpointManager, "supersede_checkpoints_for_stages"),
        (WorkflowRepository, "create_intervention"),
    ],
)
def test_intervention_failure_rolls_back_and_can_retry(gap_confirmation, monkeypatch, owner, method):
    engine, run_id, gap_id, stage_id, checkpoint_id, lineage_id = gap_confirmation
    with create_isolated_session(bind_engine=engine) as db:
        args, kwargs = _gap_edit(db, run_id, gap_id, "Retry review")

    def interrupt(*args, **kwargs):
        raise RuntimeError("simulated interruption")

    with monkeypatch.context() as patch:
        patch.setattr(owner, method, interrupt)
        with create_isolated_session(bind_engine=engine) as db:
            with pytest.raises(RuntimeError, match="simulated interruption"):
                InterventionManager(db).apply_intervention(*args, **kwargs)

    with create_isolated_session(bind_engine=engine) as db:
        assert db.get(CandidateResearchGap, gap_id).description == "Orig desc"
        repo = WorkflowRepository(db)
        assert repo.get_stage(run_id, "retrieve_counterevidence").status == "completed"
        assert repo.get_checkpoint(checkpoint_id).status == "pending_approval"
        assert db.get(ArtifactLineageRecord, lineage_id).is_current
        assert not repo.list_interventions(run_id)
        assert InterventionManager(db).apply_intervention(*args, **kwargs).status == "applied"


@pytest.mark.parametrize("operation", ["resume", "transfer"])
def test_control_transition_waits_for_intervention_persistence(gap_confirmation, monkeypatch, operation):
    engine, run_id, gap_id, _, checkpoint_id, _ = gap_confirmation
    with create_isolated_session(bind_engine=engine) as db:
        args, kwargs = _gap_edit(db, run_id, gap_id, "Completed before control request")
        request_id = WorkflowRepository(db).get_run(run_id).research_request_id
    inside_mutation = Event()
    control_started = Event()
    release_mutation = Event()
    apply_change = InterventionManager._apply_domain_change

    def hold_before_commit(self, *args):
        changed = apply_change(self, *args)
        inside_mutation.set()
        assert release_mutation.wait(timeout=5)
        return changed

    monkeypatch.setattr(InterventionManager, "_apply_domain_change", hold_before_commit)

    def confirm():
        with create_isolated_session(bind_engine=engine) as db:
            return InterventionManager(db).apply_intervention(*args, **kwargs).status

    def control():
        assert inside_mutation.wait(timeout=5)
        with create_isolated_session(bind_engine=engine) as db:
            worker = WorkflowWorker(bind_engine=engine)
            monkeypatch.setattr(worker, "launch_background", lambda *args: None)
            orch = WorkflowOrchestrator(db, worker=worker)
            control_started.set()
            if operation == "resume":
                return asyncio.run(orch.resume_run(run_id)).status
            orch.cancel_run(run_id)
            new_run = orch.create_workflow_run(request_id)
            return asyncio.run(orch.start_run(new_run.id)).status

    with ThreadPoolExecutor(2) as pool:
        mutation_future = pool.submit(confirm)
        control_future = pool.submit(control)
        assert control_started.wait(timeout=5)
        release_mutation.set()
        assert mutation_future.result(timeout=10) == "applied"
        assert control_future.result(timeout=10) == "queued"

    with create_isolated_session(bind_engine=engine) as db:
        repo = WorkflowRepository(db)
        assert repo.get_checkpoint(checkpoint_id).status == "superseded"
        assert db.get(CandidateResearchGap, gap_id).title == "Completed before control request"
        assert [row.status for row in repo.list_interventions(run_id)] == ["applied"]
        if operation == "transfer":
            with pytest.raises(CrossProjectOwnershipError):
                InterventionManager(db).apply_intervention(*args, **kwargs)


def test_committed_intervention_survives_resume_failure(gap_confirmation, monkeypatch):
    engine, run_id, gap_id, _, checkpoint_id, _ = gap_confirmation
    with create_isolated_session(bind_engine=engine) as db:
        _, kwargs = _gap_edit(db, run_id, gap_id, "Persisted before resume")
    _override_app_db(engine)

    async def fail_to_resume(*args, **kwargs):
        raise ValueError("simulated interruption before dispatch")

    with monkeypatch.context() as patch:
        patch.setattr(WorkflowOrchestrator, "resume_run", fail_to_resume)
        response = TestClient(app).post(
            f"/api/workflows/{run_id}/interventions",
            json={
                "intervention_type": "edit_candidate_gap",
                "target_entity_type": "candidate_gap",
                "target_entity_id": gap_id,
                **kwargs,
            },
        )
        assert response.status_code == 200
        assert response.json()["status"] == "applied"

    with create_isolated_session(bind_engine=engine) as db:
        repo = WorkflowRepository(db)
        assert db.get(CandidateResearchGap, gap_id).title == "Persisted before resume"
        assert repo.get_checkpoint(checkpoint_id).status == "superseded"
        assert repo.get_run(run_id).status == "paused"
        assert len(repo.list_interventions(run_id)) == 1
        worker = WorkflowWorker(bind_engine=engine)
        monkeypatch.setattr(worker, "launch_background", lambda *args: None)
        assert asyncio.run(WorkflowOrchestrator(db, worker=worker).resume_run(run_id)).status == "queued"


def test_old_failed_workflow_cannot_reclaim_a_project(gap_confirmation):
    engine, run_id, gap_id, _, _, _ = gap_confirmation
    with create_isolated_session(bind_engine=engine) as db:
        repo = WorkflowRepository(db)
        run = repo.get_run(run_id)
        # A failed workflow releases its project; a later run can take over.
        run.status = "failed"
        db.commit()
        newer = WorkflowOrchestrator(db).create_workflow_run(run.research_request_id)
        assert repo.get_latest_run_for_request(run.research_request_id).id == newer.id
        with pytest.raises(CrossProjectOwnershipError):
            _gap_edit(db, run_id, gap_id, "Historical edit")
        with pytest.raises(ValueError, match="already owns"):
            asyncio.run(WorkflowOrchestrator(db).resume_run(run_id))


@pytest.mark.asyncio
async def test_mcp_scientific_commit_is_fenced_after_lease_transfer(tmp_path, monkeypatch):
    from backend.app.services.workflow.adapters.scientific_pipeline_adapter import STAGE_HANDLER_MAP

    engine = _new_temp_engine(str(tmp_path), "lease-transfer.db")
    entered = asyncio.Event()
    resume_old = asyncio.Event()
    handler = STAGE_HANDLER_MAP["plan_strategy"]
    seen = 0

    async def delayed(session, request_id, run_id):
        nonlocal seen
        seen += 1
        if seen == 1:
            entered.set()
            await resume_old.wait()
        return await handler(session, request_id, run_id)

    monkeypatch.setitem(STAGE_HANDLER_MAP, "plan_strategy", delayed)
    worker = WorkflowWorker(bind_engine=engine)
    try:
        with create_isolated_session(bind_engine=engine) as db:
            project = ResearchRequest(topic="Lease fence", objective="Check domain persistence",
                                      domain="AI", start_year=2020, end_year=2026)
            db.add(project)
            db.commit()
            request_id = project.id
            orch = WorkflowOrchestrator(db, worker=worker)
            run_id = orch.create_workflow_run(request_id).id
            await orch.start_run(run_id)
        task = worker._tasks[run_id]
        await asyncio.wait_for(entered.wait(), timeout=10)
        with create_isolated_session(bind_engine=engine) as db:
            repo = WorkflowRepository(db)
            run = repo.get_run(run_id)
            run.worker_lease_expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
            db.commit()
            assert repo.acquire_worker_lease(run_id, "replacement-worker")
            stage = repo.get_stage(run_id, "plan_strategy")
            repo.update_stage_status(stage.id, "running", increment_attempt=True)
            attempt = stage.attempt_count
        resume_old.set()
        await asyncio.wait_for(task, timeout=10)
        with create_isolated_session(bind_engine=engine) as db:
            assert db.scalar(select(SearchStrategy).where(SearchStrategy.request_id == request_id)) is None
            result = await tool_execute_workflow_stage_mcp(
                request_id, run_id, "plan_strategy", db=db, worker_owner="replacement-worker", stage_attempt=attempt
            )
            assert result["stage_status"] == "completed"
            rows = list(db.scalars(select(SearchStrategy).where(SearchStrategy.request_id == request_id)))
            assert [row.id for row in rows] == result["artifact_ids"]
            assert WorkflowRepository(db).get_run(run_id).worker_owner == "replacement-worker"
    finally:
        resume_old.set()
        engine.dispose()


@pytest.mark.asyncio
async def test_staged_pdf_atomic_retry_and_versioned_evidence(gap_confirmation, tmp_path, monkeypatch):
    engine, run_id, _, _, _, _ = gap_confirmation
    staging = tmp_path / "staged"
    monkeypatch.setattr(pdf_staging, "DEFAULT_STAGING_ROOT", staging)
    monkeypatch.setattr("backend.app.services.document.downloader.STORAGE_DIR", str(tmp_path / "pdfs"))
    content = synthetic_pdf_bytes()
    with create_isolated_session(bind_engine=engine) as db:
        run = WorkflowRepository(db).get_run(run_id)
        paper = Paper(request_id=run.research_request_id, title="Juniper cohort", normalized_title="juniper cohort",
                      authors=["Synthetic author"], abstract="We evaluate a simulated ICU cohort. The data are limited.",
                      has_abstract=True)
        db.add(paper)
        db.commit()
        paper_id = paper.id
        record = await EvidenceExtractionService(db).extract_paper_evidence(paper_id, force_backend="rule_based")
        abstract_id = record.id
        assert record.extraction_run.source_scope == "abstract_only"
        assert all(passage.page_number is None for passage in record.passages)
        staged = pdf_staging.stage_pdf_for_workflow_paper(
            db, workflow_run_id=run_id, paper_id=paper_id, filename="juniper.pdf", file_bytes=content
        )
        assert staged["extraction_status"] == "success"
        payload = {"paper_id": paper_id, "staged_upload_id": staged["staged_upload_id"]}
        args = run_id, "upload_paper_pdf", "paper", paper_id
        token = InterventionManager(db).validate_and_analyze_impact(*args, None, payload)["preview_snapshot_hash"]

    def fail_persistence(*args, **kwargs):
        raise RuntimeError("document commit interrupted")

    with monkeypatch.context() as patch:
        patch.setattr(DocumentRepository, "create_document", fail_persistence)
        with create_isolated_session(bind_engine=engine) as db:
            with pytest.raises(RuntimeError, match="document commit interrupted"):
                InterventionManager(db).apply_intervention(*args, structured_payload=payload, expected_version_token=token)

    with create_isolated_session(bind_engine=engine) as db:
        assert DocumentRepository(db).get_by_paper_id(paper_id) is None
        assert not WorkflowRepository(db).list_interventions(run_id)
        assert (staging / run_id / staged["staged_upload_id"] / "juniper.pdf").read_bytes() == content
        manager = InterventionManager(db)
        assert manager.apply_intervention(*args, structured_payload=payload, expected_version_token=token).status == "applied"
        document = DocumentRepository(db).get_by_paper_id(paper_id)
        assert document.extraction_status == "success" and document.page_count == 1
        assert document.file_hash_sha256 == staged["sha256"]
        assert KNOWN_PASSAGE in document.raw_text
        assert Path(document.file_path).read_bytes() == content
        record = await EvidenceExtractionService(db).extract_paper_evidence(paper_id, force_backend="rule_based")
        assert record.id != abstract_id
        assert record.extraction_run.document_id == document.id
        assert record.extraction_run.source_scope == "full_text"
        assert any(p.page_number == 1 and KNOWN_PASSAGE in (p.verbatim_passage or "") for p in record.passages)
        historical = db.get(EvidenceRecord, abstract_id)
        assert historical.extraction_run.source_scope == "abstract_only" and not historical.is_current
        assert all(p.page_number is None for p in historical.passages)
        token = manager.validate_and_analyze_impact(*args, None, payload)["preview_snapshot_hash"]
        with pytest.raises(pdf_staging.PdfStagingError, match="already been consumed"):
            manager.apply_intervention(*args, structured_payload=payload, expected_version_token=token)


@pytest.mark.parametrize("condition", ["empty", "invalid", "oversized", "corrupt", "foreign", "wrong-paper", "expired", "modified"])
def test_invalid_staged_pdf_never_persists_document(gap_confirmation, tmp_path, monkeypatch, condition):
    engine, run_id, _, _, _, _ = gap_confirmation
    monkeypatch.setattr(pdf_staging, "DEFAULT_STAGING_ROOT", tmp_path / "staged")
    content = synthetic_pdf_bytes()
    with create_isolated_session(bind_engine=engine) as db:
        request_id = WorkflowRepository(db).get_run(run_id).research_request_id
        paper = db.scalar(select(Paper).where(Paper.request_id == request_id))
        original_doc_id = DocumentRepository(db).get_by_paper_id(paper.id).id
        if condition in {"empty", "invalid", "oversized", "corrupt", "foreign"}:
            if condition == "oversized":
                monkeypatch.setattr(pdf_staging, "MAX_PDF_BYTES", len(content) - 1)
            file_bytes = {"empty": b"", "invalid": b"plain text", "corrupt": b"%PDF-1.7\nbroken"}.get(
                condition, content
            )
            paper_id = _seed_full_project_artifacts(db, "foreign")["paper"].id if condition == "foreign" else paper.id
            with pytest.raises(pdf_staging.PdfStagingError):
                pdf_staging.stage_pdf_for_workflow_paper(
                    db, workflow_run_id=run_id, paper_id=paper_id, filename="paper.pdf", file_bytes=file_bytes
                )
        else:
            staged = pdf_staging.stage_pdf_for_workflow_paper(
                db, workflow_run_id=run_id, paper_id=paper.id, filename="paper.pdf", file_bytes=content
            )
            staged_id = staged["staged_upload_id"]
            folder = pdf_staging.DEFAULT_STAGING_ROOT / run_id / staged_id
            target = paper
            if condition == "wrong-paper":
                target = Paper(request_id=request_id, title="Other paper", normalized_title="other paper")
                db.add(target)
                db.commit()
            elif condition == "modified":
                (folder / "paper.pdf").write_bytes(content + b"changed")
            else:
                manifest = folder / "manifest.json"
                values = json.loads(manifest.read_text(encoding="utf-8"))
                values["expires_at"] = "2000-01-01T00:00:00+00:00"
                manifest.write_text(json.dumps(values), encoding="utf-8")
            with pytest.raises(pdf_staging.PdfStagingError):
                pdf_staging.consume_staged_pdf_for_paper(
                    db, workflow_run_id=run_id, paper_id=target.id, staged_upload_id=staged_id
                )
        assert DocumentRepository(db).get_by_paper_id(paper.id).id == original_doc_id


def test_declared_interventions_persist_typed_payloads_and_history(tmp_path):
    engine = _new_temp_engine(str(tmp_path), "intervention-contracts.db")
    try:
        with create_isolated_session(bind_engine=engine) as db:
            data = _seed_full_project_artifacts(db, "contracts")
            repo = WorkflowRepository(db)
            manager = InterventionManager(db)
            run_id = data["wf"].id
            paper = data["paper"]
            gap = data["candidate_gap"]
            passage = data["evidence_passage"]
            counter = data["counterevidence_assessment"]
            claim = data["claim_verification_assessment"]
            relationship = data["claim_relationship"]
            assessment = data["gap_assessment"]
            section = data["report_section"]
            cases = [
                ("edit_strategy_queries", None, None, {"add_query_text": "Juniper calibration"}),
                ("screening_override", "paper", paper.id, {"decision": "excluded"}),
                ("add_user_paper", None, None, {"title": "Hand-selected synthetic article"}),
                ("edit_extracted_evidence", "evidence_passage", passage.id, {"verification_status": "flagged_incorrect"}),
                ("edit_candidate_gap", "candidate_gap", gap.id, {"title": "Reviewed gap", "description": "Revised gap scope"}),
                ("override_counterevidence", "counterevidence_assessment", counter.id, {"relevance_classification": "not_relevant"}),
                ("override_claim_verification", "claim_verification_assessment", claim.id, {"revised_outcome": "refuted"}),
                ("reject_claim_relationship", "claim_relationship", relationship.id, {"reject": True}),
                ("reject_claim_relationship", "claim_relationship", relationship.id, {"reject": False}),
                ("reclassify_gap_assessment", "gap_assessment", assessment.id, {
                    "revised_classification": "already_addressed_or_substantially_resolved",
                }),
                ("edit_report_section", "report_section", section.id, {
                    "report_id": section.report_id, "content_markdown": "Revised abstract for the synthetic manuscript.",
                }),
                ("adjust_scope_or_criteria", None, None, {"inclusion_criteria": ["Independent validation"]}),
                ("natural_language_instruction", None, None, {}),
            ]
            for kind, target_type, target_id, payload in cases:
                instruction = "set year range 2021-2025" if kind == "natural_language_instruction" else None
                args = (run_id, kind, target_type, target_id, instruction)
                preview = manager.validate_and_analyze_impact(*args, payload)
                assert preview["is_valid"], preview["validation_errors"]
                root = preview["impact_analysis"]["root_stages"][0]
                cp = repo.create_checkpoint(run_id, root, status="saved")
                result = manager.apply_intervention(
                    *args[:4], raw_instruction=instruction, structured_payload=payload,
                    expected_version_token=preview["preview_snapshot_hash"],
                )
                assert result.status == "applied" and result.applied_at is not None
                assert root in result.impact_analysis["affected_stages"]
                assert repo.get_checkpoint(cp.id).status == "superseded"
                if kind == "reject_claim_relationship":
                    assert relationship.is_rejected_by_reviewer is payload["reject"]

            assert data["screening_decision"].decision == "excluded"
            assert data["screening_decision"].original_decision == "included"
            assert db.scalar(select(Paper).where(Paper.title == "Hand-selected synthetic article")).paper_origin == "manual"
            assert db.scalar(select(StrategyQuery.id).where(StrategyQuery.query_text == "Juniper calibration"))
            assert passage.verification_status == "flagged_incorrect"
            assert (gap.title, gap.description) == ("Reviewed gap", "Revised gap scope")
            assert counter.relevance_classification == "not_relevant"
            assert (claim.verification_outcome, claim.original_automated_outcome) == ("contradicted", "supported")
            assert db.scalar(select(ClaimVerificationReview).where(
                ClaimVerificationReview.assessment_id == claim.id
            )).revised_outcome == "contradicted"
            assert relationship.verification_status == "human_confirmed"
            assert assessment.final_classification == "already_addressed_or_substantially_resolved"
            assert db.scalar(select(GapAssessmentReview).where(
                GapAssessmentReview.assessment_id == assessment.id
            )).original_classification == "strong_research_opportunity"
            assert section.content_markdown == "Revised abstract for the synthetic manuscript."
            assert len(section.versions) >= 1
            assert data["req"].inclusion_criteria == ["Independent validation"]
            assert (data["req"].start_year, data["req"].end_year) == (2021, 2025)
            assert len(repo.list_interventions(run_id)) == len(cases)
    finally:
        engine.dispose()


def test_def_11_08_mandatory_mutation_bound_version_tokens():
    """Verify missing tokens, changed payloads/targets, and mutations across every scientific artifact invalidate tokens."""
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = _new_temp_engine(tmpdir, "def_11_08.db")
        db = create_isolated_session(bind_engine=eng)
        try:
            a = _seed_full_project_artifacts(db, "VTOK")
            wf_id = a["wf"].id
            imgr = InterventionManager(db)

            # 1. Missing token rejected strictly
            with pytest.raises(VersionConflictError, match="Missing preview confirmation token"):
                imgr.apply_intervention(
                    workflow_run_id=wf_id,
                    intervention_type="adjust_scope_or_criteria",
                    structured_payload={"start_year": 2021},
                    expected_version_token=None,
                )

            # Helper asserting changing a mutable artifact invalidates a previously issued preview token
            def assert_invalidated_by(mutator):
                prev = imgr.validate_and_analyze_impact(
                    wf_id, "adjust_scope_or_criteria", None, None, None, {"start_year": 2021}
                )
                tok = prev["preview_snapshot_hash"]
                mutator()
                db.commit()
                with pytest.raises(VersionConflictError, match="Stale intervention conflict"):
                    imgr.apply_intervention(
                        workflow_run_id=wf_id,
                        intervention_type="adjust_scope_or_criteria",
                        structured_payload={"start_year": 2021},
                        expected_version_token=tok,
                    )

            assert_invalidated_by(lambda: setattr(a["screening_decision"], "decision", "excluded"))
            assert_invalidated_by(lambda: setattr(a["candidate_gap"], "description", "Mutated desc"))
            assert_invalidated_by(lambda: setattr(a["evidence_passage"], "verification_status", "user_verified"))
            assert_invalidated_by(lambda: setattr(a["counterevidence_assessment"], "relevance_classification", "direct_counterevidence"))
            assert_invalidated_by(lambda: setattr(a["claim_relationship"], "is_rejected_by_reviewer", True))
            assert_invalidated_by(lambda: setattr(a["report_section"], "content_markdown", "Edited prose"))
            assert_invalidated_by(lambda: setattr(a["req"], "inclusion_criteria", ["Empirical study", "English"]))

            # Changed payload or target rejected cleanly against previous preview token
            p_gap = imgr.validate_and_analyze_impact(
                wf_id,
                "edit_candidate_gap",
                "candidate_gap",
                a["candidate_gap"].id,
                None,
                {"gap_id": a["candidate_gap"].id, "revised_title": "Title A", "revised_description": "Desc A"},
            )
            with pytest.raises(VersionConflictError):
                imgr.apply_intervention(
                    workflow_run_id=wf_id,
                    intervention_type="edit_candidate_gap",
                    target_entity_type="candidate_gap",
                    target_entity_id=a["candidate_gap"].id,
                    structured_payload={"gap_id": a["candidate_gap"].id, "revised_title": "Title DIFFERENT", "revised_description": "Desc A"},
                    expected_version_token=p_gap["preview_snapshot_hash"],
                )

            # Successful confirm + repeated apply rejected (prevents duplicate mutation)
            rec = imgr.apply_intervention(
                workflow_run_id=wf_id,
                intervention_type="edit_candidate_gap",
                target_entity_type="candidate_gap",
                target_entity_id=a["candidate_gap"].id,
                structured_payload={"gap_id": a["candidate_gap"].id, "revised_title": "Title A", "revised_description": "Desc A"},
                expected_version_token=p_gap["preview_snapshot_hash"],
            )
            assert rec.status == "applied"
            with pytest.raises(VersionConflictError):
                imgr.apply_intervention(
                    workflow_run_id=wf_id,
                    intervention_type="edit_candidate_gap",
                    target_entity_type="candidate_gap",
                    target_entity_id=a["candidate_gap"].id,
                    structured_payload={"gap_id": a["candidate_gap"].id, "revised_title": "Title A", "revised_description": "Desc A"},
                    expected_version_token=p_gap["preview_snapshot_hash"],
                )
        finally:
            db.close()
            eng.dispose()


@pytest.mark.asyncio
async def test_def_11_09_cross_project_ownership_and_historical_workflow_isolation():
    """Rejects cross-project interventions across all 18 entity types, historical bypasses & mismatched MCP stage calls."""
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = _new_temp_engine(tmpdir, "def_11_09.db")
        db = create_isolated_session(bind_engine=eng)
        try:
            proj_a = _seed_full_project_artifacts(db, "ALPHA")
            proj_b = _seed_full_project_artifacts(db, "BETA")
            wf_a_id = proj_a["wf"].id
            imgr = InterventionManager(db)

            cross_cases = [
                ("screening_override", "paper", proj_b["paper"].id, {"decision": "excluded"}),
                ("screening_override", "screening_decision", proj_b["screening_decision"].id, {"paper_id": proj_b["paper"].id, "decision": "excluded"}),
                ("edit_strategy_queries", "search_strategy", proj_b["search_strategy"].id, {"add_query_text": "hack"}),
                ("edit_strategy_queries", "strategy_query", proj_b["strategy_query"].id, {"add_query_text": "hack"}),
                ("edit_extracted_evidence", "fulltext_document", proj_b["fulltext_document"].id, {"document_id": proj_b["fulltext_document"].id}),
                ("edit_extracted_evidence", "extraction_run", proj_b["extraction_run"].id, {"extraction_run_id": proj_b["extraction_run"].id}),
                ("edit_extracted_evidence", "evidence_record", proj_b["evidence_record"].id, {"human_notes": "hijack"}),
                ("edit_extracted_evidence", "evidence_passage", proj_b["evidence_passage"].id, {"passage_id": proj_b["evidence_passage"].id, "verification_status": "flagged_incorrect"}),
                ("edit_candidate_gap", "candidate_gap", proj_b["candidate_gap"].id, {"revised_title": "Hijacked"}),
                ("override_counterevidence", "counterevidence_publication", proj_b["counterevidence_publication"].id, {"assessment_id": proj_b["counterevidence_assessment"].id, "relevance_classification": "not_relevant"}),
                ("override_counterevidence", "counterevidence_assessment", proj_b["counterevidence_assessment"].id, {"relevance_classification": "not_relevant"}),
                ("override_claim_verification", "research_claim", proj_b["research_claim"].id, {"claim_id": proj_b["research_claim"].id, "assessment_id": proj_b["claim_verification_assessment"].id}),
                ("override_claim_verification", "claim_verification_assessment", proj_b["claim_verification_assessment"].id, {"revised_outcome": "contradicted"}),
                ("reject_claim_relationship", "claim_relationship", proj_b["claim_relationship"].id, {"reject": True}),
                ("reclassify_gap_assessment", "gap_assessment", proj_b["gap_assessment"].id, {"revised_classification": "already_addressed_or_substantially_resolved"}),
                ("edit_report_section", "research_report", proj_b["research_report"].id, {"report_id": proj_b["research_report"].id, "section_id": proj_b["report_section"].id, "content_markdown": "x"}),
                ("edit_report_section", "report_section", proj_b["report_section"].id, {"report_id": proj_b["research_report"].id, "content_markdown": "x"}),
                ("adjust_scope_or_criteria", "artifact_lineage", proj_b["artifact_lineage"].id, {"start_year": 2022}),
            ]

            for itype, etype, eid, payload in cross_cases:
                with pytest.raises(CrossProjectOwnershipError):
                    imgr.validate_and_analyze_impact(wf_a_id, itype, etype, eid, None, payload)

            # Verify HTTP route returns 403 and Project B gap title stayed untouched
            _override_app_db(eng)
            client = TestClient(app)
            r403 = client.post(
                f"/api/workflows/{wf_a_id}/interventions/preview",
                json={
                    "intervention_type": "edit_candidate_gap",
                    "target_entity_type": "candidate_gap",
                    "target_entity_id": proj_b["candidate_gap"].id,
                    "structured_payload": {"revised_title": "X"},
                },
            )
            assert r403.status_code == 403
            db.refresh(proj_b["candidate_gap"])
            assert proj_b["candidate_gap"].title == "Gap BETA"

            # Conflicting target_entity_id vs payload ID rejected
            bad_conflict = imgr.validate_and_analyze_impact(
                wf_a_id,
                "edit_candidate_gap",
                "candidate_gap",
                proj_a["candidate_gap"].id,
                None,
                {"gap_id": "other-gap-id", "revised_title": "Title"},
            )
            assert bad_conflict["is_valid"] is False
            assert any("Conflicting target identifier" in e for e in bad_conflict["validation_errors"])

            # Historical failed workflow cannot mutate project when newer workflow owns project
            wf_a_old = proj_a["wf"]
            WorkflowRepository(db).transition_run_status(wf_a_old.id, "running")
            WorkflowRepository(db).transition_run_status(wf_a_old.id, "failed")
            wf_a_new = WorkflowOrchestrator(db).create_workflow_run(proj_a["req"].id, execution_mode="autonomous")
            assert wf_a_new.id != wf_a_old.id
            WorkflowRepository(db).transition_run_status(wf_a_new.id, "running")
            WorkflowRepository(db).transition_run_status(wf_a_new.id, "paused")
            with pytest.raises(CrossProjectOwnershipError):
                imgr.validate_and_analyze_impact(
                    wf_a_old.id, "adjust_scope_or_criteria", None, None, None, {"start_year": 2023}
                )

            # Direct MCP stage invocation rejects mismatched request_id vs run_id
            with pytest.raises(ValueError, match="Workflow ownership mismatch"):
                await tool_execute_workflow_stage_mcp(proj_b["req"].id, wf_a_new.id, "plan_strategy", db=db)
        finally:
            app.dependency_overrides.clear()
            db.close()
            eng.dispose()


@pytest.mark.asyncio
async def test_def_11_10_single_authoritative_report_approval_path():
    """Tests all 10 final report approval scenarios including blocking generic approve_checkpoint."""
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = _new_temp_engine(tmpdir, "def_11_10.db")
        db = create_isolated_session(bind_engine=eng)
        try:
            a = _seed_full_project_artifacts(db, "FINAL")
            b = _seed_full_project_artifacts(db, "OTHER_PROJ")
            wf_id = a["wf"].id
            repo = WorkflowRepository(db)

            # Prepare generate_report output + final_approval_gate pending checkpoint on wf_A
            gen_stage = repo.get_stage(wf_id, "generate_report")
            final_stage = repo.get_stage(wf_id, "final_approval_gate")
            rep_orch = ReportOrchestrator(db)
            rep_v1 = rep_orch.create_report(a["req"].id)
            # Mark rep_v1 historical/superseded and create rep_v2 as current validatable report
            rep_v1.is_current = False
            db.commit()
            rep_v2 = rep_orch.create_report(a["req"].id)
            rep_v2 = rep_orch.generate_complete_report(rep_v2.id)

            repo.update_stage_status(gen_stage.id, "completed", output_artifact_ids=[rep_v2.id])
            repo.update_stage_status(final_stage.id, "waiting_approval")
            cp_final = repo.create_checkpoint(
                wf_id, "final_approval_gate", "approval_gate", "pending_approval", stage_execution_id=final_stage.id
            )
            repo.transition_run_status(wf_id, "waiting_for_approval", current_stage_key="final_approval_gate")

            orch = WorkflowOrchestrator(db)
            amgr = ApprovalManager(db)

            # 2. Generic approve_checkpoint at final_approval_gate MUST FAIL
            with pytest.raises(ValueError, match="final_approval_gate cannot be approved via generic checkpoint approval"):
                await orch.approve_checkpoint(wf_id, cp_final.id, decision_by="bypass_tester")
            with pytest.raises(ValueError, match="Resolve required workflow approvals"):
                await orch.resume_run(wf_id)
            with pytest.raises(ValueError, match="are required"):
                amgr.finalize_report_with_human_approval(wf_id, rep_v2.id)

            # 3. Wrong/superseded report from SAME project MUST FAIL
            with pytest.raises(ValueError, match="historical/superseded"):
                amgr.finalize_report_with_human_approval(wf_id, rep_v1.id, **report_confirmation(db, rep_v1))

            # 4. Report from ANOTHER project MUST FAIL
            with pytest.raises(ValueError, match="does not belong"):
                foreign = b["research_report"]
                amgr.finalize_report_with_human_approval(wf_id, foreign.id, **report_confirmation(db, foreign))

            approved_input = report_confirmation(db, rep_v2)
            with pytest.raises(ValueError, match="snapshot mismatch"):
                amgr.finalize_report_with_human_approval(
                    wf_id, rep_v2.id, **{**approved_input, "expected_snapshot_hash": "wrong"}
                )
            section = rep_v2.sections[0]
            original = section.content_markdown
            section.content_markdown = original + "\n\nNew text after review."
            db.commit()
            with pytest.raises(ValueError, match="snapshot mismatch"):
                amgr.finalize_report_with_human_approval(wf_id, rep_v2.id, **approved_input)
            section.content_markdown = original
            db.commit()
            repo.update_stage_status(gen_stage.id, "completed", output_artifact_ids=[])
            with pytest.raises(ValueError, match="identified report"):
                amgr.finalize_report_with_human_approval(wf_id, rep_v2.id, **approved_input)
            repo.update_stage_status(gen_stage.id, "completed", output_artifact_ids=[rep_v2.id])
            repo.acquire_worker_lease(wf_id, "active-lease")
            with pytest.raises(ValueError, match="no worker lease"):
                amgr.finalize_report_with_human_approval(wf_id, rep_v2.id, **approved_input)
            repo.release_worker_lease(wf_id, "active-lease")

            # 6. Stale report MUST FAIL
            rep_v2.is_stale = True
            db.commit()
            with pytest.raises(ValueError, match="mandatory validation gates|stale"):
                amgr.finalize_report_with_human_approval(wf_id, rep_v2.id, **approved_input)
            rep_v2.is_stale = False
            db.commit()

            # 7. Critical validation failure MUST FAIL (patch validator to return can_finalize=False)
            from unittest.mock import patch
            from backend.app.models.report import ReportValidationResult

            def _failing_val(report, ctx, cit_summary, ack=None):
                return {
                    "report_version": report.report_version,
                    "validation_type": "strict_gate",
                    "passed": False,
                    "can_finalize": False,
                    "critical_failures": ["Critical citation grounding failure"],
                    "warnings": [],
                    "acknowledged_warnings": [],
                    "quality_dimensions": {},
                    "dimension_mean_indicator": 0.2,
                }

            with patch.object(rep_orch.validator.__class__, "run_full_validation", side_effect=_failing_val):
                with pytest.raises(ValueError, match="mandatory validation gates"):
                    amgr.finalize_report_with_human_approval(wf_id, rep_v2.id, **approved_input)

            # 8. Expected version / snapshot mismatch MUST FAIL
            with pytest.raises(ValueError, match="version mismatch"):
                amgr.finalize_report_with_human_approval(
                    wf_id, rep_v2.id, **{**approved_input, "expected_report_version": 999}
                )

            with patch.object(WorkflowRepository, "resolve_checkpoint", side_effect=RuntimeError("lost before checkpoint")):
                with pytest.raises(RuntimeError, match="lost before checkpoint"):
                    amgr.finalize_report_with_human_approval(wf_id, rep_v2.id, **approved_input)
            assert db.get(ResearchReport, rep_v2.id).status != "finalized"
            assert repo.get_checkpoint(cp_final.id).status == "pending_approval"

            # 10. Crash recovery simulation: finalize rep_v2 directly BEFORE resolving final checkpoint, then run ApprovalManager
            with pytest.raises(ValueError, match="Workflow-owned"):
                rep_orch.finalize_report(rep_v2.id, reviewer_id="recovering_user")
            rep_orch._finalize_report(rep_v2.id, "recovering_user", [], "Legacy partial finalization")
            assert db.get(ResearchReport, rep_v2.id).status == "finalized"
            approved_input = report_confirmation(db, rep_v2)
            report_id = rep_v2.id
            start_together = Barrier(2, timeout=5)

            def finalize():
                with create_isolated_session(bind_engine=eng) as concurrent_db:
                    start_together.wait()
                    return ApprovalManager(concurrent_db).finalize_report_with_human_approval(
                        wf_id, report_id, reviewer_id="recovering_user", **approved_input
                    ).status

            with ThreadPoolExecutor(2) as pool:
                requests = [pool.submit(finalize) for _ in range(2)]
                assert [request.result(timeout=10) for request in requests] == ["finalized", "finalized"]
            db.expire_all()
            final_wf = repo.get_run(wf_id)
            assert final_wf.status == "completed"
            assert repo.get_checkpoint(cp_final.id).status == "approved"
            assert repo.get_checkpoint(cp_final.id).state_snapshot["final_approval"]["reviewed_snapshot_hash"] == (
                approved_input["expected_snapshot_hash"]
            )
            assert repo.get_stage(wf_id, "final_approval_gate").status == "completed"
            assert sum(event.event_type == "run_completed" for event in final_wf.events) == 1

            # 9. Repeated finalization after completion returns safely/idempotently without creating duplicate finalized state
            again = amgr.finalize_report_with_human_approval(
                wf_id, rep_v2.id, reviewer_id="recovering_user", **approved_input
            )
            assert again.status == "finalized"
            assert rep_orch.reviewed_revision_hash(again) == approved_input["expected_snapshot_hash"]
            for mutate in (
                lambda: rep_orch.change_citation_style(report_id, "IEEE"),
                lambda: rep_orch.cancel_report(report_id),
                lambda: rep_orch.generate_complete_report(report_id),
                lambda: rep_orch.update_outline(report_id, []),
                lambda: rep_orch.edit_section(report_id, again.sections[0].id, "Unexpected change"),
            ):
                with pytest.raises(ValueError, match="immutable"):
                    mutate()
            assert rep_orch.reviewed_revision_hash(again) == approved_input["expected_snapshot_hash"]

            # 5. Cancelled workflow CANNOT finalize report
            orch.cancel_run(b["wf"].id, "Cancelled by researcher")
            with pytest.raises(ValueError, match="cancelled workflow"):
                amgr.finalize_report_with_human_approval(
                    b["wf"].id, b["research_report"].id, **report_confirmation(db, b["research_report"])
                )
        finally:
            db.close()
            eng.dispose()
