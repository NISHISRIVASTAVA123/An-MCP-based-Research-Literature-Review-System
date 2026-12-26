"""Base Academic Provider Interfaces and Models.

Defines the contract for all academic database adapters and standardizes
raw provider outputs and error classifications.
"""

from abc import ABC, abstractmethod
import asyncio
import random
import time
from typing import List, Dict, Any, Optional
import httpx
from pydantic import BaseModel, Field
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.services.workflow.budget_manager import (
    BudgetExceededError,
    acquire_provider_http_slot,
    record_provider_http_outcome,
)


class RawPaperRecord(BaseModel):
    """Raw standardized container for unnormalized provider data."""

    source_database: str = Field(..., description="Provider name: openalex, semantic_scholar, crossref, arxiv")
    external_id: Optional[str] = Field(None, description="Provider-specific identifier")
    title: str = Field(..., description="Paper title as returned by the API")
    authors: List[str] = Field(default_factory=list, description="Author names")
    abstract: Optional[str] = Field(None, description="Paper abstract text, if available")
    publication_year: Optional[int] = Field(None, description="Year of publication")
    publication_date: Optional[str] = Field(None, description="ISO publication date if available")
    doi: Optional[str] = Field(None, description="Digital Object Identifier")
    url: Optional[str] = Field(None, description="Canonical publication URL")
    pdf_url: Optional[str] = Field(None, description="Direct link to open access PDF if available")
    venue: Optional[str] = Field(None, description="Journal, conference, or repository venue")
    publication_type: Optional[str] = Field(None, description="Article, conference paper, preprint, etc.")
    citation_count: Optional[int] = Field(None, description="Total citations if provided")
    keywords: List[str] = Field(default_factory=list, description="Keywords or classifications")
    raw_metadata: Dict[str, Any] = Field(default_factory=dict, description="Complete unaltered provider response object")


class AcademicProviderException(Exception):
    """Base exception for provider failures."""
    def __init__(self, provider: str, message: str, status_code: Optional[int] = None):
        super().__init__(f"[{provider.upper()}] {message}")
        self.provider = provider
        self.status_code = status_code


class ProviderUnavailableError(AcademicProviderException):
    """Provider API returned 5xx or is temporarily unreachable."""
    pass


class ProviderRateLimitError(AcademicProviderException):
    """Provider rate limits exceeded (HTTP 429)."""
    pass


class ProviderTimeoutError(AcademicProviderException):
    """Request exceeded configured timeout."""
    pass


