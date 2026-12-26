"""Base Academic Provider Interfaces and Models.

Defines the contract for all academic database adapters and standardizes
raw provider outputs and error classifications.
"""

from abc import ABC, abstractmethod
import asyncio
import ipaddress
import random
import socket
import time
from typing import List, Dict, Any, Optional, Tuple
from urllib.parse import urljoin, urlparse
import httpx
from pydantic import BaseModel, Field
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.services.workflow.budget_manager import (
    BudgetExceededError,
    acquire_provider_http_slot,
    record_provider_http_outcome,
)
from backend.app.services.workflow.stage_fence import WorkflowLeaseLost


_SENSITIVE_REDIRECT_HEADERS = {"authorization", "proxy-authorization", "cookie", "x-api-key"}


class UnsafeRedirectError(ValueError):
    """Raised when an initial or redirected URL violates SSRF/scheme safety rules."""


class RedirectLoopError(ValueError):
    """Raised when an HTTP redirect cycle is detected."""


class RedirectLimitError(ValueError):
    """Raised when HTTP redirects exceed max_redirects."""


def is_safe_remote_http_url(url: str) -> bool:
    """Blocks non-HTTP(S) schemes, localhost, private/loopback/link-local/mapped IPs (SSRF protection)."""
    if not url or not isinstance(url, str):
        return False
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in ("http", "https"):
        return False
    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        return False
    if hostname in ("localhost", "localhost.localdomain") or hostname.endswith(".local") or hostname.endswith(".internal"):
        return False

    def _is_blocked_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
        if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
            return _is_blocked_ip(ip_obj.ipv4_mapped)
        return (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        )

    try:
        return not _is_blocked_ip(ipaddress.ip_address(hostname))
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(hostname, None)
        for info in infos:
            addr = info[4][0]
            try:
                ip = ipaddress.ip_address(addr.split("%")[0])
                if _is_blocked_ip(ip):
                    return False
            except ValueError:
                continue
    except OSError:
        # Offline or mocked unit test DNS lookup: hostname itself passed literal checks above
        pass
    return True


def _origin_of(url: str) -> Tuple[str, str, int]:
    p = urlparse(url.strip())
    scheme = p.scheme.lower()
    host = (p.hostname or "").lower()
    port = p.port or (443 if scheme == "https" else 80)
    return (scheme, host, port)


def _headers_for_redirect(headers: Optional[Dict[str, str]], original_url: str, target_url: str) -> Optional[Dict[str, str]]:
    if not headers:
        return headers
    if _origin_of(original_url) == _origin_of(target_url):
        return headers
    return {k: v for k, v in headers.items() if k.lower() not in _SENSITIVE_REDIRECT_HEADERS}


async def execute_accounted_http_get(
    provider_name: str,
    kind: str,
    url: str,
    *,
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout_seconds: float = 20.0,
    max_redirects: int = 5,
    async_client_cls: Any = httpx.AsyncClient,
    validate_fn: Any = is_safe_remote_http_url,
    attempt_key_prefix: Optional[str] = None,
) -> httpx.Response:
    """Executes HTTP GET with pre-dial budget accounting, manual SSRF-checked redirects, and header scrubbing."""
    current_url = url
    current_params = params
    current_headers = headers
    visited = {current_url}

    for hop in range(max_redirects + 1):
        if validate_fn is not None and not validate_fn(current_url):
            raise UnsafeRedirectError(f"Blocked unsafe URL (SSRF/scheme policy): {current_url}")
        hop_key = f"{attempt_key_prefix}:hop{hop}" if attempt_key_prefix else None
        await acquire_provider_http_slot(provider_name, kind=kind, attempt_key=hop_key)
        async with async_client_cls(timeout=timeout_seconds, follow_redirects=False) as client:
            response = await client.get(current_url, params=current_params, headers=current_headers)

        if response.status_code in (301, 302, 303, 307, 308):
            hdrs = getattr(response, "headers", None)
            loc = (hdrs.get("Location") or hdrs.get("location") or "").strip() if hdrs is not None and hasattr(hdrs, "get") else ""
            if not loc:
                return response
            next_url = urljoin(current_url, loc)
            if validate_fn is not None and not validate_fn(next_url):
                raise UnsafeRedirectError(f"Blocked unsafe redirect destination: {next_url}")
            if next_url in visited:
                raise RedirectLoopError(f"Redirect loop detected at {next_url}")
            if hop >= max_redirects:
                raise RedirectLimitError(f"Exceeded max_redirects={max_redirects} for {url}")
            await record_provider_http_outcome(provider_name, "redirects")
            visited.add(next_url)
            current_headers = _headers_for_redirect(headers, url, next_url)
            current_url = next_url
            current_params = None
            continue
        return response

    raise RedirectLimitError(f"Exceeded max_redirects={max_redirects} for {url}")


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
            try:
                response = await execute_accounted_http_get(
                    self.provider_name,
                    "provider_search",
                    url,
                    params=params,
                    headers=headers,
                    timeout_seconds=self.timeout_seconds,
                    max_redirects=3,
                    async_client_cls=httpx.AsyncClient,
                )
            except (BudgetExceededError, WorkflowLeaseLost):
                raise
            except (UnsafeRedirectError, RedirectLoopError, RedirectLimitError) as exc:
                logger.warning(f"{self.provider_name} blocked redirect/URL: {exc}")
                raise ProviderUnavailableError(self.provider_name, str(exc)) from exc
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

