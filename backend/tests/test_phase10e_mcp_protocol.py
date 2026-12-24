"""Milestone 10E Tests — Genuine MCP Protocol Client (stdio & memory streams), Contract Parity & Lost-Response Reconciliation."""

import os
import tempfile
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select

from backend.app.main import app
from backend.app.models.base import utc_now
from backend.app.models.paper import Paper
from backend.app.models.research_request import ResearchQuestion, ResearchRequest
from backend.app.models.screening import ScreeningRun
from backend.app.models.search_strategy import SearchStrategy
from backend.app.services.mcp.client import McpInvocationTimeoutError, McpProtocolClient
from backend.app.services.mcp.execution_adapter import McpToolExecutionAdapter
from backend.app.services.mcp.tool_contracts import compute_arguments_digest
from backend.app.services.persistence.database import create_isolated_session, init_db
from backend.app.services.persistence.workflow_repository import WorkflowRepository

client = TestClient(app)


def test_live_mcp_tool_discovery_and_secret_redaction():
    res = client.get("/api/mcp/tools")
    assert res.status_code == 200
    data = res.json()
    assert data["tool_count"] >= 96
    assert data["live_registered_count"] >= 103
    names = {t["name"] for t in data["tools"]}
    assert "execute_workflow_stage" in names
    assert "workflow_plan_strategy" in names
    assert "workflow_build_evidence_graph" in names

    d1 = compute_arguments_digest({"request_id": "r1", "api_key": "secret-123"})
    d2 = compute_arguments_digest({"request_id": "r1", "api_key": "different-secret"})
    assert d1 == d2


@pytest.mark.asyncio
async def test_real_stdio_mcp_subprocess_discovery_and_stage_execution():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "mcp_stdio_10e.db")
        db_url = f"sqlite:///{db_path}"
        eng = create_engine(db_url, connect_args={"check_same_thread": False})
        init_db(target_engine=eng)

        sess = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(
                id=f"req-stdio-{uuid.uuid4().hex[:6]}",
                topic="Federated Learning Privacy Guarantees",
                objective="Audit differential privacy budgets",
                domain="Computer Science",
                start_year=2020,
                end_year=2026,
                preferred_databases=["openalex", "arxiv"],
            )
            sess.add(req)
            sess.flush()
            sess.add(
                ResearchQuestion(
                    request_id=req.id,
                    question_text="How do privacy budgets affect utility in federated clinical models?",
                    order_index=1,
                )
            )
            sess.commit()

            wf_run = WorkflowRepository(sess).create_run(
                research_request_id=req.id,
                execution_mode="autonomous",
                approval_policy="auto_draft",
                checkpoint_policies={},
                configuration_snapshot={"mcp_transport": "stdio"},
            )
            req_id = req.id
            run_id = wf_run.id
        finally:
            sess.close()

        try:
            # Spawn real Python MCPServer subprocess over stdio ClientSession
            mcp_client = McpProtocolClient(transport="stdio", database_url=db_url, call_timeout_seconds=30.0)
            discovered = await mcp_client.discover_tools()
            assert "workflow_plan_strategy" in discovered
            assert "search_openalex" in discovered
            assert "required" in discovered["workflow_plan_strategy"]["inputSchema"]

            # Contract check rejects unknown tools or missing args before dispatch
            with pytest.raises(ValueError, match="missing required arguments"):
                await mcp_client.call_tool("workflow_plan_strategy", {"request_id": req_id}, correlation_id="corr-bad")

            # Execute real stdio workflow_plan_strategy tool against isolated test SQLite DB
            sess2 = create_isolated_session(bind_engine=eng)
            try:
                stage = WorkflowRepository(sess2).get_stage(run_id, "plan_strategy")
                adapter = McpToolExecutionAdapter(sess2, transport="stdio", call_timeout_seconds=30.0)
                out = await adapter.execute_tool(
                    tool_name="workflow_plan_strategy",
                    arguments=claim_stage_for_protocol_test(sess2, run_id, stage),
                    workflow_run_id=run_id,
                    stage=stage,
                )
                assert out["stage_status"] == "completed"

                # Verify strategy persisted by subprocess is readable from parent session + trace recorded
                strat = sess2.scalars(select(SearchStrategy).where(SearchStrategy.request_id == req_id)).first()
                assert strat is not None
                assert len(strat.queries) >= 2

                traces = WorkflowRepository(sess2).list_mcp_traces(run_id)
                assert len(traces) == 1
                assert traces[0].transport == "mcp_stdio"
                assert traces[0].status == "succeeded"
                assert traces[0].tool_name == "workflow_plan_strategy"
            finally:
                sess2.close()
        finally:
            eng.dispose()


@pytest.mark.asyncio
async def test_mcp_lost_response_timeout_reconciles_persisted_artifact():
    with tempfile.TemporaryDirectory() as tmpdir:
        eng = create_engine(
            f"sqlite:///{os.path.join(tmpdir, 'mcp_reconcile.db')}",
            connect_args={"check_same_thread": False},
        )
        init_db(target_engine=eng)
        db = create_isolated_session(bind_engine=eng)
        try:
            req = ResearchRequest(topic="Lost Resp", objective="Obj", domain="AI", start_year=2020, end_year=2026)
            db.add(req)
            db.commit()
            repo = WorkflowRepository(db)
            run = repo.create_run(req.id, "autonomous", "auto_draft", {}, {})
            stage = repo.get_stage(run.id, "screen_literature")
            repo.update_stage_status(stage.id, "running", increment_attempt=True)

            # Simulate remote MCP tool committed ScreeningRun before response channel timed out
            srun = ScreeningRun(
                request_id=req.id,
                total_papers=2,
                included_count=2,
                excluded_count=0,
                review_needed_count=0,
                executed_at=utc_now(),
            )
            db.add(srun)
            db.commit()

            adapter = McpToolExecutionAdapter(db, transport="memory")
            with patch(
                "backend.app.services.mcp.client.McpProtocolClient.call_tool",
                new_callable=AsyncMock,
                side_effect=McpInvocationTimeoutError("workflow_screen_literature", 1.0, "corr-lost"),
            ):
                reconciled = await adapter.execute_tool(
                    tool_name="workflow_screen_literature",
                    arguments={"request_id": req.id, "run_id": run.id},
                    workflow_run_id=run.id,
                    stage=stage,
                )
            assert reconciled["summary"]["reconciled_after_crash"] is True
            assert srun.id in reconciled["artifact_ids"]

            traces = repo.list_mcp_traces(run.id)
            assert traces[-1].status == "reconciled"
        finally:
            db.close()
            eng.dispose()
from backend.tests.workflow_support import claim_stage_for_protocol_test
