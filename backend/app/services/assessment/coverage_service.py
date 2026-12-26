"""Literature Coverage Assessment Engine (Phase 7).

Evaluates 8 distinct coverage dimensions using actual Phase 1–6 database records.
Separates coverage completeness from coverage confidence, marks missing search logs
as 'not_assessable' rather than inventing numbers, and never equates paper count
alone with adequate literature coverage.
"""

from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Set, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.models.research_request import ResearchRequest
from backend.app.models.search_strategy import SearchStrategy, StrategyQuery
from backend.app.models.search_execution import SearchExecution
from backend.app.models.paper import Paper, PaperSource
from backend.app.models.screening import ScreeningRun, ScreeningDecision
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import EvidenceRecord, EvidencePassage
from backend.app.models.graph import GraphNode
from backend.app.models.synthesis import CandidateResearchGap, GapEvidenceLink
from backend.app.models.counterevidence import (
    CounterevidenceSearchRun,
    CounterevidenceSearchQuery,
    CounterevidencePublication,
)
from backend.app.models.claim_verification import (
    ResearchClaim,
    ClaimVerificationAssessment,
)
from backend.app.models.gap_assessment import LiteratureCoverageAssessment
from backend.app.services.persistence.gap_assessment_repository import GapAssessmentRepository


INTEGRATED_DATABASES = {"openalex", "semantic_scholar", "crossref", "arxiv"}

COVERAGE_METHODOLOGY_VERSION = "cov-v1.0"
SYSTEMIC_MIN_INCLUDED_STUDIES_CAP_THRESHOLD = 4
SYSTEMIC_CE_FAILURE_RATIO_THRESHOLD = 0.50
SYSTEMIC_MODERATE_SCORE_CAP = 74.0
SMALL_CORPUS_CONFIDENCE_CAP_THRESHOLD = 1
SMALL_CORPUS_CONFIDENCE_CAP = 0.42

ALL_COVERAGE_DIMENSIONS = (
    "database_coverage",
    "search_query_coverage",
    "temporal_coverage",
    "publication_type_coverage",
    "methodological_coverage",
    "application_domain_coverage",
    "evidence_coverage",
    "claim_coverage",
)


def _score_to_status(score: Optional[float]) -> str:
    if score is None:
        return "not_assessable"
    if score >= 75.0:
        return "high_coverage"
    if score >= 50.0:
        return "moderate_coverage"
    if score >= 25.0:
        return "low_coverage"
    return "insufficient_coverage"


