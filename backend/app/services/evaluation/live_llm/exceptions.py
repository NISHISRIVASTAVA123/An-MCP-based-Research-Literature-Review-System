"""Normalized exception taxonomy and secret-masking helpers for Live LLM providers."""

from typing import Optional

ERROR_CATEGORIES = (
    "authentication_error",
    "invalid_configuration",
    "model_unavailable",
    "provider_rate_limited",
    "quota_exhausted",
    "timeout",
    "connection_error",
    "context_limit_exceeded",
    "malformed_response",
    "schema_validation_failed",
    "safety_blocked",
    "provider_unavailable",
    "cancelled",
    "unknown_provider_error",
)


def mask_secrets(text: str, secret: Optional[str] = None) -> str:
    """Redacts any supplied API key or credential tokens from messages/logs."""
    out = str(text or "")
    if secret and len(secret) > 4:
        out = out.replace(secret, "***REDACTED***")
    return out


class LiveLLMError(Exception):
    """Normalized error raised by provider adapters, quota manager, or validator."""

    def __init__(
        self,
        category: str,
        message: str,
        status_code: Optional[int] = None,
        retry_after_seconds: Optional[float] = None,
        is_retryable: bool = False,
        secret_to_mask: Optional[str] = None,
    ):
        self.category = category if category in ERROR_CATEGORIES else "unknown_provider_error"
        self.status_code = status_code
        self.retry_after_seconds = retry_after_seconds
        self.is_retryable = is_retryable
        clean_msg = mask_secrets(message, secret_to_mask)
        super().__init__(clean_msg)
        self.message = clean_msg

    def to_dict(self) -> dict:
        return {
            "category": self.category,
            "message": self.message,
            "status_code": self.status_code,
            "retry_after_seconds": self.retry_after_seconds,
            "is_retryable": self.is_retryable,
        }
