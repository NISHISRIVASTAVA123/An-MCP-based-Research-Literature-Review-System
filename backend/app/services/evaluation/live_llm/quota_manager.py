"""Centralized application-level request budget and free-tier safety manager."""

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional, List
from backend.app.core.config import settings
from backend.app.services.evaluation.live_llm.exceptions import LiveLLMError

# Models clearly known to be paid-only hosted commercial endpoints
KNOWN_PAID_ONLY_PREFIXES = (
    "gpt-4",
    "gpt-3.5",
    "o1",
    "o3",
    "o4",
    "claude-",
)


class RequestQuotaManager:
    """Tracks requests, retries, tokens, minute/day/experiment caps, and paid-usage guards."""

    def __init__(self, state_path: Optional[str] = None):
        self.state_path = Path(state_path or settings.LLM_QUOTA_STATE_PATH)
        self._minute_timestamps: List[float] = []
        self._experiment_requests: Dict[str, int] = {}
        self._experiment_tokens: Dict[str, int] = {}
        self._state: Dict[str, Any] = self._load_state()

    def _today_key(self) -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def _load_state(self) -> Dict[str, Any]:
        today = self._today_key()
        default = {
            "date": today,
            "requests_attempted": 0,
            "requests_succeeded": 0,
            "requests_failed": 0,
            "retries": 0,
            "requests_today": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
        }
        if not self.state_path.exists():
            return default
        try:
            raw = json.loads(self.state_path.read_text(encoding="utf-8"))
            if raw.get("date") != today:
                return default
            default.update({k: raw.get(k, v) for k, v in default.items()})
            return default
        except Exception:
            return default

    def _persist_state(self) -> None:
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(json.dumps(self._state, indent=2), encoding="utf-8")
        except Exception:
            # Persistence errors must never leak credentials or crash offline tests
            pass

    def _prune_minute_window(self) -> None:
        now = time.monotonic()
        self._minute_timestamps = [ts for ts in self._minute_timestamps if now - ts < 60.0]

    def seconds_until_rpm_slot(self) -> float:
        """Returns seconds until the oldest call leaves the 60s window (0.0 if slot is free)."""
        self._prune_minute_window()
        if not self._minute_timestamps:
            return 0.0
        elapsed = time.monotonic() - min(self._minute_timestamps)
        return round(max(0.5, 60.5 - elapsed), 2)

    def check_model_pricing_policy(
        self,
        provider: str,
        model: str,
        allow_paid_usage: Optional[bool] = None,
    ) -> str:
        """Validates free-usage guard; returns pricing status ('local_inference', 'free_tier_candidate', 'unverified', 'paid_allowed')."""
        paid_ok = settings.LLM_ALLOW_PAID_USAGE if allow_paid_usage is None else allow_paid_usage
        prov = provider.strip().lower()
        mod_low = model.strip().lower()

        if prov == "ollama":
            return "local_inference"

        is_known_paid = any(mod_low.startswith(pref) for pref in KNOWN_PAID_ONLY_PREFIXES) or (
            prov == "openai"
        ) or (prov == "openrouter" and not mod_low.endswith(":free"))

        if is_known_paid and not paid_ok:
            raise LiveLLMError(
                "invalid_configuration",
                f"Model '{model}' on provider '{provider}' appears to require paid billing or is not marked ':free', "
                "and LLM_ALLOW_PAID_USAGE is false. Enable paid usage explicitly or select an eligible free-tier/local model.",
            )
        if paid_ok:
            return "paid_or_user_authorized"
        if prov in ("gemini", "groq") or (prov == "openrouter" and mod_low.endswith(":free")):
            return "free_tier_candidate_unverified_billing"
        return "unverified"

    def check_pre_request_budget(
        self,
        *,
        experiment_id: Optional[str] = None,
        estimated_input_tokens: int = 0,
        max_requests_per_minute: Optional[int] = None,
        max_requests_per_experiment: Optional[int] = None,
        max_requests_per_day: Optional[int] = None,
    ) -> None:
        """Enforces application-level minute, day, experiment, and token budgets before calling provider."""
        today = self._today_key()
        if self._state.get("date") != today:
            self._state = self._load_state()

        self._prune_minute_window()
        rpm_cap = max_requests_per_minute or settings.LLM_MAX_REQUESTS_PER_MINUTE
        daily_cap = max_requests_per_day or settings.LLM_MAX_REQUESTS_PER_DAY
        exp_cap = max_requests_per_experiment or settings.LLM_MAX_REQUESTS_PER_EXPERIMENT

        if self._state["requests_today"] >= daily_cap:
            raise LiveLLMError(
                "quota_exhausted",
                f"Application daily request budget exhausted ({self._state['requests_today']}/{daily_cap}).",
            )
        if len(self._minute_timestamps) >= rpm_cap:
            raise LiveLLMError(
                "provider_rate_limited",
                f"Application per-minute throttle reached ({len(self._minute_timestamps)}/{rpm_cap} RPM).",
                retry_after_seconds=5.0,
                is_retryable=True,
            )
        if experiment_id:
            used_exp = self._experiment_requests.get(experiment_id, 0)
            if used_exp >= exp_cap:
                raise LiveLLMError(
                    "quota_exhausted",
                    f"Per-experiment request budget exhausted ({used_exp}/{exp_cap}) for '{experiment_id}'.",
                )
            used_tok = self._experiment_tokens.get(experiment_id, 0)
            if used_tok + estimated_input_tokens > settings.LLM_MAX_TOTAL_TOKENS_PER_EXPERIMENT:
                raise LiveLLMError(
                    "quota_exhausted",
                    f"Per-experiment token budget exceeded ({used_tok}/{settings.LLM_MAX_TOTAL_TOKENS_PER_EXPERIMENT}).",
                )

        if estimated_input_tokens > settings.LLM_MAX_INPUT_TOKENS_PER_REQUEST:
            raise LiveLLMError(
                "context_limit_exceeded",
                f"Estimated input tokens ({estimated_input_tokens}) exceed LLM_MAX_INPUT_TOKENS_PER_REQUEST ({settings.LLM_MAX_INPUT_TOKENS_PER_REQUEST}).",
            )

    def record_attempt(
        self,
        *,
        experiment_id: Optional[str] = None,
        is_retry: bool = False,
        succeeded: bool = False,
        input_tokens: Optional[int] = None,
        output_tokens: Optional[int] = None,
        total_tokens: Optional[int] = None,
    ) -> None:
        """Records every call attempt (including retries) in minute, daily, and experiment counters."""
        now = time.monotonic()
        self._minute_timestamps.append(now)
        self._state["requests_attempted"] += 1
        self._state["requests_today"] += 1
        if is_retry:
            self._state["retries"] += 1
        if succeeded:
            self._state["requests_succeeded"] += 1
        else:
            self._state["requests_failed"] += 1

        in_t = int(input_tokens or 0)
        out_t = int(output_tokens or 0)
        tot_t = int(total_tokens if total_tokens is not None else (in_t + out_t))
        self._state["input_tokens"] += in_t
        self._state["output_tokens"] += out_t
        self._state["total_tokens"] += tot_t

        if experiment_id:
            self._experiment_requests[experiment_id] = self._experiment_requests.get(experiment_id, 0) + 1
            self._experiment_tokens[experiment_id] = self._experiment_tokens.get(experiment_id, 0) + tot_t

        self._persist_state()

    def get_status(self, experiment_id: Optional[str] = None) -> Dict[str, Any]:
        self._prune_minute_window()
        daily_cap = settings.LLM_MAX_REQUESTS_PER_DAY
        exp_cap = settings.LLM_MAX_REQUESTS_PER_EXPERIMENT
        used_exp = self._experiment_requests.get(experiment_id, 0) if experiment_id else 0
        return {
            "date_utc": self._state.get("date"),
            "requests_attempted": self._state["requests_attempted"],
            "requests_succeeded": self._state["requests_succeeded"],
            "requests_failed": self._state["requests_failed"],
            "retries": self._state["retries"],
            "requests_current_minute": len(self._minute_timestamps),
            "requests_today": self._state["requests_today"],
            "remaining_daily_application_budget": max(0, daily_cap - self._state["requests_today"]),
            "configured_daily_cap": daily_cap,
            "configured_rpm_cap": settings.LLM_MAX_REQUESTS_PER_MINUTE,
            "configured_experiment_cap": exp_cap,
            "experiment_requests_used": used_exp if experiment_id else None,
            "remaining_experiment_budget": max(0, exp_cap - used_exp) if experiment_id else None,
            "input_tokens": self._state["input_tokens"],
            "output_tokens": self._state["output_tokens"],
            "total_tokens": self._state["total_tokens"],
            "quota_scope_note": (
                "Tracks application-configured local request/token budgets only; actual provider quotas depend on your provider account."
            ),
        }
