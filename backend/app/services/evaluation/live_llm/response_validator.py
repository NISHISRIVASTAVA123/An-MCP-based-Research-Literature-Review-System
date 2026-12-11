"""Strict JSON extraction and Pydantic validation for Live LLM gap predictions."""

import json
import re
from typing import Tuple, Optional, Dict, Any
from pydantic import ValidationError
from backend.app.services.evaluation.live_llm.schemas import LiveLLMGapPrediction
from backend.app.services.evaluation.live_llm.exceptions import LiveLLMError

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.MULTILINE)


def parse_and_validate_prediction(
    raw_text: str,
    expected_candidate_gap_id: str,
) -> Tuple[Dict[str, Any], LiveLLMGapPrediction]:
    """Parses JSON output strictly and validates against canonical taxonomy and gap ID.

    Never coerces invalid labels into valid ones and preserves fabricated paper IDs
    or unmatched quotes so downstream MetricsService scores them honestly.
    """
    cleaned = (raw_text or "").strip()
    if not cleaned:
        raise LiveLLMError("malformed_response", "Provider returned an empty response body.")

    cleaned = _FENCE_RE.sub("", cleaned).strip()
    # Extract outermost JSON object if provider added preamble text
    if not cleaned.startswith("{"):
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            cleaned = cleaned[start : end + 1]

    try:
        raw_obj = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise LiveLLMError("malformed_response", f"Invalid JSON from provider: {exc}") from exc

    if not isinstance(raw_obj, dict):
        raise LiveLLMError("schema_validation_failed", "Expected top-level JSON object from provider.")

    try:
        pred = LiveLLMGapPrediction.model_validate(raw_obj)
    except ValidationError as exc:
        raise LiveLLMError(
            "schema_validation_failed",
            f"Prediction schema validation failed: {exc.errors()[0].get('msg', str(exc))}",
        ) from exc

    if pred.candidate_gap_id.strip() != expected_candidate_gap_id.strip():
        raise LiveLLMError(
            "schema_validation_failed",
            f"Returned candidate_gap_id '{pred.candidate_gap_id}' does not match expected '{expected_candidate_gap_id}'.",
        )

    return raw_obj, pred
