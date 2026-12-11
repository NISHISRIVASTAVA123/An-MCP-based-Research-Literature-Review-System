"""Fair, Leakage-Free Shared Benchmark Input Builder (Phase 9 Extension).

Constructs identical normalized scientific evidence contexts for all compared
systems (Full Framework, Baseline E, Baseline F) while strictly isolating
ground-truth labels, BenchmarkAnnotations, and Phase 5–7 verdicts.
"""

import hashlib
import json
from typing import Dict, Any, List, Optional, Tuple
from backend.app.core.config import settings
from backend.app.models.evaluation import BenchmarkDataset
from backend.app.services.evaluation.live_llm.token_estimator import estimate_tokens

CONTEXT_PREP_VERSION = "shared-fixed-corpus-v1.0"

# Keys that MUST NEVER leak into shared evaluation inputs
FORBIDDEN_LEAKAGE_KEYS = frozenset({
    "expected_classification",
    "expected_is_gap",
    "expected_rank",
    "expected_label",
    "expected_metadata",
    "ce_mode",
    "ce_paper_refs",
    "claim_outcomes",
    "annotations",
    "reference_verdict",
})


def _strip_forbidden(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_forbidden(v) for k, v in obj.items() if k not in FORBIDDEN_LEAKAGE_KEYS}
    if isinstance(obj, list):
        return [_strip_forbidden(v) for v in obj]
    return obj