class BaseAcademicProvider(ABC):
    """Abstract Base Class for all academic retrieval adapters."""

    _rate_limit_locks: Dict[str, asyncio.Lock] = {}
    _last_request_at: Dict[str, float] = {}

    def __init__(
        self,
        provider_name: str,
        timeout_seconds: float = 15.0,
        max_retries: Optional[int] = None,
        min_request_interval_seconds: float = 0.0,
        backoff_base_seconds: float = 0.05,
    ):
        self.provider_name = provider_name
        self.timeout_seconds = timeout_seconds
        self.max_retries = settings.MAX_RETRIES if max_retries is None else max(0, int(max_retries))
        self.min_request_interval_seconds = max(0.0, float(min_request_interval_seconds))
        self.backoff_base_seconds = max(0.0, float(backoff_base_seconds))
        self._response_cache: Optional[Dict[str, httpx.Response]] = None

    async def _respect_rate_limit(self) -> None:
        """Applies lightweight per-provider request pacing across concurrent calls."""
        if self.min_request_interval_seconds <= 0:
            return
        lock = self._rate_limit_locks.get(self.provider_name)
        if lock is None:
            lock = asyncio.Lock()
            self._rate_limit_locks[self.provider_name] = lock
        async with lock:
            now = time.monotonic()
            last = self._last_request_at.get(self.provider_name, 0.0)
            wait_s = self.min_request_interval_seconds - (now - last)
            if wait_s > 0:
                await asyncio.sleep(wait_s)
            self._last_request_at[self.provider_name] = time.monotonic()

    @staticmethod
    def _parse_retry_after(response: Any) -> Optional[float]:
        headers = getattr(response, "headers", None)
        if headers is None or not hasattr(headers, "get"):
            return None
        try:
            raw = headers.get("Retry-After")
            if raw is None or isinstance(raw, (bool, dict, list)):
                return None
            val = float(str(raw).strip())
            return max(0.0, min(val, 5.0))
        except (TypeError, ValueError):
            return None

    async def _http_get_with_retry(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> httpx.Response:
        """Executes HTTP GET with bounded transient retries, 429 Retry-After, and timeout classification."""
        cache_key = None
        if self._response_cache is not None:
            sorted_params = tuple(sorted((str(k), str(v)) for k, v in (params or {}).items()))
            cache_key = f"{url}|{sorted_params}"
            cached = self._response_cache.get(cache_key)
            if cached is not None:
                await record_provider_http_outcome(self.provider_name, "cache_hits")
                return cached

        attempts = self.max_retries + 1
        last_exc: Optional[Exception] = None

        for attempt in range(attempts):
            await self._respect_rate_limit()
            await acquire_provider_http_slot(self.provider_name, kind="provider_search")
            try:
                async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                    response = await client.get(url, params=params, headers=headers)
            except BudgetExceededError:
                raise
            except httpx.TimeoutException as exc:
                last_exc = exc
                await record_provider_http_outcome(self.provider_name, "timeouts")
                if attempt < self.max_retries:
                    await record_provider_http_outcome(self.provider_name, "retries")
                    delay = self.backoff_base_seconds * (2 ** attempt) + random.uniform(0.0, 0.02)
                    await asyncio.sleep(delay)
                    continue
                logger.warning(f"{self.provider_name} request timed out after {self.timeout_seconds}s: {exc}")
                raise ProviderTimeoutError(self.provider_name, "Request timed out") from exc
            except (ProviderRateLimitError, ProviderUnavailableError, ProviderTimeoutError):
                raise
            except httpx.RequestError as exc:
                last_exc = exc
                await record_provider_http_outcome(self.provider_name, "server_errors")
                if attempt < self.max_retries:
                    await record_provider_http_outcome(self.provider_name, "retries")
                    delay = self.backoff_base_seconds * (2 ** attempt) + random.uniform(0.0, 0.02)
                    await asyncio.sleep(delay)
                    continue
                raise ProviderUnavailableError(self.provider_name, str(exc)) from exc
            except Exception as exc:
                logger.error(f"Unexpected error querying {self.provider_name}: {exc}")
                raise ProviderUnavailableError(self.provider_name, str(exc)) from exc

            if response.status_code == 429:
                await record_provider_http_outcome(self.provider_name, "rate_limited")
                retry_after = self._parse_retry_after(response)
                if attempt < self.max_retries:
                    await record_provider_http_outcome(self.provider_name, "retries")
                    delay = retry_after if retry_after is not None else (self.backoff_base_seconds * (2 ** attempt))
                    logger.warning(f"{self.provider_name} rate limited (HTTP 429); retrying in {delay:.2f}s.")
                    await asyncio.sleep(delay)
                    continue
                raise ProviderRateLimitError(self.provider_name, "Rate limit exceeded (HTTP 429)", 429)

            if response.status_code >= 500:
                await record_provider_http_outcome(self.provider_name, "server_errors")
                if attempt < self.max_retries:
                    await record_provider_http_outcome(self.provider_name, "retries")
                    delay = self.backoff_base_seconds * (2 ** attempt) + random.uniform(0.0, 0.02)
                    logger.warning(f"{self.provider_name} returned HTTP {response.status_code}; retrying.")
                    await asyncio.sleep(delay)
                    continue
                raise ProviderUnavailableError(
                    self.provider_name,
                    f"Service error (HTTP {response.status_code})",
                    response.status_code,
                )

            await record_provider_http_outcome(self.provider_name, "success")
            if self._response_cache is not None and cache_key is not None and response.status_code == 200:
                self._response_cache[cache_key] = response
            return response

        raise ProviderUnavailableError(self.provider_name, str(last_exc or "Transient failure"))

    @abstractmethod
    async def search(
        self,
        query: str,
        start_year: Optional[int] = None,
        end_year: Optional[int] = None,
        limit: int = 25,
    ) -> List[RawPaperRecord]:
        """Executes academic literature search against provider API."""
        pass

    @abstractmethod
    async def retrieve_by_doi(self, doi: str) -> Optional[RawPaperRecord]:
        """Retrieves single work metadata via DOI."""
        pass

