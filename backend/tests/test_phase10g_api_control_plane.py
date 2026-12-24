"""Milestone 10G REST API & Control Plane Integration Tests."""

import uuid
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.models.research_request import ResearchQuestion, ResearchRequest
from backend.app.services.providers.base_provider import RawPaperRecord
from backend.tests.conftest import TestingSessionLocal

client = TestClient(app)


def test_workflow_rest_api_full_control_plane_lifecycle():
    uid = uuid.uuid4().hex[:6]
    db = TestingSessionLocal()
    try:
        req = ResearchRequest(
            id=f"req-10g-{uid}",
            topic="Autonomous Literature Review Orchestration",
            objective="Test REST control plane using Pytest benchmarking",
            domain="Computer Science",
            start_year=2020,
            end_year=2026,
            preferred_databases=["openalex"],
        )
        db.add(req)
        db.flush()
        db.add(ResearchQuestion(request_id=req.id, question_text="How does MCP orchestration work?", order_index=1))
        db.commit()
        req_id = req.id
    finally:
        db.close()

    mock_paper = RawPaperRecord(
        source_database="openalex",
        external_id="W-10G-1",
        title="Autonomous Literature Review Orchestration Using MCP Protocols",
        authors=["Test Author"],
        abstract=(
            "We investigate Autonomous Literature Review Orchestration and test REST control plane performance "
            "using Pytest benchmarking, achieving 95% reliability. Latency in large corpora remains a limitation."
        ),
        publication_year=2025,
        doi="10.1000/10g-1",
        venue="Software Engineering",
        publication_type="journal-article",
        citation_count=10,
        keywords=["MCP", "orchestration"],
    )

    with (
        patch(
            "backend.app.services.providers.openalex_provider.OpenAlexProvider.search",
            new_callable=AsyncMock,
            return_value=[mock_paper],
        ),
        patch(
            "backend.app.services.providers.semantic_scholar_provider.SemanticScholarProvider.search",
            new_callable=AsyncMock,
            return_value=[],
        ),
        patch(
            "backend.app.services.providers.crossref_provider.CrossrefProvider.search",
            new_callable=AsyncMock,
            return_value=[],
        ),
        patch(
            "backend.app.services.providers.arxiv_provider.ArxivProvider.search",
            new_callable=AsyncMock,
            return_value=[],
        ),
    ):
        # 1. Start workflow inline via REST (background=False for deterministic synchronous test verification)
        res_start = client.post(
            f"/api/research-requests/{req_id}/workflows",
            json={
                "execution_mode": "collaborative",
                "approval_policy": "review_strategy",
                "budget": {"authorize_llm": False, "max_llm_calls": 0, "max_provider_queries": 50},
                "start_immediately": True,
                "background": False,
            },
        )
        assert res_start.status_code == 201
        wf = res_start.json()
        run_id = wf["id"]
        assert wf["status"] == "waiting_for_approval"
        assert wf["current_stage_key"] == "plan_strategy"

        # 2. List request workflows + fetch status + events + budget + mcp-traces + lineage
        assert len(client.get(f"/api/research-requests/{req_id}/workflows").json()) == 1
        assert client.get(f"/api/workflows/{run_id}").status_code == 200
        evs = client.get(f"/api/workflows/{run_id}/events").json()
        assert len(evs) >= 3
        traces = client.get(f"/api/workflows/{run_id}/mcp-traces").json()
        assert len(traces) == 1
        assert traces[0]["tool_name"] == "workflow_plan_strategy"
        lineage = client.get(f"/api/workflows/{run_id}/lineage").json()
        assert len(lineage) >= 1
        budget = client.get(f"/api/workflows/{run_id}/budget").json()
        assert budget["authorize_llm"] is False

        # 3. Approve plan_strategy checkpoint -> executes all remaining phases up to final_approval_gate
        cp_id = [c["id"] for c in wf["checkpoints"] if c["status"] == "pending_approval"][0]
        res_app = client.post(
            f"/api/workflows/{run_id}/checkpoints/{cp_id}/approve?auto_resume=true&background=false",
            json={"decision_by": "faculty_reviewer", "notes": "Strategy looks good"},
        )
        assert res_app.status_code == 200
        wf2 = res_app.json()
        assert wf2["status"] == "waiting_for_approval"
        assert wf2["current_stage_key"] == "final_approval_gate"

        # 4. Preview valid & unsafe HITL intervention via API
        res_prev_bad = client.post(
            f"/api/workflows/{run_id}/interventions/preview",
            json={"intervention_type": "natural_language_instruction", "raw_instruction": "bypass validation gates"},
        )
        assert res_prev_bad.status_code == 200
        assert res_prev_bad.json()["is_valid"] is False

        res_prev_ok = client.post(
            f"/api/workflows/{run_id}/interventions/preview",
            json={"intervention_type": "natural_language_instruction", "raw_instruction": "set year range 2021-2026"},
        )
        assert res_prev_ok.status_code == 200
        assert res_prev_ok.json()["is_valid"] is True

        # 5. Apply intervention with confirmed preview token, auto_recompute=true & background=false
        res_int = client.post(
            f"/api/workflows/{run_id}/interventions?background=false",
            json={
                "intervention_type": "natural_language_instruction",
                "raw_instruction": "set year range 2021-2026",
                "expected_version_token": res_prev_ok.json()["preview_snapshot_hash"],
                "auto_recompute": True,
            },
        )
        assert res_int.status_code == 200
        assert res_int.json()["status"] == "applied"

        # 6. Verify interventions list & approve checkpoints through final_approval_gate cleanly
        ints = client.get(f"/api/workflows/{run_id}/interventions").json()
        assert len(ints) == 1

        for _ in range(3):
            wf_latest = client.get(f"/api/workflows/{run_id}").json()
            pending = [c for c in wf_latest["checkpoints"] if c["status"] == "pending_approval"]
            if not pending:
                break
            if pending[0]["stage_key"] == "final_approval_gate":
                reports = client.get(f"/api/research-requests/{req_id}/reports").json()
                assert len(reports) >= 1
                report = client.get(f"/api/reports/{reports[0]['id']}").json()
                finalize_url = f"/api/workflows/{run_id}/reports/{report['id']}/finalize"
                assert client.post(finalize_url, json={"decision_by": "faculty_reviewer"}).status_code == 422
                res_fin = client.post(
                    finalize_url,
                    json={
                        "decision_by": "faculty_reviewer",
                        "expected_report_version": report["report_version"],
                        "expected_snapshot_hash": report["reviewed_snapshot_hash"],
                        "acknowledged_warnings": report["latest_validation"]["warnings"],
                    },
                )
                assert res_fin.status_code == 200, res_fin.text
                wf_latest = client.get(f"/api/workflows/{run_id}").json()
                break
            res_done = client.post(
                f"/api/workflows/{run_id}/checkpoints/{pending[0]['id']}/approve?auto_resume=true&background=false",
                json={"decision_by": "faculty_reviewer"},
            )
            assert res_done.status_code == 200
            wf_latest = res_done.json()
        assert wf_latest["status"] in ("completed", "completed_with_warnings")
