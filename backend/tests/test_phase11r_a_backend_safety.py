"""Phase 11R-A Critical Backend Safety Regression Suite (DEF-11-07, DEF-11-08, DEF-11-09, DEF-11-10).

Tests cooperative safe pause boundaries, worker lease fencing, mandatory mutation-bound version tokens
across all mutable scientific artifacts, cross-project & historical workflow ownership enforcement,
and the single authoritative report-finalization gate against isolated temporary SQLite DBs.
"""

import asyncio
import os
import tempfile
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.app.main import app
from backend.app.models.claim_verification import (
    ClaimEvidenceRelationship,
    ClaimVerificationAssessment,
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
    ResearchGapAssessment,
)
from backend.app.models.paper import Paper
from backend.app.models.report import ReportSection, ResearchReport
from backend.app.models.research_request import ResearchRequest
from backend.app.models.screening import ScreeningDecision, ScreeningRun
from backend.app.models.search_strategy import SearchStrategy, StrategyQuery
from backend.app.models.synthesis import CandidateResearchGap, SynthesisRun
from backend.app.models.workflow import ArtifactLineageRecord, ResearchWorkflowRun
from backend.app.services.mcp.tools import tool_execute_workflow_stage_mcp
from backend.app.services.persistence.database import create_isolated_session, get_db, init_db
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
from backend.app.services.workflow.approval_manager import ApprovalManager
from backend.app.services.workflow.intervention_manager import (
    CrossProjectOwnershipError,
    InterventionManager,
    VersionConflictError,
    WorkflowBoundaryError,
)
from backend.app.services.workflow.workflow_orchestrator import WorkflowOrchestrator
from backend.app.services.workflow.workflow_worker import WorkflowWorker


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

            # 3. Wrong/superseded report from SAME project MUST FAIL
            with pytest.raises(ValueError, match="historical/superseded"):
                amgr.finalize_report_with_human_approval(wf_id, rep_v1.id)

            # 4. Report from ANOTHER project MUST FAIL
            with pytest.raises(ValueError, match="does not belong"):
                amgr.finalize_report_with_human_approval(wf_id, b["research_report"].id)

            # 6. Stale report MUST FAIL
            rep_v2.is_stale = True
            db.commit()
            with pytest.raises(ValueError, match="mandatory validation gates|stale"):
                amgr.finalize_report_with_human_approval(wf_id, rep_v2.id)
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
                    amgr.finalize_report_with_human_approval(wf_id, rep_v2.id)

            # 8. Expected version / snapshot mismatch MUST FAIL
            with pytest.raises(ValueError, match="version mismatch"):
                amgr.finalize_report_with_human_approval(wf_id, rep_v2.id, expected_report_version=999)

            # 10. Crash recovery simulation: finalize rep_v2 directly BEFORE resolving final checkpoint, then run ApprovalManager
            rep_orch.finalize_report(rep_v2.id, reviewer_id="recovering_user")
            assert db.get(ResearchReport, rep_v2.id).status == "finalized"
            completed_rep = amgr.finalize_report_with_human_approval(wf_id, rep_v2.id, reviewer_id="recovering_user")
            assert completed_rep.status == "finalized"
            final_wf = repo.get_run(wf_id)
            assert final_wf.status == "completed"
            assert repo.get_checkpoint(cp_final.id).status == "approved"
            assert repo.get_stage(wf_id, "final_approval_gate").status == "completed"

            # 9. Repeated finalization after completion returns safely/idempotently without creating duplicate finalized state
            again = amgr.finalize_report_with_human_approval(wf_id, rep_v2.id, reviewer_id="recovering_user")
            assert again.status == "finalized"

            # 5. Cancelled workflow CANNOT finalize report
            orch.cancel_run(b["wf"].id, "Cancelled by researcher")
            with pytest.raises(ValueError, match="cancelled workflow"):
                amgr.finalize_report_with_human_approval(b["wf"].id, b["research_report"].id)
        finally:
            db.close()
            eng.dispose()
