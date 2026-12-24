"""Regression tests for Milestone 11R-E workflow event pagination and filtering."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.models.base import Base
from backend.app.models.research_request import ResearchRequest
from backend.app.services.persistence.database import get_db
from backend.app.services.persistence.workflow_repository import WorkflowRepository


@pytest.fixture()
def events_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestingSession() as db:
        req = ResearchRequest(
            id="req-ev-1",
            topic="Event Pagination Check",
            objective="Verify full workflow event history and server filters.",
            domain="AI",
            start_year=2020,
            end_year=2026,
            max_papers=10,
            citation_style="APA",
        )
        db.add(req)
        db.commit()

        repo = WorkflowRepository(db)
        run = repo.create_run(
            req.id,
            execution_mode="autonomous",
            approval_policy="auto_draft",
            checkpoint_policies={},
            configuration_snapshot={},
        )
        for idx in range(1, 16):
            sev = "warning" if idx % 3 == 0 else ("error" if idx == 10 else "info")
            ev_type = "stage_completed" if idx % 2 == 0 else "stage_started"
            repo.append_event(run.id, ev_type, f"Event message #{idx}", severity=sev)
        run_id = run.id

    client = TestClient(app)
    yield client, run_id
    app.dependency_overrides.clear()


def test_def_11_20_events_pagination_and_filtering(events_client):
    client, run_id = events_client

    # Verify latest slice using before_seq returns ascending order prior to cursor
    res_before = client.get(f"/api/workflows/{run_id}/events?before_seq=8&limit=4")
    assert res_before.status_code == 200
    rows = res_before.json()
    seqs = [r["sequence_number"] for r in rows]
    assert seqs == [4, 5, 6, 7]

    # Verify severity & event_type filter
    res_warn = client.get(f"/api/workflows/{run_id}/events?severity=warning&event_type=stage_completed")
    assert res_warn.status_code == 200
    warn_rows = res_warn.json()
    assert len(warn_rows) > 0
    assert all(r["severity"] == "warning" and r["event_type"] == "stage_completed" for r in warn_rows)
