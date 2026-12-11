"""Reusable OpenAI-compatible provider adapter (Groq, OpenRouter, OpenAI)."""

import time
from typing import Dict, Any, Optional
import httpx

from backend.app.services.evaluation.live_llm.base import BaseLLMProvider, ProviderCapabilities
from backend.app.services.evaluation.live_llm.schemas import LiveLLMCallResult
from backend.app.services.evaluation.live_llm.exceptions import LiveLLMError


class OpenAICompatibleProvider(BaseLLMProvider):
    """Handles chat/completions endpoints for Groq, OpenRouter, and OpenAI via HTTPX."""

    def __init__(self, provider_name: str = "groq", default_base_url: str = "https://api.groq.com/openai/v1"):
        self.provider_name = provider_name
        self.capabilities = ProviderCapabilities(
            name=provider_name,
            supports_json_schema=(provider_name == "openai"),
            supports_json_mode=(provider_name in ("openai", "groq", "openrouter")),
            requires_api_key=True,
            default_base_url=default_base_url,
            is_local=False,
        )

    def validate_config(self, model: str, api_key: Optional[str], base_url: Optional[str]) -> None:
        if not model or not model.strip():
            raise LiveLLMError("invalid_configuration", f"{self.provider_name} requires a model identifier.")
        if not api_key or not api_key.strip():
            raise LiveLLMError("authentication_error", f"{self.provider_name} requires an API key (not supplied).")

    async def test_connection(
        self,
        model: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout_seconds: float = 30.0,
    ) -> Dict[str, Any]:
        self.validate_config(model, api_key, base_url)
        res = await self.generate_structured(
            model=model,
            system_prompt="Return compact JSON: {\"ok\": true}.",
            user_prompt="Connectivity check. Reply with {\"ok\": true}.",
            api_key=api_key,
            base_url=base_url,
            temperature=0.0,
            max_output_tokens=256,
            timeout_seconds=timeout_seconds,
        )
        return {
            "ok": True,
            "provider": self.provider_name,
            "requested_model": model,
            "provider_reported_model": res.provider_reported_model,
            "latency_ms": res.latency_ms,
            "input_tokens": res.input_tokens,
            "output_tokens": res.output_tokens,
        }

    async def generate_structured(
        self,
        *,
        model: str,
        system_prompt: str,
        user_prompt: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        temperature: float = 0.0,
        max_output_tokens: int = 1200,
        timeout_seconds: float = 60.0,
    ) -> LiveLLMCallResult:
        self.validate_config(model, api_key, base_url)
        from backend.app.services.evaluation.live_llm.provider_registry import validate_safe_endpoint

        root = validate_safe_endpoint(self.provider_name, base_url)
        url = f"{root}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key.strip()}",
        }
        body: Dict[str, Any] = {
            "model": model.strip(),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_output_tokens,
        }
        if self.capabilities.supports_json_mode:
            body["response_format"] = {"type": "json_object"}

        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                resp = await client.post(url, headers=headers, json=body)
                # Graceful fallback if a specific model/provider rejects response_format or fails JSON mode validation
                if resp.status_code == 400 and (
                    "response_format" in resp.text.lower() or "json_validate_failed" in resp.text.lower()
                ) and "response_format" in body:
                    body.pop("response_format", None)
                    resp = await client.post(url, headers=headers, json=body)
        except httpx.TimeoutException as exc:
            raise LiveLLMError("timeout", f"{self.provider_name} timed out after {timeout_seconds}s", is_retryable=True, secret_to_mask=api_key) from exc
        except httpx.ConnectError as exc:
            raise LiveLLMError("connection_error", f"Failed to reach {self.provider_name}: {exc}", is_retryable=True, secret_to_mask=api_key) from exc
        except httpx.HTTPError as exc:
            raise LiveLLMError("unknown_provider_error", f"HTTP error calling {self.provider_name}: {exc}", secret_to_mask=api_key) from exc

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if resp.status_code in (401, 403):
            raise LiveLLMError("authentication_error", f"{self.provider_name} rejected API credentials.", status_code=resp.status_code, secret_to_mask=api_key)
        if resp.status_code == 404:
            raise LiveLLMError("model_unavailable", f"Model '{model}' unavailable on {self.provider_name}.", status_code=404, secret_to_mask=api_key)
        if resp.status_code == 429:
            ra_hdr = resp.headers.get("retry-after")
            try:
                retry_after = max(0.0, float(ra_hdr)) if ra_hdr else None
            except ValueError:
                retry_after = None
            raise LiveLLMError("provider_rate_limited", f"{self.provider_name} rate limited request (HTTP 429).", status_code=429, retry_after_seconds=retry_after, is_retryable=True, secret_to_mask=api_key)
        if resp.status_code == 400 and ("context" in resp.text.lower() or "maximum" in resp.text.lower() or "token" in resp.text.lower()):
            raise LiveLLMError("context_limit_exceeded", f"{self.provider_name} context length exceeded.", status_code=400, secret_to_mask=api_key)
        if resp.status_code >= 500:
            raise LiveLLMError("provider_unavailable", f"{self.provider_name} upstream HTTP {resp.status_code}.", status_code=resp.status_code, is_retryable=True, secret_to_mask=api_key)
        if resp.status_code >= 400:
            raise LiveLLMError("unknown_provider_error", f"{self.provider_name} returned HTTP {resp.status_code}.", status_code=resp.status_code, secret_to_mask=api_key)

        try:
            data = resp.json()
        except Exception as exc:
            raise LiveLLMError("malformed_response", f"{self.provider_name} returned non-JSON payload.", secret_to_mask=api_key) from exc

        choices = data.get("choices") or []
        if not choices:
            raise LiveLLMError("malformed_response", f"{self.provider_name} response contained no choices.", secret_to_mask=api_key)
        choice = choices[0]
        if choice.get("finish_reason") == "content_filter":
            raise LiveLLMError("safety_blocked", f"{self.provider_name} blocked output via content_filter.", secret_to_mask=api_key)

        raw_text = str(((choice.get("message") or {}).get("content")) or "")
        usage = data.get("usage") or {}
        return LiveLLMCallResult(
            status="completed",
            provider=self.provider_name,
            requested_model=model,
            provider_reported_model=data.get("model") or model,
            raw_text=raw_text,
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
            total_tokens=usage.get("total_tokens"),
            latency_ms=latency_ms,
        )
