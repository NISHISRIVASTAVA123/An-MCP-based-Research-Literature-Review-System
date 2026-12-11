"""Provider registry and SSRF-safe endpoint validation for Live LLM adapters."""

from urllib.parse import urlparse
from typing import Optional, Dict
from backend.app.services.evaluation.live_llm.base import BaseLLMProvider
from backend.app.services.evaluation.live_llm.exceptions import LiveLLMError
from backend.app.services.evaluation.live_llm.gemini_provider import GeminiProvider
from backend.app.services.evaluation.live_llm.openai_compatible_provider import OpenAICompatibleProvider
from backend.app.services.evaluation.live_llm.ollama_provider import OllamaProvider

APPROVED_HOSTED_ENDPOINTS: Dict[str, str] = {
    "gemini": "https://generativelanguage.googleapis.com",
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "openai": "https://api.openai.com/v1",
}

APPROVED_HOSTED_HOSTS = {
    "gemini": {"generativelanguage.googleapis.com"},
    "groq": {"api.groq.com"},
    "openrouter": {"openrouter.ai"},
    "openai": {"api.openai.com"},
}

LOCAL_OLLAMA_HOSTS = {"localhost", "127.0.0.1", "::1"}


def validate_safe_endpoint(provider: str, base_url: Optional[str]) -> str:
    """Enforces approved hosted endpoints and restricts arbitrary SSRF targets."""
    prov = provider.strip().lower()
    if prov == "ollama":
        url = (base_url or "http://127.0.0.1:11434").strip().rstrip("/")
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or (parsed.hostname or "").lower() not in LOCAL_OLLAMA_HOSTS:
            raise LiveLLMError(
                "invalid_configuration",
                "Ollama endpoint is restricted to local loopback hosts (127.0.0.1 / localhost) for SSRF safety.",
            )
        return url

    if prov not in APPROVED_HOSTED_ENDPOINTS:
        raise LiveLLMError("invalid_configuration", f"Unsupported LLM provider '{provider}'.")

    default_url = APPROVED_HOSTED_ENDPOINTS[prov]
    if not base_url or not base_url.strip():
        return default_url

    parsed = urlparse(base_url.strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in APPROVED_HOSTED_HOSTS[prov]:
        raise LiveLLMError(
            "invalid_configuration",
            f"Unapproved endpoint URL for provider '{prov}'. Arbitrary remote endpoints are blocked.",
        )
    return base_url.strip().rstrip("/")


def get_provider_adapter(provider: str) -> BaseLLMProvider:
    prov = (provider or "").strip().lower()
    if prov == "gemini":
        return GeminiProvider()
    if prov in ("groq", "openai", "openrouter"):
        return OpenAICompatibleProvider(provider_name=prov, default_base_url=APPROVED_HOSTED_ENDPOINTS[prov])
    if prov == "ollama":
        return OllamaProvider()
    raise LiveLLMError(
        "invalid_configuration",
        f"Unsupported provider '{provider}'. Supported: gemini, groq, openrouter, openai, ollama.",
    )


def list_supported_providers() -> list[dict]:
    return [
        {
            "id": "gemini",
            "label": "Google Gemini (Official API)",
            "requires_api_key": True,
            "is_local": False,
            "note": "Initial hosted free-tier option; verify eligible model & AI Studio billing settings.",
        },
        {
            "id": "groq",
            "label": "Groq (OpenAI-Compatible)",
            "requires_api_key": True,
            "is_local": False,
            "note": "Alternative hosted free-tier option; verify current rate limits & model IDs.",
        },
        {
            "id": "openrouter",
            "label": "OpenRouter (Free ':free' models)",
            "requires_api_key": True,
            "is_local": False,
            "note": "Requires explicit ':free' model suffix when paid usage is disabled.",
        },
        {
            "id": "ollama",
            "label": "Ollama (Local Inference)",
            "requires_api_key": False,
            "is_local": True,
            "note": "Optional local inference; depends on local hardware and installed models.",
        },
        {
            "id": "openai",
            "label": "OpenAI (Paid/Optional)",
            "requires_api_key": True,
            "is_local": False,
            "note": "Requires explicit LLM_ALLOW_PAID_USAGE=true authorization.",
        },
    ]
