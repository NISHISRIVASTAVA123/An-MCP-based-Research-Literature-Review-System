"""Abstract base interface and capability metadata for Live LLM providers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Any, Optional
from backend.app.services.evaluation.live_llm.schemas import LiveLLMCallResult


@dataclass(frozen=True)
class ProviderCapabilities:
    name: str
    supports_json_schema: bool
    supports_json_mode: bool
    requires_api_key: bool
    default_base_url: str
    is_local: bool = False


class BaseLLMProvider(ABC):
    """Common asynchronous provider contract for Phase 9 live LLM comparisons."""

    capabilities: ProviderCapabilities

    @abstractmethod
    def validate_config(self, model: str, api_key: Optional[str], base_url: Optional[str]) -> None:
        """Validates provider credentials, endpoint safety, and model identifier."""

    @abstractmethod
    async def test_connection(
        self,
        model: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout_seconds: float = 30.0,
    ) -> Dict[str, Any]:
        """Performs a minimal bounded connectivity check (requires explicit user action)."""

    @abstractmethod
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
        """Executes one structured JSON completion and returns normalized usage & latency."""
