"""Offline mocked tests for Live LLM providers, schema validation, error taxonomy & security."""

import json
import httpx
import pytest

from backend.app.services.evaluation.live_llm.exceptions import LiveLLMError, mask_secrets
from backend.app.services.evaluation.live_llm.gemini_provider import GeminiProvider
from backend.app.services.evaluation.live_llm.openai_compatible_provider import OpenAICompatibleProvider
from backend.app.services.evaluation.live_llm.ollama_provider import OllamaProvider
from backend.app.services.evaluation.live_llm.provider_registry import validate_safe_endpoint
from backend.app.services.evaluation.live_llm.quota_manager import RequestQuotaManager
from backend.app.services.evaluation.live_llm.response_validator import parse_and_validate_prediction


def _valid_pred_json(gap_id: str = "cs-gap-1", cls: str = "partially_addressed_research_gap") -> str:
    return json.dumps({
        "candidate_gap_id": gap_id,
        "classification": cls,
        "confidence": 0.78,
        "cited_paper_ids": ["cs-p1"],
        "supporting_evidence": [
            {"paper_id": "cs-p1", "passage_id": "ep-cs-p1", "quote": "Exact text excerpt", "relationship": "supporting", "claim": "Test claim"}
        ],
        "counterevidence": [],
        "coverage_limitations": ["Short abstracts only"],
        "addressed_components": [],
        "unresolved_components": ["Temporal propagation"],
        "reasoning": "Evidence grounded assessment.",
    })


@pytest.mark.asyncio
async def test_gemini_valid_response_and_usage(monkeypatch):
    async def _fake_post(self, url, headers=None, json=None):
        req = httpx.Request("POST", url)
        return httpx.Response(
            200,
            request=req,
            json={
                "modelVersion": "gemini-2.5-flash",
                "candidates": [{"content": {"parts": [{"text": _valid_pred_json()}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 120, "candidatesTokenCount": 45, "totalTokenCount": 165},
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)
    prov = GeminiProvider()
    res = await prov.generate_structured(
        model="gemini-2.5-flash", system_prompt="sys", user_prompt="usr", api_key="secret-gemini-12345"
    )
    assert res.status == "completed"
    assert res.input_tokens == 120
    assert res.output_tokens == 45
    assert res.provider_reported_model == "gemini-2.5-flash"


@pytest.mark.asyncio
async def test_openai_compatible_groq_and_fallback_response_format(monkeypatch):
    calls = {"count": 0}

    async def _fake_post(self, url, headers=None, json=None):
        calls["count"] += 1
        req = httpx.Request("POST", url)
        if calls["count"] == 1 and "response_format" in (json or {}):
            return httpx.Response(400, request=req, text="response_format is unsupported for this model")
        return httpx.Response(
            200,
            request=req,
            json={
                "model": "llama-3.3-70b-versatile",
                "choices": [{"message": {"content": _valid_pred_json()}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 90, "completion_tokens": 30, "total_tokens": 120},
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)
    prov = OpenAICompatibleProvider("groq", "https://api.groq.com/openai/v1")
    res = await prov.generate_structured(
        model="llama-3.3-70b-versatile", system_prompt="sys", user_prompt="usr", api_key="gsk_secret_key_999"
    )
    assert calls["count"] == 2
    assert res.status == "completed"
    assert res.total_tokens == 120


@pytest.mark.asyncio
async def test_ollama_valid_response_without_api_key(monkeypatch):
    async def _fake_post(self, url, json=None):
        req = httpx.Request("POST", url)
        return httpx.Response(
            200,
            request=req,
            json={"model": "llama3", "message": {"content": _valid_pred_json()}, "prompt_eval_count": 50, "eval_count": 20},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)
    prov = OllamaProvider()
    res = await prov.generate_structured(model="llama3", system_prompt="sys", user_prompt="usr")
    assert res.status == "completed"
    assert res.total_tokens == 70


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status_code,body_text,expected_cat",
    [
        (401, "Invalid API key", "authentication_error"),
        (404, "Model not found", "model_unavailable"),
        (429, "Rate limit exceeded per minute", "provider_rate_limited"),
        (500, "Internal server error", "provider_unavailable"),
    ],
)
async def test_provider_error_normalization_and_secret_masking(monkeypatch, status_code, body_text, expected_cat):
    secret = "AIzaSecretKeyShouldNeverAppear"

    async def _fake_post(self, url, headers=None, json=None):
        return httpx.Response(status_code, request=httpx.Request("POST", url), text=f"{body_text} {secret}")

    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)
    prov = GeminiProvider()
    with pytest.raises(LiveLLMError) as exc_info:
        await prov.generate_structured(model="gemini-2.5-flash", system_prompt="s", user_prompt="u", api_key=secret)
    assert exc_info.value.category == expected_cat
    assert secret not in str(exc_info.value)


@pytest.mark.asyncio
async def test_provider_timeout_normalized(monkeypatch):
    async def _fake_post(self, url, headers=None, json=None):
        raise httpx.ReadTimeout("Timed out")

    monkeypatch.setattr(httpx.AsyncClient, "post", _fake_post)
    prov = GeminiProvider()
    with pytest.raises(LiveLLMError) as exc_info:
        await prov.generate_structured(model="gemini-2.5-flash", system_prompt="s", user_prompt="u", api_key="key12345")
    assert exc_info.value.category == "timeout"


def test_schema_validation_rejects_invalid_labels_and_mismatched_gap():
    raw, pred = parse_and_validate_prediction(f"```json\n{_valid_pred_json('g1', 'strong_research_opportunity')}\n```", "g1")
    assert pred.classification == "strong_research_opportunity"

    with pytest.raises(LiveLLMError) as e1:
        parse_and_validate_prediction(_valid_pred_json("g1", "invented_label"), "g1")
    assert e1.value.category == "schema_validation_failed"

    with pytest.raises(LiveLLMError) as e2:
        parse_and_validate_prediction(_valid_pred_json("wrong-gap-id"), "g1")
    assert e2.value.category == "schema_validation_failed"

    with pytest.raises(LiveLLMError) as e3:
        parse_and_validate_prediction("not json at all", "g1")
    assert e3.value.category == "malformed_response"


def test_ssrf_endpoint_guards_and_paid_model_blocking(tmp_path):
    assert validate_safe_endpoint("ollama", "http://127.0.0.1:11434") == "http://127.0.0.1:11434"
    with pytest.raises(LiveLLMError):
        validate_safe_endpoint("ollama", "https://evil.example.com")
    with pytest.raises(LiveLLMError):
        validate_safe_endpoint("gemini", "https://attacker.internal/v1")

    qm = RequestQuotaManager(state_path=str(tmp_path / "q.json"))
    with pytest.raises(LiveLLMError) as e_paid:
        qm.check_model_pricing_policy("openai", "gpt-4o", allow_paid_usage=False)
    assert e_paid.value.category == "invalid_configuration"
    with pytest.raises(LiveLLMError):
        qm.check_model_pricing_policy("openrouter", "meta-llama/llama-3-70b", allow_paid_usage=False)
    assert "free_tier_candidate" in qm.check_model_pricing_policy("openrouter", "meta-llama/llama-3-8b:free", allow_paid_usage=False)
    assert mask_secrets("err with my-secret-token-99", "my-secret-token-99") == "err with ***REDACTED***"
