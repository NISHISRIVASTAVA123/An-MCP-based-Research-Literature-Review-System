"""Tests for leakage-free BenchmarkInputBuilder, evidence validation, E2E flow, resume & MCP tools."""

import json
import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.models.base import Base
import backend.app.models  # noqa: F401
from backend.app.models.evaluation import LiveLLMPrediction
from backend.app.services.persistence.database import get_db
from backend.app.services.evaluation.dataset_service import BenchmarkDatasetService
from backend.app.services.evaluation.benchmark_input_builder import BenchmarkInputBuilder, FORBIDDEN_LEAKAGE_KEYS
from backend.app.services.evaluation.live_llm.schemas import LiveLLMGapPrediction, LiveLLMEvidenceItem
from backend.app.services.evaluation.live_llm_baseline_service import validate_prediction_evidence
from backend.app.services.evaluation.metrics_service import MetricsService
from backend.app.services.mcp.tools import (
    tool_get_live_llm_status,
    tool_estimate_live_llm_experiment,
    tool_validate_live_llm_configuration,
)


def _setup_test_client():
    eng = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=eng)
    Sess = sessionmaker(bind=eng)

    def _override():
        db = Sess()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override
    return TestClient(app), Sess


def test_benchmark_input_builder_zero_leakage_and_budget_trimming():
    eng = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=eng)
    db = sessionmaker(bind=eng)()
    try:
        ds_list = BenchmarkDatasetService(db).ensure_default_benchmarks()
        ds = ds_list[0]
        builder = BenchmarkInputBuilder()
        cases = builder.build_dataset_case_inputs(ds)
        assert len(cases) >= 1
        dumped = json.dumps(cases)
        for bad_key in FORBIDDEN_LEAKAGE_KEYS:
            assert f'"{bad_key}"' not in dumped

        # Context window cap triggers label-blind trimming + records omitted papers
        trimmed = builder.build_dataset_case_inputs(ds, max_input_tokens=450)
        assert trimmed[0]["context_limited"] is True
        assert len(trimmed[0]["omitted_paper_ids"]) >= 1
    finally:
        db.close()


def test_independent_citation_passage_and_genuine_gap_metrics():
    shared = {
        "papers": [
            {
                "paper_id": "p1",
                "title": "Alpha Study",
                "abstract": "We introduce multi-hop\nhyphen-\nated verification.",
                "passages": [{"passage_id": "ep-1", "quote": "Exact verified passage from Alpha."}],
            },
            {
                "paper_id": "p2",
                "title": "Beta Study",
                "abstract": "Beta evaluates something else.",
                "passages": [{"passage_id": "ep-2", "quote": "Beta unique text."}],
            },
        ]
    }
    pred = LiveLLMGapPrediction(
        candidate_gap_id="g1",
        classification="partially_addressed_research_gap",
        confidence=0.75,
        cited_paper_ids=["p1", "fake-p99"],
        supporting_evidence=[
            LiveLLMEvidenceItem(paper_id="p1", passage_id="ep-1", quote="Exact verified passage from Alpha.", relationship="supporting"),
            LiveLLMEvidenceItem(paper_id="p1", quote="Beta unique text.", relationship="supporting"),  # wrong paper!
            LiveLLMEvidenceItem(paper_id="p2", quote="Fabricated text.", relationship="supporting"),
        ],
        counterevidence=[LiveLLMEvidenceItem(paper_id="p1", quote="We introduce multi-hop hyphenated verification.")],
    )
    res = validate_prediction_evidence(pred, shared, ce_expected_refs={"g1:p2"})
    assert res["citation_validity"] == 0.5  # 1 real, 1 fake
    assert res["quotes_valid"] == 2
    assert res["quotes_wrong_paper"] == 1
    assert res["quotes_fabricated"] == 1

    ms = MetricsService()
    gen = ms.genuine_gap_recall_and_precision([False, False], ["already_addressed_or_substantially_resolved", "strong_research_opportunity"])
    assert gen["genuine_gap_recall"] is None  # zero denominator never turns into 0.0
    assert gen["genuine_gap_precision"] == 0.0


