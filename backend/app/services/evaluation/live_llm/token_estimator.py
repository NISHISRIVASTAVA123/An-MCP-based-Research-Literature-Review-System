"""Token and request budget estimation helpers for free-tier Live LLM execution."""

from typing import Dict, Any, List
from backend.app.core.config import settings


def estimate_tokens(text: str) -> int:
    """Conservative deterministic token approximation (~4 chars per token)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def estimate_experiment_budget(
    *,
    num_gaps: int,
    num_live_baselines: int,
    repetitions: int,
    avg_prompt_chars: int = 8000,
    max_output_tokens: int = 1200,
    max_retries: int = 2,
    max_requests_per_experiment: int | None = None,
    remaining_daily_budget: int | None = None,
) -> Dict[str, Any]:
    """Computes pre-execution API request and token budget estimates."""
    nominal_requests = max(0, num_gaps) * max(0, num_live_baselines) * max(1, repetitions)
    worst_case_with_retries = nominal_requests * (1 + max(0, max_retries))

    est_input_per_req = estimate_tokens("x" * avg_prompt_chars)
    est_total_input = nominal_requests * est_input_per_req
    est_max_output = nominal_requests * max_output_tokens
    est_total_tokens = est_total_input + est_max_output

    exp_limit = max_requests_per_experiment or settings.LLM_MAX_REQUESTS_PER_EXPERIMENT
    daily_rem = remaining_daily_budget if remaining_daily_budget is not None else settings.LLM_MAX_REQUESTS_PER_DAY
    token_limit = settings.LLM_MAX_TOTAL_TOKENS_PER_EXPERIMENT

    exceeds_reasons: List[str] = []
    if nominal_requests > exp_limit:
        exceeds_reasons.append(
            f"Nominal requests ({nominal_requests}) exceed configured per-experiment limit ({exp_limit})."
        )
    if nominal_requests > daily_rem:
        exceeds_reasons.append(
            f"Nominal requests ({nominal_requests}) exceed remaining daily application budget ({daily_rem})."
        )
    if est_input_per_req > settings.LLM_MAX_INPUT_TOKENS_PER_REQUEST:
        exceeds_reasons.append(
            f"Estimated input tokens/request ({est_input_per_req}) exceed configured limit ({settings.LLM_MAX_INPUT_TOKENS_PER_REQUEST})."
        )
    if est_total_tokens > token_limit:
        exceeds_reasons.append(
            f"Estimated total tokens ({est_total_tokens}) exceed per-experiment token cap ({token_limit})."
        )

    return {
        "num_gaps": num_gaps,
        "num_live_baselines": num_live_baselines,
        "repetitions": repetitions,
        "nominal_requests": nominal_requests,
        "worst_case_requests_with_retries": worst_case_with_retries,
        "estimated_input_tokens_per_request": est_input_per_req,
        "estimated_total_input_tokens": est_total_input,
        "configured_max_output_tokens_per_request": max_output_tokens,
        "estimated_max_total_tokens": est_total_tokens,
        "configured_max_requests_per_experiment": exp_limit,
        "remaining_daily_application_budget": daily_rem,
        "configured_max_total_tokens_per_experiment": token_limit,
        "within_application_budget": len(exceeds_reasons) == 0,
        "budget_warnings": exceeds_reasons,
        "billing_warning": (
            "Application-level budgets track local usage only and CANNOT guarantee zero provider billing. "
            "Verify your provider account tier and set provider-side spending caps."
        ),
    }
