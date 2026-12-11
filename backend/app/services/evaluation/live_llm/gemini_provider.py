"""Official Google Gemini REST API adapter using HTTPX."""

import time
from typing import Dict, Any, Optional
import httpx

from backend.app.services.evaluation.live_llm.base import BaseLLMProvider, ProviderCapabilities
from backend.app.services.evaluation.live_llm.schemas import LiveLLMCallResult
from backend.app.services.evaluation.live_llm.exceptions import LiveLLMError


def _parse_retry_after(headers: httpx.Headers) -> Optional[float]:
    val = headers.get("retry-after")
    if not val:
        return None
    try:
        return max(0.0, float(val))
    except ValueError:
        return None


class GeminiProvider(BaseLLMProvider):
    """Calls Gemini generateContent REST API directly via HTTPX without extra SDK lock-in."""

    capabilities = ProviderCapabilities(
        name="gemini",
        supports_json_schema=True,
        supports_json_mode=True,
        requires_api_key=True,
        default_base_url="https://generativelanguage.googleapis.com",
        is_local=False,
    )

    def validate_config(self, model: str, api_key: Optional[str], base_url: Optional[str]) -> None:
        if not model or not model.strip():
            raise LiveLLMError("invalid_configuration", "Gemini requires a model identifier.")
        if not api_key or not api_key.strip():
            raise LiveLLMError("authentication_error", "Gemini requires an API key (not supplied).")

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
            max_output_tokens=32,
            timeout_seconds=timeout_seconds,
        )
        return {
            "ok": True,
            "provider": "gemini",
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

        root = validate_safe_endpoint("gemini", base_url)
        url = f"{root}/v1beta/models/{model.strip()}:generateContent"
        headers = {"Content-Type": "application/json", "x-goog-api-key": api_key.strip()}
        body = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_output_tokens,
                "responseMimeType": "application/json",
            },
        }

        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                resp = await client.post(url, headers=headers, json=body)
        except httpx.TimeoutException as exc:
            raise LiveLLMError("timeout", f"Gemini request timed out after {timeout_seconds}s", is_retryable=True, secret_to_mask=api_key) from exc
        except httpx.ConnectError as exc:
            raise LiveLLMError("connection_error", f"Failed to reach Gemini endpoint: {exc}", is_retryable=True, secret_to_mask=api_key) from exc
        except httpx.HTTPError as exc:
            raise LiveLLMError("unknown_provider_error", f"HTTP error calling Gemini: {exc}", secret_to_mask=api_key) from exc

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if resp.status_code in (401, 403):
            raise LiveLLMError("authentication_error", "Gemini rejected API credentials.", status_code=resp.status_code, secret_to_mask=api_key)
        if resp.status_code == 404:
            raise LiveLLMError("model_unavailable", f"Gemini model '{model}' not found or unavailable.", status_code=404, secret_to_mask=api_key)
        if resp.status_code == 429:
            retry_after = _parse_retry_after(resp.headers)
            msg_low = resp.text.lower()
            if "daily" in msg_low or "quota" in msg_low and "per minute" not in msg_low:
                raise LiveLLMError("quota_exhausted", "Gemini reported quota exhaustion (HTTP 429).", status_code=429, retry_after_seconds=retry_after, is_retryable=False, secret_to_mask=api_key)
            raise LiveLLMError("provider_rate_limited", "Gemini rate limited request (HTTP 429).", status_code=429, retry_after_seconds=retry_after, is_retryable=True, secret_to_mask=api_key)
        if resp.status_code == 400 and ("token" in resp.text.lower() or "context" in resp.text.lower()):
            raise LiveLLMError("context_limit_exceeded", "Gemini context window limit exceeded.", status_code=400, secret_to_mask=api_key)
        if resp.status_code >= 500:
            raise LiveLLMError("provider_unavailable", f"Gemini upstream error HTTP {resp.status_code}.", status_code=resp.status_code, is_retryable=True, secret_to_mask=api_key)
        if resp.status_code >= 400:
            raise LiveLLMError("unknown_provider_error", f"Gemini returned HTTP {resp.status_code}.", status_code=resp.status_code, secret_to_mask=api_key)

        try:
            data = resp.json()
        except Exception as exc:
            raise LiveLLMError("malformed_response", "Gemini returned non-JSON HTTP response.", secret_to_mask=api_key) from exc

        feedback = data.get("promptFeedback") or {}
        if feedback.get("blockReason"):
            raise LiveLLMError("safety_blocked", f"Gemini blocked prompt: {feedback.get('blockReason')}", secret_to_mask=api_key)

        candidates = data.get("candidates") or []
        if not candidates:
            raise LiveLLMError("malformed_response", "Gemini response contained no candidates.", secret_to_mask=api_key)
        cand = candidates[0]
        if cand.get("finishReason") in ("SAFETY", "RECITATION", "BLOCKLIST"):
            raise LiveLLMError("safety_blocked", f"Gemini finishReason={cand.get('finishReason')}", secret_to_mask=api_key)

        parts = ((cand.get("content") or {}).get("parts")) or []
        raw_text = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
        usage = data.get("usageMetadata") or {}
        in_tok = usage.get("promptTokenCount")
        out_tok = usage.get("candidatesTokenCount")
        tot_tok = usage.get("totalTokenCount")

        return LiveLLMCallResult(
            status="completed",
            provider="gemini",
            requested_model=model,
            provider_reported_model=data.get("modelVersion") or model,
            raw_text=raw_text,
            input_tokens=in_tok,
            output_tokens=out_tok,
            total_tokens=tot_tok,
            latency_ms=latency_ms,
        )