def test_e2e_live_llm_benchmark_api_resume_and_security(monkeypatch, tmp_path):
    monkeypatch.setattr("backend.app.core.config.settings.LLM_QUOTA_STATE_PATH", str(tmp_path / "e2e_quota.json"))
    monkeypatch.setattr("backend.app.core.config.settings.LLM_MAX_REQUESTS_PER_MINUTE", 100)
    monkeypatch.setattr("backend.app.core.config.settings.LLM_MAX_REQUESTS_PER_DAY", 100)
    monkeypatch.setattr("backend.app.core.config.settings.LLM_MAX_REQUESTS_PER_EXPERIMENT", 100)

    call_log = {"n": 0, "fail_after_3": True}

    async def _fake_post(self, url, headers=None, json=None):
        call_log["n"] += 1
        req = httpx.Request("POST", url)
        # Simulate quota pause on 3rd live API call during first run, then recover on resume!
        if call_log["fail_after_3"] and call_log["n"] == 3:
            return httpx.Response(429, request=req, text="Daily quota exhausted")

        user_msg = (json or {}).get("contents", [{}])[0].get("parts", [{}])[0].get("text", "")
        gap_id = "cs-gap-1"
        if "candidate_gap_id='" in user_msg:
            gap_id = user_msg.split("candidate_gap_id='")[1].split("'")[0]

        payload = {
            "candidate_gap_id": gap_id,
            "classification": "strong_research_opportunity",
            "confidence": 0.88,
            "cited_paper_ids": ["cs-p1"],
            "supporting_evidence": [],
            "counterevidence": [],
            "coverage_limitations": [],
            "addressed_components": [],
            "unresolved_components": [],
            "reasoning": "Mocked E2E assessment.",
        }
        return httpx.Response(
            200,
            request=req,
            json={
                "modelVersion": "gemini-2.5-flash",
                "candidates": [{"content": {"parts": [{"text": json_mod_dumps(payload)}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 50, "candidatesTokenCount": 30, "totalTokenCount": 80},
            },
        )

    json_mod_dumps = json.dumps
    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)

    client, Sess = _setup_test_client()
    try:
        # 1. Check non-secret LLM status + budget estimation
        r_stat = client.get("/api/evaluation/llm-status")
        assert r_stat.status_code == 200
        assert '"api_key"' not in r_stat.text
        assert "api_key" not in r_stat.json()

        r_est = client.post("/api/evaluation/experiments/estimate", json={
            "dataset_id": "ds-cs-ai-graphs",
            "selected_configurations": ["full_framework", "live_llm_single_pass", "live_llm_structured"],
            "repetitions": 1,
            "execution_profile": "economical_pilot",
        })
        assert r_est.status_code == 200
        assert r_est.json()["nominal_requests"] == 6  # 3 gaps in ds-cs-ai-graphs * 2 live baselines * 1 rep

        # 2. Create experiment with temporary secret key — verify key is NEVER persisted in DB/responses
        secret = "transient-secret-key-98765"
        r_create = client.post("/api/evaluation/experiments", json={
            "name": "E2E Live Comparison Pilot",
            "dataset_id": "ds-cs-ai-graphs",
            "selected_configurations": ["full_framework", "live_llm_single_pass", "live_llm_structured"],
            "include_live_llm": True,
            "execution_profile": "economical_pilot",
            "llm_config": {
                "provider": "gemini",
                "model": "gemini-2.5-flash",
                "api_key": secret,
                "confirm_free_tier_or_authorized": True,
                "confirm_data_sharing": True,
            },
        })
        assert r_create.status_code == 201
        assert secret not in r_create.text
        exp_id = r_create.json()["id"]

        # 3. Run -> hits quota pause after completing 2 cases
        r_run = client.post(f"/api/evaluation/experiments/{exp_id}/run", json={"api_key": secret})
        assert r_run.status_code == 200
        assert r_run.json()["status"] == "paused_quota_limit"

        # 4. Resume -> completes remaining cases without re-running completed gaps
        call_log["fail_after_3"] = False
        r_res = client.post(f"/api/evaluation/experiments/{exp_id}/resume", json={"api_key": secret})
        assert r_res.status_code == 200
        assert r_res.json()["status"] == "completed"
        assert secret not in r_res.text

        # Verify cases endpoint & exports contain full_framework + live_llm_single_pass + live_llm_structured
        r_cases = client.get(f"/api/evaluation/experiments/{exp_id}/cases")
        assert r_cases.status_code == 200
        assert len(r_cases.json()["case_comparisons"]) == 3
        assert "live_llm_single_pass" in r_cases.json()["case_comparisons"][0]["verdicts"]

        r_csv = client.get(f"/api/evaluation/experiments/{exp_id}/export?format=csv")
        assert r_csv.status_code == 200
        assert "live_llm_single_pass" in r_csv.text
        assert "live_llm_structured" in r_csv.text

        # Verify MCP tools safely work offline
        db = Sess()
        try:
            assert "supported_providers" in tool_get_live_llm_status()
            assert tool_validate_live_llm_configuration("gemini", "gemini-2.5-flash")["valid"] is True
            est_mcp = tool_estimate_live_llm_experiment("ds-cs-ai-graphs", db=db)
            assert est_mcp["nominal_requests"] == 6
            preds = list(db.scalars(select(LiveLLMPrediction).where(LiveLLMPrediction.experiment_id == exp_id)).all())
            assert sum(1 for p in preds if p.status == "completed") == 6  # 3 gaps * 2 live baselines, zero duplicates!
        finally:
            db.close()
    finally:
        app.dependency_overrides.clear()
