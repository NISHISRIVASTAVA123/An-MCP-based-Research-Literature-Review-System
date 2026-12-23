"""Focused regression tests for Phase 11 additive backend integration contracts."""

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import EvidenceRecord, ExtractionRun
from backend.app.models.paper import Paper
from backend.app.models.research_request import ResearchRequest
from backend.app.models.workflow import ResearchWorkflowRun
from backend.tests.conftest import TestingSessionLocal


def test_phase11_additive_request_summary_paper_origin_and_bulk_evidence_library():
    """Verify summary counts, paper_origin/in_timeframe fields, and bulk evidence-library endpoint."""
    db = TestingSessionLocal()
    try:
        req = ResearchRequest(
            topic="Clinical Decision Support Explainability",
            objective="Evaluate post-hoc explainability gaps in ICU alert workflows.",
            domain="Healthcare",
            start_year=2020,
            end_year=2025,
            citation_style="APA",
        )
        db.add(req)
        db.commit()
        db.refresh(req)

        p1 = Paper(
            request_id=req.id,
            title="ICU Alert Calibration Study",
            normalized_title="icu alert calibration study",
            authors=["Dr. Patel"],
            publication_year=2023,
            paper_origin="initial_search",
        )
        p2 = Paper(
            request_id=req.id,
            title="Out-of-Window Counterevidence Meta-Analysis",
            normalized_title="out-of-window counterevidence meta-analysis",
            authors=["Dr. Kim"],
            publication_year=2018,
            paper_origin="counterevidence",
        )
        db.add_all([p1, p2])
        db.commit()
        db.refresh(p1)
        db.refresh(p2)

        run = ExtractionRun(
            paper_id=p1.id,
            source_scope="abstract_only",
            extractor_backend="rule_based",
            status="completed",
        )
        db.add(run)
        db.commit()
        db.refresh(run)

        ev = EvidenceRecord(
            paper_id=p1.id,
            extraction_run_id=run.id,
            research_objective={"problem_statement": "Reduce ICU false alarms."},
        )
        doc = FulltextDocument(
            paper_id=p1.id,
            source_type="open_access_url",
            extraction_status="no_access",
            error_details="Paywalled publisher PDF",
        )
        wf = ResearchWorkflowRun(
            research_request_id=req.id,
            execution_mode="collaborative",
            approval_policy="collaborative",
            status="waiting_for_approval",
            current_stage_key="screening",
        )
        db.add_all([ev, doc, wf])
        db.commit()

        client = TestClient(app)

        # 1. ResearchRequestSummary additive fields
        res_list = client.get("/api/research-requests")
        assert res_list.status_code == 200
        matched = [item for item in res_list.json() if item["id"] == req.id]
        assert len(matched) == 1
        summary = matched[0]
        assert summary["initial_papers_count"] == 1
        assert summary["counterevidence_papers_count"] == 1
        assert summary["latest_workflow_id"] == wf.id
        assert summary["latest_workflow_status"] == "waiting_for_approval"
        assert summary["latest_execution_mode"] == "collaborative"
        assert summary["latest_stage_key"] == "screening"
        assert summary["has_report"] is False

        # 2. PaperResponse paper_origin and in_timeframe
        res_papers = client.get(f"/api/research-requests/{req.id}/papers")
        assert res_papers.status_code == 200
        papers_by_id = {p["id"]: p for p in res_papers.json()["items"]}
        assert papers_by_id[p1.id]["paper_origin"] == "initial_search"
        assert papers_by_id[p1.id]["in_timeframe"] is True
        assert papers_by_id[p2.id]["paper_origin"] == "counterevidence"
        assert papers_by_id[p2.id]["in_timeframe"] is False
        assert "2018" in (papers_by_id[p2.id]["publication_scope_note"] or "")

        # 3. Bulk evidence-library endpoint
        res_bulk = client.get(f"/api/research-requests/{req.id}/evidence-library")
        assert res_bulk.status_code == 200
        payload = res_bulk.json()
        assert len(payload["records"]) == 1
        assert payload["records"][0]["paper_id"] == p1.id
        assert payload["document_statuses"][p1.id]["extraction_status"] == "no_access"
    finally:
        db.close()