class BenchmarkInputBuilder:
    """Builds compact, deterministic, context-budgeted evaluation inputs without label leakage."""

    def build_dataset_case_inputs(
        self,
        dataset: BenchmarkDataset,
        max_input_tokens: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Builds one leakage-free shared input bundle per candidate gap in the dataset."""
        payload = dataset.corpus_payload or {}
        raw_papers = payload.get("papers", [])
        raw_gaps = payload.get("gaps", [])
        years = payload.get("years", [])
        dbs = payload.get("databases", [])
        coverage_mode = payload.get("coverage_mode", "standard")
        token_cap = max_input_tokens or settings.LLM_MAX_INPUT_TOKENS_PER_REQUEST

        # Build deduplicated, stable paper + passage records
        normalized_papers: List[Dict[str, Any]] = []
        seen_passages: set = set()
        ft_count = 0
        abs_count = 0
        meta_count = 0

        for idx, ps in enumerate(raw_papers):
            pref = str(ps.get("ref") or f"paper_{idx + 1}")
            title = str(ps.get("title") or "").strip()
            has_ft = bool(ps.get("ft", False))
            abstract = str(
                ps.get("abstract")
                or f"Study investigating {dataset.research_topic}: {title}."
            ).strip()

            if has_ft:
                ft_count += 1
            elif abstract:
                abs_count += 1
            else:
                meta_count += 1

            passages: List[Dict[str, Any]] = []
            raw_passages = ps.get("passages")
            if isinstance(raw_passages, list) and raw_passages:
                for p_i, rp in enumerate(raw_passages):
                    quote = str(rp.get("quote") or rp.get("verbatim_passage") or "").strip()
                    dedup_key = (pref, quote.lower())
                    if quote and dedup_key not in seen_passages:
                        seen_passages.add(dedup_key)
                        passages.append({
                            "passage_id": str(rp.get("passage_id") or f"ep-{pref}-{p_i + 1}"),
                            "section_heading": rp.get("section_heading") or ("Limitations" if has_ft else "Abstract"),
                            "page_number": rp.get("page_number") if has_ft else None,
                            "quote": quote,
                        })
            else:
                default_quote = f"Exact text excerpt from {title}."
                dedup_key = (pref, default_quote.lower())
                if dedup_key not in seen_passages:
                    seen_passages.add(dedup_key)
                    passages.append({
                        "passage_id": f"ep-{pref}",
                        "section_heading": "Limitations" if has_ft else "Abstract",
                        "page_number": 3 if has_ft else None,
                        "quote": default_quote,
                    })

            normalized_papers.append({
                "paper_id": pref,
                "title": title,
                "publication_year": ps.get("year"),
                "venue": ps.get("venue"),
                "publication_type": ps.get("pub_type", "journal"),
                "abstract": abstract,
                "has_fulltext": has_ft,
                "evidence_access_level": "full_text" if has_ft else ("abstract_only" if abstract else "metadata_only"),
                "methods": list(ps.get("methods", [])),
                "datasets": list(ps.get("datasets", [])),
                "metrics": list(ps.get("metrics", [])),
                "passages": passages,
            })

        access_limitations: List[str] = []
        if abs_count > 0:
            access_limitations.append(f"{abs_count} paper(s) lack full-text PDFs (abstract-only).")
        if meta_count > 0:
            access_limitations.append(f"{meta_count} paper(s) are metadata-only.")
        if coverage_mode == "low":
            access_limitations.append("Search coverage mode is low/incomplete across providers.")
        provider_failures = list(payload.get("provider_failures", []))

        cases: List[Dict[str, Any]] = []
        for g in raw_gaps:
            gid = str(g["ref"])
            sup_refs = [str(r) for r in g.get("supporting_refs", [])]
            gap_block = {
                "candidate_gap_id": gid,
                "title": str(g.get("title") or ""),
                "description": str(g.get("description") or f"Candidate gap exploring {g.get('title', '')}."),
                "category": str(g.get("category") or "methodological_gap"),
                "supporting_paper_ids": sup_refs,
            }

            base_context = {
                "context_prep_version": CONTEXT_PREP_VERSION,
                "evaluation_mode": "fixed_corpus",
                "dataset_id": dataset.id,
                "dataset_version": dataset.version,
                "research_topic": dataset.research_topic,
                "research_objective": dataset.research_objective,
                "research_questions": list(dataset.research_questions or []),
                "inclusion_criteria": list(dataset.inclusion_criteria or []),
                "timeframe": {
                    "start_year": min(years) if years else None,
                    "end_year": max(years) if years else None,
                },
                "raw_coverage_context": {
                    "databases_queried": list(dbs),
                    "coverage_mode": coverage_mode,
                    "total_papers_in_corpus": len(normalized_papers),
                    "fulltext_papers": ft_count,
                    "abstract_only_papers": abs_count,
                    "metadata_only_papers": meta_count,
                    "provider_failures": provider_failures,
                    "evidence_access_limitations": access_limitations,
                },
                "candidate_gap": gap_block,
            }

            included_papers, ctx_meta = self._fit_papers_within_budget(
                base_context=base_context,
                papers=normalized_papers,
                supporting_refs=set(sup_refs),
                max_input_tokens=token_cap,
            )

            shared_payload = _strip_forbidden({
                **base_context,
                "context_window_metadata": ctx_meta,
                "papers": included_papers,
            })
            corpus_hash = hashlib.sha256(
                json.dumps(shared_payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
            ).hexdigest()

            cases.append({
                "candidate_gap_id": gid,
                "shared_input": shared_payload,
                "input_corpus_hash": corpus_hash,
                "estimated_tokens": estimate_tokens(json.dumps(shared_payload, ensure_ascii=False)),
                "context_limited": ctx_meta["context_limited"],
                "included_paper_ids": [p["paper_id"] for p in included_papers],
                "omitted_paper_ids": ctx_meta["omitted_paper_ids"],
            })

        return cases

    def _fit_papers_within_budget(
        self,
        *,
        base_context: Dict[str, Any],
        papers: List[Dict[str, Any]],
        supporting_refs: set,
        max_input_tokens: int,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Deterministically prepares a shared subset if corpus exceeds context budget (label-blind)."""
        full_est = estimate_tokens(json.dumps({**base_context, "papers": papers}, ensure_ascii=False))
        total_passages = sum(len(p.get("passages", [])) for p in papers)
        if full_est <= max_input_tokens:
            return papers, {
                "context_limited": False,
                "original_papers_count": len(papers),
                "included_papers_count": len(papers),
                "original_passages_count": total_passages,
                "included_passages_count": total_passages,
                "omitted_paper_ids": [],
            }

        # Deterministic label-blind priority: supporting papers first, then newest year, then paper_id
        ordered = sorted(
            papers,
            key=lambda p: (
                0 if p["paper_id"] in supporting_refs else 1,
                -(p.get("publication_year") or 0),
                p["paper_id"],
            ),
        )
        selected: List[Dict[str, Any]] = []
        omitted: List[str] = []
        for p in ordered:
            candidate = selected + [p]
            est = estimate_tokens(json.dumps({**base_context, "papers": candidate}, ensure_ascii=False))
            if est <= max_input_tokens or not selected:
                selected.append(p)
            else:
                omitted.append(p["paper_id"])

        inc_passages = sum(len(p.get("passages", [])) for p in selected)
        return selected, {
            "context_limited": len(omitted) > 0,
            "original_papers_count": len(papers),
            "included_papers_count": len(selected),
            "original_passages_count": total_passages,
            "included_passages_count": inc_passages,
            "omitted_paper_ids": omitted,
        }
