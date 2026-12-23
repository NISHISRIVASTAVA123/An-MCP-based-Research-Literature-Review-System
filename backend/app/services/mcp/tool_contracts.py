"""MCP Tool Contract Validation & Diagnostics Helpers (Phase 10E)."""

import hashlib
import json
from typing import Any, Dict, Iterable, List, Optional


SECRET_FIELD_SUBSTRINGS = ("api_key", "token", "secret", "password", "authorization")


def compute_arguments_digest(arguments: Dict[str, Any]) -> str:
    """Computes a non-secret SHA-256 digest of normalized MCP tool call arguments."""
    sanitized = _redact_secrets(arguments or {})
    canonical = json.dumps(sanitized, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _redact_secrets(obj: Any) -> Any:
    if isinstance(obj, dict):
        cleaned: Dict[str, Any] = {}
        for k, v in obj.items():
            kl = str(k).lower()
            if any(s in kl for s in SECRET_FIELD_SUBSTRINGS):
                cleaned[k] = "***REDACTED***"
            else:
                cleaned[k] = _redact_secrets(v)
        return cleaned
    if isinstance(obj, list):
        return [_redact_secrets(v) for v in obj]
    return obj


def validate_tool_call_contract(
    tool_name: str,
    arguments: Dict[str, Any],
    discovered_tools: Dict[str, Dict[str, Any]],
) -> None:
    """Verifies that a tool exists in the live MCP server discovery catalog and satisfies required params."""
    if tool_name not in discovered_tools:
        raise ValueError(f"MCP tool '{tool_name}' not found in live server tool registry.")
    schema = (
        discovered_tools[tool_name].get("inputSchema")
        or discovered_tools[tool_name].get("input_schema")
        or {}
    )
    required: Iterable[str] = schema.get("required") or []
    missing = [r for r in required if r not in (arguments or {}) or arguments[r] is None]
    if missing:
        raise ValueError(f"MCP tool '{tool_name}' missing required arguments: {missing}")


def extract_tool_result_payload(call_result: Any) -> Dict[str, Any]:
    """Parses an MCP SDK CallToolResult object safely and raises on protocol/tool error envelopes."""
    is_error = bool(getattr(call_result, "isError", False))
    structured = getattr(call_result, "structuredContent", None)
    text_parts: List[str] = []
    for item in getattr(call_result, "content", None) or []:
        txt = getattr(item, "text", None)
        if txt:
            text_parts.append(str(txt))

    payload: Dict[str, Any] = {}
    if isinstance(structured, dict):
        payload = dict(structured)
    elif text_parts:
        joined = "\n".join(text_parts).strip()
        try:
            parsed = json.loads(joined)
            if isinstance(parsed, dict):
                payload = parsed
            else:
                payload = {"result": parsed}
        except ValueError:
            payload = {"raw_text": joined[:2000]}

    if is_error:
        err_msg = payload.get("error") or "\n".join(text_parts) or "MCP tool returned isError=True"
        raise RuntimeError(str(err_msg))
    if isinstance(payload, dict) and payload.get("error"):
        raise RuntimeError(str(payload["error"]))
    return payload
