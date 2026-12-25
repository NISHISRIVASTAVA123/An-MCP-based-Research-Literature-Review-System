"""Canonical Report Data Snapshot, Population Accounting & Readiness Assessment (Phase 8).

Provides a single authoritative, immutable, hash-verified snapshot of Phases 1-7
persisted records so title page, abstract, methodology, tables, charts, claims,
gaps, recommendations, quality validation, and exports share identical counts and
denominators. Never mutates historical upstream records.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple
from sqlalchemy import select, desc
from sqlalchemy.orm import Session

from backend.app.models.base import generate_uuid
from backend.app.models.research_request import ResearchRequest, ResearchQuestion
from backend.app.models.search_strategy import SearchStrategy, StrategyQuery
from backend.app.models.search_execution import SearchExecution
from backend.app.models.paper import Paper, PaperSource
from backend.app.models.screening import ScreeningRun, ScreeningDecision
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import EvidenceRecord, EvidencePassage
from backend.app.models.graph import GraphNode, GraphEdge, GraphBuildRun
from backend.app.models.synthesis import (
    SynthesisRun,
    LiteratureTheme,
    LiteraturePattern,
    CandidateResearchGap,
    GapEvidenceLink,
)
from backend.app.models.counterevidence import (
    CounterevidenceSearchRun,
    CounterevidenceSearchQuery,
    CounterevidencePublication,
    CounterevidenceAssessment,
    CounterevidenceProfile,
)
from backend.app.models.claim_verification import (
    ResearchClaim,
    ClaimEvidenceRelationship,
    ClaimVerificationAssessment,
    EvidenceContradiction,
    ClaimVerificationReport,
)
from backend.app.models.gap_assessment import (
    LiteratureCoverageAssessment,
    ResearchGapAssessment,
    ResidualResearchGap,
    ResearchOpportunityRanking,
    ResearchDirectionRecommendation,
)
from backend.app.models.report import ReportDataSnapshot


ALL_KNOWN_PROVIDERS = ("openalex", "semantic_scholar", "crossref", "arxiv")

SIX_GAP_CATEGORIES = (
    "strong_research_opportunity",
    "promising_requires_further_investigation",
    "partially_addressed_research_gap",
    "already_addressed_or_substantially_resolved",
    "insufficiently_supported_research_gap",
    "inconclusive_due_to_insufficient_coverage",
)

MALFORMED_GAP_PATTERNS = (
    re.compile(r"\bthe study concludes with future research\b", re.I),
    re.compile(r"\bfuture research directions aimed at\b", re.I),
    re.compile(r"\bthis (?:review|paper|study|survey|work) examines\b", re.I),
    re.compile(r"\bsection\s+\d+\s*\(", re.I),
    re.compile(r"^\s*investigating\s+(?:the study|this study|authors in)\b", re.I),
)


def normalize_gap_title_key(title: Optional[str]) -> str:
    """Canonicalizes a gap title for exact & near-duplicate comparison."""
    clean = re.sub(r"\s+", " ", (title or "")).strip().lower()
    clean = re.sub(r"^investigating\s+", "", clean)
    clean = re.sub(r"[^a-z0-9\s]", " ", clean)
    return re.sub(r"\s+", " ", clean).strip()


def is_malformed_gap_title(title: Optional[str]) -> bool:
    """Detects boilerplate future-work phrases or truncated fragments masquerading as gap titles."""
    raw = (title or "").strip()
    if not raw or len(raw.split()) < 3:
        return True
    if "\n" in raw:
        raw_clean = re.sub(r"\s+", " ", raw).strip()
    else:
        raw_clean = raw
    for pat in MALFORMED_GAP_PATTERNS:
        if pat.search(raw_clean):
            return True
    # Detect obvious mid-word/incomplete ending prepositions or articles
    last_word = raw_clean.rstrip(".,;:").split()[-1].lower()
    if last_word in {"at", "to", "in", "of", "for", "with", "by", "as", "from", "into", "on", "via", "which", "that", "aimed", "and", "or", "the", "a", "an"}:
        return True
    return False


def _token_jaccard(a: str, b: str) -> float:
    ta = {t for t in normalize_gap_title_key(a).split() if len(t) > 2}
    tb = {t for t in normalize_gap_title_key(b).split() if len(t) > 2}
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def summarize_provider_outcomes(
    planned: List[str], executions: List[SearchExecution]
) -> Dict[str, Any]:
    """Reconciles planned, attempted, succeeded, partial, failed, and unselected providers."""
    planned_set = {p.lower().strip() for p in planned if p}
    if not planned_set and executions:
        for ex in executions:
            planned_set.update(k.lower() for k in (ex.provider_statuses or {}).keys())

    per_provider: Dict[str, Dict[str, Any]] = {}
    for ex in sorted(executions, key=lambda x: x.executed_at or datetime.min):
        pstat = ex.provider_statuses or {}
        for pname, info in pstat.items():
            key = pname.lower().strip()
            info_d = info if isinstance(info, dict) else {"status": str(info), "retrieved_count": 0}
            raw_status = str(info_d.get("status", "unknown")).lower()
            ret = int(info_d.get("retrieved_count") or 0)
            err = info_d.get("error")
            prev = per_provider.get(key)
            if not prev:
                per_provider[key] = {
                    "provider": key,
                    "raw_status": raw_status,
                    "retrieved_count": ret,
                    "errors": [str(err)] if err else [],
                    "has_success": raw_status == "success" and ret > 0,
                    "has_zero_success": raw_status == "success" and ret == 0 and not err,
                    "has_error": raw_status in ("failed", "partial_failure") or bool(err),
                }
            else:
                prev["retrieved_count"] = max(prev["retrieved_count"], ret) if len(executions) > 1 else (prev["retrieved_count"] + ret)
                if err and str(err) not in prev["errors"]:
                    prev["errors"].append(str(err))
                if raw_status == "success" and ret > 0:
                    prev["has_success"] = True
                if raw_status in ("failed", "partial_failure") or bool(err):
                    prev["has_error"] = True

    attempted = sorted(per_provider.keys())
    succeeded: List[str] = []
    partial: List[str] = []
    failed: List[str] = []

    for pname, st in sorted(per_provider.items()):
        if st["has_error"] and st["retrieved_count"] > 0:
            st["normalized_status"] = "partial_failure"
            partial.append(pname)
        elif st["has_error"] and st["retrieved_count"] == 0:
            st["normalized_status"] = "failed"
            failed.append(pname)
        elif st["has_success"] or st["has_zero_success"]:
            st["normalized_status"] = "success"
            succeeded.append(pname)
        else:
            st["normalized_status"] = st["raw_status"] or "unknown"

    unselected = sorted(p for p in ALL_KNOWN_PROVIDERS if planned_set and p not in planned_set and p not in per_provider)
    not_attempted = sorted(p for p in planned_set if p not in per_provider)

    return {
        "planned_providers": sorted(planned_set),
        "attempted_providers": attempted,
        "succeeded_providers": succeeded,
        "partial_providers": partial,
        "failed_providers": failed,
        "unselected_providers": unselected,
        "not_attempted_providers": not_attempted,
        "details": per_provider,
    }


def reconcile_canonical_gaps(
    gaps: List[CandidateResearchGap],
    gap_assessments: List[ResearchGapAssessment],
    latest_syn_id: Optional[str] = None,
    verified_gap_ids: Optional[Set[str]] = None,
) -> Tuple[List[CandidateResearchGap], Dict[str, List[str]], Dict[str, str]]:
    """Deduplicates candidate gaps across repeated synthesis runs without deleting historical rows.

    Returns:
        canonical_gaps: ordered list of unique canonical CandidateResearchGap objects.
        aliases_map: {canonical_gap_id: [merged_duplicate_gap_ids]}.
        id_remap: {any_gap_id -> canonical_gap_id}.
    """
    ass_by_gap = {a.candidate_gap_id: a for a in gap_assessments if a.is_current}
    v_set = verified_gap_ids or set()

    def _score_priority(g: CandidateResearchGap) -> Tuple[int, int, int, int, int, str]:
        has_ver = 1 if g.id in v_set else 0
        has_ass = 1 if g.id in ass_by_gap else 0
        in_latest = 1 if (latest_syn_id and g.synthesis_run_id == latest_syn_id) else 0
        cur_flag = 1 if getattr(g, "is_current", True) else 0
        not_malformed = 0 if is_malformed_gap_title(g.title) else 1
        return (in_latest, cur_flag, has_ver, has_ass, not_malformed, g.id)

    sorted_gaps = sorted(gaps, key=_score_priority, reverse=True)
    canonical: List[CandidateResearchGap] = []
    aliases_map: Dict[str, List[str]] = {}
    id_remap: Dict[str, str] = {}

    for g in sorted_gaps:
        explicit_canon = getattr(g, "canonical_gap_id", None)
        matched_canon: Optional[CandidateResearchGap] = None
        for c in canonical:
            if explicit_canon and explicit_canon == c.id:
                matched_canon = c
                break
            if normalize_gap_title_key(g.title) == normalize_gap_title_key(c.title):
                matched_canon = c
                break
            if g.category == c.category and _token_jaccard(g.title, c.title) >= 0.85:
                matched_canon = c
                break
        if matched_canon is None:
            if latest_syn_id and g.synthesis_run_id != latest_syn_id and not g.is_current:
                # A superseded candidate can explain an alias but cannot
                # contribute an old verdict to the current scientific corpus.
                continue
            canonical.append(g)
            aliases_map[g.id] = []
            id_remap[g.id] = g.id
        else:
            aliases_map[matched_canon.id].append(g.id)
            id_remap[g.id] = matched_canon.id

    # Preserve chronological / assessment stability order
    canonical.sort(key=lambda c: (c.created_at or datetime.min, c.id))
    return canonical, aliases_map, id_remap


class CanonicalSnapshotAndReadinessService:
    """Builds immutable CanonicalReportDataSnapshots and readiness/adequacy assessments."""

    def __init__(self, db: Session):
        self.db = db

    def build_snapshot_and_readiness(self, request_id: str) -> Dict[str, Any]:
        req = self.db.get(ResearchRequest, request_id)
        if not req:
            raise ValueError(f"ResearchRequest '{request_id}' not found.")

        questions = list(
            self.db.scalars(
                select(ResearchQuestion)
                .where(ResearchQuestion.request_id == request_id)
                .order_by(ResearchQuestion.order_index.asc())
            ).all()
        )
        strategy = self.db.scalars(select(SearchStrategy).where(SearchStrategy.request_id == request_id)).first()
        strategy_queries = list(
            self.db.scalars(
                select(StrategyQuery).where(StrategyQuery.strategy_id == strategy.id).order_by(StrategyQuery.order_index)
            ).all()
        ) if strategy else []
        executions = list(
            self.db.scalars(
                select(SearchExecution).where(SearchExecution.request_id == request_id).order_by(desc(SearchExecution.executed_at))
            ).all()
        )

        all_papers = list(
            self.db.scalars(
                select(Paper).where(Paper.request_id == request_id).order_by(Paper.publication_year.desc())
            ).all()
        )
        all_paper_ids = [p.id for p in all_papers]

        latest_sr = self.db.scalars(
            select(ScreeningRun).where(ScreeningRun.request_id == request_id).order_by(desc(ScreeningRun.executed_at)).limit(1)
        ).first()
        decisions = list(
            self.db.scalars(select(ScreeningDecision).where(ScreeningDecision.run_id == latest_sr.id)).all()
        ) if latest_sr else []
        dec_by_paper = {d.paper_id: d for d in decisions}

        ft_docs = list(
            self.db.scalars(select(FulltextDocument).where(FulltextDocument.paper_id.in_(all_paper_ids))).all()
        ) if all_paper_ids else []
        ft_by_paper = {d.paper_id: d for d in ft_docs}

        ev_records = list(
            self.db.scalars(select(EvidenceRecord).where(EvidenceRecord.paper_id.in_(all_paper_ids))).all()
        ) if all_paper_ids else []
        ev_by_paper = {er.paper_id: er for er in ev_records}

        passages = list(
            self.db.scalars(select(EvidencePassage).where(EvidencePassage.paper_id.in_(all_paper_ids))).all()
        ) if all_paper_ids else []

        graph_nodes = list(
            self.db.scalars(select(GraphNode).where(GraphNode.request_id == request_id, GraphNode.is_active == True)).all()
        )
        graph_edges = list(
            self.db.scalars(select(GraphEdge).where(GraphEdge.request_id == request_id)).all()
        )
        latest_graph_run = self.db.scalars(
            select(GraphBuildRun).where(GraphBuildRun.request_id == request_id).order_by(desc(GraphBuildRun.created_at)).limit(1)
        ).first()

        syn_runs = list(
            self.db.scalars(
                select(SynthesisRun).where(SynthesisRun.research_request_id == request_id).order_by(desc(SynthesisRun.run_number))
            ).all()
        )
        latest_syn = syn_runs[0] if syn_runs else None
        all_gaps = list(
            self.db.scalars(
                select(CandidateResearchGap)
                .where(CandidateResearchGap.research_request_id == request_id)
                .order_by(CandidateResearchGap.created_at.asc())
            ).all()
        )
        all_gap_ids = [g.id for g in all_gaps]

        ce_runs = list(
            self.db.scalars(select(CounterevidenceSearchRun).where(CounterevidenceSearchRun.research_request_id == request_id)).all()
        )
        ce_queries = list(
            self.db.scalars(select(CounterevidenceSearchQuery).where(CounterevidenceSearchQuery.candidate_gap_id.in_(all_gap_ids))).all()
        ) if all_gap_ids else []
        ce_pubs = list(
            self.db.scalars(select(CounterevidencePublication).where(CounterevidencePublication.candidate_gap_id.in_(all_gap_ids))).all()
        ) if all_gap_ids else []
        ce_only_paper_ids: Set[str] = {
            cp.paper_id for cp in ce_pubs if cp.paper_id and cp.is_newly_discovered
        }

        # Isolate initial corpus papers vs counterevidence-discovered papers
        initial_papers: List[Paper] = []
        counterevidence_only_papers: List[Paper] = []
        for p in all_papers:
            origin = getattr(p, "paper_origin", "initial_search")
            is_legacy_ce_only = (
                origin == "counterevidence"
                or (p.id in ce_only_paper_ids and p.id not in dec_by_paper and p.id not in ev_by_paper)
            )
            if is_legacy_ce_only:
                counterevidence_only_papers.append(p)
            else:
                initial_papers.append(p)

        # Screening partitions STRICTLY over initial_papers (no counterevidence pollution)
        included_papers: List[Paper] = []
        excluded_papers: List[Paper] = []
        needs_review_papers: List[Paper] = []
        unscreened_initial_papers: List[Paper] = []
        for p in initial_papers:
            d = dec_by_paper.get(p.id)
            if not d:
                unscreened_initial_papers.append(p)
            elif d.decision == "included":
                included_papers.append(p)
            elif d.decision == "excluded":
                excluded_papers.append(p)
            else:
                needs_review_papers.append(p)

        # Timeframe check on initial papers
        start_y = req.start_year
        end_y = req.end_year
        in_window_initial = [
            p for p in initial_papers
            if (p.publication_year is None or ((start_y is None or p.publication_year >= start_y) and (end_y is None or p.publication_year <= end_y)))
        ]
        out_of_window_initial = [p for p in initial_papers if p not in in_window_initial]
        in_window_included = [
            p for p in included_papers
            if (p.publication_year is None or ((start_y is None or p.publication_year >= start_y) and (end_y is None or p.publication_year <= end_y)))
        ]

        # Evidence levels over initial_papers & included_papers
        def _evidence_breakdown(subset: List[Paper]) -> Dict[str, int]:
            ft_parsed = 0
            ft_failed = 0
            abstract_only = 0
            metadata_only = 0
            extracted = 0
            for p in subset:
                ft = ft_by_paper.get(p.id)
                if ft and ft.extraction_status in ("success", "partial"):
                    ft_parsed += 1
                else:
                    if ft and ft.extraction_status == "failed":
                        ft_failed += 1
                    if p.abstract and len(p.abstract.strip()) > 20:
                        abstract_only += 1
                    else:
                        metadata_only += 1
                if p.id in ev_by_paper:
                    extracted += 1
            return {
                "total": len(subset),
                "fulltext_parsed": ft_parsed,
                "fulltext_failed": ft_failed,
                "abstract_only": abstract_only,
                "metadata_only": metadata_only,
                "structured_extracted": extracted,
            }

        initial_ev = _evidence_breakdown(initial_papers)
        included_ev = _evidence_breakdown(included_papers)

        # Phase 7 current assessments & Canonical Gap reconciliation
        gap_assessments_all = list(
            self.db.scalars(
                select(ResearchGapAssessment).where(
                    ResearchGapAssessment.research_request_id == request_id,
                    ResearchGapAssessment.is_current == True,
                )
            ).all()
        )
        claims_all = list(
            self.db.scalars(select(ResearchClaim).where(ResearchClaim.research_request_id == request_id).order_by(ResearchClaim.order_index)).all()
        )
        verified_gap_ids = {c.candidate_gap_id for c in claims_all if c.candidate_gap_id}
        canonical_gaps, gap_aliases, gap_id_remap = reconcile_canonical_gaps(
            all_gaps, gap_assessments_all, latest_syn_id=latest_syn.id if latest_syn else None, verified_gap_ids=verified_gap_ids
        )
        canonical_gap_ids = [g.id for g in canonical_gaps]

        ce_profiles = list(
            self.db.scalars(select(CounterevidenceProfile).where(CounterevidenceProfile.candidate_gap_id.in_(canonical_gap_ids))).all()
        ) if canonical_gap_ids else []
        ce_assessments = list(
            self.db.scalars(select(CounterevidenceAssessment).where(CounterevidenceAssessment.candidate_gap_id.in_(canonical_gap_ids))).all()
        ) if canonical_gap_ids else []

        # Filter claims to canonical gaps when available (claims_all fetched above)
        # Filter claims to canonical gaps when available
        canonical_claims = [c for c in claims_all if c.candidate_gap_id in set(canonical_gap_ids)] if canonical_gap_ids else claims_all
        canonical_claim_ids = [c.id for c in canonical_claims]
        claim_assessments = list(
            self.db.scalars(
                select(ClaimVerificationAssessment).where(
                    ClaimVerificationAssessment.claim_id.in_(canonical_claim_ids),
                    ClaimVerificationAssessment.is_current == True,
                )
            ).all()
        ) if canonical_claim_ids else []
        claim_outcomes: Dict[str, int] = {
            "supported": 0,
            "partially_supported": 0,
            "qualified": 0,
            "contradicted": 0,
            "conflicting_evidence": 0,
            "insufficient_evidence": 0,
        }
        for ca in claim_assessments:
            claim_outcomes[ca.verification_outcome] = claim_outcomes.get(ca.verification_outcome, 0) + 1

        req_coverage = self.db.scalars(
            select(LiteratureCoverageAssessment).where(
                LiteratureCoverageAssessment.research_request_id == request_id,
                LiteratureCoverageAssessment.candidate_gap_id.is_(None),
                LiteratureCoverageAssessment.is_current == True,
            ).order_by(desc(LiteratureCoverageAssessment.generated_at)).limit(1)
        ).first()

        canonical_gap_ass_map = {a.candidate_gap_id: a for a in gap_assessments_all if a.candidate_gap_id in set(canonical_gap_ids)}
        gap_classification_distribution: Dict[str, int] = {k: 0 for k in SIX_GAP_CATEGORIES}
        for gid in canonical_gap_ids:
            ga = canonical_gap_ass_map.get(gid)
            if ga:
                cls_key = ga.final_classification
                gap_classification_distribution[cls_key] = gap_classification_distribution.get(cls_key, 0) + 1

        raw_retrieved_total = sum(int(ex.total_raw_retrieved or 0) for ex in executions) or len(initial_papers)
        raw_duplicates_removed = sum(int(ex.total_duplicates_removed or 0) for ex in executions)
        provider_summary = summarize_provider_outcomes(req.preferred_databases or [], executions)

        ce_queries_success = sum(1 for q in ce_queries if q.execution_status == "success")
        ce_queries_failed = sum(1 for q in ce_queries if q.execution_status == "failed")
        ce_queries_pending = sum(1 for q in ce_queries if q.execution_status == "pending")

        ce_relevance_counts: Dict[str, int] = {
            "direct_counterevidence": 0,
            "partial_counterevidence": 0,
            "related_evidence": 0,
            "not_relevant": 0,
            "insufficient_information": 0,
        }
        for cea in ce_assessments:
            lbl = cea.relevance_classification or "insufficient_information"
            ce_relevance_counts[lbl] = ce_relevance_counts.get(lbl, 0) + 1

        stale_gap_assessments_count = sum(1 for a in canonical_gap_ass_map.values() if a.is_stale)
        malformed_canonical_gaps = [g.id for g in canonical_gaps if is_malformed_gap_title(g.title)]

        population_counts = {
            "initial_raw_retrieved": raw_retrieved_total,
            "initial_duplicates_removed": raw_duplicates_removed,
            "initial_unique_papers": len(initial_papers),
            "counterevidence_only_papers": len(counterevidence_only_papers),
            "total_db_paper_rows": len(all_papers),
            "screened_initial_papers": len(initial_papers) - len(unscreened_initial_papers),
            "included_papers": len(included_papers),
            "excluded_papers": len(excluded_papers),
            "needs_review_papers": len(needs_review_papers),
            "unscreened_initial_papers": len(unscreened_initial_papers),
            "in_timeframe_initial_papers": len(in_window_initial),
            "out_of_timeframe_initial_papers": len(out_of_window_initial),
            "in_timeframe_included_papers": len(in_window_included),
            "initial_evidence": initial_ev,
            "included_evidence": included_ev,
            "unique_evidence_passages": len(passages),
            "graph_nodes": len(graph_nodes),
            "graph_edges": len(graph_edges),
            "total_gap_rows_in_db": len(all_gaps),
            "canonical_gaps_count": len(canonical_gaps),
            "duplicate_gaps_superseded": len(gap_id_remap) - len(canonical_gaps),
            "malformed_canonical_gaps_count": len(malformed_canonical_gaps),
            "assessed_canonical_gaps": len(canonical_gap_ass_map),
            "gap_classification_distribution": gap_classification_distribution,
            "claims_assessed_total": len(claim_assessments),
            "claims_total": len(canonical_claims),
            "claim_outcomes": claim_outcomes,
            "ce_queries_total": len(ce_queries),
            "ce_queries_success": ce_queries_success,
            "ce_queries_failed": ce_queries_failed,
            "ce_queries_pending": ce_queries_pending,
            "ce_relevance_counts": ce_relevance_counts,
        }

        upstream_versions = {
            "search_execution_ids": [ex.id for ex in executions],
            "latest_screening_run_id": latest_sr.id if latest_sr else None,
            "latest_graph_build_run_id": latest_graph_run.id if latest_graph_run else None,
            "latest_synthesis_run_id": latest_syn.id if latest_syn else None,
            "synthesis_run_ids": [sr.id for sr in syn_runs],
            "counterevidence_run_ids": [cr.id for cr in ce_runs],
            "latest_coverage_assessment_id": req_coverage.id if req_coverage else None,
            "canonical_gap_ids": canonical_gap_ids,
        }

        readiness = self._assess_readiness_and_adequacy(
            req=req,
            questions=questions,
            pop=population_counts,
            provider_summary=provider_summary,
            has_graph=bool(graph_nodes),
            has_synthesis=bool(syn_runs or all_gaps),
            has_ce=bool(ce_profiles),
            has_claim_ver=bool(claim_assessments),
            has_coverage=bool(req_coverage),
            has_gap_assessments=bool(canonical_gap_ass_map),
            stale_gap_assessments_count=stale_gap_assessments_count,
            unassessed_canonical_gaps=len(canonical_gaps) - len(canonical_gap_ass_map),
            malformed_canonical_gaps=malformed_canonical_gaps,
        )

        hash_input = json.dumps(
            {
                "request_id": request_id,
                "population_counts": population_counts,
                "upstream_versions": upstream_versions,
                "readiness_status": readiness["readiness_status"],
                "evidence_adequacy_status": readiness["evidence_adequacy_status"],
            },
            sort_keys=True,
            default=str,
        )
        snapshot_hash = hashlib.sha256(hash_input.encode("utf-8")).hexdigest()

        return {
            "snapshot_hash": snapshot_hash,
            "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "research_request_id": request_id,
            "topic": req.topic,
            "domain": req.domain,
            "timeframe": f"{req.start_year or 'unspecified'}–{req.end_year or 'present'}",
            "population_counts": population_counts,
            "provider_summary": provider_summary,
            "upstream_versions": upstream_versions,
            "canonical_gap_ids": canonical_gap_ids,
            "gap_aliases": gap_aliases,
            "gap_id_remap": gap_id_remap,
            "counterevidence_only_paper_ids": sorted(p.id for p in counterevidence_only_papers),
            "initial_paper_ids": sorted(p.id for p in initial_papers),
            "readiness": readiness,
        }

    def _assess_readiness_and_adequacy(
        self,
        req: ResearchRequest,
        questions: List[ResearchQuestion],
        pop: Dict[str, Any],
        provider_summary: Dict[str, Any],
        has_graph: bool,
        has_synthesis: bool,
        has_ce: bool,
        has_claim_ver: bool,
        has_coverage: bool,
        has_gap_assessments: bool,
        stale_gap_assessments_count: int,
        unassessed_canonical_gaps: int,
        malformed_canonical_gaps: List[str],
    ) -> Dict[str, Any]:
        missing_phases: List[str] = []
        warnings: List[str] = []
        recovery_steps: List[str] = []

        initial_u = pop["initial_unique_papers"]
        inc = pop["included_papers"]
        needs_rev = pop["needs_review_papers"]
        unscr = pop["unscreened_initial_papers"]
        ev_inc = pop["included_evidence"]["structured_extracted"]
        ft_inc = pop["included_evidence"]["fulltext_parsed"]

        if initial_u == 0:
            missing_phases.append("Phase 1 (Retrieved Literature Corpus)")
            warnings.append("No initial corpus papers retrieved; report must be treated as preliminary only.")
            recovery_steps.append("Execute Phase 1 literature search across healthy academic providers.")
        if initial_u > 0 and (needs_rev > 0 or unscr > 0):
            warnings.append(
                f"Screening incomplete on initial corpus ({inc} included, {pop['excluded_papers']} excluded, {needs_rev} needs review, {unscr} unscreened out of {initial_u} initial papers)."
            )
            recovery_steps.append("Review pending 'needs_human_review' papers in Phase 2 Screening.")
        if inc == 0 and initial_u > 0:
            missing_phases.append("Phase 2 (Included Studies)")
            warnings.append("Zero initial corpus papers are explicitly included; synthesis cannot claim validated included-study support.")
            recovery_steps.append("Include eligible studies or broaden screening criteria in Phase 2.")
        if ev_inc == 0 and inc > 0:
            missing_phases.append("Phase 2 (Structured Evidence Extraction)")
            warnings.append("No included study has completed structured evidence extraction.")
            recovery_steps.append("Run Phase 2 structured evidence extraction on included papers.")
        if not has_graph:
            missing_phases.append("Phase 3 (Evidence Graph)")
            recovery_steps.append("Build the Phase 3 Evidence Knowledge Graph.")
        if not has_synthesis:
            missing_phases.append("Phase 4 (Literature Synthesis & Candidate Gaps)")
            recovery_steps.append("Run Phase 4 literature synthesis.")
        if pop["canonical_gaps_count"] > 0 and not has_ce:
            missing_phases.append("Phase 5 (Counterevidence Search)")
            recovery_steps.append("Execute Phase 5 counterevidence searches for all canonical candidate gaps.")
        if pop["canonical_gaps_count"] > 0 and not has_claim_ver:
            missing_phases.append("Phase 6 (Claim Verification)")
            recovery_steps.append("Run Phase 6 claim verification on all canonical candidate gaps.")
        if not has_coverage or not has_gap_assessments:
            missing_phases.append("Phase 7 (Coverage-Aware Research-Gap Assessment)")
            recovery_steps.append("Run Phase 7 coverage and gap assessment.")

        if stale_gap_assessments_count > 0:
            warnings.append(f"{stale_gap_assessments_count} Phase 7 gap assessment(s) are stale due to upstream edits.")
            recovery_steps.append("Re-run Phase 7 gap assessment to clear stale flags.")
        if unassessed_canonical_gaps > 0:
            warnings.append(f"{unassessed_canonical_gaps} canonical candidate gap(s) lack current Phase 7 assessments.")
        if pop["duplicate_gaps_superseded"] > 0:
            warnings.append(
                f"Reconciled {pop['duplicate_gaps_superseded']} duplicate candidate gap record(s) across repeated synthesis runs into {pop['canonical_gaps_count']} canonical gap(s)."
            )
        if malformed_canonical_gaps:
            warnings.append(
                f"{len(malformed_canonical_gaps)} candidate gap title(s) contain low-quality future-direction phrasing and require editorial refinement."
            )
        if provider_summary["failed_providers"] or provider_summary["partial_providers"]:
            warnings.append(
                f"Provider disruptions recorded (partial: {provider_summary['partial_providers'] or 'none'}, failed: {provider_summary['failed_providers'] or 'none'})."
            )
        if pop["ce_queries_failed"] > 0 or pop["ce_queries_pending"] > 0:
            warnings.append(
                f"Counterevidence query execution incomplete: {pop['ce_queries_success']}/{pop['ce_queries_total']} succeeded, {pop['ce_queries_failed']} failed, {pop['ce_queries_pending']} pending."
            )
            recovery_steps.append("Retry failed/pending Phase 5 counterevidence queries with rate-limit throttling.")

        # Scientific evidence adequacy classification (independent of pipeline merely running)
        single_study_mode = inc <= 1
        if inc == 0 or ev_inc == 0:
            adequacy = "insufficient"
        elif inc == 1:
            adequacy = "single_study_only"
            warnings.append(
                "Single-study corpus: analyzed corpus has only 1 explicitly included study; findings represent a single-study baseline rather than cross-study consensus."
            )
        elif inc < 3 or ft_inc < max(1, inc // 2):
            adequacy = "limited_preliminary"
        elif provider_summary["failed_providers"] or pop["ce_queries_failed"] > max(2, pop["ce_queries_total"] * 0.25):
            adequacy = "moderate"
        else:
            adequacy = "strong"

        # Overall report readiness status
        if stale_gap_assessments_count > 0:
            readiness_status = "stale_report"
        elif initial_u == 0 or not has_synthesis:
            readiness_status = "requires_upstream_processing"
        elif adequacy == "insufficient":
            readiness_status = "insufficient_evidence"
        elif single_study_mode or adequacy == "limited_preliminary" or len(missing_phases) > 0:
            readiness_status = "preliminary_assessment"
        elif warnings:
            readiness_status = "ready_with_limitations"
        else:
            readiness_status = "ready_for_full_synthesis"

        return {
            "readiness_status": readiness_status,
            "evidence_adequacy_status": adequacy,
            "single_study_mode": single_study_mode,
            "stale_gap_assessments_count": stale_gap_assessments_count,
            "ready_for_complete_report": len(missing_phases) == 0 and stale_gap_assessments_count == 0,
            "ready_for_strict_finalization": (
                len(missing_phases) == 0
                and stale_gap_assessments_count == 0
                and inc > 0
                and unassessed_canonical_gaps == 0
            ),
            "missing_phases": missing_phases,
            "warnings": warnings,
            "actionable_recovery_steps": recovery_steps,
            "checks": {
                "initial_retrieval_completed": initial_u > 0,
                "screening_complete": initial_u > 0 and unscr == 0 and needs_rev == 0,
                "has_included_papers": inc > 0,
                "has_structured_extraction": ev_inc > 0,
                "graph_current": has_graph,
                "synthesis_current": has_synthesis,
                "counterevidence_completed": has_ce and pop["ce_queries_pending"] == 0,
                "claim_verification_completed": has_claim_ver,
                "phase7_current": has_gap_assessments and stale_gap_assessments_count == 0,
                "questions_count": len(questions),
            },
        }

    def persist_snapshot(
        self, request_id: str, report_id: Optional[str] = None, snapshot_dict: Optional[Dict[str, Any]] = None
    ) -> ReportDataSnapshot:
        snap = snapshot_dict or self.build_snapshot_and_readiness(request_id)
        existing_max = self.db.scalars(
            select(ReportDataSnapshot.snapshot_version)
            .where(ReportDataSnapshot.research_request_id == request_id)
            .order_by(desc(ReportDataSnapshot.snapshot_version))
            .limit(1)
        ).first()
        ver = (existing_max or 0) + 1
        rec = ReportDataSnapshot(
            id=generate_uuid(),
            research_request_id=request_id,
            report_id=report_id,
            snapshot_version=ver,
            snapshot_hash=snap["snapshot_hash"],
            readiness_status=snap["readiness"]["readiness_status"],
            evidence_adequacy_status=snap["readiness"]["evidence_adequacy_status"],
            population_counts=snap["population_counts"],
            upstream_versions=snap["upstream_versions"],
            readiness_payload=snap["readiness"],
            snapshot_payload={
                "topic": snap["topic"],
                "domain": snap["domain"],
                "timeframe": snap["timeframe"],
                "provider_summary": snap["provider_summary"],
                "canonical_gap_ids": snap["canonical_gap_ids"],
                "gap_aliases": snap["gap_aliases"],
            },
        )
        self.db.add(rec)
        self.db.commit()
        self.db.refresh(rec)
        return rec
