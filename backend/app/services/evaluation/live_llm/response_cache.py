"""Deterministic SQLite-backed response cache for Live LLM development replay."""

import hashlib
import json
import time
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import select
from backend.app.models.evaluation import LLMResponseCache
from backend.app.services.evaluation.live_llm.schemas import LiveLLMCallResult


def compute_cache_key(
    *,
    provider: str,
    model: str,
    prompt_version: str,
    prompt_hash: str,
    input_corpus_hash: str,
    candidate_gap_id: str,
    gap_content: str,
    baseline_configuration: str,
    temperature: float,
    max_output_tokens: int,
) -> str:
    """Computes deterministic SHA-256 cache key WITHOUT including raw API credentials."""
    payload = {
        "provider": provider.strip().lower(),
        "model": model.strip(),
        "prompt_version": prompt_version,
        "prompt_hash": prompt_hash,
        "input_corpus_hash": input_corpus_hash,
        "candidate_gap_id": candidate_gap_id,
        "gap_content_hash": hashlib.sha256(gap_content.encode("utf-8")).hexdigest(),
        "baseline_configuration": baseline_configuration,
        "temperature": round(float(temperature), 4),
        "max_output_tokens": int(max_output_tokens),
    }
    serialized = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


class PersistentResponseCache:
    """Stores and retrieves development replay responses safely in SQLite."""

    def __init__(self, db: Optional[Session]):
        self.db = db

    def get(self, cache_key: str) -> Optional[LiveLLMCallResult]:
        if self.db is None:
            return None
        t0 = time.perf_counter()
        row = self.db.scalars(
            select(LLMResponseCache).where(LLMResponseCache.cache_key == cache_key).limit(1)
        ).first()
        if not row:
            return None
        lookup_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        data = dict(row.response_payload or {})
        data["from_cache"] = True
        data["cache_lookup_ms"] = lookup_ms
        data["original_latency_ms"] = row.original_latency_ms
        data["latency_ms"] = lookup_ms
        return LiveLLMCallResult.model_validate(data)

    def put(
        self,
        *,
        cache_key: str,
        provider: str,
        model: str,
        prompt_version: str,
        prompt_hash: str,
        input_corpus_hash: str,
        candidate_gap_id: str,
        baseline_configuration: str,
        result: LiveLLMCallResult,
    ) -> None:
        if self.db is None or result.status != "completed":
            return
        existing = self.db.scalars(
            select(LLMResponseCache).where(LLMResponseCache.cache_key == cache_key).limit(1)
        ).first()
        payload_dict = result.model_dump()
        if existing:
            existing.response_payload = payload_dict
            existing.original_latency_ms = result.latency_ms
        else:
            self.db.add(
                LLMResponseCache(
                    cache_key=cache_key,
                    provider=provider,
                    model=model,
                    prompt_version=prompt_version,
                    prompt_hash=prompt_hash,
                    input_corpus_hash=input_corpus_hash,
                    candidate_gap_id=candidate_gap_id,
                    baseline_configuration=baseline_configuration,
                    original_latency_ms=result.latency_ms,
                    response_payload=payload_dict,
                )
            )
        self.db.commit()