class LiteratureCoverageService:
    """Computes transparent, reproducible 8-dimension coverage assessments."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = GapAssessmentRepository(db)

    def assess_coverage(
        self,
        request_id: str,
        candidate_gap_id: Optional[str] = None,
        methodology_version: str = COVERAGE_METHODOLOGY_VERSION,
        include_counterevidence: bool = True,
        include_claim_verification: bool = True,
        persist: bool = True,
    ) -> LiteratureCoverageAssessment | Dict[str, Any]:
        """Evaluates all 8 coverage dimensions for a research request or specific candidate gap."""
        req = self.db.get(ResearchRequest, request_id)
        if not req:
            raise ValueError(f"ResearchRequest '{request_id}' not found.")

        gap = self.db.get(CandidateResearchGap, candidate_gap_id) if candidate_gap_id else None
        if candidate_gap_id and not gap:
            raise ValueError(f"CandidateResearchGap '{candidate_gap_id}' not found.")

        ctx = self._gather_context(req, gap, include_counterevidence, include_claim_verification)
        dimensions = [
            self._eval_database_coverage(ctx),
            self._eval_search_query_coverage(ctx),
            self._eval_temporal_coverage(ctx),
            self._eval_publication_type_coverage(ctx),
            self._eval_methodological_coverage(ctx),
            self._eval_application_domain_coverage(ctx),
            self._eval_evidence_coverage(ctx),
            self._eval_claim_coverage(ctx),
        ]

        assessable = [d for d in dimensions if d["dimension_score"] is not None]
        missing = [d for d in dimensions if d["dimension_score"] is None]

        if not assessable:
            overall_score: Optional[float] = None
            overall_status = "not_assessable"
        else:
            overall_score = round(sum(d["dimension_score"] for d in assessable) / len(assessable), 1)
            overall_status = _score_to_status(overall_score)
            # Gate: cannot claim 'high_coverage' when evidence depth, included PDFs,
            # included corpus size, or counterevidence query reliability is insufficient
            ev_dim = next((d for d in dimensions if d["dimension_name"] == "evidence_coverage"), None)
            inc_cnt = ctx.get("included_papers_count", len(ctx["eligible_papers"]))
            ft_inc_cnt = ctx.get("included_fulltext_count", len(ctx["ft_docs"]))
            ce_q_total = len(ctx.get("ce_queries", []))
            ce_fail_ratio = (ctx["ce_query_failures"] / ce_q_total) if ce_q_total > 0 else 0.0
            systemic_limitation = (
                (ev_dim is not None and ev_dim["dimension_status"] in ("insufficient_coverage", "low_coverage"))
                or (inc_cnt > 0 and inc_cnt <= SYSTEMIC_MIN_INCLUDED_STUDIES_CAP_THRESHOLD)
                or (inc_cnt > 0 and ft_inc_cnt == 0)
                or (ce_q_total > 0 and ce_fail_ratio >= SYSTEMIC_CE_FAILURE_RATIO_THRESHOLD)
            )
            if systemic_limitation and overall_status == "high_coverage":
                overall_status = "moderate_coverage"
                overall_score = round(min(overall_score, SYSTEMIC_MODERATE_SCORE_CAP), 1)

        # Separate Coverage Confidence computation based on telemetry completeness & failures
        conf_score = len(assessable) / len(dimensions)
        if ctx["provider_failures"] > 0:
            conf_score = max(0.10, conf_score - 0.12 * min(ctx["provider_failures"], 4))
        ce_q_total = len(ctx.get("ce_queries", []))
        if ctx["ce_query_failures"] > 0:
            ce_fail_ratio = (ctx["ce_query_failures"] / ce_q_total) if ce_q_total > 0 else 0.25
            conf_score = max(0.10, conf_score - max(0.08 * min(ctx["ce_query_failures"], 3), 0.30 * ce_fail_ratio))
        if ctx["failed_fulltext_count"] > 0:
            conf_score = max(0.10, conf_score - 0.05 * min(ctx["failed_fulltext_count"], 4))
        # Penalize single-study or tiny included corpora honestly
        inc_cnt = ctx.get("included_papers_count", len(ctx["eligible_papers"]))
        if inc_cnt <= SMALL_CORPUS_CONFIDENCE_CAP_THRESHOLD:
            conf_score = min(conf_score, SMALL_CORPUS_CONFIDENCE_CAP)
        conf_score = round(min(1.0, max(0.0, conf_score)), 2)
        conf_label = "high" if conf_score >= 0.75 else "moderate" if conf_score >= 0.45 else "low"

        limitations: List[str] = []
        for d in dimensions:
            limitations.extend(d.get("limitations", []))
        if missing:
            limitations.append(
                f"{len(missing)} coverage dimension(s) could not be assessed due to missing upstream records: "
                + ", ".join(m["dimension_name"] for m in missing)
            )
        dedup_lims = list(dict.fromkeys(limitations))

        snapshot = {
            "total_papers": len(ctx["papers"]),
            "eligible_papers": len(ctx["eligible_papers"]),
            "search_executions_count": len(ctx["executions"]),
            "counterevidence_runs_count": len(ctx["ce_runs"]),
            "claims_count": len(ctx["claims"]),
            "provider_failures": ctx["provider_failures"],
            "ce_query_failures": ctx["ce_query_failures"],
            "latest_search_at": ctx["latest_search_at"],
        }

        assessment_payload = {
            "research_request_id": request_id,
            "candidate_gap_id": candidate_gap_id,
            "coverage_status": overall_status,
            "overall_coverage_score": overall_score,
            "coverage_confidence": conf_score,
            "coverage_confidence_label": conf_label,
            "assessment_method": "rule_based_audit",
            "methodology_version": methodology_version,
            "assessable_dimensions_count": len(assessable),
            "missing_dimensions_count": len(missing),
            "limitations": dedup_lims,
            "source_snapshot": snapshot,
            "is_current": True,
        }

        if not persist:
            return {"assessment": assessment_payload, "dimensions": dimensions}

        return self.repo.save_coverage_assessment(assessment_payload, dimensions)

    def evaluate_single_dimension(
        self,
        request_id: str,
        dimension_name: str,
        candidate_gap_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Evaluates one specific coverage dimension sharing exact core computation."""
        if dimension_name not in ALL_COVERAGE_DIMENSIONS:
            raise ValueError(f"Unknown coverage dimension '{dimension_name}'. Valid: {ALL_COVERAGE_DIMENSIONS}")
        req = self.db.get(ResearchRequest, request_id)
        if not req:
            raise ValueError(f"ResearchRequest '{request_id}' not found.")
        gap = self.db.get(CandidateResearchGap, candidate_gap_id) if candidate_gap_id else None
        ctx = self._gather_context(req, gap, True, True)
        fn_map = {
            "database_coverage": self._eval_database_coverage,
            "search_query_coverage": self._eval_search_query_coverage,
            "temporal_coverage": self._eval_temporal_coverage,
            "publication_type_coverage": self._eval_publication_type_coverage,
            "methodological_coverage": self._eval_methodological_coverage,
            "application_domain_coverage": self._eval_application_domain_coverage,
            "evidence_coverage": self._eval_evidence_coverage,
            "claim_coverage": self._eval_claim_coverage,
        }
        return fn_map[dimension_name](ctx)

    # ==========================================
    # Upstream Data Gathering
    # ==========================================

    def _gather_context(
        self,
        req: ResearchRequest,
        gap: Optional[CandidateResearchGap],
        include_ce: bool,
        include_cv: bool,
    ) -> Dict[str, Any]:
        strategy = self.db.scalars(
            select(SearchStrategy).where(SearchStrategy.request_id == req.id).limit(1)
        ).first()
        strategy_queries = list(
            self.db.scalars(
                select(StrategyQuery).where(StrategyQuery.strategy_id == strategy.id)
            ).all()
        ) if strategy else []
        executions = list(
            self.db.scalars(
                select(SearchExecution).where(SearchExecution.request_id == req.id)
                .order_by(SearchExecution.executed_at.desc())
            ).all()
        )
        all_papers = list(
            self.db.scalars(select(Paper).where(Paper.request_id == req.id)).all()
        )
        # Keep initial corpus separate from counterevidence-only discoveries
        papers = [p for p in all_papers if getattr(p, "paper_origin", "initial_search") != "counterevidence"]
        if not papers:
            papers = all_papers
        paper_ids = [p.id for p in papers]
        paper_sources = list(
            self.db.scalars(select(PaperSource).where(PaperSource.paper_id.in_(paper_ids))).all()
        ) if paper_ids else []

        # Excluded & included IDs from latest screening run
        latest_sr = self.db.scalars(
            select(ScreeningRun).where(ScreeningRun.request_id == req.id).order_by(ScreeningRun.executed_at.desc()).limit(1)
        ).first()
        excluded_ids: Set[str] = set()
        included_ids: Set[str] = set()
        if latest_sr:
            decs = list(self.db.scalars(select(ScreeningDecision).where(ScreeningDecision.run_id == latest_sr.id)).all())
            excluded_ids = {d.paper_id for d in decs if d.decision == "excluded"}
            included_ids = {d.paper_id for d in decs if d.decision == "included"}
        eligible_papers = [p for p in papers if p.id not in excluded_ids]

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
            self.db.scalars(select(GraphNode).where(GraphNode.request_id == req.id, GraphNode.is_active == True)).all()
        )

        # Phase 5 Counterevidence (strictly scoped to this request_id)
        ce_runs: List[CounterevidenceSearchRun] = []
        ce_queries: List[CounterevidenceSearchQuery] = []
        ce_pubs: List[CounterevidencePublication] = []
        if include_ce:
            r_stmt = select(CounterevidenceSearchRun).where(CounterevidenceSearchRun.research_request_id == req.id)
            if gap:
                r_stmt = r_stmt.where(CounterevidenceSearchRun.candidate_gap_id == gap.id)
            ce_runs = list(self.db.scalars(r_stmt).all())
            run_ids = [r.id for r in ce_runs]
            if run_ids:
                q_stmt = select(CounterevidenceSearchQuery).where(CounterevidenceSearchQuery.search_run_id.in_(run_ids))
                p_stmt = select(CounterevidencePublication).where(CounterevidencePublication.search_run_id.in_(run_ids))
                if gap:
                    q_stmt = q_stmt.where(CounterevidenceSearchQuery.candidate_gap_id == gap.id)
                    p_stmt = p_stmt.where(CounterevidencePublication.candidate_gap_id == gap.id)
                ce_queries = list(self.db.scalars(q_stmt).all())
                ce_pubs = list(self.db.scalars(p_stmt).all())

        # Phase 6 Claim Verification
        claims: List[ResearchClaim] = []
        assessments_by_claim: Dict[str, ClaimVerificationAssessment] = {}
        if include_cv:
            c_stmt = select(ResearchClaim).where(ResearchClaim.research_request_id == req.id)
            if gap:
                c_stmt = c_stmt.where(ResearchClaim.candidate_gap_id == gap.id)
            claims = list(self.db.scalars(c_stmt).all())
            for cl in claims:
                cur_ass = self.db.scalars(
                    select(ClaimVerificationAssessment)
                    .where(ClaimVerificationAssessment.claim_id == cl.id, ClaimVerificationAssessment.is_current == True)
                    .limit(1)
                ).first()
                if cur_ass:
                    assessments_by_claim[cl.id] = cur_ass

        # Failure counting
        provider_failures = 0
        for ex in executions:
            for _, st in (ex.provider_statuses or {}).items():
                if isinstance(st, dict) and st.get("status") in ("failed", "error", "rate_limited"):
                    provider_failures += 1
                elif isinstance(st, str) and st.lower() in ("failed", "error", "rate_limited"):
                    provider_failures += 1

        ce_query_failures = sum(1 for q in ce_queries if q.execution_status in ("failed", "rate_limited"))
        failed_ft = sum(1 for d in ft_docs if d.extraction_status in ("failed", "corrupt_unreadable", "no_access"))
        # Distinguish explicitly included studies when ScreeningRun exists
        eff_included_ids = included_ids if latest_sr else {p.id for p in eligible_papers}
        included_ft_count = len({
            d.paper_id for d in ft_docs
            if d.paper_id in eff_included_ids and d.extraction_status in ("success", "partial")
        })

        latest_search_at = None
        if executions and executions[0].executed_at:
            latest_search_at = executions[0].executed_at.isoformat()
        elif ce_runs:
            dates = [r.started_at for r in ce_runs if r.started_at]
            if dates:
                latest_search_at = max(dates).isoformat()

        return {
            "request": req,
            "gap": gap,
            "strategy": strategy,
            "strategy_queries": strategy_queries,
            "executions": executions,
            "papers": papers,
            "eligible_papers": eligible_papers,
            "paper_sources": paper_sources,
            "ft_docs": ft_docs,
            "ev_records": ev_records,
            "passages": passages,
            "graph_nodes": graph_nodes,
            "ce_runs": ce_runs,
            "ce_queries": ce_queries,
            "ce_pubs": ce_pubs,
            "claims": claims,
            "assessments_by_claim": assessments_by_claim,
            "provider_failures": provider_failures,
            "ce_query_failures": ce_query_failures,
            "failed_fulltext_count": failed_ft,
            "included_papers_count": len(eff_included_ids),
            "included_fulltext_count": included_ft_count,
            "latest_search_at": latest_search_at,
        }

    # ==========================================
    # Individual Dimension Evaluators
    # ==========================================

    def _eval_database_coverage(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        req: ResearchRequest = ctx["request"]
        preferred = [d.lower() for d in (req.preferred_databases or [])]
        searched_ok: Set[str] = set()
        failed_dbs: Set[str] = set()

        for ex in ctx["executions"]:
            for db_name, st in (ex.provider_statuses or {}).items():
                status_val = st.get("status") if isinstance(st, dict) else str(st)
                if status_val.lower() in ("failed", "error", "rate_limited"):
                    failed_dbs.add(db_name.lower())
                else:
                    searched_ok.add(db_name.lower())
            if not ex.provider_statuses and ex.queries_executed:
                for q in ex.queries_executed:
                    if isinstance(q, dict) and q.get("target_database"):
                        searched_ok.add(str(q["target_database"]).lower())

        for ps in ctx["paper_sources"]:
            searched_ok.add(ps.source_database.lower())

        for ce_q in ctx["ce_queries"]:
            if ce_q.execution_status in ("failed", "rate_limited"):
                failed_dbs.add(ce_q.source_database.lower())
            elif ce_q.execution_status in ("success", "empty_results"):
                searched_ok.add(ce_q.source_database.lower())

        configured_pool = set(preferred) | failed_dbs if preferred else INTEGRATED_DATABASES | failed_dbs
        # Single-database queries cannot yield 100/100 database coverage; benchmark against >= integrated DB pool
        target_pool = configured_pool if len(configured_pool) >= 2 else (INTEGRATED_DATABASES | failed_dbs)

        if not searched_ok and not failed_dbs:
            return {
                "dimension_name": "database_coverage",
                "observed_data": {"searched_databases": [], "failed_databases": [], "preferred_databases": preferred},
                "expected_scope": ", ".join(sorted(target_pool)),
                "dimension_score": None,
                "dimension_status": "not_assessable",
                "confidence_level": "low",
                "data_source": "SearchExecution, PaperSource, CounterevidenceSearchQuery",
                "missing_information": ["No SearchExecution logs, PaperSource rows, or CounterevidenceSearchQuery records recorded."],
                "calculation_method": "Cannot evaluate without search execution or provider provenance records.",
                "explanation": "Database coverage is not_assessable because no search execution or provider provenance records exist.",
                "limitations": ["Database coverage unknown without search logs."],
            }

        covered = len(searched_ok & target_pool) if target_pool else len(searched_ok)
        raw_ratio = covered / max(len(target_pool), 1)
        penalty = min(35.0, len(failed_dbs) * 15.0)
        score = round(max(0.0, min(100.0, raw_ratio * 100.0 - penalty)), 1)
        missing_dbs = sorted(target_pool - searched_ok)
        lims = []
        if failed_dbs:
            lims.append(f"Provider failures occurred for: {', '.join(sorted(failed_dbs))}.")
        if len(searched_ok) <= 1:
            lims.append("Search covered at most 1 academic database; cannot claim broad coverage.")
        conf = "low" if failed_dbs else ("high" if ctx["executions"] or ctx["ce_queries"] else "moderate")

        return {
            "dimension_name": "database_coverage",
            "observed_data": {
                "searched_databases": sorted(searched_ok),
                "failed_databases": sorted(failed_dbs),
                "missing_from_target_pool": missing_dbs,
            },
            "expected_scope": f"Target pool: {', '.join(sorted(target_pool))}",
            "dimension_score": score,
            "dimension_status": _score_to_status(score),
            "confidence_level": conf,
            "data_source": "SearchExecution, PaperSource, CounterevidenceSearchQuery",
            "missing_information": [f"Databases not searched: {', '.join(missing_dbs)}"] if missing_dbs else [],
            "calculation_method": "(covered_target_databases / target_pool_size) * 100 - 15 * failed_provider_count",
            "explanation": (
                f"Successfully queried {len(searched_ok)} database(s) ({', '.join(sorted(searched_ok)) or 'none'}); "
                f"{len(failed_dbs)} failed; score={score}/100."
            ),
            "limitations": lims,
        }

    def _eval_search_query_coverage(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        strategy: Optional[SearchStrategy] = ctx["strategy"]
        s_queries: List[StrategyQuery] = ctx["strategy_queries"]
        ce_queries: List[CounterevidenceSearchQuery] = ctx["ce_queries"]

        if not strategy and not s_queries and not ce_queries:
            return {
                "dimension_name": "search_query_coverage",
                "observed_data": {"strategy_present": False, "query_count": 0},
                "expected_scope": "Decomposed concepts, synonyms, and boolean queries",
                "dimension_score": None,
                "dimension_status": "not_assessable",
                "confidence_level": "low",
                "data_source": "SearchStrategy, StrategyQuery, CounterevidenceSearchQuery",
                "missing_information": ["No SearchStrategy or executed search queries found."],
                "calculation_method": "Requires SearchStrategy or executed query records.",
                "explanation": "Search query coverage is not_assessable because strategy and query records are absent.",
                "limitations": ["Query breadth cannot be verified without strategy history."],
            }

        concepts = len(strategy.concepts or []) if strategy else 0
        keywords = len(strategy.keywords or []) if strategy else 0
        synonym_groups = len(strategy.synonyms or {}) if strategy else 0
        enabled_queries = [q for q in s_queries if q.is_enabled]
        ce_types = {q.query_type for q in ce_queries}
        failed_ce = sum(1 for q in ce_queries if q.execution_status in ("failed", "rate_limited"))

        score = 0.0
        if len(enabled_queries) + len(ce_queries) >= 4:
            score += 35.0
        elif len(enabled_queries) + len(ce_queries) >= 1:
            score += 20.0
        if keywords >= 4 or len(ce_types) >= 2:
            score += 25.0
        elif keywords >= 1:
            score += 12.0
        if synonym_groups >= 1 or "synonym_expansion" in ce_types:
            score += 20.0
        if concepts >= 2 or len(ce_types) >= 3:
            score += 20.0

        if failed_ce > 0 and len(ce_queries) > 0:
            score -= (failed_ce / len(ce_queries)) * 30.0
        score = round(max(0.0, min(100.0, score)), 1)

        missing = []
        if synonym_groups == 0 and "synonym_expansion" not in ce_types:
            missing.append("No synonym expansion terms recorded.")
        if concepts < 2 and not strategy:
            missing.append("Phase 1 SearchStrategy concept decomposition missing.")

        return {
            "dimension_name": "search_query_coverage",
            "observed_data": {
                "concepts_count": concepts,
                "keywords_count": keywords,
                "synonym_groups_count": synonym_groups,
                "phase1_queries_count": len(enabled_queries),
                "phase5_counter_queries_count": len(ce_queries),
                "phase5_query_angles": sorted(ce_types),
                "failed_queries_count": failed_ce,
            },
            "expected_scope": "Multi-concept queries with synonyms & adversarial angles",
            "dimension_score": score,
            "dimension_status": _score_to_status(score),
            "confidence_level": "high" if strategy else "moderate",
            "data_source": "SearchStrategy, StrategyQuery, CounterevidenceSearchQuery",
            "missing_information": missing,
            "calculation_method": "Additive weights: query volume (35) + keyword/angle diversity (25) + synonyms (20) + concepts (20) - failure penalty",
            "explanation": (
                f"Evaluated {len(enabled_queries)} Phase 1 + {len(ce_queries)} Phase 5 queries "
                f"({keywords} keywords, {synonym_groups} synonym groups, {len(ce_types)} CE angles)."
            ),
            "limitations": [f"{failed_ce} counterevidence queries failed."] if failed_ce else [],
        }

    def _eval_temporal_coverage(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        req: ResearchRequest = ctx["request"]
        years = sorted([p.publication_year for p in ctx["papers"] if p.publication_year])
        if not years:
            return {
                "dimension_name": "temporal_coverage",
                "observed_data": {"requested_range": f"{req.start_year}-{req.end_year}", "papers_with_year": 0},
                "expected_scope": f"{req.start_year}-{req.end_year}",
                "dimension_score": None,
                "dimension_status": "not_assessable",
                "confidence_level": "low",
                "data_source": "ResearchRequest, Paper.publication_year, SearchExecution.executed_at",
                "missing_information": ["No publication_year values present across retrieved papers."],
                "calculation_method": "Requires publication_year across corpus.",
                "explanation": "Temporal coverage is not_assessable without publication years.",
                "limitations": ["Publication timeline unknown."],
            }

        req_span = max(1, (req.end_year - req.start_year) + 1)
        covered_years = {y for y in years if req.start_year <= y <= req.end_year}
        year_ratio = len(covered_years) / req_span
        includes_recent = any(y >= req.end_year - 1 for y in years)

        score = round(min(100.0, year_ratio * 70.0 + (30.0 if includes_recent else 10.0)), 1)
        missing = []
        missing_yrs = [y for y in range(req.start_year, req.end_year + 1) if y not in covered_years]
        if missing_yrs:
            missing.append(f"Years without papers in corpus: {missing_yrs}")

        return {
            "dimension_name": "temporal_coverage",
            "observed_data": {
                "requested_start_year": req.start_year,
                "requested_end_year": req.end_year,
                "earliest_paper_year": years[0],
                "latest_paper_year": years[-1],
                "distinct_years_covered": sorted(covered_years),
                "latest_search_executed_at": ctx["latest_search_at"],
            },
            "expected_scope": f"{req.start_year}-{req.end_year} (search date separated from pub year)",
            "dimension_score": score,
            "dimension_status": _score_to_status(score),
            "confidence_level": "high",
            "data_source": "ResearchRequest, Paper.publication_year, SearchExecution.executed_at",
            "missing_information": missing,
            "calculation_method": "70 * (covered_years / requested_span) + recent_year_bonus (30 if end_year-1..end_year covered else 10)",
            "explanation": (
                f"Papers span {years[0]}–{years[-1]} covering {len(covered_years)}/{req_span} requested years "
                f"(retrieval timestamp: {ctx['latest_search_at'] or 'unrecorded'})."
            ),
            "limitations": ([] if includes_recent else [f"No papers from recent window {req.end_year-1}-{req.end_year} retrieved."]),
        }

    def _eval_publication_type_coverage(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        req: ResearchRequest = ctx["request"]
        papers: List[Paper] = ctx["papers"]
        types_seen: Dict[str, int] = {}
        for p in papers:
            pt = (p.publication_type or "").strip().lower()
            if not pt and p.venue:
                pt = "preprint" if "arxiv" in p.venue.lower() else "conference_or_journal"
            if pt:
                types_seen[pt] = types_seen.get(pt, 0) + 1

        if not types_seen:
            return {
                "dimension_name": "publication_type_coverage",
                "observed_data": {"requested_types": req.publication_types or [], "observed_types": {}},
                "expected_scope": ", ".join(req.publication_types or ["journal", "conference", "preprint"]),
                "dimension_score": None,
                "dimension_status": "not_assessable",
                "confidence_level": "low",
                "data_source": "Paper.publication_type, Paper.venue",
                "missing_information": ["Publication types and venues absent across corpus metadata."],
                "calculation_method": "Requires publication_type or venue metadata.",
                "explanation": "Publication-type coverage is not_assessable without venue/type metadata.",
                "limitations": ["Evidentiary distinction between peer-reviewed and preprint sources unavailable."],
            }

        distinct = len(types_seen)
        has_peer_reviewed = any(k in types_seen for k in ("journal", "conference", "journal-article", "proceedings-article", "conference_or_journal", "review"))
        score = round(min(100.0, (45.0 if has_peer_reviewed else 20.0) + min(distinct, 3) * 18.3), 1)
        lims = []
        if not has_peer_reviewed:
            lims.append("Corpus consists solely of preprints/non-peer-reviewed types; lower evidentiary authority.")

        types_summary = ", ".join(f"{k} ({v})" for k, v in sorted(types_seen.items()))
        return {
            "dimension_name": "publication_type_coverage",
            "observed_data": {"observed_types": types_seen, "has_peer_reviewed": has_peer_reviewed},
            "expected_scope": ", ".join(req.publication_types or ["peer-reviewed", "preprint"]),
            "dimension_score": score,
            "dimension_status": _score_to_status(score),
            "confidence_level": "moderate",
            "data_source": "Paper.publication_type, Paper.venue",
            "missing_information": [] if has_peer_reviewed else ["Peer-reviewed journal/conference articles missing."],
            "calculation_method": "Peer-reviewed presence (45) + distinct publication types bonus (up to 55)",
            "explanation": f"Observed {distinct} publication type(s): {types_summary}.",
            "limitations": lims,
        }

    def _eval_methodological_coverage(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        nodes: List[GraphNode] = ctx["graph_nodes"]
        method_nodes = [n for n in nodes if n.node_type in ("METHOD", "MODEL")]
        method_labels = {n.normalized_label or n.label for n in method_nodes}

        # Fallback to EvidenceRecord.methodology if graph hasn't been built yet
        for er in ctx["ev_records"]:
            meth = er.methodology
            if isinstance(meth, dict):
                for item in meth.get("items", []):
                    if isinstance(item, dict) and (item.get("method_name") or item.get("approach_name")):
                        method_labels.add(str(item.get("method_name") or item.get("approach_name")).lower())
                for m in meth.get("models", []):
                    if isinstance(m, dict) and m.get("model_name"):
                        method_labels.add(str(m["model_name"]).lower())
            elif isinstance(meth, list):
                for item in meth:
                    if isinstance(item, dict) and (item.get("approach_name") or item.get("method_name")):
                        method_labels.add(str(item.get("approach_name") or item.get("method_name")).lower())

        if not ctx["ev_records"] and not method_nodes:
            return {
                "dimension_name": "methodological_coverage",
                "observed_data": {"distinct_methods_models": 0},
                "expected_scope": "Multiple competing algorithms/frameworks represented",
                "dimension_score": None,
                "dimension_status": "not_assessable",
                "confidence_level": "low",
                "data_source": "GraphNode[METHOD/MODEL], EvidenceRecord.methodology",
                "missing_information": ["No Phase 2 evidence extractions or Phase 3 graph methodology nodes exist."],
                "calculation_method": "Requires extracted methodology or graph entities.",
                "explanation": "Methodological coverage cannot be assessed without Phase 2 extractions or Phase 3 graph nodes.",
                "limitations": ["No structured methodologies available."],
            }

        cnt = len(method_labels)
        score = round(min(100.0, cnt * 25.0), 1)  # 4+ distinct methods/models => 100
        lims = ["Only 1 methodology/model identified; competing baselines may be overlooked."] if cnt <= 1 else []
        return {
            "dimension_name": "methodological_coverage",
            "observed_data": {"distinct_methods_models_count": cnt, "sample_methods": sorted(method_labels)[:10]},
            "expected_scope": "Competing algorithms & frameworks across reviewed papers",
            "dimension_score": score,
            "dimension_status": _score_to_status(score),
            "confidence_level": "high" if method_nodes else "moderate",
            "data_source": "GraphNode[METHOD/MODEL], EvidenceRecord.methodology",
            "missing_information": ["Additional competing baseline methods"] if cnt < 3 else [],
            "calculation_method": "min(100, distinct_method_and_model_entities * 25)",
            "explanation": f"Identified {cnt} distinct methodological/model entities across extracted evidence and graph.",
            "limitations": lims,
        }

    def _eval_application_domain_coverage(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        req: ResearchRequest = ctx["request"]
        gap: Optional[CandidateResearchGap] = ctx["gap"]
        dataset_nodes = [n for n in ctx["graph_nodes"] if n.node_type == "DATASET"]
        datasets = {n.normalized_label or n.label for n in dataset_nodes}
        for er in ctx["ev_records"]:
            for d in (er.datasets or []):
                if isinstance(d, dict) and d.get("dataset_name"):
                    datasets.add(str(d["dataset_name"]).lower())

        domain_tokens = {tok.lower() for tok in (req.domain or "").split() if len(tok) >= 3}
        papers: List[Paper] = ctx["papers"]
        if not papers:
            return {
                "dimension_name": "application_domain_coverage",
                "observed_data": {"target_domain": req.domain, "datasets_count": 0},
                "expected_scope": req.domain,
                "dimension_score": None,
                "dimension_status": "not_assessable",
                "confidence_level": "low",
                "data_source": "ResearchRequest, Paper, GraphNode[DATASET]",
                "missing_information": ["No retrieved papers exist for domain inspection."],
                "calculation_method": "Requires retrieved papers and dataset benchmarks.",
                "explanation": "Application-domain coverage is not_assessable without papers.",
                "limitations": [],
            }

        domain_matched = sum(
            1 for p in papers
            if any(dt in f"{p.title} {p.abstract or ''}".lower() for dt in domain_tokens)
        )
        ds_cnt = len(datasets)
        match_ratio = domain_matched / len(papers)
        score = round(min(100.0, match_ratio * 55.0 + min(ds_cnt, 3) * 15.0), 1)
        lims = []
        if ds_cnt <= 1:
            lims.append("Empirical coverage relies on at most 1 dataset; cross-domain transferability unverified.")
        if gap and gap.scope == "retrieved_corpus_subset":
            lims.append("Findings apply strictly to retrieved corpus subset rather than all domains.")

        return {
            "dimension_name": "application_domain_coverage",
            "observed_data": {
                "target_domain": req.domain,
                "domain_aligned_papers": domain_matched,
                "total_papers": len(papers),
                "distinct_datasets_count": ds_cnt,
            },
            "expected_scope": f"{req.domain} + representative datasets",
            "dimension_score": score,
            "dimension_status": _score_to_status(score),
            "confidence_level": "moderate",
            "data_source": "ResearchRequest, Paper, GraphNode[DATASET], EvidenceRecord.datasets",
            "missing_information": ["Diverse domain benchmarks"] if ds_cnt < 2 else [],
            "calculation_method": "55 * domain_aligned_paper_ratio + min(distinct_datasets, 3) * 15",
            "explanation": f"{domain_matched}/{len(papers)} papers align with '{req.domain}' across {ds_cnt} benchmark dataset(s).",
            "limitations": lims,
        }

    def _eval_evidence_coverage(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        papers: List[Paper] = ctx["eligible_papers"] or ctx["papers"]
        if not papers:
            return {
                "dimension_name": "evidence_coverage",
                "observed_data": {"eligible_papers": 0},
                "expected_scope": "Full-text parsed + verified evidence passages",
                "dimension_score": 0.0,
                "dimension_status": "insufficient_coverage",
                "confidence_level": "high",
                "data_source": "FulltextDocument, EvidenceRecord, EvidencePassage",
                "missing_information": ["Zero eligible papers available."],
                "calculation_method": "0 when eligible_papers == 0",
                "explanation": "Evidence coverage is insufficient (0 eligible papers).",
                "limitations": ["No papers available for evidence extraction."],
            }

        p_ids = {p.id for p in papers}
        ft_ok = {d.paper_id for d in ctx["ft_docs"] if d.paper_id in p_ids and d.extraction_status in ("success", "partial")}
        ft_fail = {d.paper_id for d in ctx["ft_docs"] if d.paper_id in p_ids and d.extraction_status in ("failed", "corrupt_unreadable", "no_access")}
        ev_pids = {e.paper_id for e in ctx["ev_records"] if e.paper_id in p_ids}
        pass_objs = [ps for ps in ctx["passages"] if ps.paper_id in p_ids]
        verified_passages = [ps for ps in pass_objs if ps.verification_status == "user_verified" or ps.page_number is not None]
        missing_pages = sum(1 for ps in pass_objs if ps.page_number is None)
        abstract_only = sum(1 for p in papers if p.id not in ft_ok and bool(p.abstract))
        metadata_only = sum(1 for p in papers if p.id not in ft_ok and not p.abstract)

        n = len(papers)
        ft_rate = len(ft_ok) / n
        ev_rate = len(ev_pids) / n
        ver_rate = (len(verified_passages) / len(pass_objs)) if pass_objs else 0.0

        score = round(min(100.0, ft_rate * 40.0 + ev_rate * 35.0 + ver_rate * 25.0), 1)
        lims = []
        if ft_fail:
            lims.append(f"{len(ft_fail)} paper(s) had failed or inaccessible full-text PDF extraction.")
        if metadata_only > 0:
            lims.append(f"{metadata_only} paper(s) are metadata-only (no abstract or full text).")
        if missing_pages > 0:
            lims.append(f"{missing_pages} evidence passage(s) lack page numbers.")

        return {
            "dimension_name": "evidence_coverage",
            "observed_data": {
                "eligible_papers": n,
                "fulltext_accessible_papers": len(ft_ok),
                "fulltext_failed_papers": len(ft_fail),
                "papers_with_evidence_records": len(ev_pids),
                "total_passages": len(pass_objs),
                "verified_or_paged_passages": len(verified_passages),
                "abstract_only_papers": abstract_only,
                "metadata_only_papers": metadata_only,
            },
            "expected_scope": "Full-text retrieval + structured extraction + page-anchored passages",
            "dimension_score": score,
            "dimension_status": _score_to_status(score),
            "confidence_level": "high",
            "data_source": "FulltextDocument, EvidenceRecord, EvidencePassage",
            "missing_information": ([] if len(ft_ok) == n else [f"{n - len(ft_ok)}/{n} papers lack accessible full-text PDFs."]),
            "calculation_method": "40 * fulltext_rate + 35 * evidence_record_rate + 25 * passage_verification_rate",
            "explanation": (
                f"Full text verified for {len(ft_ok)}/{n} papers; structured evidence for {len(ev_pids)}/{n}; "
                f"{len(verified_passages)}/{len(pass_objs)} passages have verification/page anchors."
            ),
            "limitations": lims,
        }

    def _eval_claim_coverage(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        claims: List[ResearchClaim] = ctx["claims"]
        if not claims:
            return {
                "dimension_name": "claim_coverage",
                "observed_data": {"total_claims": 0},
                "expected_scope": "Phase 6 atomic claim decomposition & verification completed",
                "dimension_score": None,
                "dimension_status": "not_assessable",
                "confidence_level": "low",
                "data_source": "ResearchClaim, ClaimVerificationAssessment",
                "missing_information": ["No Phase 6 ResearchClaim verification outputs exist for this scope."],
                "calculation_method": "Requires Phase 6 atomic claims and assessments.",
                "explanation": "Claim coverage is not_assessable because Phase 6 claim verification has not run yet.",
                "limitations": ["Phase 6 atomic claims unavailable."],
            }

        counts = {
            "supported": 0,
            "contradicted": 0,
            "partially_supported": 0,
            "qualified": 0,
            "conflicting_evidence": 0,
            "insufficient_evidence": 0,
            "unassessed": 0,
        }
        ass_map: Dict[str, ClaimVerificationAssessment] = ctx["assessments_by_claim"]
        for c in claims:
            ass = ass_map.get(c.id)
            if not ass:
                counts["unassessed"] += 1
            elif ass.verification_outcome in counts:
                counts[ass.verification_outcome] += 1
            else:
                counts["unassessed"] += 1

        total = len(claims)
        assessed = total - counts["unassessed"]
        decisive = assessed - counts["insufficient_evidence"]

        assessed_ratio = assessed / total
        decisive_ratio = decisive / total
        score = round(min(100.0, assessed_ratio * 45.0 + decisive_ratio * 55.0), 1)
        lims = []
        if counts["insufficient_evidence"] > 0:
            lims.append(f"{counts['insufficient_evidence']}/{total} atomic claims remain insufficient_evidence.")
        if counts["unassessed"] > 0:
            lims.append(f"{counts['unassessed']}/{total} atomic claims lack assessments.")

        return {
            "dimension_name": "claim_coverage",
            "observed_data": {"total_claims": total, "outcome_breakdown": counts},
            "expected_scope": "All atomic claims verified with decisive Level 1-3 evidence",
            "dimension_score": score,
            "dimension_status": _score_to_status(score),
            "confidence_level": "high" if counts["unassessed"] == 0 else "moderate",
            "data_source": "ResearchClaim, ClaimVerificationAssessment",
            "missing_information": lims,
            "calculation_method": "45 * (assessed_claims / total_claims) + 55 * (decisive_non_insufficient_claims / total_claims)",
            "explanation": (
                f"Verified {assessed}/{total} claims ({decisive} with sufficient evidence to classify support/contradiction/qualification)."
            ),
            "limitations": lims,
        }
