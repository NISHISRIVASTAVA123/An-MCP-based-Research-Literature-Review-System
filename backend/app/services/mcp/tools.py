"""MCP Tool implementations wrapping academic providers and strategy services.

These tool functions serve both as direct internal Python services
and as registered tools on the official Python MCP server.
"""

from typing import List, Dict, Any, Optional
from backend.app.services.workflow.workflow_locks import check_mcp_mutation_lock
from backend.app.services.providers.openalex_provider import OpenAlexProvider
from backend.app.services.providers.semantic_scholar_provider import SemanticScholarProvider
from backend.app.services.providers.crossref_provider import CrossrefProvider
from backend.app.services.providers.arxiv_provider import ArxivProvider
from backend.app.services.literature.normalization_service import NormalizationService
from backend.app.services.planner.strategy_generator import strategy_planner


async def tool_search_openalex(
    query: str,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
    limit: int = 15,
) -> List[Dict[str, Any]]:
    """Searches OpenAlex works and returns normalized records."""
    provider = OpenAlexProvider()
    records = await provider.search(query, start_year, end_year, limit)
    normalizer = NormalizationService()
    return [normalizer.normalize_record(r).model_dump() for r in records]


async def tool_search_semantic_scholar(
    query: str,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
    limit: int = 15,
) -> List[Dict[str, Any]]:
    """Searches Semantic Scholar academic graph and returns normalized records."""
    provider = SemanticScholarProvider()
    records = await provider.search(query, start_year, end_year, limit)
    normalizer = NormalizationService()
    return [normalizer.normalize_record(r).model_dump() for r in records]


async def tool_search_crossref(
    query: str,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
    limit: int = 15,
) -> List[Dict[str, Any]]:
    """Searches Crossref works and returns normalized records."""
    provider = CrossrefProvider()
    records = await provider.search(query, start_year, end_year, limit)
    normalizer = NormalizationService()
    return [normalizer.normalize_record(r).model_dump() for r in records]


async def tool_search_arxiv(
    query: str,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
    limit: int = 15,
) -> List[Dict[str, Any]]:
    """Searches arXiv scientific preprints and returns normalized records."""
    provider = ArxivProvider()
    records = await provider.search(query, start_year, end_year, limit)
    normalizer = NormalizationService()
    return [normalizer.normalize_record(r).model_dump() for r in records]


async def tool_retrieve_paper_by_doi(doi: str, provider: str = "crossref") -> Optional[Dict[str, Any]]:
    """Retrieves authoritative paper metadata for a given DOI."""
    target_prov = provider.lower()
    if target_prov == "crossref":
        prov = CrossrefProvider()
    elif target_prov == "openalex":
        prov = OpenAlexProvider()
    elif target_prov in ("semantic_scholar", "semanticscholar"):
        prov = SemanticScholarProvider()
    else:
        prov = CrossrefProvider()

    record = await prov.retrieve_by_doi(doi)
    if not record:
        return None
    return NormalizationService().normalize_record(record).model_dump()


