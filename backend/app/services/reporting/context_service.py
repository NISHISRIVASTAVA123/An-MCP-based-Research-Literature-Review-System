"""Research Context Preparation Service (Phase 8).

Strictly read-only aggregation of persisted Phases 1–7 outputs into a normalized
context dictionary used for prerequisite auditing, outline creation, section
generation, claim-level provenance tracing, and citation/quality validation.
Never silently reconstructs or mutates upstream records.
"""

from datetime import datetime
from typing import Dict, Any, List, Optional, Set
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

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
from backend.app.services.reporting.snapshot_and_readiness_service import (
    CanonicalSnapshotAndReadinessService,
)


class ResearchContextService:
    """Assembles an immutable, evidence-indexed snapshot from Phases 1–7."""

    def __init__(self, db: Session):
        self.db = db

    def inspect_prerequisites(self, request_id: str) -> Dict[str, Any]:
        snap = CanonicalSnapshotAndReadinessService(self.db).build_snapshot_and_readiness(request_id)
        pop = snap["population_counts"]
        rd = snap["readiness"]
        return {
            "research_request_id": request_id,
            "ready_for_complete_report": rd["ready_for_complete_report"],
            "ready_for_strict_finalization": rd["ready_for_strict_finalization"],
            "readiness_status": rd["readiness_status"],
            "evidence_adequacy_status": rd["evidence_adequacy_status"],
            "single_study_mode": rd["single_study_mode"],
            "has_research_request": True,
            "papers_count": pop["initial_unique_papers"],
            "total_db_paper_rows": pop["total_db_paper_rows"],
            "counterevidence_only_papers_count": pop["counterevidence_only_papers"],
            "included_papers_count": pop["included_papers"],
            "excluded_papers_count": pop["excluded_papers"],
            "needs_review_papers_count": pop["needs_review_papers"],
            "unscreened_initial_papers_count": pop["unscreened_initial_papers"],
            "fulltext_documents_count": pop["included_evidence"]["fulltext_parsed"],
            "evidence_records_count": pop["included_evidence"]["structured_extracted"],
            "evidence_passages_count": pop["unique_evidence_passages"],
            "graph_nodes_count": pop["graph_nodes"],
            "synthesis_runs_count": len(snap["upstream_versions"]["synthesis_run_ids"]),
            "candidate_gaps_count": pop["canonical_gaps_count"],
            "duplicate_gaps_superseded": pop["duplicate_gaps_superseded"],
            "counterevidence_profiles_count": pop["canonical_gaps_count"] if rd["checks"]["counterevidence_completed"] else 0,
            "claims_count": pop["claims_total"],
            "claim_assessments_count": pop["claims_assessed_total"],
            "coverage_assessments_count": 1 if snap["upstream_versions"]["latest_coverage_assessment_id"] else 0,
            "gap_assessments_count": pop["assessed_canonical_gaps"],
            "stale_gap_assessments_count": rd.get("stale_gap_assessments_count", 0),
            "missing_phases": rd["missing_phases"],
            "warnings": rd["warnings"],
            "actionable_recovery_steps": rd["actionable_recovery_steps"],
            "checks": rd["checks"],
            "snapshot_hash": snap["snapshot_hash"],
        }

    def prepare_context(self, request_id: str) -> Dict[str, Any]:
        """Builds full normalized report context from CanonicalSnapshot & Phases 1–7 outputs."""
        req = self.db.get(ResearchRequest, request_id)
        if not req:
            raise ValueError(f"ResearchRequest '{request_id}' not found.")

        snapshot = CanonicalSnapshotAndReadinessService(self.db).build_snapshot_and_readiness(request_id)
        prereq = self.inspect_prerequisites(request_id)
        questions = list(
            self.db.scalars(
                select(ResearchQuestion)
                .where(ResearchQuestion.request_id == request_id)
                .order_by(ResearchQuestion.order_index.asc())
            ).all()
        )
        strategy = self.db.scalars(select(SearchStrategy).where(SearchStrategy.request_id == request_id)).first()
        strategy_queries = list(
            self.db.scalars(select(StrategyQuery).where(StrategyQuery.strategy_id == strategy.id).order_by(StrategyQuery.order_index)).all()
        ) if strategy else []
        executions = list(
            self.db.scalars(select(SearchExecution).where(SearchExecution.request_id == request_id).order_by(desc(SearchExecution.executed_at))).all()
        )

        all_papers = list(self.db.scalars(select(Paper).where(Paper.request_id == request_id).order_by(Paper.publication_year.desc())).all())
        all_paper_ids = [p.id for p in all_papers]
        paper_map: Dict[str, Paper] = {p.id: p for p in all_papers}

        ce_only_set = set(snapshot["counterevidence_only_paper_ids"])
        initial_papers = [p for p in all_papers if p.id not in ce_only_set]
        counterevidence_only_papers = [p for p in all_papers if p.id in ce_only_set]

        paper_sources = list(
            self.db.scalars(select(PaperSource).where(PaperSource.paper_id.in_(all_paper_ids))).all()
        ) if all_paper_ids else []

        latest_sr = self.db.scalars(
            select(ScreeningRun).where(ScreeningRun.request_id == request_id).order_by(desc(ScreeningRun.executed_at)).limit(1)
        ).first()
        screening_decisions = list(
            self.db.scalars(select(ScreeningDecision).where(ScreeningDecision.run_id == latest_sr.id)).all()
        ) if latest_sr else []
        dec_by_paper = {d.paper_id: d for d in screening_decisions}

        if screening_decisions:
            included_papers = [p for p in initial_papers if p.id in dec_by_paper and dec_by_paper[p.id].decision == "included"]
            excluded_papers = [p for p in initial_papers if p.id in dec_by_paper and dec_by_paper[p.id].decision == "excluded"]
            needs_review_papers = [p for p in initial_papers if p.id in dec_by_paper and dec_by_paper[p.id].decision == "needs_human_review"]
            unscreened_papers = [p for p in initial_papers if p.id not in dec_by_paper]
        else:
            included_papers = []
            excluded_papers = []
            needs_review_papers = []
            unscreened_papers = initial_papers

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
        passages_by_paper: Dict[str, List[EvidencePassage]] = {}
        for ps in passages:
            passages_by_paper.setdefault(ps.paper_id, []).append(ps)

        graph_nodes = list(
            self.db.scalars(select(GraphNode).where(GraphNode.request_id == request_id, GraphNode.is_active == True)).all()
        )
        graph_edges = list(
            self.db.scalars(select(GraphEdge).where(GraphEdge.request_id == request_id)).all()
        )
        latest_graph_run = self.db.scalars(
            select(GraphBuildRun).where(GraphBuildRun.request_id == request_id).order_by(desc(GraphBuildRun.created_at)).limit(1)
        ).first()

        # Phase 4 (scoped to canonical gaps across synthesis runs)
        latest_syn = self.db.scalars(
            select(SynthesisRun).where(SynthesisRun.research_request_id == request_id).order_by(desc(SynthesisRun.run_number)).limit(1)
        ).first()
        themes = list(
            self.db.scalars(select(LiteratureTheme).where(LiteratureTheme.synthesis_run_id == latest_syn.id)).all()
        ) if latest_syn else []
        patterns = list(
            self.db.scalars(select(LiteraturePattern).where(LiteraturePattern.synthesis_run_id == latest_syn.id)).all()
        ) if latest_syn else []
        all_gaps = list(
            self.db.scalars(select(CandidateResearchGap).where(CandidateResearchGap.research_request_id == request_id).order_by(CandidateResearchGap.created_at)).all()
        )
        canonical_ids_ordered = snapshot["canonical_gap_ids"]
        gap_lookup = {g.id: g for g in all_gaps}
        gaps = [gap_lookup[gid] for gid in canonical_ids_ordered if gid in gap_lookup]
        gap_ids = [g.id for g in gaps]
        all_gap_ids = [g.id for g in all_gaps]
        gap_links = list(
            self.db.scalars(select(GapEvidenceLink).where(GapEvidenceLink.candidate_gap_id.in_(gap_ids))).all()
        ) if gap_ids else []

        # Phase 5 (partition meaningful vs audit-only CE)
        ce_runs = list(
            self.db.scalars(select(CounterevidenceSearchRun).where(CounterevidenceSearchRun.research_request_id == request_id)).all()
        )
        ce_queries = list(
            self.db.scalars(select(CounterevidenceSearchQuery).where(CounterevidenceSearchQuery.candidate_gap_id.in_(all_gap_ids))).all()
        ) if all_gap_ids else []
        ce_pubs = list(
            self.db.scalars(select(CounterevidencePublication).where(CounterevidencePublication.candidate_gap_id.in_(gap_ids))).all()
        ) if gap_ids else []
        ce_assessments = list(
            self.db.scalars(select(CounterevidenceAssessment).where(CounterevidenceAssessment.candidate_gap_id.in_(gap_ids))).all()
        ) if gap_ids else []
        ce_profiles = list(
            self.db.scalars(select(CounterevidenceProfile).where(CounterevidenceProfile.candidate_gap_id.in_(gap_ids))).all()
        ) if gap_ids else []

        # Deduplicate CE assessments per (gap_id, paper_id) keeping highest relevance
        rel_rank = {
            "direct_counterevidence": 5,
            "partial_counterevidence": 4,
            "related_evidence": 3,
            "insufficient_information": 2,
            "not_relevant": 1,
        }
        ce_dedup: Dict[tuple, CounterevidenceAssessment] = {}
        for cea in ce_assessments:
            k = (cea.candidate_gap_id, cea.paper_id)
            prev = ce_dedup.get(k)
            if not prev or rel_rank.get(cea.relevance_classification, 0) > rel_rank.get(prev.relevance_classification, 0):
                ce_dedup[k] = cea
        unique_ce_assessments = list(ce_dedup.values())
        relevant_ce_assessments = [
            cea for cea in unique_ce_assessments
            if cea.relevance_classification in ("direct_counterevidence", "partial_counterevidence", "related_evidence")
        ]
        audit_only_ce_assessments = [
            cea for cea in unique_ce_assessments
            if cea.relevance_classification not in ("direct_counterevidence", "partial_counterevidence", "related_evidence")
        ]

        # Phase 6 (scoped to canonical gaps)
        claims_all = list(
            self.db.scalars(select(ResearchClaim).where(ResearchClaim.research_request_id == request_id).order_by(ResearchClaim.order_index)).all()
        )
        claims = [c for c in claims_all if c.candidate_gap_id in set(gap_ids)] if gap_ids else claims_all
        claim_ids = [c.id for c in claims]
        claim_assessments = list(
            self.db.scalars(
                select(ClaimVerificationAssessment).where(
                    ClaimVerificationAssessment.claim_id.in_(claim_ids),
                    ClaimVerificationAssessment.is_current == True,
                )
            ).all()
        ) if claim_ids else []
        claim_ass_map = {ca.claim_id: ca for ca in claim_assessments}
        claim_rels = list(
            self.db.scalars(
                select(ClaimEvidenceRelationship).where(
                    ClaimEvidenceRelationship.claim_id.in_(claim_ids),
                    ClaimEvidenceRelationship.is_rejected_by_reviewer == False,
                )
            ).all()
        ) if claim_ids else []
        contradictions = list(
            self.db.scalars(select(EvidenceContradiction).where(EvidenceContradiction.claim_id.in_(claim_ids))).all()
        ) if claim_ids else []
        cv_reports = list(
            self.db.scalars(select(ClaimVerificationReport).where(ClaimVerificationReport.candidate_gap_id.in_(gap_ids))).all()
        ) if gap_ids else []

        # Phase 7 (deduplicated strictly to canonical gap IDs)
        req_coverage = self.db.scalars(
            select(LiteratureCoverageAssessment).where(
                LiteratureCoverageAssessment.research_request_id == request_id,
                LiteratureCoverageAssessment.candidate_gap_id.is_(None),
                LiteratureCoverageAssessment.is_current == True,
            ).order_by(desc(LiteratureCoverageAssessment.generated_at)).limit(1)
        ).first()
        gap_assessments_all = list(
            self.db.scalars(
                select(ResearchGapAssessment).where(
                    ResearchGapAssessment.research_request_id == request_id,
                    ResearchGapAssessment.is_current == True,
                )
            ).all()
        )
        gap_ass_by_gap = {a.candidate_gap_id: a for a in gap_assessments_all}
        gap_assessments = [gap_ass_by_gap[gid] for gid in gap_ids if gid in gap_ass_by_gap]

        rankings_all = list(
            self.db.scalars(
                select(ResearchOpportunityRanking).where(
                    ResearchOpportunityRanking.research_request_id == request_id,
                    ResearchOpportunityRanking.is_current == True,
                ).order_by(ResearchOpportunityRanking.ranking_position.asc())
            ).all()
        )
        rankings_by_gap: Dict[str, ResearchOpportunityRanking] = {}
        for rk in rankings_all:
            if rk.candidate_gap_id in set(gap_ids) and rk.candidate_gap_id not in rankings_by_gap:
                rankings_by_gap[rk.candidate_gap_id] = rk
        rankings = sorted(rankings_by_gap.values(), key=lambda r: r.ranking_position)

        directions_all = list(
            self.db.scalars(
                select(ResearchDirectionRecommendation).where(
                    ResearchDirectionRecommendation.research_request_id == request_id
                ).order_by(desc(ResearchDirectionRecommendation.generated_at))
            ).all()
        )
        # Keep only latest recommendation per canonical gap ID
        dir_by_gap: Dict[str, ResearchDirectionRecommendation] = {}
        for d in directions_all:
            if getattr(d, "is_current", True) and d.candidate_gap_id in set(gap_ids) and d.candidate_gap_id not in dir_by_gap:
                dir_by_gap[d.candidate_gap_id] = d
        directions = [dir_by_gap[gid] for gid in gap_ids if gid in dir_by_gap]

        # Source snapshot timestamps for upstream staleness comparisons
        latest_upstream_ts = self._compute_latest_upstream_timestamp(
            all_papers, ft_docs, ce_assessments, claim_assessments, gap_assessments
        )

        return {
            "request": req,
            "questions": questions,
            "prerequisites": prereq,
            "snapshot": snapshot,
            "population_counts": snapshot["population_counts"],
            "provider_summary": snapshot["provider_summary"],
            "readiness": snapshot["readiness"],
            "strategy": strategy,
            "strategy_queries": strategy_queries,
            "executions": executions,
            "papers": initial_papers,
            "all_db_papers": all_papers,
            "counterevidence_only_papers": counterevidence_only_papers,
            "paper_map": paper_map,
            "paper_sources": paper_sources,
            "screening_run": latest_sr,
            "screening_decisions": screening_decisions,
            "included_papers": included_papers,
            "excluded_papers": excluded_papers,
            "needs_review_papers": needs_review_papers,
            "unscreened_papers": unscreened_papers,
            "analyzed_papers": included_papers,
            "ft_by_paper": ft_by_paper,
            "ev_records": ev_records,
            "ev_by_paper": ev_by_paper,
            "passages": passages,
            "passages_by_paper": passages_by_paper,
            "graph_nodes": graph_nodes,
            "graph_edges": graph_edges,
            "graph_build_run": latest_graph_run,
            "synthesis_run": latest_syn,
            "themes": themes,
            "patterns": patterns,
            "gaps": gaps,
            "all_gaps_raw": all_gaps,
            "gap_aliases": snapshot["gap_aliases"],
            "gap_links": gap_links,
            "ce_runs": ce_runs,
            "ce_queries": ce_queries,
            "ce_pubs": ce_pubs,
            "ce_assessments": unique_ce_assessments,
            "relevant_ce_assessments": relevant_ce_assessments,
            "audit_only_ce_assessments": audit_only_ce_assessments,
            "ce_profiles": ce_profiles,
            "claims": claims,
            "claim_ass_map": claim_ass_map,
            "claim_rels": claim_rels,
            "contradictions": contradictions,
            "cv_reports": cv_reports,
            "req_coverage": req_coverage,
            "gap_assessments": gap_assessments,
            "rankings": rankings,
            "directions": directions,
            "latest_upstream_ts": latest_upstream_ts,
        }

    def _compute_latest_upstream_timestamp(
        self,
        papers: List[Paper],
        ft_docs: List[FulltextDocument],
        ce_assessments: List[CounterevidenceAssessment],
        claim_assessments: List[ClaimVerificationAssessment],
        gap_assessments: List[ResearchGapAssessment],
    ) -> Optional[datetime]:
        ts_list: List[datetime] = []
        for dt in (
            [p.created_at for p in papers if p.created_at]
            + [fd.retrieved_at for fd in ft_docs if fd.retrieved_at]
            + [ca.updated_at for ca in ce_assessments if ca.updated_at]
            + [cva.updated_at for cva in claim_assessments if cva.updated_at]
            + [ga.updated_at for ga in gap_assessments if ga.updated_at]
        ):
            ts_list.append(dt.replace(tzinfo=None) if dt.tzinfo is not None else dt)
        return max(ts_list) if ts_list else None
