"""Transient Failure Classification and Bounded Retry Policy (Phase 10D)."""

import asyncio
import random
import sqlite3
from typing import Tuple
import httpx
from sqlalchemy.exc import OperationalError

from backend.app.services.providers.base_provider import (
    ProviderRateLimitError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)


TRANSIENT_EXCEPTION_TYPES: Tuple[type, ...] = (
    ProviderRateLimitError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    httpx.TimeoutException,
    httpx.ConnectError,
    httpx.NetworkError,
    TimeoutError,
    ConnectionError,
    asyncio.TimeoutError,
    sqlite3.OperationalError,
    OperationalError,
)


class StageRetryPolicy:
    """Distinguishes transient recoverable errors from permanent failures with bounded backoff."""

    def __init__(self, base_delay_seconds: float = 0.05, max_delay_seconds: float = 2.0):
        self.base_delay_seconds = max(0.0, float(base_delay_seconds))
        self.max_delay_seconds = max(self.base_delay_seconds, float(max_delay_seconds))

    @staticmethod
    def is_transient_error(exc: Exception) -> bool:
        if isinstance(exc, TRANSIENT_EXCEPTION_TYPES):
            if isinstance(exc, (sqlite3.OperationalError, OperationalError)):
                msg = str(exc).lower()
                return "locked" in msg or "busy" in msg
            return True
        msg = str(exc).lower()
        return any(tok in msg for tok in ("429", "rate limit", "timed out", "timeout", "temporarily unavailable", "database is locked"))

    def compute_delay(self, attempt_index: int) -> float:
        exp = min(self.max_delay_seconds, self.base_delay_seconds * (2 ** max(0, attempt_index)))
        return exp + random.uniform(0.0, min(0.02, exp * 0.25 if exp > 0 else 0.01))

    async def wait_before_retry(self, attempt_index: int) -> float:
        delay = self.compute_delay(attempt_index)
        if delay > 0:
            await asyncio.sleep(delay)
        return delay
