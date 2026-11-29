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


class ResearchContextService:
    """Assembles an immutable, evidence-indexed snapshot from Phases 1–7."""

    def __init__(self, db: Session):
        self.db = db

    def inspect_prerequisites(self, request_id: str) -> Dict[str, Any]:
        req = self.db.get(ResearchRequest, request_id)
        if not req:
            raise ValueError(f"ResearchRequest '{request_id}' not found.")

        papers = list(self.db.scalars(select(Paper).where(Paper.request_id == request_id)).all())
        paper_ids = [p.id for p in papers]

        latest_sr = self.db.scalars(
            select(ScreeningRun).where(ScreeningRun.request_id == request_id).order_by(desc(ScreeningRun.executed_at)).limit(1)
        ).first()
        decisions = list(
            self.db.scalars(select(ScreeningDecision).where(ScreeningDecision.run_id == latest_sr.id)).all()
        ) if latest_sr else []
        included_ids = {d.paper_id for d in decisions if d.decision == "included"}
        excluded_ids = {d.paper_id for d in decisions if d.decision == "excluded"}
        if not decisions and papers:
            # If no explicit screening run, keep papers unscreened (do not falsely mark all excluded)
            included_count = 0
        else:
            included_count = len(included_ids)

        ft_docs = list(
            self.db.scalars(select(FulltextDocument).where(FulltextDocument.paper_id.in_(paper_ids))).all()
        ) if paper_ids else []
        ev_records = list(
            self.db.scalars(select(EvidenceRecord).where(EvidenceRecord.paper_id.in_(paper_ids))).all()
        ) if paper_ids else []
        passages = list(
            self.db.scalars(select(EvidencePassage).where(EvidencePassage.paper_id.in_(paper_ids))).all()
        ) if paper_ids else []
        graph_nodes = list(
            self.db.scalars(select(GraphNode).where(GraphNode.request_id == request_id, GraphNode.is_active == True)).all()
        )
        syn_runs = list(
            self.db.scalars(select(SynthesisRun).where(SynthesisRun.research_request_id == request_id)).all()
        )
        gaps = list(
            self.db.scalars(select(CandidateResearchGap).where(CandidateResearchGap.research_request_id == request_id)).all()
        )
        gap_ids = [g.id for g in gaps]
        ce_profiles = list(
            self.db.scalars(select(CounterevidenceProfile).where(CounterevidenceProfile.candidate_gap_id.in_(gap_ids))).all()
        ) if gap_ids else []
        claims = list(
            self.db.scalars(select(ResearchClaim).where(ResearchClaim.research_request_id == request_id)).all()
        )
        claim_assessments = list(
            self.db.scalars(
                select(ClaimVerificationAssessment).where(
                    ClaimVerificationAssessment.candidate_gap_id.in_(gap_ids),
                    ClaimVerificationAssessment.is_current == True,
                )
            ).all()
        ) if gap_ids else []
        cov_assessments = list(
            self.db.scalars(
                select(LiteratureCoverageAssessment).where(
                    LiteratureCoverageAssessment.research_request_id == request_id,
                    LiteratureCoverageAssessment.is_current == True,
                )
            ).all()
        )
        gap_assessments = list(
            self.db.scalars(
                select(ResearchGapAssessment).where(
                    ResearchGapAssessment.research_request_id == request_id,
                    ResearchGapAssessment.is_current == True,
                )
            ).all()
        )
        stale_cnt = sum(1 for a in gap_assessments if a.is_stale)

        missing_phases: List[str] = []
        warnings: List[str] = []
        if not papers:
            missing_phases.append("Phase 1 (Retrieved Literature Corpus)")
            warnings.append("Literature corpus is empty; report sections will state missing studies without fabrication.")
        if papers and not ev_records:
            missing_phases.append("Phase 2 (Structured Evidence Extraction)")
            warnings.append("No extracted EvidenceRecords found; comparative claims will be strictly bounded to metadata/abstracts.")
        if not graph_nodes:
            missing_phases.append("Phase 3 (Evidence Graph)")
        if not syn_runs and not gaps:
            missing_phases.append("Phase 4 (Literature Synthesis & Candidate Gaps)")
        if gaps and not ce_profiles:
            missing_phases.append("Phase 5 (Counterevidence Profiles)")
            warnings.append("Counterevidence retrieval has not completed for candidate gaps; conclusions carry higher uncertainty.")
        if gaps and not claim_assessments:
            missing_phases.append("Phase 6 (Claim Verification)")
            warnings.append("Phase 6 claim verification outputs missing; unresolved claims will be marked unverified.")
        if not gap_assessments:
            missing_phases.append("Phase 7 (Coverage-Aware Research-Gap Assessment)")
            warnings.append("Missing Phase 7 gap assessments: defensible final gap classifications cannot be generated or invented.")
        if stale_cnt > 0:
            warnings.append(f"{stale_cnt} Phase 7 gap assessment(s) are marked stale due to newer upstream Phase 1–6 changes.")

        ft_ok_cnt = sum(1 for d in ft_docs if d.extraction_status in ("success", "partial"))
        if papers and ft_ok_cnt < len(papers):
            warnings.append(
                f"Full-text extraction succeeded for {ft_ok_cnt}/{len(papers)} corpus papers; remaining papers are restricted to abstract/metadata."
            )

        return {
            "research_request_id": request_id,
            "ready_for_complete_report": len(missing_phases) == 0 and stale_cnt == 0,
            "has_research_request": True,
            "papers_count": len(papers),
            "included_papers_count": included_count,
            "excluded_papers_count": len(excluded_ids),
            "fulltext_documents_count": len(ft_docs),
            "evidence_records_count": len(ev_records),
            "evidence_passages_count": len(passages),
            "graph_nodes_count": len(graph_nodes),
            "synthesis_runs_count": len(syn_runs),
            "candidate_gaps_count": len(gaps),
            "counterevidence_profiles_count": len(ce_profiles),
            "claims_count": len(claims),
            "claim_assessments_count": len(claim_assessments),
            "coverage_assessments_count": len(cov_assessments),
            "gap_assessments_count": len(gap_assessments),
            "stale_gap_assessments_count": stale_cnt,
            "missing_phases": missing_phases,
            "warnings": warnings,
        }

    def prepare_context(self, request_id: str) -> Dict[str, Any]:
        """Builds full normalized report context from stored Phases 1–7 outputs."""
        req = self.db.get(ResearchRequest, request_id)
        if not req:
            raise ValueError(f"ResearchRequest '{request_id}' not found.")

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

        papers = list(self.db.scalars(select(Paper).where(Paper.request_id == request_id).order_by(Paper.publication_year.desc())).all())
        paper_ids = [p.id for p in papers]
        paper_map: Dict[str, Paper] = {p.id: p for p in papers}

        paper_sources = list(
            self.db.scalars(select(PaperSource).where(PaperSource.paper_id.in_(paper_ids))).all()
        ) if paper_ids else []

        latest_sr = self.db.scalars(
            select(ScreeningRun).where(ScreeningRun.request_id == request_id).order_by(desc(ScreeningRun.executed_at)).limit(1)
        ).first()
        screening_decisions = list(
            self.db.scalars(select(ScreeningDecision).where(ScreeningDecision.run_id == latest_sr.id)).all()
        ) if latest_sr else []
        dec_by_paper = {d.paper_id: d for d in screening_decisions}

        if screening_decisions:
            included_papers = [p for p in papers if p.id in dec_by_paper and dec_by_paper[p.id].decision == "included"]
            excluded_papers = [p for p in papers if p.id in dec_by_paper and dec_by_paper[p.id].decision == "excluded"]
            unscreened_papers = [p for p in papers if p.id not in dec_by_paper or dec_by_paper[p.id].decision == "needs_human_review"]
        else:
            included_papers = []
            excluded_papers = []
            unscreened_papers = papers

        ft_docs = list(
            self.db.scalars(select(FulltextDocument).where(FulltextDocument.paper_id.in_(paper_ids))).all()
        ) if paper_ids else []
        ft_by_paper = {d.paper_id: d for d in ft_docs}

        ev_records = list(
            self.db.scalars(select(EvidenceRecord).where(EvidenceRecord.paper_id.in_(paper_ids))).all()
        ) if paper_ids else []
        ev_by_paper = {er.paper_id: er for er in ev_records}

        passages = list(
            self.db.scalars(select(EvidencePassage).where(EvidencePassage.paper_id.in_(paper_ids))).all()
        ) if paper_ids else []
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

        # Phase 4
        latest_syn = self.db.scalars(
            select(SynthesisRun).where(SynthesisRun.research_request_id == request_id).order_by(desc(SynthesisRun.run_number)).limit(1)
        ).first()
        themes = list(
            self.db.scalars(select(LiteratureTheme).where(LiteratureTheme.synthesis_run_id == latest_syn.id)).all()
        ) if latest_syn else []
        patterns = list(
            self.db.scalars(select(LiteraturePattern).where(LiteraturePattern.synthesis_run_id == latest_syn.id)).all()
        ) if latest_syn else []
        gaps = list(
            self.db.scalars(select(CandidateResearchGap).where(CandidateResearchGap.research_request_id == request_id).order_by(CandidateResearchGap.created_at)).all()
        )
        gap_ids = [g.id for g in gaps]
        gap_links = list(
            self.db.scalars(select(GapEvidenceLink).where(GapEvidenceLink.candidate_gap_id.in_(gap_ids))).all()
        ) if gap_ids else []

        # Phase 5
        ce_runs = list(
            self.db.scalars(select(CounterevidenceSearchRun).where(CounterevidenceSearchRun.research_request_id == request_id)).all()
        )
        ce_queries = list(
            self.db.scalars(select(CounterevidenceSearchQuery).where(CounterevidenceSearchQuery.candidate_gap_id.in_(gap_ids))).all()
        ) if gap_ids else []
        ce_pubs = list(
            self.db.scalars(select(CounterevidencePublication).where(CounterevidencePublication.candidate_gap_id.in_(gap_ids))).all()
        ) if gap_ids else []
        ce_assessments = list(
            self.db.scalars(select(CounterevidenceAssessment).where(CounterevidenceAssessment.candidate_gap_id.in_(gap_ids))).all()
        ) if gap_ids else []
        ce_profiles = list(
            self.db.scalars(select(CounterevidenceProfile).where(CounterevidenceProfile.candidate_gap_id.in_(gap_ids))).all()
        ) if gap_ids else []

        # Phase 6
        claims = list(
            self.db.scalars(select(ResearchClaim).where(ResearchClaim.research_request_id == request_id).order_by(ResearchClaim.order_index)).all()
        )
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

        # Phase 7
        req_coverage = self.db.scalars(
            select(LiteratureCoverageAssessment).where(
                LiteratureCoverageAssessment.research_request_id == request_id,
                LiteratureCoverageAssessment.candidate_gap_id.is_(None),
                LiteratureCoverageAssessment.is_current == True,
            ).order_by(desc(LiteratureCoverageAssessment.generated_at)).limit(1)
        ).first()
        gap_assessments = list(
            self.db.scalars(
                select(ResearchGapAssessment).where(
                    ResearchGapAssessment.research_request_id == request_id,
                    ResearchGapAssessment.is_current == True,
                )
            ).all()
        )
        rankings = list(
            self.db.scalars(
                select(ResearchOpportunityRanking).where(
                    ResearchOpportunityRanking.research_request_id == request_id,
                    ResearchOpportunityRanking.is_current == True,
                ).order_by(ResearchOpportunityRanking.ranking_position.asc())
            ).all()
        )
        directions = list(
            self.db.scalars(
                select(ResearchDirectionRecommendation).where(ResearchDirectionRecommendation.research_request_id == request_id)
            ).all()
        )

        # Source snapshot timestamps for upstream staleness comparisons
        latest_upstream_ts = self._compute_latest_upstream_timestamp(
            papers, ft_docs, ce_assessments, claim_assessments, gap_assessments
        )

        return {
            "request": req,
            "questions": questions,
            "prerequisites": prereq,
            "strategy": strategy,
            "strategy_queries": strategy_queries,
            "executions": executions,
            "papers": papers,
            "paper_map": paper_map,
            "paper_sources": paper_sources,
            "screening_run": latest_sr,
            "screening_decisions": screening_decisions,
            "included_papers": included_papers,
            "excluded_papers": excluded_papers,
            "unscreened_papers": unscreened_papers,
            "analyzed_papers": included_papers if included_papers else papers,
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
            "gap_links": gap_links,
            "ce_runs": ce_runs,
            "ce_queries": ce_queries,
            "ce_pubs": ce_pubs,
            "ce_assessments": ce_assessments,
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
        for p in papers:
            if p.created_at:
                ts_list.append(p.created_at)
        for fd in ft_docs:
            if fd.retrieved_at:
                ts_list.append(fd.retrieved_at)
        for ca in ce_assessments:
            if ca.updated_at:
                ts_list.append(ca.updated_at)
        for cva in claim_assessments:
            if cva.updated_at:
                ts_list.append(cva.updated_at)
        for ga in gap_assessments:
            if ga.updated_at:
                ts_list.append(ga.updated_at)
        return max(ts_list) if ts_list else None
