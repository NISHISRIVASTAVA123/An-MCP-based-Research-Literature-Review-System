"""Unified Authorized Scientific LLM Gateway (Phases 2, 6, 7, 8 + Persistent Budget & Cache).

Resolves credentials cleanly across explicit env overrides (`GROQ_API_KEY`, `OPENAI_API_KEY`)
and repository settings (`settings.LLM_API_KEY`, `settings.LLM_PROVIDER`, `settings.LLM_MODEL`),
enforcing explicit authorization, persistent pre-request budget reservations, token accounting,
optional response caching, and safe deterministic fallback on invalid/refused outputs.
"""

import contextvars
import hashlib
import json
import os
import re
import time
from typing import Any, Dict, List, Optional, Tuple
import httpx
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.services.evaluation.live_llm.response_cache import PersistentResponseCache
from backend.app.services.evaluation.live_llm.schemas import LiveLLMCallResult
from backend.app.services.evaluation.live_llm.token_estimator import estimate_tokens
from backend.app.services.workflow.budget_manager import BudgetExceededError, BudgetManager

# Ambient execution context bound cleanly by scientific workflow stage adapters
active_workflow_run_id: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "active_workflow_run_id", default=None
)
active_workflow_db: contextvars.ContextVar[Optional[Session]] = contextvars.ContextVar(
    "active_workflow_db", default=None
)


_ENDPOINT_MAP = {
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "openai": "https://api.openai.com/openai/v1/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
}


