"""Tests for Live LLM request quota tracking, retry accounting & deterministic replay cache."""

import json
import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.models.base import Base
import backend.app.models  # noqa: F401
from backend.app.services.evaluation.live_llm.client import LiveLLMClient
from backend.app.services.evaluation.live_llm.quota_manager import RequestQuotaManager
from backend.app.services.evaluation.live_llm.response_cache import compute_cache_key
from backend.app.services.evaluation.live_llm.schemas import LiveLLMConfigInput


def _make_db():
    eng = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=eng)
    return sessionmaker(bind=eng)()


def _mock_ok_gemini(gap_id: str = "g1"):
    return {
        "modelVersion": "gemini-2.5-flash",
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": json.dumps({
                                "candidate_gap_id": gap_id,
                                "classification": "strong_research_opportunity",
                                "confidence": 0.85,
                                "cited_paper_ids": ["p1"],
                                "supporting_evidence": [],
                                "counterevidence": [],
                                "coverage_limitations": [],
                                "addressed_components": [],
                                "unresolved_components": [],
                                "reasoning": "Verified.",
                            })
                        }
                    ]
                },
                "finishReason": "STOP",
            }
        ],
        "usageMetadata": {"promptTokenCount": 40, "candidatesTokenCount": 25, "totalTokenCount": 65},
    }


@pytest.mark.asyncio
async def test_quota_limit_retry_and_cache_modes(monkeypatch, tmp_path):
    monkeypatch.setattr("backend.app.core.config.settings.LLM_MAX_REQUESTS_PER_MINUTE", 100)
    db = _make_db()
    qm = RequestQuotaManager(state_path=str(tmp_path / "quota.json"))
    client = LiveLLMClient(db=db, quota_manager=qm)

    calls = {"count": 0}

    async def _fake_post(self, url, headers=None, json=None):
        calls["count"] += 1
        req = httpx.Request("POST", url)
        if calls["count"] == 1:
            return httpx.Response(429, request=req, headers={"retry-after": "0"}, text="Per minute rate limit")
        return httpx.Response(200, request=req, json=_mock_ok_gemini("g1"))

    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)

    cfg_replay = LiveLLMConfigInput(
        provider="gemini",
        model="gemini-2.5-flash",
        api_key="test-key-12345",
        use_cache=True,
        execution_mode="replay",
        max_requests_per_minute=100,
        max_requests_per_experiment=10,
        max_requests_per_day=10,
    )
    # 1st call hits 429 once then succeeds -> 2 attempts, 1 retry
    r1 = await client.execute_gap_prediction(
        cfg=cfg_replay, experiment_id="exp-1", candidate_gap_id="g1", gap_content="gap",
        baseline_configuration="live_llm_single_pass", system_prompt="s", user_prompt="u",
        prompt_version="v1", prompt_hash="ph1", input_corpus_hash="ch1",
    )
    assert r1.status == "completed"
    assert r1.retries == 1
    assert calls["count"] == 2

    # 2nd call in replay mode uses SQLite cache (0 new HTTP calls!)
    r2 = await client.execute_gap_prediction(
        cfg=cfg_replay, experiment_id="exp-1", candidate_gap_id="g1", gap_content="gap",
        baseline_configuration="live_llm_single_pass", system_prompt="s", user_prompt="u",
        prompt_version="v1", prompt_hash="ph1", input_corpus_hash="ch1",
    )
    assert r2.from_cache is True
    assert calls["count"] == 2

    # Fresh experimental mode bypasses replay cache cleanly
    cfg_fresh = LiveLLMConfigInput(
        provider="gemini", model="gemini-2.5-flash", api_key="test-key-12345",
        use_cache=False, execution_mode="fresh", max_requests_per_experiment=10, max_requests_per_day=10,
    )
    r3 = await client.execute_gap_prediction(
        cfg=cfg_fresh, experiment_id="exp-1", candidate_gap_id="g1", gap_content="gap",
        baseline_configuration="live_llm_single_pass", system_prompt="s", user_prompt="u",
        prompt_version="v1", prompt_hash="ph1", input_corpus_hash="ch1",
    )
    assert r3.from_cache is False
    assert calls["count"] == 3

    # Enforce per-experiment cap -> quota_limited
    cfg_tiny = LiveLLMConfigInput(
        provider="gemini", model="gemini-2.5-flash", api_key="test-key-12345",
        use_cache=False, execution_mode="fresh", max_requests_per_experiment=2, max_requests_per_day=10,
    )
    r4 = await client.execute_gap_prediction(
        cfg=cfg_tiny, experiment_id="exp-1", candidate_gap_id="g1", gap_content="gap",
        baseline_configuration="live_llm_single_pass", system_prompt="s", user_prompt="u",
        prompt_version="v1", prompt_hash="ph1", input_corpus_hash="ch1",
    )
    assert r4.status == "quota_limited"
    assert r4.error_category == "quota_exhausted"


def test_cache_key_excludes_api_key_and_detects_mutations():
    k1 = compute_cache_key(
        provider="gemini", model="m1", prompt_version="v1", prompt_hash="ph", input_corpus_hash="ch",
        candidate_gap_id="g1", gap_content="gap", baseline_configuration="live_llm_single_pass",
        temperature=0.0, max_output_tokens=1200,
    )
    k_model = compute_cache_key(
        provider="gemini", model="m2", prompt_version="v1", prompt_hash="ph", input_corpus_hash="ch",
        candidate_gap_id="g1", gap_content="gap", baseline_configuration="live_llm_single_pass",
        temperature=0.0, max_output_tokens=1200,
    )
    k_prompt = compute_cache_key(
        provider="gemini", model="m1", prompt_version="v2", prompt_hash="ph2", input_corpus_hash="ch",
        candidate_gap_id="g1", gap_content="gap", baseline_configuration="live_llm_single_pass",
        temperature=0.0, max_output_tokens=1200,
    )
    assert k1 != k_model
    assert k1 != k_prompt
