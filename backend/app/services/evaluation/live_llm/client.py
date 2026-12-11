"""Quota-aware, cached, retrying Live LLM execution client."""

import asyncio
from typing import Optional
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.services.evaluation.live_llm.exceptions import LiveLLMError
from backend.app.services.evaluation.live_llm.provider_registry import get_provider_adapter
from backend.app.services.evaluation.live_llm.quota_manager import RequestQuotaManager
from backend.app.services.evaluation.live_llm.response_cache import PersistentResponseCache, compute_cache_key
from backend.app.services.evaluation.live_llm.response_validator import parse_and_validate_prediction
from backend.app.services.evaluation.live_llm.schemas import LiveLLMCallResult, LiveLLMConfigInput
from backend.app.services.evaluation.live_llm.token_estimator import estimate_tokens


class LiveLLMClient:
    """Coordinates provider dispatch, quota accounting, retry backoff, validation, and replay caching."""

    def __init__(self, db: Optional[Session] = None, quota_manager: Optional[RequestQuotaManager] = None):
        self.db = db
        self.quota = quota_manager or RequestQuotaManager()
        self.cache = PersistentResponseCache(db)

    async def execute_gap_prediction(
        self,
        *,
        cfg: LiveLLMConfigInput,
        experiment_id: Optional[str],
        candidate_gap_id: str,
        gap_content: str,
        baseline_configuration: str,
        system_prompt: str,
        user_prompt: str,
        prompt_version: str,
        prompt_hash: str,
        input_corpus_hash: str,
    ) -> LiveLLMCallResult:
        pricing_status = self.quota.check_model_pricing_policy(
            cfg.provider, cfg.model, allow_paid_usage=cfg.allow_paid_usage
        )
        adapter = get_provider_adapter(cfg.provider)
        api_key = cfg.api_key or (settings.LLM_API_KEY or None)
        adapter.validate_config(cfg.model, api_key, cfg.base_url)

        cache_key = compute_cache_key(
            provider=cfg.provider,
            model=cfg.model,
            prompt_version=prompt_version,
            prompt_hash=prompt_hash,
            input_corpus_hash=input_corpus_hash,
            candidate_gap_id=candidate_gap_id,
            gap_content=gap_content,
            baseline_configuration=baseline_configuration,
            temperature=cfg.temperature,
            max_output_tokens=cfg.max_output_tokens,
        )

        # Replay cache allowed ONLY in development replay mode (never fresh experimental trials!)
        if cfg.use_cache and cfg.execution_mode == "replay":
            cached = self.cache.get(cache_key)
            if cached is not None:
                cached.pricing_status = pricing_status
                return cached

        est_in = estimate_tokens(system_prompt + "\n" + user_prompt)
        max_retries = max(0, settings.LLM_MAX_RETRIES)
        attempts = 0
        retries = 0
        last_err: Optional[LiveLLMError] = None

        for attempt_idx in range(max_retries + 1):
            is_retry = attempt_idx > 0
            try:
                self.quota.check_pre_request_budget(
                    experiment_id=experiment_id,
                    estimated_input_tokens=est_in,
                    max_requests_per_minute=cfg.max_requests_per_minute,
                    max_requests_per_experiment=cfg.max_requests_per_experiment,
                    max_requests_per_day=cfg.max_requests_per_day,
                )
            except LiveLLMError as qerr:
                if qerr.category == "provider_rate_limited":
                    # Polite local RPM pacing: wait until oldest timestamp exits 60s sliding window
                    wait_slot = min(62.0, self.quota.seconds_until_rpm_slot())
                    await asyncio.sleep(wait_slot)
                    try:
                        self.quota.check_pre_request_budget(
                            experiment_id=experiment_id,
                            estimated_input_tokens=est_in,
                            max_requests_per_minute=cfg.max_requests_per_minute,
                            max_requests_per_experiment=cfg.max_requests_per_experiment,
                            max_requests_per_day=cfg.max_requests_per_day,
                        )
                    except LiveLLMError as qerr2:
                        status = "quota_limited" if qerr2.category in ("quota_exhausted", "provider_rate_limited") else "failed"
                        return LiveLLMCallResult(
                            status=status,
                            provider=cfg.provider,
                            requested_model=cfg.model,
                            attempts=attempts,
                            retries=retries,
                            error_category=qerr2.category,
                            error_message=qerr2.message,
                            pricing_status=pricing_status,
                        )
                else:
                    status = "quota_limited" if qerr.category in ("quota_exhausted", "provider_rate_limited") else "failed"
                    return LiveLLMCallResult(
                        status=status,
                        provider=cfg.provider,
                        requested_model=cfg.model,
                        attempts=attempts,
                        retries=retries,
                        error_category=qerr.category,
                        error_message=qerr.message,
                        pricing_status=pricing_status,
                    )

            attempts += 1
            if is_retry:
                retries += 1

            try:
                raw_res = await adapter.generate_structured(
                    model=cfg.model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    api_key=api_key,
                    base_url=cfg.base_url,
                    temperature=cfg.temperature,
                    max_output_tokens=cfg.max_output_tokens,
                    timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
                )
                self.quota.record_attempt(
                    experiment_id=experiment_id,
                    is_retry=is_retry,
                    succeeded=True,
                    input_tokens=raw_res.input_tokens,
                    output_tokens=raw_res.output_tokens,
                    total_tokens=raw_res.total_tokens,
                )

                raw_obj, pred = parse_and_validate_prediction(raw_res.raw_text or "", candidate_gap_id)
                raw_res.parsed_json = raw_obj
                raw_res.prediction = pred
                raw_res.attempts = attempts
                raw_res.retries = retries
                raw_res.pricing_status = pricing_status

                if cfg.use_cache:
                    self.cache.put(
                        cache_key=cache_key,
                        provider=cfg.provider,
                        model=cfg.model,
                        prompt_version=prompt_version,
                        prompt_hash=prompt_hash,
                        input_corpus_hash=input_corpus_hash,
                        candidate_gap_id=candidate_gap_id,
                        baseline_configuration=baseline_configuration,
                        result=raw_res,
                    )
                return raw_res

            except LiveLLMError as err:
                # Record failed attempt (only if network call ran; parse failure already succeeded HTTP-wise so record once)
                if err.category not in ("malformed_response", "schema_validation_failed"):
                    self.quota.record_attempt(experiment_id=experiment_id, is_retry=is_retry, succeeded=False)
                last_err = err
                if err.category == "quota_exhausted" or not err.is_retryable or attempt_idx >= max_retries:
                    break
                wait_s = min(30.0, float(err.retry_after_seconds or (2.0 * (attempt_idx + 1))))
                await asyncio.sleep(wait_s)

        err_cat = last_err.category if last_err else "unknown_provider_error"
        status = "quota_limited" if err_cat in ("quota_exhausted", "provider_rate_limited") else "failed"
        return LiveLLMCallResult(
            status=status,
            provider=cfg.provider,
            requested_model=cfg.model,
            attempts=attempts,
            retries=retries,
            error_category=err_cat,
            error_message=last_err.message if last_err else "Live LLM execution failed.",
            pricing_status=pricing_status,
        )