class ScientificLLMGateway:
    """Single authorized execution point for Phase 2, 6, 7, and 8 optional LLM operations."""

    @staticmethod
    def resolve_provider_config() -> Optional[Tuple[str, str, str]]:
        """Returns `(provider, model, api_key)` if an active key is configured cleanly."""
        groq_env = os.getenv("GROQ_API_KEY", "").strip()
        openai_env = os.getenv("OPENAI_API_KEY", "").strip()
        if groq_env:
            model = os.getenv("GROQ_MODEL", "").strip() or (
                settings.LLM_MODEL if settings.LLM_PROVIDER == "groq" and settings.LLM_MODEL else "llama-3.3-70b-versatile"
            )
            return "groq", model, groq_env
        if openai_env:
            return "openai", os.getenv("OPENAI_MODEL", "gpt-4o-mini"), openai_env

        if settings.LLM_API_KEY and settings.LLM_PROVIDER:
            prov = settings.LLM_PROVIDER.strip().lower()
            model = (settings.LLM_MODEL or "").strip() or (
                "llama-3.3-70b-versatile" if prov == "groq" else "gpt-4o-mini"
            )
            return prov, model, settings.LLM_API_KEY.strip()
        return None

    @staticmethod
    def compute_cache_key(
        provider: str,
        model: str,
        phase_tag: str,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        raw = json.dumps(
            {
                "provider": provider,
                "model": model,
                "phase_tag": phase_tag,
                "system": system_prompt,
                "user": user_prompt,
            },
            sort_keys=True,
        ).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    @classmethod
    def _post_chat_completion(
        cls,
        provider: str,
        model: str,
        api_key: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        max_tokens: int = 1200,
        json_mode: bool = True,
        timeout_seconds: float = 25.0,
    ) -> Dict[str, Any]:
        """Executes single bounded chat-completion request synchronously via OpenAI-compatible HTTP endpoint."""
        url = settings.LLM_BASE_URL.strip() if settings.LLM_BASE_URL else _ENDPOINT_MAP.get(provider)
        if not url:
            raise ValueError(f"Unsupported synchronous scientific endpoint for provider '{provider}'.")

        body: Dict[str, Any] = {
            "model": model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if json_mode and provider in ("groq", "openai"):
            body["response_format"] = {"type": "json_object"}

        resp = httpx.post(
            url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=body,
            timeout=timeout_seconds,
        )
        if resp.status_code == 429:
            raise RuntimeError("Provider rate limit (HTTP 429)")
        if resp.status_code in (401, 403):
            raise PermissionError(f"Provider rejected credentials (HTTP {resp.status_code})")
        if resp.status_code >= 400:
            raise RuntimeError(f"Provider returned HTTP {resp.status_code}: {resp.text[:250]}")

        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise ValueError("Provider returned empty choices list.")
        msg = choices[0].get("message") or {}
        content = (msg.get("content") or "").strip()
        usage = data.get("usage") or {}
        return {
            "content": content,
            "input_tokens": int(usage.get("prompt_tokens") or estimate_tokens(system_prompt + user_prompt)),
            "output_tokens": int(usage.get("completion_tokens") or estimate_tokens(content)),
            "total_tokens": int(
                usage.get("total_tokens")
                or (estimate_tokens(system_prompt + user_prompt) + estimate_tokens(content))
            ),
            "provider": provider,
            "model": data.get("model") or model,
        }

    @classmethod
    def execute_json_task(
        cls,
        *,
        phase_tag: str,
        stage_key: str,
        system_prompt: str,
        user_prompt: str,
        authorize_llm: bool = False,
        db: Optional[Session] = None,
        workflow_run_id: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 1200,
        use_cache: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """Executes an authorized, budgeted, cache-aware JSON LLM task; returns None on fallback."""
        if not authorize_llm:
            return None

        if db is None:
            db = active_workflow_db.get()
        if workflow_run_id is None:
            workflow_run_id = active_workflow_run_id.get()

        resolved = cls.resolve_provider_config()
        if resolved is None:
            logger.info(f"[{phase_tag}] No active LLM credentials configured; using deterministic fallback.")
            return None

        provider, model, api_key = resolved
        cache_key = cls.compute_cache_key(provider, model, phase_tag, system_prompt, user_prompt)
        cache = PersistentResponseCache(db)

        if use_cache:
            cached = cache.get(cache_key)
            if cached is not None and cached.status == "completed" and (cached.parsed_json is not None or cached.raw_text):
                try:
                    parsed = (
                        cached.parsed_json
                        if cached.parsed_json is not None
                        else json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", (cached.raw_text or "").strip(), flags=re.S))
                    )
                    return {
                        "parsed": parsed,
                        "provider": provider,
                        "model": cached.provider_reported_model or model,
                        "cached": True,
                        "input_tokens": cached.input_tokens or 0,
                        "output_tokens": cached.output_tokens or 0,
                        "total_tokens": cached.total_tokens or ((cached.input_tokens or 0) + (cached.output_tokens or 0)),
                    }
                except ValueError:
                    pass

        call_res_id: Optional[str] = None
        tok_res_id: Optional[str] = None
        est_tokens = float(estimate_tokens(system_prompt + user_prompt) + min(max_tokens, 600))
        bm = BudgetManager(db) if (db is not None and workflow_run_id) else None

        if bm is not None and workflow_run_id:
            try:
                bm.check_runtime_within_budget(workflow_run_id)
                call_res = bm.reserve_budget(workflow_run_id, stage_key, "llm_calls", 1.0)
                call_res_id = call_res.id
                pol = bm.get_policy(workflow_run_id)
                if pol.max_llm_tokens > 0:
                    tok_res = bm.reserve_budget(workflow_run_id, stage_key, "llm_tokens", est_tokens)
                    tok_res_id = tok_res.id
            except BudgetExceededError:
                if call_res_id:
                    bm.release_reservation(call_res_id)
                raise

        t0 = time.perf_counter()
        try:
            res = cls._post_chat_completion(
                provider=provider,
                model=model,
                api_key=api_key,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                json_mode=True,
            )
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", res["content"], flags=re.S).strip()
            parsed = json.loads(cleaned)

            if bm is not None:
                if call_res_id:
                    bm.commit_reservation(call_res_id, 1.0)
                if tok_res_id:
                    bm.commit_reservation(tok_res_id, float(res["total_tokens"]))

            if use_cache:
                cache.put(
                    cache_key=cache_key,
                    provider=provider,
                    model=model,
                    prompt_version=f"{phase_tag}-v1",
                    prompt_hash=hashlib.sha256(system_prompt.encode("utf-8")).hexdigest(),
                    input_corpus_hash=hashlib.sha256(user_prompt.encode("utf-8")).hexdigest(),
                    candidate_gap_id=stage_key,
                    baseline_configuration=phase_tag,
                    result=LiveLLMCallResult(
                        status="completed",
                        provider=provider,
                        requested_model=model,
                        provider_reported_model=res["model"],
                        raw_text=cleaned,
                        parsed_json=parsed if isinstance(parsed, dict) else None,
                        input_tokens=res["input_tokens"],
                        output_tokens=res["output_tokens"],
                        total_tokens=res["total_tokens"],
                        latency_ms=elapsed_ms,
                        pricing_status="unverified",
                    ),
                )

            return {
                "parsed": parsed,
                "provider": provider,
                "model": res["model"],
                "cached": False,
                "input_tokens": res["input_tokens"],
                "output_tokens": res["output_tokens"],
                "total_tokens": res["total_tokens"],
            }
        except BudgetExceededError:
            raise
        except Exception as exc:
            if bm is not None:
                # Commit request count if a remote HTTP request actually fired, or release if pre-request failure
                if call_res_id:
                    if isinstance(exc, (RuntimeError, PermissionError, ValueError)) and "Provider" in str(exc):
                        bm.commit_reservation(call_res_id, 1.0)
                    else:
                        bm.release_reservation(call_res_id)
                if tok_res_id:
                    bm.release_reservation(tok_res_id)
            logger.warning(f"[{phase_tag}] Authorized LLM call failed cleanly ({exc}); falling back to deterministic engine.")
            return None
