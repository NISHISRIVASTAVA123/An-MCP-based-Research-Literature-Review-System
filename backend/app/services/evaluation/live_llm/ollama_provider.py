"""Optional local Ollama inference adapter using HTTPX."""

import time
from typing import Dict, Any, Optional
import httpx

from backend.app.services.evaluation.live_llm.base import BaseLLMProvider, ProviderCapabilities
from backend.app.services.evaluation.live_llm.schemas import LiveLLMCallResult
from backend.app.services.evaluation.live_llm.exceptions import LiveLLMError


class OllamaProvider(BaseLLMProvider):
    """Connects to an already-running local Ollama daemon without requiring API keys."""

    capabilities = ProviderCapabilities(
        name="ollama",
        supports_json_schema=False,
        supports_json_mode=True,
        requires_api_key=False,
        default_base_url="http://127.0.0.1:11434",
        is_local=True,
    )

    def validate_config(self, model: str, api_key: Optional[str], base_url: Optional[str]) -> None:
        if not model or not model.strip():
            raise LiveLLMError("invalid_configuration", "Ollama requires an installed local model name.")

    async def test_connection(
        self,
        model: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout_seconds: float = 30.0,
    ) -> Dict[str, Any]:
        self.validate_config(model, api_key, base_url)
        from backend.app.services.evaluation.live_llm.provider_registry import validate_safe_endpoint

        root = validate_safe_endpoint("ollama", base_url)
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                resp = await client.get(f"{root}/api/tags")
        except httpx.TimeoutException as exc:
            raise LiveLLMError("timeout", f"Ollama /api/tags timed out after {timeout_seconds}s") from exc
        except httpx.ConnectError as exc:
            raise LiveLLMError("connection_error", f"Local Ollama server is unreachable at {root}.") from exc

        if resp.status_code >= 400:
            raise LiveLLMError("provider_unavailable", f"Ollama returned HTTP {resp.status_code}.", status_code=resp.status_code)
        data = resp.json()
        installed = [m.get("name") for m in data.get("models", []) if isinstance(m, dict)]
        return {
            "ok": True,
            "provider": "ollama",
            "requested_model": model,
            "model_installed": any(model.strip() in str(n) for n in installed),
            "installed_models": installed[:20],
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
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
        timeout_seconds: float = 120.0,
    ) -> LiveLLMCallResult:
        self.validate_config(model, api_key, base_url)
        from backend.app.services.evaluation.live_llm.provider_registry import validate_safe_endpoint

        root = validate_safe_endpoint("ollama", base_url)
        body = {
            "model": model.strip(),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "format": "json",
            "options": {"temperature": temperature, "num_predict": max_output_tokens},
        }
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                resp = await client.post(f"{root}/api/chat", json=body)
        except httpx.TimeoutException as exc:
            raise LiveLLMError("timeout", f"Ollama inference timed out after {timeout_seconds}s", is_retryable=True) from exc
        except httpx.ConnectError as exc:
            raise LiveLLMError("connection_error", f"Local Ollama server unreachable at {root}.") from exc
        except httpx.HTTPError as exc:
            raise LiveLLMError("unknown_provider_error", f"Ollama HTTP error: {exc}") from exc

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if resp.status_code == 404:
            raise LiveLLMError("model_unavailable", f"Ollama model '{model}' is not installed locally.", status_code=404)
        if resp.status_code >= 500:
            raise LiveLLMError("provider_unavailable", f"Ollama error HTTP {resp.status_code}.", status_code=resp.status_code, is_retryable=True)
        if resp.status_code >= 400:
            raise LiveLLMError("unknown_provider_error", f"Ollama HTTP {resp.status_code}.", status_code=resp.status_code)

        try:
            data = resp.json()
        except Exception as exc:
            raise LiveLLMError("malformed_response", "Ollama returned non-JSON payload.") from exc

        raw_text = str(((data.get("message") or {}).get("content")) or "")
        in_tok = data.get("prompt_eval_count")
        out_tok = data.get("eval_count")
        tot_tok = (in_tok + out_tok) if (in_tok is not None and out_tok is not None) else None
        return LiveLLMCallResult(
            status="completed",
            provider="ollama",
            requested_model=model,
            provider_reported_model=data.get("model") or model,
            raw_text=raw_text,
            input_tokens=in_tok,
            output_tokens=out_tok,
            total_tokens=tot_tok,
            latency_ms=latency_ms,
        )