def tool_generate_search_strategy(
    topic: str,
    objective: str,
    domain: str,
    research_questions: List[str],
    preferred_databases: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Generates structured search concepts, keywords, and database queries."""
    dbs = preferred_databases or ["openalex", "semantic_scholar", "crossref", "arxiv"]
    return strategy_planner.generate(topic, objective, domain, research_questions, dbs)


def tool_screen_paper_content(
    title: str,
    abstract: str,
    topic: str,
    objective: str,
    start_year: int,
    end_year: int,
    publication_year: Optional[int] = None,
) -> Dict[str, Any]:
    """Performs staged screening evaluation on a paper's title and abstract."""
    from backend.app.models.paper import Paper
    from backend.app.models.research_request import ResearchRequest
    from backend.app.services.screening.criteria_evaluator import ScreeningCriteriaEvaluator

    dummy_paper = Paper(
        id="mcp-temp",
        request_id="mcp-req",
        title=title,
        normalized_title=title.lower(),
        abstract=abstract,
        publication_year=publication_year or start_year,
        keywords=[],
    )
    dummy_req = ResearchRequest(
        id="mcp-req",
        topic=topic,
        objective=objective,
        domain="AI",
        start_year=start_year,
        end_year=end_year,
    )
    evaluator = ScreeningCriteriaEvaluator()
    decision, reason, evaluated, satisfied, unsatisfied, missing, conf = evaluator.evaluate_paper(
        dummy_paper, dummy_req
    )
    return {
        "decision": decision,
        "reason": reason,
        "criteria_evaluated": evaluated,
        "criteria_satisfied": satisfied,
        "criteria_unsatisfied": unsatisfied,
        "missing_information": missing,
        "confidence_score": conf,
    }


async def tool_extract_paper_evidence(
    paper_id: str,
    title: str,
    abstract: Optional[str] = None,
    raw_text: Optional[str] = None,
) -> Dict[str, Any]:
    """Extracts structured research objectives, methodologies, datasets, findings, and limitations."""
    from backend.app.services.extraction.rule_extractor import RuleBasedEvidenceExtractor

    extractor = RuleBasedEvidenceExtractor()
    sections = []
    scope = "abstract_only"
    if raw_text and len(raw_text) > 100:
        sections = [{"page_number": 1, "heading": "Main Text", "text": raw_text}]
        scope = "full_text"

    res = await extractor.extract_evidence(
        paper_id=paper_id,
        title=title,
        abstract=abstract,
        fulltext_sections=sections,
        source_scope=scope,
    )
    return res.model_dump()


# ---------------------------------------------------------
# Phase 3: Evidence Graph MCP Tool Implementations
# ---------------------------------------------------------

def tool_build_evidence_graph(request_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Constructs knowledge graph for a research request from Phase 2 evidence."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.graph.graph_builder import EvidenceGraphBuilder
    from backend.app.services.graph.graph_validation_service import GraphValidationService

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, request_id=request_id):
            return lock
        builder = EvidenceGraphBuilder(session)
        run = builder.build_graph(request_id, trigger_type="full_build")
        val = GraphValidationService(session).validate_graph(request_id, build_run_id=run.id)
        return {
            "status": "completed",
            "run_number": run.run_number,
            "total_nodes": run.total_nodes,
            "total_edges": run.total_edges,
            "nodes_added": run.nodes_added,
            "edges_added": run.edges_added,
            "papers_processed": run.papers_processed,
            "integrity_status": val.integrity_status,
        }
    finally:
        if db is None:
            session.close()


def tool_synchronize_evidence_graph(request_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Idempotently synchronizes newly extracted evidence into the graph."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.graph.graph_builder import EvidenceGraphBuilder

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, request_id=request_id):
            return lock
        builder = EvidenceGraphBuilder(session)
        run = builder.build_graph(request_id, trigger_type="incremental_sync")
        return {
            "status": "synchronized",
            "run_number": run.run_number,
            "total_nodes": run.total_nodes,
            "total_edges": run.total_edges,
            "nodes_added": run.nodes_added,
            "nodes_updated": run.nodes_updated,
            "edges_added": run.edges_added,
        }
    finally:
        if db is None:
            session.close()


def tool_get_graph_statistics(request_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Retrieves real-time counts and verification stats of the evidence graph."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.graph_repository import GraphRepository

    session = db or SessionLocal()
    try:
        repo = GraphRepository(session)
        nodes = repo.get_nodes_by_request(request_id)
        edges = repo.get_edges_by_request(request_id)
        nodes_by_type = {}
        for n in nodes:
            nodes_by_type[n.node_type] = nodes_by_type.get(n.node_type, 0) + 1
        rels_by_type = {}
        for e in edges:
            rels_by_type[e.relationship_type] = rels_by_type.get(e.relationship_type, 0) + 1
        return {
            "request_id": request_id,
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "nodes_by_type": nodes_by_type,
            "relationships_by_type": rels_by_type,
        }
    finally:
        if db is None:
            session.close()


def tool_query_papers_by_method(request_id: str, method_name: str, db: Optional[Any] = None) -> List[Dict[str, Any]]:
    """Finds all papers utilizing a particular methodology."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.graph.graph_query_service import EvidenceGraphQueryService

    session = db or SessionLocal()
    try:
        return EvidenceGraphQueryService(session).find_papers_by_method(request_id, method_name)
    finally:
        if db is None:
            session.close()


def tool_query_papers_by_dataset(request_id: str, dataset_name: str, db: Optional[Any] = None) -> List[Dict[str, Any]]:
    """Finds all papers evaluated on a benchmark dataset."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.graph.graph_query_service import EvidenceGraphQueryService

    session = db or SessionLocal()
    try:
        return EvidenceGraphQueryService(session).find_papers_by_dataset(request_id, dataset_name)
    finally:
        if db is None:
            session.close()


def tool_query_papers_by_model(request_id: str, model_name: str, db: Optional[Any] = None) -> List[Dict[str, Any]]:
    """Finds all papers using a specific model architecture."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.graph.graph_query_service import EvidenceGraphQueryService

    session = db or SessionLocal()
    try:
        return EvidenceGraphQueryService(session).find_papers_by_model(request_id, model_name)
    finally:
        if db is None:
            session.close()


def tool_get_paper_evidence_graph(paper_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Retrieves the connected neighborhood for a research paper."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.graph.graph_query_service import EvidenceGraphQueryService

    session = db or SessionLocal()
    try:
        sub = EvidenceGraphQueryService(session).get_paper_subgraph(paper_id)
        return {
            "paper_id": paper_id,
            "nodes_count": len(sub["nodes"]),
            "edges_count": len(sub["edges"]),
            "nodes": [{"id": n.id, "type": n.node_type, "label": n.label} for n in sub["nodes"]],
        }
    finally:
        if db is None:
            session.close()


def tool_get_claim_evidence(claim_id: str, db: Optional[Any] = None) -> List[Dict[str, Any]]:
    """Retrieves exact evidence passages supporting a claim."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.graph.graph_query_service import EvidenceGraphQueryService

    session = db or SessionLocal()
    try:
        return EvidenceGraphQueryService(session).find_passages_supporting_claim(claim_id)
    finally:
        if db is None:
            session.close()


def tool_get_evidence_provenance(claim_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Retrieves full provenance chain for a claim."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.graph.graph_query_service import EvidenceGraphQueryService

    session = db or SessionLocal()
    try:
        chain = EvidenceGraphQueryService(session).get_claim_provenance_chain(claim_id)
        return chain.model_dump()
    finally:
        if db is None:
            session.close()


def tool_get_graph_validation_report(request_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Audits graph integrity and provenance consistency."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.graph.graph_validation_service import GraphValidationService

    session = db or SessionLocal()
    try:
        val = GraphValidationService(session).validate_graph(request_id)
        return {
            "integrity_status": val.integrity_status,
            "total_nodes": val.total_nodes,
            "total_relationships": val.total_relationships,
            "claims_with_evidence": val.claims_with_evidence,
            "claims_without_evidence": val.claims_without_evidence,
            "orphan_nodes_count": val.orphan_nodes_count,
            "unresolved_entities_count": val.unresolved_entities_count,
        }
    finally:
        if db is None:
            session.close()


def tool_find_shared_methods(paper_id_a: str, paper_id_b: str, db: Optional[Any] = None) -> List[str]:
    """Identifies methods used by both papers."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.graph.graph_query_service import EvidenceGraphQueryService

    session = db or SessionLocal()
    try:
        return EvidenceGraphQueryService(session).find_shared_methods_between_papers(paper_id_a, paper_id_b)
    finally:
        if db is None:
            session.close()


def tool_find_shared_datasets(paper_id_a: str, paper_id_b: str, db: Optional[Any] = None) -> List[str]:
    """Identifies datasets evaluated in both papers."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.graph.graph_query_service import EvidenceGraphQueryService

    session = db or SessionLocal()
    try:
        return EvidenceGraphQueryService(session).find_shared_datasets_between_papers(paper_id_a, paper_id_b)
    finally:
        if db is None:
            session.close()


# ==============================================================================
# PHASE 4 MCP TOOLS: Literature Synthesis & Candidate Gap Generation
# ==============================================================================

def tool_generate_literature_synthesis(
    request_id: str,
    selected_paper_ids: Optional[List[str]] = None,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Generates a complete literature synthesis run with themes, patterns, and candidate gaps."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.synthesis.synthesis_orchestrator import SynthesisOrchestrator
    from backend.app.schemas.synthesis import SynthesisRunCreate

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, request_id=request_id):
            return lock
        orchestrator = SynthesisOrchestrator(session)
        payload = SynthesisRunCreate(selected_paper_ids=selected_paper_ids)
        run = orchestrator.execute_synthesis_run(request_id, payload)
        return {
            "run_id": run.id,
            "status": run.status,
            "run_number": run.run_number,
            "selected_papers_count": len(run.selected_paper_ids or []),
            "created_at": run.created_at.isoformat() if run.created_at else None,
        }
    finally:
        if db is None:
            session.close()


def tool_get_literature_synthesis(
    request_id: str,
    run_id: Optional[str] = None,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Retrieves the narrative and structured literature synthesis for a run."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.synthesis_repository import SynthesisRepository

    session = db or SessionLocal()
    try:
        repo = SynthesisRepository(session)
        run = repo.get_synthesis_run(run_id) if run_id else repo.get_latest_synthesis_run(request_id)
        if not run:
            return {"error": "No synthesis run found."}
        return {
            "run_id": run.id,
            "status": run.status,
            "summary_narrative": run.summary_narrative,
            "created_at": run.created_at.isoformat() if run.created_at else None,
        }
    finally:
        if db is None:
            session.close()


def tool_get_paper_comparison_matrix(
    request_id: str,
    method: Optional[str] = None,
    dataset: Optional[str] = None,
    model: Optional[str] = None,
    year: Optional[int] = None,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Constructs dynamic multidimensional comparison matrix across papers."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.synthesis.comparison_matrix_service import PaperComparisonMatrixService

    session = db or SessionLocal()
    try:
        matrix = PaperComparisonMatrixService(session).generate_matrix(
            request_id=request_id,
            method_filter=method,
            dataset_filter=dataset,
            model_filter=model,
            year_filter=year,
        )
        return matrix.model_dump()
    finally:
        if db is None:
            session.close()


def tool_identify_research_themes(
    request_id: str,
    db: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Discovers recurring research themes across retrieved literature."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.synthesis.theme_service import ResearchThemeService

    session = db or SessionLocal()
    try:
        return ResearchThemeService(session).identify_themes(request_id)
    finally:
        if db is None:
            session.close()


def tool_analyze_methodology_trends(
    request_id: str,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Analyzes methodology usage frequencies and combinations across papers."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.synthesis.pattern_analysis_service import PatternAnalysisService

    session = db or SessionLocal()
    try:
        patterns = PatternAnalysisService(session).analyze_patterns(request_id)
        meth_pat = next((p for p in patterns if p["pattern_type"] == "methodology"), None)
        return meth_pat or {"error": "No methodology pattern detected."}
    finally:
        if db is None:
            session.close()


def tool_analyze_dataset_trends(
    request_id: str,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Analyzes benchmark dataset distributions and method-dataset cross-tabulations."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.synthesis.pattern_analysis_service import PatternAnalysisService

    session = db or SessionLocal()
    try:
        patterns = PatternAnalysisService(session).analyze_patterns(request_id)
        ds_pat = next((p for p in patterns if p["pattern_type"] == "dataset"), None)
        return ds_pat or {"error": "No dataset pattern detected."}
    finally:
        if db is None:
            session.close()


def tool_analyze_research_trends(
    request_id: str,
    db: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Analyzes comprehensive empirical, evaluation, and publication year trends."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.synthesis.pattern_analysis_service import PatternAnalysisService

    session = db or SessionLocal()
    try:
        return PatternAnalysisService(session).analyze_patterns(request_id)
    finally:
        if db is None:
            session.close()


def tool_generate_candidate_research_gaps(
    request_id: str,
    synthesis_run_id: Optional[str] = None,
    db: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Generates traceable candidate research gaps from literature patterns."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.synthesis_repository import SynthesisRepository
    from backend.app.services.synthesis.gap_generator import CandidateResearchGapGenerator

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, request_id=request_id):
            return [lock]
        repo = SynthesisRepository(session)
        run = repo.get_synthesis_run(synthesis_run_id) if synthesis_run_id else repo.get_latest_synthesis_run(request_id)
        if not run:
            # Trigger run if none exists
            from backend.app.services.synthesis.synthesis_orchestrator import SynthesisOrchestrator
            run = SynthesisOrchestrator(session).execute_synthesis_run(request_id)

        gaps = repo.get_candidate_gaps_by_run(run.id)
        return [
            {
                "id": g.id,
                "title": g.title,
                "category": g.category,
                "preliminary_confidence": g.preliminary_confidence,
                "supporting_papers_count": len(g.supporting_paper_ids or []),
                "review_status": g.human_review_status,
            }
            for g in gaps
        ]
    finally:
        if db is None:
            session.close()


def tool_get_candidate_gap_details(
    gap_id: str,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Retrieves full candidate research gap description, rationale, and assumptions."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.synthesis.review_service import SynthesisReviewService

    session = db or SessionLocal()
    try:
        gap = SynthesisReviewService(session).get_gap_with_provenance(gap_id)
        return gap or {"error": f"Candidate gap '{gap_id}' not found."}
    finally:
        if db is None:
            session.close()


def tool_get_candidate_gap_evidence(
    gap_id: str,
    db: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Retrieves verbatim evidence passages and grounding links backing a candidate gap."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.synthesis.review_service import SynthesisReviewService

    session = db or SessionLocal()
    try:
        gap = SynthesisReviewService(session).get_gap_with_provenance(gap_id)
        if not gap:
            return [{"error": f"Candidate gap '{gap_id}' not found."}]
        return gap.get("evidence_links", [])
    finally:
        if db is None:
            session.close()


def tool_update_candidate_gap_review(
    gap_id: str,
    action: str,
    reviewer: str = "agent",
    comment: Optional[str] = None,
    revised_title: Optional[str] = None,
    revised_description: Optional[str] = None,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Records a human or agent review decision on a candidate research gap."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.synthesis.review_service import SynthesisReviewService
    from backend.app.schemas.synthesis import HumanReviewRequest

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, gap_id=gap_id):
            return lock
        req = HumanReviewRequest(
            reviewer_reference=reviewer,
            review_action=action,
            reviewer_comment=comment,
            revised_title=revised_title,
            revised_description=revised_description,
        )
        updated_gap = SynthesisReviewService(session).review_candidate_gap(gap_id, req)
        return {
            "id": updated_gap.id,
            "title": updated_gap.title,
            "human_review_status": updated_gap.human_review_status,
            "updated_at": updated_gap.updated_at.isoformat() if updated_gap.updated_at else None,
        }
    finally:
        if db is None:
            session.close()


def tool_get_synthesis_history(
    request_id: str,
    db: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Lists past synthesis runs with version metadata for reproducibility."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.synthesis_repository import SynthesisRepository

    session = db or SessionLocal()
    try:
        runs = SynthesisRepository(session).get_synthesis_runs_by_request(request_id)
        return [
            {
                "id": r.id,
                "run_number": r.run_number,
                "status": r.status,
                "paper_count": len(r.selected_paper_ids or []),
                "graph_version": r.evidence_graph_version,
                "model_name": r.model_name,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in runs
        ]
    finally:
        if db is None:
            session.close()


# ==========================================
# Phase 5 MCP Tools: Explicit Counterevidence Retrieval
# ==========================================

def tool_generate_counterevidence_queries(
    gap_id: str,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Decomposes a candidate gap into empirical claims and generates counterevidence queries."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.models.synthesis import CandidateResearchGap
    from backend.app.services.counterevidence.claim_decomposer import GapClaimDecomposer
    from backend.app.services.counterevidence.query_generator import CounterevidenceQueryGenerator
    from sqlalchemy import select

    session = db or SessionLocal()
    try:
        gap = session.execute(
            select(CandidateResearchGap).where(CandidateResearchGap.id == gap_id)
        ).scalar_one_or_none()
        if not gap:
            return {"error": f"Candidate gap '{gap_id}' not found."}

        claims = GapClaimDecomposer().decompose_gap(gap)
        queries = CounterevidenceQueryGenerator().generate_queries_for_claims(
            candidate_gap_id=gap.id,
            gap_title=gap.title,
            claims=claims,
        )
        return {
            "candidate_gap_id": gap_id,
            "gap_title": gap.title,
            "decomposed_claims": claims,
            "generated_queries": queries,
        }
    finally:
        if db is None:
            session.close()


async def tool_search_counterevidence(
    gap_id: str,
    request_id: str,
    databases: Optional[List[str]] = None,
    max_results: int = 10,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Runs autonomous counterevidence retrieval, relevance assessment, and profile aggregation for a gap."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.counterevidence.counterevidence_orchestrator import CounterevidenceOrchestrator

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, request_id=request_id, gap_id=gap_id):
            return lock
        orchestrator = CounterevidenceOrchestrator(session)
        return await orchestrator.execute_search_for_gap(
            candidate_gap_id=gap_id,
            research_request_id=request_id,
            databases=databases,
            max_results_per_query=max_results,
        )
    finally:
        if db is None:
            session.close()


def tool_get_counterevidence_search_status(
    run_id: str,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Gets the execution status and metrics of a counterevidence search run."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.counterevidence_repository import CounterevidenceRepository

    session = db or SessionLocal()
    try:
        run = CounterevidenceRepository(session).get_search_run(run_id)
        if not run:
            return {"error": f"Search run '{run_id}' not found."}
        return {
            "id": run.id,
            "status": run.status,
            "candidate_gap_id": run.candidate_gap_id,
            "claims_count": run.total_claims_decomposed,
            "queries_count": run.total_queries_executed,
            "publications_found": run.total_publications_found,
            "newly_discovered_count": run.newly_discovered_count,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            "error_message": run.error_message,
        }
    finally:
        if db is None:
            session.close()


def tool_get_counterevidence_publications(
    gap_id: str,
    db: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Retrieves publications discovered specifically through counterevidence queries for a candidate gap."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.counterevidence_repository import CounterevidenceRepository

    session = db or SessionLocal()
    try:
        pubs = CounterevidenceRepository(session).get_publications_by_gap(gap_id)
        results = []
        for p in pubs:
            paper = p.paper
            results.append({
                "id": p.id,
                "paper_id": p.paper_id,
                "title": paper.title if paper else None,
                "authors": paper.authors if paper else [],
                "year": paper.publication_year if paper else None,
                "doi": paper.doi if paper else None,
                "discovery_source": p.discovery_source,
                "is_newly_discovered": p.is_newly_discovered,
                "screening_status": p.screening_status,
                "retrieved_at": p.retrieved_at.isoformat() if p.retrieved_at else None,
            })
        return results
    finally:
        if db is None:
            session.close()


def tool_assess_counterevidence_relevance(
    gap_id: str,
    paper_id: str,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Assesses whether an individual paper directly, partially, or weakly challenges a candidate gap."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.counterevidence_repository import CounterevidenceRepository
    from backend.app.services.counterevidence.relevance_assessor import CounterevidenceRelevanceAssessor
    from backend.app.models.paper import Paper
    from backend.app.models.synthesis import CandidateResearchGap
    from backend.app.models.document import FulltextDocument
    from sqlalchemy import select

    session = db or SessionLocal()
    try:
        paper = session.execute(select(Paper).where(Paper.id == paper_id)).scalar_one_or_none()
        gap = session.execute(select(CandidateResearchGap).where(CandidateResearchGap.id == gap_id)).scalar_one_or_none()
        if not paper or not gap:
            return {"error": "Paper or CandidateGap not found."}

        ft_doc = session.execute(select(FulltextDocument).where(FulltextDocument.paper_id == paper_id)).scalar_one_or_none()
        assessment = CounterevidenceRelevanceAssessor().assess_paper_against_gap(paper, gap, fulltext_doc=ft_doc)
        return assessment
    finally:
        if db is None:
            session.close()


def tool_extract_counterevidence_evidence(
    gap_id: str,
    db: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Retrieves inspectable verbatim source passages supporting counterevidence assessments."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.counterevidence_repository import CounterevidenceRepository

    session = db or SessionLocal()
    try:
        items = CounterevidenceRepository(session).get_evidence_items_by_gap(gap_id)
        return [
            {
                "id": it.id,
                "paper_id": it.paper_id,
                "verbatim_passage": it.verbatim_passage,
                "page_number": it.page_number,
                "section_heading": it.section_heading,
                "evidence_type": it.evidence_type,
                "evidence_summary": it.evidence_summary,
                "verification_status": it.verification_status,
            }
            for it in items
        ]
    finally:
        if db is None:
            session.close()


def tool_get_counterevidence_profile(
    gap_id: str,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Retrieves the aggregated counterevidence impact assessment profile for a candidate gap."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.counterevidence_repository import CounterevidenceRepository

    session = db or SessionLocal()
    try:
        profile = CounterevidenceRepository(session).get_profile_by_gap(gap_id)
        if not profile:
            return {"error": f"Counterevidence profile for gap '{gap_id}' has not been generated yet."}
        return {
            "candidate_gap_id": profile.candidate_gap_id,
            "impact_assessment": profile.impact_assessment,
            "total_retrieved": profile.total_retrieved,
            "direct_counterevidence_count": profile.direct_counterevidence_count,
            "partial_counterevidence_count": profile.partial_counterevidence_count,
            "related_evidence_count": profile.related_evidence_count,
            "irrelevant_count": profile.irrelevant_count,
            "inconclusive_count": profile.inconclusive_count,
            "executive_summary": profile.executive_summary,
            "remaining_unresolved_claims": profile.remaining_unresolved_claims,
            "verification_status": profile.verification_status,
            "generated_at": profile.generated_at.isoformat() if profile.generated_at else None,
        }
    finally:
        if db is None:
            session.close()


# ==========================================
# Phase 6 MCP Tools: Evidence-Graph Claim Verification
# ==========================================

def tool_decompose_research_gap_into_claims(
    gap_id: str,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Decomposes a candidate research gap into atomic, independently verifiable claims (Phase 6)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.verification.claim_decomposer import ClaimDecompositionAgent

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, gap_id=gap_id):
            return lock
        claims = ClaimDecompositionAgent(session).decompose_gap(gap_id)
        return {
            "candidate_gap_id": gap_id,
            "claims_count": len(claims),
            "claims": [
                {
                    "id": c.id,
                    "claim_text": c.claim_text,
                    "claim_type": c.claim_type,
                    "research_domain": c.research_domain,
                    "related_methodologies": c.related_methodologies,
                    "supporting_paper_ids": c.supporting_paper_ids,
                }
                for c in claims
            ],
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_retrieve_claim_evidence_from_graph(
    claim_id: str,
    max_depth: int = 2,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Retrieves relevant evidence candidates for an atomic claim using bounded Phase 3 evidence graph traversal."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository
    from backend.app.services.verification.graph_traversal_service import EvidenceGraphTraversalService

    session = db or SessionLocal()
    try:
        claim = ClaimVerificationRepository(session).get_claim(claim_id)
        if not claim:
            return {"error": f"Claim '{claim_id}' not found."}
        trav = EvidenceGraphTraversalService(session).retrieve_evidence_for_claim(claim, max_depth=max_depth)
        return {
            "claim_id": claim.id,
            "claim_node_id": trav["claim_node_id"],
            "traversal_strategy": trav["traversal_strategy"],
            "traversal_summary": trav["traversal_summary"],
            "candidates": [
                {
                    "paper_id": c["paper_id"],
                    "paper_title": c["paper"].title,
                    "evidence_level": c["evidence_level"],
                    "source_quotation": c["source_quotation"],
                    "page_number": c["page_number"],
                    "section_heading": c["section_heading"],
                    "origin_hint": c["origin_hint"],
                }
                for c in trav["candidates"]
            ],
        }
    finally:
        if db is None:
            session.close()


def tool_get_claim_evidence_relationships(
    claim_id: str,
    classification: Optional[str] = None,
    db: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Retrieves persisted evidence relationships, source levels, and quotations for an atomic claim."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository
    from backend.app.models.paper import Paper

    session = db or SessionLocal()
    try:
        rels = ClaimVerificationRepository(session).get_relationships_by_claim(claim_id, include_rejected=True)
        if classification:
            rels = [r for r in rels if r.evidence_classification == classification]
        results = []
        for r in rels:
            paper = session.get(Paper, r.paper_id)
            results.append({
                "id": r.id,
                "claim_id": r.claim_id,
                "paper_id": r.paper_id,
                "paper_title": paper.title if paper else r.paper_id,
                "graph_relationship_type": r.graph_relationship_type,
                "evidence_classification": r.evidence_classification,
                "evidence_strength": r.evidence_strength,
                "evidence_level": r.evidence_level,
                "source_quotation": r.source_quotation,
                "page_number": r.page_number,
                "section_heading": r.section_heading,
                "explanation": r.explanation,
                "is_rejected_by_reviewer": r.is_rejected_by_reviewer,
            })
        return results
    finally:
        if db is None:
            session.close()


def tool_classify_claim_evidence(
    claim_id: str,
    max_depth: int = 2,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Classifies evidence candidates against an atomic claim (supporting, contradicting, qualifying, etc.)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository
    from backend.app.services.verification.graph_traversal_service import EvidenceGraphTraversalService
    from backend.app.services.verification.evidence_classifier import EvidenceClassificationAgent

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, claim_id=claim_id):
            return lock
        claim = ClaimVerificationRepository(session).get_claim(claim_id)
        if not claim:
            return {"error": f"Claim '{claim_id}' not found."}
        trav = EvidenceGraphTraversalService(session).retrieve_evidence_for_claim(claim, max_depth=max_depth)
        rels = EvidenceClassificationAgent(session).classify_and_persist_candidates(claim, trav["candidates"])
        return {
            "claim_id": claim.id,
            "classified_count": len(rels),
            "relationships": [
                {
                    "id": r.id,
                    "paper_id": r.paper_id,
                    "classification": r.evidence_classification,
                    "strength": r.evidence_strength,
                    "evidence_level": r.evidence_level,
                    "graph_relationship_type": r.graph_relationship_type,
                }
                for r in rels
            ],
        }
    finally:
        if db is None:
            session.close()


def tool_identify_claim_contradictions(
    claim_id: str,
    db: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Identifies cross-paper contradictions and methodological/dataset differences for an atomic claim."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository
    from backend.app.services.verification.contradiction_analyzer import ContradictionAnalysisAgent
    from backend.app.models.paper import Paper

    session = db or SessionLocal()
    try:
        repo = ClaimVerificationRepository(session)
        claim = repo.get_claim(claim_id)
        if not claim:
            return [{"error": f"Claim '{claim_id}' not found."}]
        rels = repo.get_relationships_by_claim(claim_id, include_rejected=False)
        existing_run = repo.get_runs_by_request(claim.research_request_id)
        run_id = existing_run[0].id if existing_run else None
        cons = ContradictionAnalysisAgent(session).analyze_claim_contradictions(claim, rels, verification_run_id=run_id)
        out = []
        for c in cons:
            pa = session.get(Paper, c.publication_a_id)
            pb = session.get(Paper, c.publication_b_id)
            out.append({
                "id": c.id,
                "contradiction_type": c.contradiction_type,
                "publication_a": pa.title if pa else c.publication_a_id,
                "publication_b": pb.title if pb else c.publication_b_id,
                "methodological_differences": c.methodological_differences,
                "dataset_differences": c.dataset_differences,
                "evaluation_differences": c.evaluation_differences,
                "potential_explanation": c.potential_explanation,
                "verification_status": c.verification_status,
            })
        return out
    finally:
        if db is None:
            session.close()


def tool_compare_cross_paper_findings(
    claim_id: str,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Compares findings, methodologies, datasets, and metrics across papers relevant to a claim."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository
    from backend.app.services.verification.contradiction_analyzer import ContradictionAnalysisAgent

    session = db or SessionLocal()
    try:
        claim = ClaimVerificationRepository(session).get_claim(claim_id)
        if not claim:
            return {"error": f"Claim '{claim_id}' not found."}
        return ContradictionAnalysisAgent(session).compare_cross_paper_findings(claim)
    finally:
        if db is None:
            session.close()


def tool_verify_research_claim(
    claim_id: str,
    max_depth: int = 2,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Executes full evidence-graph verification for an atomic claim and stores its verdict."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.verification.claim_verifier import ClaimVerificationOrchestrator

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, claim_id=claim_id):
            return lock
        ass = ClaimVerificationOrchestrator(session).verify_single_claim(claim_id, max_traversal_depth=max_depth)
        return {
            "assessment_id": ass.id,
            "claim_id": ass.claim_id,
            "verification_outcome": ass.verification_outcome,
            "evidence_strength": ass.evidence_strength,
            "highest_evidence_level": ass.highest_evidence_level,
            "supporting_evidence_count": ass.supporting_evidence_count,
            "contradicting_evidence_count": ass.contradicting_evidence_count,
            "qualifying_evidence_count": ass.qualifying_evidence_count,
            "explanation": ass.explanation,
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_get_claim_verification_status(
    claim_id: str,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Retrieves current verification outcome, evidence strength, source level, and human review status of a claim."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository

    session = db or SessionLocal()
    try:
        repo = ClaimVerificationRepository(session)
        claim = repo.get_claim(claim_id)
        if not claim:
            return {"error": f"Claim '{claim_id}' not found."}
        ass = repo.get_current_assessment(claim_id)
        if not ass:
            return {"claim_id": claim.id, "status": "unverified", "claim_text": claim.claim_text}
        return {
            "claim_id": claim.id,
            "claim_text": claim.claim_text,
            "assessment_id": ass.id,
            "verification_outcome": ass.verification_outcome,
            "original_automated_outcome": ass.original_automated_outcome,
            "evidence_strength": ass.evidence_strength,
            "highest_evidence_level": ass.highest_evidence_level,
            "human_review_status": ass.human_review_status,
            "explanation": ass.explanation,
        }
    finally:
        if db is None:
            session.close()


def tool_get_claim_verification_report(
    gap_id: str,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Retrieves the gap-level claim verification summary report aggregating atomic claim outcomes (Phase 6)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository

    session = db or SessionLocal()
    try:
        rep = ClaimVerificationRepository(session).get_latest_report_by_gap(gap_id)
        if not rep:
            return {"error": f"Claim verification report for gap '{gap_id}' has not been generated yet."}
        return {
            "report_id": rep.id,
            "candidate_gap_id": rep.candidate_gap_id,
            "total_claims": rep.total_claims,
            "supported_claims": rep.supported_claims,
            "contradicted_claims": rep.contradicted_claims,
            "partially_supported_claims": rep.partially_supported_claims,
            "qualified_claims": rep.qualified_claims,
            "insufficient_evidence_claims": rep.insufficient_evidence_claims,
            "conflicting_evidence_claims": rep.conflicting_evidence_claims,
            "contradictions_count": rep.contradictions_count,
            "summary": rep.summary,
            "limitations": rep.limitations,
            "generated_at": rep.generated_at.isoformat() if rep.generated_at else None,
        }
    finally:
        if db is None:
            session.close()


# ==========================================
# Phase 7 MCP Tools: Coverage-Aware Gap Assessment & Prioritization
# ==========================================

def tool_assess_literature_coverage(
    request_id: str,
    gap_id: Optional[str] = None,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Evaluates 8-dimension literature coverage completeness and confidence (Phase 7)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.assessment.coverage_service import LiteratureCoverageService

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, request_id=request_id, gap_id=gap_id):
            return lock
        cov = LiteratureCoverageService(session).assess_coverage(
            request_id=request_id, candidate_gap_id=gap_id, persist=True
        )
        return {
            "coverage_assessment_id": cov.id,
            "research_request_id": cov.research_request_id,
            "candidate_gap_id": cov.candidate_gap_id,
            "coverage_status": cov.coverage_status,
            "overall_coverage_score": cov.overall_coverage_score,
            "coverage_confidence": cov.coverage_confidence,
            "coverage_confidence_label": cov.coverage_confidence_label,
            "assessable_dimensions_count": cov.assessable_dimensions_count,
            "missing_dimensions_count": cov.missing_dimensions_count,
            "limitations": cov.limitations,
            "dimensions": [
                {
                    "dimension_name": d.dimension_name,
                    "dimension_score": d.dimension_score,
                    "dimension_status": d.dimension_status,
                    "confidence_level": d.confidence_level,
                    "explanation": d.explanation,
                    "missing_information": d.missing_information,
                }
                for d in (cov.dimensions or [])
            ],
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def _eval_coverage_dim_tool(request_id: str, dim_name: str, gap_id: Optional[str] = None, db: Optional[Any] = None) -> Dict[str, Any]:
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.assessment.coverage_service import LiteratureCoverageService

    session = db or SessionLocal()
    try:
        return LiteratureCoverageService(session).evaluate_single_dimension(
            request_id=request_id, dimension_name=dim_name, candidate_gap_id=gap_id
        )
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_evaluate_database_coverage(request_id: str, gap_id: Optional[str] = None, db: Optional[Any] = None) -> Dict[str, Any]:
    """Evaluates academic database breadth and provider failure impacts (Phase 7)."""
    return _eval_coverage_dim_tool(request_id, "database_coverage", gap_id=gap_id, db=db)


def tool_evaluate_search_query_coverage(request_id: str, gap_id: Optional[str] = None, db: Optional[Any] = None) -> Dict[str, Any]:
    """Evaluates keyword diversity, synonym expansion, and query angle breadth (Phase 7)."""
    return _eval_coverage_dim_tool(request_id, "search_query_coverage", gap_id=gap_id, db=db)


def tool_evaluate_temporal_coverage(request_id: str, gap_id: Optional[str] = None, db: Optional[Any] = None) -> Dict[str, Any]:
    """Evaluates publication timeframe representation vs search currency (Phase 7)."""
    return _eval_coverage_dim_tool(request_id, "temporal_coverage", gap_id=gap_id, db=db)


def tool_evaluate_methodological_coverage(request_id: str, gap_id: Optional[str] = None, db: Optional[Any] = None) -> Dict[str, Any]:
    """Evaluates diversity of competing methodologies & models in the graph/corpus (Phase 7)."""
    return _eval_coverage_dim_tool(request_id, "methodological_coverage", gap_id=gap_id, db=db)


def tool_evaluate_claim_coverage(request_id: str, gap_id: Optional[str] = None, db: Optional[Any] = None) -> Dict[str, Any]:
    """Evaluates Phase 6 claim verification completeness per gap or request (Phase 7)."""
    return _eval_coverage_dim_tool(request_id, "claim_coverage", gap_id=gap_id, db=db)


def tool_assess_candidate_research_gap(gap_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Runs complete coverage-aware assessment, residual gap refinement & direction for a gap (Phase 7)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.assessment.ranking_and_direction_service import GapAssessmentOrchestrator

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, gap_id=gap_id):
            return lock
        ass = GapAssessmentOrchestrator(session).assess_single_gap(gap_id=gap_id)
        return {
            "assessment_id": ass.id,
            "candidate_gap_id": ass.candidate_gap_id,
            "final_classification": ass.final_classification,
            "classification_confidence": ass.classification_confidence,
            "composite_decision_indicator": ass.composite_decision_indicator,
            "coverage_gate_applied": ass.coverage_gate_applied,
            "residual_gap_description": ass.residual_gap_description,
            "assessment_explanation": ass.assessment_explanation,
            "decision_rule_trace": ass.decision_rule_trace,
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_identify_residual_research_gap(gap_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Identifies addressed vs unexplored components and produces a refined residual gap description (Phase 7)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.models.synthesis import CandidateResearchGap
    from backend.app.services.assessment.residual_gap_service import ResidualGapService

    session = db or SessionLocal()
    try:
        gap = session.get(CandidateResearchGap, gap_id)
        if not gap:
            return {"error": f"CandidateResearchGap '{gap_id}' not found."}
        return ResidualGapService(session).analyze_residual_gap(gap)
    finally:
        if db is None:
            session.close()


def tool_classify_research_gap(gap_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Evaluates and returns the decision-gated 6-category final gap classification (Phase 7)."""
    res = tool_assess_candidate_research_gap(gap_id=gap_id, db=db)
    if "error" in res:
        return res
    return {
        "candidate_gap_id": gap_id,
        "assessment_id": res["assessment_id"],
        "final_classification": res["final_classification"],
        "classification_confidence": res["classification_confidence"],
        "coverage_gate_applied": res["coverage_gate_applied"],
        "decision_rule_trace": res["decision_rule_trace"],
        "assessment_explanation": res["assessment_explanation"],
    }


def tool_score_research_gap_dimensions(gap_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Returns transparent 0-100 multidimensional assessment scores with calculation rules (Phase 7)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.gap_assessment_repository import GapAssessmentRepository
    from backend.app.services.assessment.ranking_and_direction_service import GapAssessmentOrchestrator

    session = db or SessionLocal()
    try:
        repo = GapAssessmentRepository(session)
        ass = repo.get_current_gap_assessment(gap_id)
        if not ass:
            ass = GapAssessmentOrchestrator(session).assess_single_gap(gap_id)
        return {
            "candidate_gap_id": gap_id,
            "assessment_id": ass.id,
            "composite_decision_indicator": ass.composite_decision_indicator,
            "dimensions": [
                {
                    "dimension_name": d.dimension_name,
                    "dimension_score": d.dimension_score,
                    "dimension_status": d.dimension_status,
                    "weight": d.weight,
                    "calculation_rule": d.calculation_rule,
                    "explanation": d.explanation,
                }
                for d in (ass.dimensions or [])
            ],
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_rank_research_opportunities(
    request_id: str,
    sort_by: Optional[str] = None,
    db: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Generates prioritized research opportunity rankings with explanations (Phase 7)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.assessment.ranking_and_direction_service import GapAssessmentOrchestrator

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, request_id=request_id):
            return [lock]
        orch = GapAssessmentOrchestrator(session)
        if not orch.repo.get_current_assessments_by_request(request_id):
            orch.assess_request(request_id)
        ranks = orch.generate_rankings(request_id=request_id, sort_by=sort_by)
        return [
            {
                "ranking_position": r.ranking_position,
                "candidate_gap_id": r.candidate_gap_id,
                "ranking_score": r.ranking_score,
                "final_classification": r.final_classification,
                "dimension_scores": r.dimension_scores_snapshot,
                "ranking_explanation": r.ranking_explanation,
            }
            for r in ranks
        ]
    except Exception as e:
        return [{"error": str(e)}]
    finally:
        if db is None:
            session.close()


def tool_generate_research_direction(gap_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Generates evidence-grounded actionable research directions for a candidate gap (Phase 7)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.assessment.ranking_and_direction_service import GapAssessmentOrchestrator

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, gap_id=gap_id):
            return lock
        rec = GapAssessmentOrchestrator(session).generate_research_direction(gap_id=gap_id)
        return {
            "recommendation_id": rec.id,
            "candidate_gap_id": rec.candidate_gap_id,
            "research_problem": rec.research_problem,
            "accomplished_in_existing_work": rec.accomplished_in_existing_work,
            "remaining_unresolved": rec.remaining_unresolved,
            "proposed_methodology": rec.proposed_methodology,
            "evaluation_strategy": rec.evaluation_strategy,
            "potential_datasets": rec.potential_datasets,
            "expected_contribution": rec.expected_contribution,
            "evidence_supported_points": rec.evidence_supported_points,
            "model_generated_suggestions": rec.model_generated_suggestions,
            "validation_needed_points": rec.validation_needed_points,
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_get_gap_assessment_report(gap_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Retrieves full current Phase 7 coverage, residual gap, dimensions & classification report for a gap."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.gap_assessment_repository import GapAssessmentRepository

    session = db or SessionLocal()
    try:
        ass = GapAssessmentRepository(session).get_current_gap_assessment(gap_id)
        if not ass:
            return {"error": f"No Phase 7 assessment found for gap '{gap_id}'."}
        return {
            "assessment_id": ass.id,
            "candidate_gap_id": ass.candidate_gap_id,
            "final_classification": ass.final_classification,
            "original_automated_classification": ass.original_automated_classification,
            "classification_confidence": ass.classification_confidence,
            "composite_decision_indicator": ass.composite_decision_indicator,
            "coverage_gate_applied": ass.coverage_gate_applied,
            "residual_gap_description": ass.residual_gap_description,
            "is_stale": ass.is_stale,
            "stale_reason": ass.stale_reason,
            "human_review_status": ass.human_review_status,
            "assessment_explanation": ass.assessment_explanation,
            "limitations": ass.limitations,
        }
    finally:
        if db is None:
            session.close()









# ==========================================
# Phase 8 MCP Tools: Research Report Generation & Export (17 Tools)
# ==========================================

def tool_prepare_research_report_context(request_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Prepares normalized Phases 1–7 summary context prior to report authoring (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.context_service import ResearchContextService

    session = db or SessionLocal()
    try:
        ctx = ResearchContextService(session).prepare_context(request_id)
        return {
            "research_request_id": request_id,
            "topic": ctx["request"].topic,
            "domain": ctx["request"].domain,
            "prerequisites": ctx["prerequisites"],
            "analyzed_papers_count": len(ctx["analyzed_papers"]),
            "themes_count": len(ctx["themes"]),
            "gaps_count": len(ctx["gaps"]),
            "gap_assessments_count": len(ctx["gap_assessments"]),
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_validate_report_prerequisites(request_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Audits Phases 1–7 data readiness and warnings for a research project (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.report_orchestrator import ReportOrchestrator

    session = db or SessionLocal()
    try:
        return ReportOrchestrator(session).check_prerequisites(request_id)
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_generate_research_report_outline(
    request_id: str,
    report_scope: str = "complete_report",
    report_depth: str = "standard",
    citation_style: str = "APA",
    title: Optional[str] = None,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Creates a versioned report draft and editable outline mapped to evidence availability (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.report_orchestrator import ReportOrchestrator

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, request_id=request_id):
            return lock
        orch = ReportOrchestrator(session)
        rep = orch.create_report(
            request_id=request_id,
            title=title,
            report_scope=report_scope,
            report_depth=report_depth,
            citation_style=citation_style,
        )
        out = rep.outlines[-1] if rep.outlines else None
        return {
            "report_id": rep.id,
            "report_version": rep.report_version,
            "title": rep.title,
            "outline_id": out.id if out else None,
            "sections_spec": out.sections_spec if out else [],
            "missing_data_warnings": out.missing_data_warnings if out else [],
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_review_research_report_outline(
    report_id: str,
    sections_spec: List[Dict[str, Any]],
    approve: bool = True,
    approved_by: str = "mcp_agent",
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Updates and optionally approves a report outline before full section writing (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.report_orchestrator import ReportOrchestrator

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, report_id=report_id):
            return lock
        out = ReportOrchestrator(session).update_outline(
            report_id=report_id,
            sections_spec=sections_spec,
            approve=approve,
            approved_by=approved_by,
        )
        return {
            "outline_id": out.id,
            "report_id": out.report_id,
            "version": out.version,
            "is_approved": out.is_approved,
            "sections_count": len(out.sections_spec or []),
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_generate_research_report_section(
    report_id: str,
    section_key: str,
    use_llm: bool = False,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Generates one evidence-grounded academic report section cleanly (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.report_orchestrator import ReportOrchestrator

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, report_id=report_id):
            return lock
        orch = ReportOrchestrator(session)
        sec = orch.generate_single_section(report_id=report_id, section_key=section_key, use_llm=use_llm)
        rep = orch.repo.get_report(report_id)
        return {
            "section_id": sec.id,
            "section_key": sec.section_key,
            "title": sec.title,
            "version_number": sec.current_version_number,
            "status": sec.status,
            "rendered_markdown": orch.render_section_markdown(rep, sec) if rep else sec.content_markdown,
            "claims_count": len(sec.claims or []),
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_generate_complete_research_report(
    report_id: str,
    use_llm: bool = False,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Generates all sections, citations, provenance links, and quality checks for a report (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.report_orchestrator import ReportOrchestrator

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, report_id=report_id):
            return lock
        rep = ReportOrchestrator(session).generate_complete_report(report_id=report_id, use_llm=use_llm)
        val = rep.validations[-1] if rep.validations else None
        return {
            "report_id": rep.id,
            "report_version": rep.report_version,
            "status": rep.status,
            "sections_count": len(rep.sections or []),
            "citations_count": len(rep.citations or []),
            "claims_count": len(rep.claims or []),
            "validation_passed": val.passed if val else False,
            "can_finalize": val.can_finalize if val else False,
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_regenerate_research_report_section(
    report_id: str,
    section_key: str,
    use_llm: bool = False,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Regenerates a specific report section preserving previous section versions (Phase 8)."""
    return tool_generate_research_report_section(report_id=report_id, section_key=section_key, use_llm=use_llm, db=db)


def tool_validate_report_citations(report_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Validates in-text citations, unresolved markers, and bibliography correspondence (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.report_orchestrator import ReportOrchestrator

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, report_id=report_id):
            return lock
        orch = ReportOrchestrator(session)
        val = orch.validate_report(report_id)
        cit_dim = (val.quality_dimensions or {}).get("citation_integrity", {})
        return {
            "report_id": report_id,
            "passed": cit_dim.get("score", 0) >= 80,
            "citation_integrity": cit_dim,
            "critical_failures": val.critical_failures,
            "warnings": val.warnings,
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_validate_report_evidence_grounding(report_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Validates claim-to-evidence grounding, counterevidence integration, and provenance (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.report_orchestrator import ReportOrchestrator

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, report_id=report_id):
            return lock
        val = ReportOrchestrator(session).validate_report(report_id)
        qd = val.quality_dimensions or {}
        return {
            "report_id": report_id,
            "evidence_grounding": qd.get("evidence_grounding", {}),
            "source_traceability": qd.get("source_traceability", {}),
            "counterevidence_integration": qd.get("counterevidence_integration", {}),
            "critical_failures": val.critical_failures,
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_validate_report_references(report_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Checks completeness of bibliography metadata and uncited reference entries (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.report_orchestrator import ReportOrchestrator

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, report_id=report_id):
            return lock
        orch = ReportOrchestrator(session)
        val = orch.validate_report(report_id)
        rep = orch.repo.get_report(report_id)
        return {
            "report_id": report_id,
            "total_citations": len(rep.citations or []) if rep else 0,
            "incomplete_metadata_count": sum(1 for c in (rep.citations or []) if c.has_incomplete_metadata) if rep else 0,
            "reference_completeness": (val.quality_dimensions or {}).get("reference_completeness", {}),
            "warnings": val.warnings,
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_assess_report_quality(report_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Executes all 12 transparent academic quality dimensions and mandatory finalization gates (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.report_orchestrator import ReportOrchestrator

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, report_id=report_id):
            return lock
        val = ReportOrchestrator(session).validate_report(report_id)
        return {
            "validation_id": val.id,
            "report_id": val.report_id,
            "passed": val.passed,
            "can_finalize": val.can_finalize,
            "critical_failures": val.critical_failures,
            "warnings": val.warnings,
            "quality_dimensions": val.quality_dimensions,
            "dimension_mean_indicator": val.dimension_mean_indicator,
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_get_report_generation_status(report_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Returns real backend report status, active stage, staleness, and section states (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.report_orchestrator import ReportOrchestrator

    session = db or SessionLocal()
    try:
        orch = ReportOrchestrator(session)
        rep = orch._require_report(report_id)
        orch.check_and_mark_staleness(rep.research_request_id)
        session.refresh(rep)
        return {
            "report_id": rep.id,
            "report_version": rep.report_version,
            "status": rep.status,
            "generation_stage": rep.generation_stage,
            "is_partial": rep.is_partial,
            "is_stale": rep.is_stale,
            "stale_reason": rep.stale_reason,
            "sections_status": {s.section_key: s.status for s in (rep.sections or [])},
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_get_research_report(report_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Retrieves full structured Phase 8 report sections, citations & validation summary."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.report_orchestrator import ReportOrchestrator

    session = db or SessionLocal()
    try:
        orch = ReportOrchestrator(session)
        rep = orch._require_report(report_id)
        return {
            "report_id": rep.id,
            "research_request_id": rep.research_request_id,
            "report_version": rep.report_version,
            "title": rep.title,
            "report_scope": rep.report_scope,
            "citation_style": rep.citation_style,
            "status": rep.status,
            "is_stale": rep.is_stale,
            "sections": [
                {
                    "section_key": s.section_key,
                    "title": s.title,
                    "status": s.status,
                    "version": s.current_version_number,
                    "rendered_markdown": orch.render_section_markdown(rep, s),
                }
                for s in sorted(rep.sections or [], key=lambda x: x.order_index)
            ],
            "citations_count": len(rep.citations or []),
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_get_research_report_history(request_id: str, db: Optional[Any] = None) -> List[Dict[str, Any]]:
    """Lists all historical and current report versions for a research project (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.report_orchestrator import ReportOrchestrator

    session = db or SessionLocal()
    try:
        orch = ReportOrchestrator(session)
        orch.check_and_mark_staleness(request_id)
        reps = orch.repo.list_reports(request_id)
        return [
            {
                "report_id": r.id,
                "report_version": r.report_version,
                "title": r.title,
                "status": r.status,
                "is_current": r.is_current,
                "is_stale": r.is_stale,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in reps
        ]
    except Exception as e:
        return [{"error": str(e)}]
    finally:
        if db is None:
            session.close()


def tool_finalize_research_report(
    report_id: str,
    reviewer_id: str = "mcp_agent",
    comment: Optional[str] = None,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Finalizes a report strictly after passing citation, grounding & staleness gates (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.report_orchestrator import ReportOrchestrator

    session = db or SessionLocal()
    try:
        if lock := check_mcp_mutation_lock(session, report_id=report_id):
            return lock
        rep = ReportOrchestrator(session).finalize_report(report_id=report_id, reviewer_id=reviewer_id, comment=comment)
        return {
            "report_id": rep.id,
            "status": rep.status,
            "finalized_at": rep.finalized_at.isoformat() if rep.finalized_at else None,
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_export_research_report(
    report_id: str,
    export_format: str = "markdown",
    citation_style: Optional[str] = None,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Renders & stores an exported report in pdf, docx, markdown, html, audit_pdf, audit_markdown, or audit_json format (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.report_orchestrator import ReportOrchestrator

    session = db or SessionLocal()
    try:
        exp = ReportOrchestrator(session).export_report(report_id=report_id, export_format=export_format, citation_style=citation_style)
        return {
            "export_id": exp.id,
            "report_id": exp.report_id,
            "export_format": exp.export_format,
            "citation_style": exp.citation_style,
            "status": exp.status,
            "file_name": exp.file_name,
            "file_size_bytes": exp.file_size_bytes,
            "download_url": f"/api/report-exports/{exp.id}/download" if exp.status == "completed" else None,
            "error_message": exp.error_message,
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_get_report_export_status(export_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Retrieves export job status, SHA-256 hash, size, and safe download path (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.report_repository import ReportRepository

    session = db or SessionLocal()
    try:
        exp = ReportRepository(session).get_export(export_id)
        if not exp:
            return {"error": f"ReportExport '{export_id}' not found."}
        return {
            "export_id": exp.id,
            "report_id": exp.report_id,
            "export_format": exp.export_format,
            "status": exp.status,
            "file_name": exp.file_name,
            "file_size_bytes": exp.file_size_bytes,
            "file_hash_sha256": exp.file_hash_sha256,
            "download_url": f"/api/report-exports/{exp.id}/download" if exp.status == "completed" else None,
            "error_message": exp.error_message,
        }
    finally:
        if db is None:
            session.close()


def tool_get_canonical_report_snapshot(request_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Builds and returns the canonical immutable population, readiness, and evidence-adequacy snapshot for a project (Phase 8)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.reporting.snapshot_and_readiness_service import CanonicalSnapshotAndReadinessService

    session = db or SessionLocal()
    try:
        svc = CanonicalSnapshotAndReadinessService(session)
        snap = svc.build_snapshot_and_readiness(request_id)
        pop = snap.get("population_counts", {})
        return {
            "research_request_id": request_id,
            "readiness_status": snap.get("readiness", {}).get("readiness_status"),
            "evidence_adequacy_status": snap.get("readiness", {}).get("evidence_adequacy_status"),
            "snapshot_hash": snap.get("snapshot_hash"),
            "population_counts": pop,
            "provider_summary": snap.get("provider_summary", {}),
            "gap_classification_distribution": pop.get("gap_classification_distribution", {}),
            "readiness": snap.get("readiness", {}),
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


# ==========================================
# Phase 9 MCP Tools: Experimental Evaluation & Benchmarking (18 Tools)
# ==========================================

def tool_create_benchmark_dataset(
    name: str,
    domain: str,
    research_topic: str,
    corpus_payload: Optional[Dict[str, Any]] = None,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Registers a new frozen benchmark dataset for reproducible Phase 9 evaluation."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.evaluation_repository import EvaluationRepository

    session = db or SessionLocal()
    try:
        ds = EvaluationRepository(session).create_dataset({
            "name": name,
            "domain": domain,
            "version": "v1.0-frozen",
            "dataset_source": "custom_frozen_corpus",
            "research_topic": research_topic,
            "corpus_payload": corpus_payload or {"papers": [], "gaps": []},
        })
        return {"dataset_id": ds.id, "name": ds.name, "domain": ds.domain, "is_frozen": ds.is_frozen}
    finally:
        if db is None:
            session.close()


def tool_validate_benchmark_dataset(dataset_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Validates benchmark dataset schema, frozen status, and annotation presence (Phase 9)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.evaluation.dataset_service import BenchmarkDatasetService

    session = db or SessionLocal()
    try:
        svc = BenchmarkDatasetService(session)
        svc.ensure_default_benchmarks()
        return svc.validate_dataset(dataset_id)
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_create_experiment(
    name: str,
    experiment_type: str = "comparative_benchmark",
    dataset_id: Optional[str] = None,
    repetitions: int = 1,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Creates a reproducible evaluation experiment configuration (Phase 9)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.evaluation.experiment_runner import ExperimentRunner

    session = db or SessionLocal()
    try:
        exp = ExperimentRunner(session).create_experiment(
            name=name, experiment_type=experiment_type, dataset_id=dataset_id, repetitions=repetitions
        )
        return {"experiment_id": exp.id, "name": exp.name, "status": exp.status, "type": exp.experiment_type}
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_run_benchmark_experiment(experiment_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Executes configured benchmark experiment, baselines, ablations & statistics (Phase 9)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.evaluation.experiment_runner import ExperimentRunner

    session = db or SessionLocal()
    try:
        exp = ExperimentRunner(session).run_experiment(experiment_id)
        rep = exp.comparison_reports[-1] if exp.comparison_reports else None
        return {
            "experiment_id": exp.id,
            "status": exp.status,
            "runs_count": len(exp.runs or []),
            "results_count": len(exp.results or []),
            "statistical_summary": rep.statistical_summary if rep else {},
        }
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_run_baseline_evaluation(dataset_id: Optional[str] = None, db: Optional[Any] = None) -> Dict[str, Any]:
    """Executes full comparative benchmark against Baselines B, C, and D (Phase 9)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.evaluation.experiment_runner import ExperimentRunner

    session = db or SessionLocal()
    try:
        runner = ExperimentRunner(session)
        exp = runner.create_experiment(
            name="MCP Baseline Comparison Run", experiment_type="comparative_benchmark", dataset_id=dataset_id
        )
        exp = runner.run_experiment(exp.id)
        rep = exp.comparison_reports[-1] if exp.comparison_reports else None
        return {"experiment_id": exp.id, "status": exp.status, "summary": rep.statistical_summary if rep else {}}
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_run_ablation_study(dataset_id: Optional[str] = None, db: Optional[Any] = None) -> Dict[str, Any]:
    """Executes controlled component ablation studies isolating CE, Verification, Coverage & Graph (Phase 9)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.evaluation.experiment_runner import ExperimentRunner

    session = db or SessionLocal()
    try:
        runner = ExperimentRunner(session)
        exp = runner.create_experiment(
            name="MCP Controlled Ablation Study", experiment_type="ablation_study", dataset_id=dataset_id
        )
        exp = runner.run_experiment(exp.id)
        rep = exp.comparison_reports[-1] if exp.comparison_reports else None
        return {"experiment_id": exp.id, "status": exp.status, "summary": rep.statistical_summary if rep else {}}
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def _eval_phase_scope(dataset_id: str, scope: str, db: Optional[Any] = None) -> Dict[str, Any]:
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.evaluation.dataset_service import BenchmarkDatasetService
    from backend.app.services.evaluation.baselines_and_ablations import BaselineAndAblationRunner

    session = db or SessionLocal()
    try:
        svc = BenchmarkDatasetService(session)
        svc.ensure_default_benchmarks()
        ds = svc.repo.get_dataset(dataset_id)
        if not ds:
            return {"error": f"Dataset '{dataset_id}' not found."}
        anns = svc.repo.list_annotations(ds.id)
        res = BaselineAndAblationRunner(session).execute_configuration(ds, anns, "full_framework")
        return {"dataset_id": dataset_id, "phase_scope": scope, "metrics": res["metrics"], "duration_ms": res["duration_ms"]}
    except Exception as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_evaluate_literature_discovery(dataset_id: str = "ds-cs-ai-graphs", db: Optional[Any] = None) -> Dict[str, Any]:
    """Evaluates Phase 1 discovery coverage & citation metrics over a benchmark corpus (Phase 9)."""
    return _eval_phase_scope(dataset_id, "phase1_discovery", db=db)


def tool_evaluate_evidence_extraction(dataset_id: str = "ds-cs-ai-graphs", db: Optional[Any] = None) -> Dict[str, Any]:
    """Evaluates Phase 2 extraction & full-text passage grounding over a benchmark corpus (Phase 9)."""
    return _eval_phase_scope(dataset_id, "phase2_extraction", db=db)


def tool_evaluate_evidence_graph(dataset_id: str = "ds-cs-ai-graphs", db: Optional[Any] = None) -> Dict[str, Any]:
    """Evaluates Phase 3 graph connectivity & provenance grounding metrics (Phase 9)."""
    return _eval_phase_scope(dataset_id, "phase3_graph", db=db)


def tool_evaluate_counterevidence_retrieval(dataset_id: str = "ds-cs-ai-graphs", db: Optional[Any] = None) -> Dict[str, Any]:
    """Evaluates Phase 5 counterevidence precision, recall & omission safety (Phase 9)."""
    return _eval_phase_scope(dataset_id, "phase5_counterevidence", db=db)


def tool_evaluate_claim_verification(dataset_id: str = "ds-cs-ai-graphs", db: Optional[Any] = None) -> Dict[str, Any]:
    """Evaluates Phase 6 atomic claim verification accuracy & traceability (Phase 9)."""
    return _eval_phase_scope(dataset_id, "phase6_claim_verification", db=db)


def tool_evaluate_research_gap_assessment(dataset_id: str = "ds-cs-ai-graphs", db: Optional[Any] = None) -> Dict[str, Any]:
    """Evaluates Phase 7 gap accuracy, Macro-F1, False Gap Rate, nDCG & ECE calibration (Phase 9)."""
    return _eval_phase_scope(dataset_id, "phase7_gap_assessment", db=db)


def tool_evaluate_research_report(dataset_id: str = "ds-cs-ai-graphs", db: Optional[Any] = None) -> Dict[str, Any]:
    """Evaluates Phase 8 report grounding rate, citation precision & unsupported claim rate (Phase 9)."""
    return _eval_phase_scope(dataset_id, "phase8_report", db=db)


def tool_compare_experiments(experiment_ids: List[str], db: Optional[Any] = None) -> Dict[str, Any]:
    """Compares stored EvaluationResult metrics across multiple experiments (Phase 9)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.evaluation_repository import EvaluationRepository

    session = db or SessionLocal()
    try:
        repo = EvaluationRepository(session)
        out = {}
        for eid in experiment_ids:
            exp = repo.get_experiment(eid)
            if exp:
                rep = exp.comparison_reports[-1] if exp.comparison_reports else None
                out[eid] = {
                    "name": exp.name,
                    "status": exp.status,
                    "configurations": (rep.statistical_summary or {}).get("configurations", {}) if rep else {},
                }
        return {"compared": out}
    finally:
        if db is None:
            session.close()


def tool_perform_statistical_analysis(values_a: List[float], values_b: List[float]) -> Dict[str, Any]:
    """Runs descriptive bootstrap CIs, Cohen's d & paired permutation test via NumPy (Phase 9)."""
    from backend.app.services.evaluation.statistics_service import StatisticalAnalysisService

    svc = StatisticalAnalysisService()
    return {
        "group_a": svc.descriptive_stats(values_a),
        "group_b": svc.descriptive_stats(values_b),
        "paired_permutation": svc.paired_permutation_test(values_a, values_b),
        "cohens_d": svc.cohens_d_paired(values_a, values_b),
    }


def tool_benchmark_mcp_orchestration() -> Dict[str, Any]:
    """Benchmarks FastMCP catalog discovery, serialization latency overhead & error recovery (Phase 9)."""
    from backend.app.services.evaluation.mcp_and_robustness_service import McpAndRobustnessEvaluator
    return McpAndRobustnessEvaluator().benchmark_mcp_architecture()


def tool_get_experiment_status(experiment_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Returns real execution stage, status, runs count & limitations of an experiment (Phase 9)."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.evaluation_repository import EvaluationRepository

    session = db or SessionLocal()
    try:
        exp = EvaluationRepository(session).get_experiment(experiment_id)
        if not exp:
            return {"error": f"Experiment '{experiment_id}' not found."}
        return {
            "experiment_id": exp.id,
            "name": exp.name,
            "status": exp.status,
            "current_stage": exp.current_stage,
            "runs_count": len(exp.runs or []),
            "results_count": len(exp.results or []),
        }
    finally:
        if db is None:
            session.close()


def tool_get_experiment_results(experiment_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Returns complete Phase 9 evaluation metrics, statistical comparisons & calibration bins."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.evaluation_repository import EvaluationRepository

    session = db or SessionLocal()
    try:
        exp = EvaluationRepository(session).get_experiment(experiment_id)
        if not exp:
            return {"error": f"Experiment '{experiment_id}' not found."}
        rep = exp.comparison_reports[-1] if exp.comparison_reports else None
        return {
            "experiment_id": exp.id,
            "status": exp.status,
            "statistical_summary": rep.statistical_summary if rep else {},
            "markdown_content": rep.markdown_content if rep else "",
        }
    finally:
        if db is None:
            session.close()


def tool_get_live_llm_status() -> Dict[str, Any]:
    """Returns non-secret Live LLM evaluation availability, supported providers & application quota usage."""
    from backend.app.core.config import settings
    from backend.app.services.evaluation.live_llm.provider_registry import list_supported_providers
    from backend.app.services.evaluation.live_llm.quota_manager import RequestQuotaManager

    quota = RequestQuotaManager()
    return {
        "llm_enabled": settings.LLM_ENABLED,
        "default_credentials_configured": bool(settings.LLM_API_KEY and settings.LLM_API_KEY.strip()),
        "configured_provider": settings.LLM_PROVIDER or "",
        "configured_model": settings.LLM_MODEL or "",
        "allow_paid_usage": settings.LLM_ALLOW_PAID_USAGE,
        "supported_providers": list_supported_providers(),
        "quota_usage": quota.get_status(),
    }


def tool_estimate_live_llm_experiment(
    dataset_id: Optional[str] = None,
    selected_configurations: Optional[List[str]] = None,
    repetitions: int = 1,
    execution_profile: str = "economical_pilot",
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Estimates Live LLM request counts and token consumption before any external call."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.evaluation.experiment_runner import ExperimentRunner

    session = db or SessionLocal()
    try:
        return ExperimentRunner(session).estimate_experiment(
            dataset_id=dataset_id,
            selected_configurations=selected_configurations or ["full_framework", "live_llm_single_pass", "live_llm_structured"],
            repetitions=repetitions,
            execution_profile=execution_profile,
        )
    except ValueError as e:
        return {"error": str(e)}
    finally:
        if db is None:
            session.close()


def tool_validate_live_llm_configuration(
    provider: str,
    model: str,
    allow_paid_usage: bool = False,
    base_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Validates provider endpoint safety, model pricing policy & non-secret configuration without external calls."""
    from backend.app.services.evaluation.live_llm.provider_registry import validate_safe_endpoint
    from backend.app.services.evaluation.live_llm.quota_manager import RequestQuotaManager
    from backend.app.services.evaluation.live_llm.exceptions import LiveLLMError

    try:
        endpoint = validate_safe_endpoint(provider, base_url)
        pricing_status = RequestQuotaManager().check_model_pricing_policy(
            provider, model, allow_paid_usage=allow_paid_usage
        )
        return {
            "valid": True,
            "provider": provider,
            "model": model,
            "approved_endpoint": endpoint,
            "pricing_status": pricing_status,
        }
    except LiveLLMError as exc:
        return {"valid": False, "error": exc.to_dict()}


def tool_run_live_llm_benchmark(
    name: str,
    provider: str,
    model: str,
    dataset_id: Optional[str] = None,
    selected_configurations: Optional[List[str]] = None,
    execution_profile: str = "economical_pilot",
    repetitions: int = 1,
    confirm_free_tier_or_authorized: bool = False,
    confirm_data_sharing: bool = False,
    db: Optional[Any] = None,
) -> Dict[str, Any]:
    """Executes an explicitly authorized Live LLM benchmark experiment subject to request budgets."""
    if not (confirm_free_tier_or_authorized and confirm_data_sharing):
        return {
            "error": "Explicit authorization required: set confirm_free_tier_or_authorized=True and confirm_data_sharing=True."
        }
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.evaluation.experiment_runner import ExperimentRunner

    session = db or SessionLocal()
    try:
        runner = ExperimentRunner(session)
        exp = runner.create_experiment(
            name=name,
            dataset_id=dataset_id,
            include_live_llm=True,
            execution_profile=execution_profile,
            selected_configurations=selected_configurations or ["full_framework", "live_llm_single_pass", "live_llm_structured"],
            repetitions=repetitions,
            llm_config={
                "provider": provider,
                "model": model,
                "confirm_free_tier_or_authorized": confirm_free_tier_or_authorized,
                "confirm_data_sharing": confirm_data_sharing,
                "execution_profile": execution_profile,
            },
        )
        done = runner.run_experiment(exp.id)
        return {"experiment_id": done.id, "status": done.status, "runs_count": len(done.runs or [])}
    except Exception as exc:
        return {"error": str(exc)}
    finally:
        if db is None:
            session.close()


def tool_get_live_llm_experiment_results(experiment_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Returns summary metrics and case-by-case Live LLM comparison details without exposing secrets."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.persistence.evaluation_repository import EvaluationRepository

    session = db or SessionLocal()
    try:
        repo = EvaluationRepository(session)
        exp = repo.get_experiment(experiment_id)
        if not exp:
            return {"error": f"Experiment '{experiment_id}' not found."}
        rep = exp.comparison_reports[-1] if exp.comparison_reports else None
        summary = rep.statistical_summary if rep else {}
        return {
            "experiment_id": exp.id,
            "status": exp.status,
            "configurations": summary.get("configurations", {}),
            "case_comparisons": summary.get("case_comparisons", []),
            "quota_status": summary.get("quota_status"),
        }
    finally:
        if db is None:
            session.close()


def tool_resume_live_llm_experiment(experiment_id: str, db: Optional[Any] = None) -> Dict[str, Any]:
    """Resumes an interrupted or quota-paused Live LLM experiment preserving completed predictions."""
    from backend.app.services.persistence.database import SessionLocal
    from backend.app.services.evaluation.experiment_runner import ExperimentRunner

    session = db or SessionLocal()
    try:
        done = ExperimentRunner(session).resume_experiment(experiment_id)
        return {"experiment_id": done.id, "status": done.status, "runs_count": len(done.runs or [])}
    except Exception as exc:
        return {"error": str(exc)}
    finally:
        if db is None:
            session.close()


# ==========================================
# Phase 10 Persistent Workflow MCP Tools
# ==========================================

async def tool_execute_workflow_stage_mcp(
    request_id: str,
    run_id: str,
    stage_key: str,
    db: Optional[Any] = None,
    *,
    worker_owner: Optional[str] = None,
    stage_attempt: Optional[int] = None,
) -> Dict[str, Any]:
    """Executes any Phase 1–8 workflow stage via MCP protocol against the shared persistent database."""
    from backend.app.services.persistence.database import (
        active_workflow_db_engine,
        create_isolated_session,
    )
    from backend.app.services.workflow.adapters.scientific_pipeline_adapter import STAGE_HANDLER_MAP
    from backend.app.services.workflow.budget_manager import BudgetExceededError
    from backend.app.services.workflow.llm_gateway import active_workflow_db, active_workflow_run_id
    from backend.app.services.workflow.stage_fence import WorkflowLeaseLost, fence_stage_commits, lease_is_current
    from backend.app.services.persistence.workflow_repository import WorkflowRepository

    handler = STAGE_HANDLER_MAP.get(stage_key)
    if handler is None:
        return {"stage_status": "completed", "artifact_ids": [], "summary": {"stage_key": stage_key}, "warnings": []}

    bound_engine = active_workflow_db_engine.get()
    session = db or create_isolated_session(bind_engine=bound_engine, enforce_foreign_keys=True)
    from backend.app.models.workflow import ResearchWorkflowRun

    wf_run = session.get(ResearchWorkflowRun, run_id)
    if wf_run is None or wf_run.research_request_id != request_id:
        if db is None:
            session.close()
        raise ValueError(
            f"Workflow ownership mismatch: run '{run_id}' does not belong to research request '{request_id}'."
        )
    stage = WorkflowRepository(session).get_stage(run_id, stage_key)
    if (
        not worker_owner
        or not lease_is_current(wf_run, worker_owner)
        or stage is None
        or stage.status != "running"
        or stage.attempt_count != stage_attempt
    ):
        if db is None:
            session.close()
        raise WorkflowLeaseLost(f"Workflow '{run_id}' has no matching active lease for '{stage_key}'.")
    fence_stage_commits(session, run_id, stage.id, worker_owner, stage_attempt)
    tok_run = active_workflow_run_id.set(run_id)
    tok_db = active_workflow_db.set(session)
    try:
        return await handler(session, request_id, run_id)
    except BudgetExceededError as bex:
        return {
            "_budget_exceeded": {
                "resource_type": bex.resource_type,
                "cap": bex.limit,
                "attempted": bex.used_plus_reserved,
            }
        }
    except Exception as exc:
        return {"error": str(exc)}
    finally:
        active_workflow_db.reset(tok_db)
        active_workflow_run_id.reset(tok_run)
        if db is None:
            session.close()
