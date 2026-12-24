"""Official Python MCP Server for Academic Literature Retrieval.

Exposes standardized MCP tools allowing autonomous AI research agents
to search academic databases, resolve DOIs, and construct search strategies.
"""

from typing import List, Optional, Dict, Any
from mcp.server.mcpserver import MCPServer
from backend.app.services.mcp.tools import (
    tool_search_openalex,
    tool_search_semantic_scholar,
    tool_search_crossref,
    tool_search_arxiv,
    tool_retrieve_paper_by_doi,
    tool_generate_search_strategy,
    tool_screen_paper_content,
    tool_extract_paper_evidence,
    tool_build_evidence_graph,
    tool_synchronize_evidence_graph,
    tool_get_graph_statistics,
    tool_query_papers_by_method,
    tool_query_papers_by_dataset,
    tool_query_papers_by_model,
    tool_get_paper_evidence_graph,
    tool_get_claim_evidence,
    tool_get_evidence_provenance,
    tool_get_graph_validation_report,
    tool_find_shared_methods,
    tool_find_shared_datasets,
    tool_get_literature_synthesis,
    tool_generate_literature_synthesis,
    tool_get_paper_comparison_matrix,
    tool_identify_research_themes,
    tool_analyze_methodology_trends,
    tool_analyze_dataset_trends,
    tool_analyze_research_trends,
    tool_generate_candidate_research_gaps,
    tool_get_candidate_gap_details,
    tool_get_candidate_gap_evidence,
    tool_update_candidate_gap_review,
    tool_get_synthesis_history,
    tool_generate_counterevidence_queries,
    tool_search_counterevidence,
    tool_get_counterevidence_search_status,
    tool_get_counterevidence_publications,
    tool_assess_counterevidence_relevance,
    tool_extract_counterevidence_evidence,
    tool_get_counterevidence_profile,
    tool_decompose_research_gap_into_claims,
    tool_retrieve_claim_evidence_from_graph,
    tool_get_claim_evidence_relationships,
    tool_classify_claim_evidence,
    tool_identify_claim_contradictions,
    tool_compare_cross_paper_findings,
    tool_verify_research_claim,
    tool_get_claim_verification_status,
    tool_get_claim_verification_report,
    tool_assess_literature_coverage,
    tool_evaluate_database_coverage,
    tool_evaluate_search_query_coverage,
    tool_evaluate_temporal_coverage,
    tool_evaluate_methodological_coverage,
    tool_evaluate_claim_coverage,
    tool_assess_candidate_research_gap,
    tool_identify_residual_research_gap,
    tool_classify_research_gap,
    tool_score_research_gap_dimensions,
    tool_rank_research_opportunities,
    tool_generate_research_direction,
    tool_get_gap_assessment_report,
    tool_prepare_research_report_context,
    tool_validate_report_prerequisites,
    tool_generate_research_report_outline,
    tool_review_research_report_outline,
    tool_generate_research_report_section,
    tool_generate_complete_research_report,
    tool_regenerate_research_report_section,
    tool_validate_report_citations,
    tool_validate_report_evidence_grounding,
    tool_validate_report_references,
    tool_assess_report_quality,
    tool_get_report_generation_status,
    tool_get_research_report,
    tool_get_research_report_history,
    tool_finalize_research_report,
    tool_export_research_report,
    tool_get_report_export_status,
    tool_get_canonical_report_snapshot,
    tool_create_benchmark_dataset,
    tool_validate_benchmark_dataset,
    tool_create_experiment,
    tool_run_benchmark_experiment,
    tool_run_baseline_evaluation,
    tool_run_ablation_study,
    tool_evaluate_literature_discovery,
    tool_evaluate_evidence_extraction,
    tool_evaluate_evidence_graph,
    tool_evaluate_counterevidence_retrieval,
    tool_evaluate_claim_verification,
    tool_evaluate_research_gap_assessment,
    tool_evaluate_research_report,
    tool_compare_experiments,
    tool_perform_statistical_analysis,
    tool_benchmark_mcp_orchestration,
    tool_get_experiment_status,
    tool_get_experiment_results,
    tool_get_live_llm_status,
    tool_estimate_live_llm_experiment,
    tool_validate_live_llm_configuration,
    tool_run_live_llm_benchmark,
    tool_get_live_llm_experiment_results,
    tool_resume_live_llm_experiment,
    tool_execute_workflow_stage_mcp,
)

# Initialize MCP server
mcp_server = MCPServer("academic-literature-review-mcp")


@mcp_server.tool()
async def search_openalex(
    query: str,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
    limit: int = 15,
) -> List[Dict[str, Any]]:
    """Searches OpenAlex works repository.

    Args:
        query: Academic search query string or topic.
        start_year: Minimum publication year filter.
        end_year: Maximum publication year filter.
        limit: Number of results to return (max 50).
    """
    return await tool_search_openalex(query, start_year, end_year, limit)


@mcp_server.tool()
async def search_semantic_scholar(
    query: str,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
    limit: int = 15,
) -> List[Dict[str, Any]]:
    """Searches Semantic Scholar academic graph.

    Args:
        query: Academic search query.
        start_year: Minimum publication year filter.
        end_year: Maximum publication year filter.
        limit: Number of results to return (max 50).
    """
    return await tool_search_semantic_scholar(query, start_year, end_year, limit)


@mcp_server.tool()
async def search_crossref(
    query: str,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
    limit: int = 15,
) -> List[Dict[str, Any]]:
    """Searches Crossref bibliographic database.

    Args:
        query: Search query for titles, authors, and bibliographic works.
        start_year: Minimum publication year filter.
        end_year: Maximum publication year filter.
        limit: Number of results to return (max 50).
    """
    return await tool_search_crossref(query, start_year, end_year, limit)


@mcp_server.tool()
async def search_arxiv(
    query: str,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
    limit: int = 15,
) -> List[Dict[str, Any]]:
    """Searches arXiv preprint repository.

    Args:
        query: Scientific search query (e.g., all:"transformer" AND all:"interpretability").
        start_year: Minimum publication year filter.
        end_year: Maximum publication year filter.
        limit: Number of results to return (max 50).
    """
    return await tool_search_arxiv(query, start_year, end_year, limit)


@mcp_server.tool()
async def retrieve_paper_by_doi(
    doi: str,
    provider: str = "crossref",
) -> Optional[Dict[str, Any]]:
    """Retrieves authoritative paper metadata for a specific DOI identifier.

    Args:
        doi: Clean DOI (e.g. 10.1145/3308558.3313704) or URL.
        provider: Provider to consult ("crossref", "openalex", "semantic_scholar").
    """
    return await tool_retrieve_paper_by_doi(doi, provider)


@mcp_server.tool()
def generate_academic_search_strategy(
    topic: str,
    objective: str,
    domain: str,
    research_questions: List[str],
    preferred_databases: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Generates structured academic concepts, keywords, synonyms, and database queries.

    Args:
        topic: Core scientific research topic.
        objective: Main research objective of review.
        domain: Academic domain (e.g. Artificial Intelligence, NLP).
        research_questions: Specific research questions.
        preferred_databases: List of target databases (openalex, semantic_scholar, crossref, arxiv).
    """
    return tool_generate_search_strategy(topic, objective, domain, research_questions, preferred_databases)


@mcp_server.tool()
def screen_research_paper(
    title: str,
    abstract: str,
    topic: str,
    objective: str,
    start_year: int,
    end_year: int,
    publication_year: Optional[int] = None,
) -> Dict[str, Any]:
    """Evaluates paper eligibility against research scope and criteria (Phase 2).

    Args:
        title: Scientific paper title.
        abstract: Paper abstract text.
        topic: Research topic to screen against.
        objective: Primary research objective.
        start_year: Minimum publication year.
        end_year: Maximum publication year.
        publication_year: Optional publication year of paper.
    """
    return tool_screen_paper_content(
        title, abstract, topic, objective, start_year, end_year, publication_year
    )


@mcp_server.tool()
async def extract_paper_evidence(
    paper_id: str,
    title: str,
    abstract: Optional[str] = None,
    raw_text: Optional[str] = None,
) -> Dict[str, Any]:
    """Extracts structured research objectives, methodologies, datasets, findings, and limitations (Phase 2).

    Args:
        paper_id: Paper unique identifier.
        title: Title of research article.
        abstract: Abstract text.
        raw_text: Optional full-text extracted paper content.
    """
    return await tool_extract_paper_evidence(paper_id, title, abstract, raw_text)


# ---------------------------------------------------------
# Phase 3: Evidence Graph MCP Tools
# ---------------------------------------------------------

@mcp_server.tool()
def build_evidence_graph(request_id: str) -> Dict[str, Any]:
    """Constructs knowledge graph for a research request from Phase 2 evidence (Phase 3)."""
    return tool_build_evidence_graph(request_id)


@mcp_server.tool()
def synchronize_evidence_graph(request_id: str) -> Dict[str, Any]:
    """Idempotently synchronizes newly extracted evidence into the graph (Phase 3)."""
    return tool_synchronize_evidence_graph(request_id)


@mcp_server.tool()
def get_graph_statistics(request_id: str) -> Dict[str, Any]:
    """Retrieves real-time counts and verification stats of the evidence graph (Phase 3)."""
    return tool_get_graph_statistics(request_id)


@mcp_server.tool()
def query_papers_by_method(request_id: str, method_name: str) -> List[Dict[str, Any]]:
    """Finds all papers utilizing a particular methodology (Phase 3)."""
    return tool_query_papers_by_method(request_id, method_name)


@mcp_server.tool()
def query_papers_by_dataset(request_id: str, dataset_name: str) -> List[Dict[str, Any]]:
    """Finds all papers evaluated on a benchmark dataset (Phase 3)."""
    return tool_query_papers_by_dataset(request_id, dataset_name)


@mcp_server.tool()
def query_papers_by_model(request_id: str, model_name: str) -> List[Dict[str, Any]]:
    """Finds all papers using a specific model architecture (Phase 3)."""
    return tool_query_papers_by_model(request_id, model_name)


@mcp_server.tool()
def get_paper_evidence_graph(paper_id: str) -> Dict[str, Any]:
    """Retrieves the connected neighborhood for a research paper (Phase 3)."""
    return tool_get_paper_evidence_graph(paper_id)


@mcp_server.tool()
def get_claim_evidence(claim_id: str) -> List[Dict[str, Any]]:
    """Retrieves exact evidence passages supporting a claim (Phase 3)."""
    return tool_get_claim_evidence(claim_id)


@mcp_server.tool()
def get_evidence_provenance(claim_id: str) -> Dict[str, Any]:
    """Retrieves full provenance chain for a claim (Phase 3)."""
    return tool_get_evidence_provenance(claim_id)


@mcp_server.tool()
def get_graph_validation_report(request_id: str) -> Dict[str, Any]:
    """Audits graph integrity and provenance consistency (Phase 3)."""
    return tool_get_graph_validation_report(request_id)


@mcp_server.tool()
def find_shared_methods(paper_id_a: str, paper_id_b: str) -> List[str]:
    """Identifies methods used by both papers (Phase 3)."""
    return tool_find_shared_methods(paper_id_a, paper_id_b)


@mcp_server.tool()
def find_shared_datasets(paper_id_a: str, paper_id_b: str) -> List[str]:
    """Identifies datasets evaluated in both papers (Phase 3)."""
    return tool_find_shared_datasets(paper_id_a, paper_id_b)


# ==============================================================================
# PHASE 4 TOOLS: Literature Synthesis & Candidate Research-Gap Generation
# ==============================================================================

@mcp_server.tool()
def generate_literature_synthesis(
    request_id: str,
    selected_paper_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Executes a full literature synthesis run producing themes, patterns, and candidate gaps (Phase 4)."""
    return tool_generate_literature_synthesis(request_id, selected_paper_ids)


@mcp_server.tool()
def get_literature_synthesis(
    request_id: str,
    run_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Retrieves structured narrative literature synthesis and section overviews (Phase 4)."""
    return tool_get_literature_synthesis(request_id, run_id)


@mcp_server.tool()
def get_paper_comparison_matrix(
    request_id: str,
    method: Optional[str] = None,
    dataset: Optional[str] = None,
    model: Optional[str] = None,
    year: Optional[int] = None,
) -> Dict[str, Any]:
    """Extracts a multidimensional comparison matrix across screened papers (Phase 4)."""
    return tool_get_paper_comparison_matrix(request_id, method, dataset, model, year)


@mcp_server.tool()
def identify_research_themes(
    request_id: str,
) -> List[Dict[str, Any]]:
    """Identifies recurring methodological, empirical, and theoretical research themes (Phase 4)."""
    return tool_identify_research_themes(request_id)


@mcp_server.tool()
def analyze_methodology_trends(
    request_id: str,
) -> Dict[str, Any]:
    """Analyzes methodology frequencies and algorithmic combinations across literature (Phase 4)."""
    return tool_analyze_methodology_trends(request_id)


@mcp_server.tool()
def analyze_dataset_trends(
    request_id: str,
) -> Dict[str, Any]:
    """Analyzes benchmark dataset usage and method-dataset cross-tabulations (Phase 4)."""
    return tool_analyze_dataset_trends(request_id)


@mcp_server.tool()
def analyze_research_trends(
    request_id: str,
) -> List[Dict[str, Any]]:
    """Analyzes empirical patterns across methods, datasets, models, metrics, and years (Phase 4)."""
    return tool_analyze_research_trends(request_id)


@mcp_server.tool()
def generate_candidate_research_gaps(
    request_id: str,
    synthesis_run_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Generates evidence-backed candidate research gaps across 10 gap categories (Phase 4)."""
    return tool_generate_candidate_research_gaps(request_id, synthesis_run_id)


@mcp_server.tool()
def get_candidate_gap_details(
    gap_id: str,
) -> Dict[str, Any]:
    """Retrieves full candidate research gap description, rationale, assumptions, and validation queries (Phase 4)."""
    return tool_get_candidate_gap_details(gap_id)


@mcp_server.tool()
def get_candidate_gap_evidence(
    gap_id: str,
) -> List[Dict[str, Any]]:
    """Retrieves verbatim evidence passages and grounding links backing a candidate gap (Phase 4)."""
    return tool_get_candidate_gap_evidence(gap_id)


@mcp_server.tool()
def update_candidate_gap_review(
    gap_id: str,
    action: str,
    reviewer: str = "agent",
    comment: Optional[str] = None,
    revised_title: Optional[str] = None,
    revised_description: Optional[str] = None,
) -> Dict[str, Any]:
    """Records human review decisions (accept, reject, request_evidence, edit) on a candidate gap (Phase 4)."""
    return tool_update_candidate_gap_review(
        gap_id, action, reviewer, comment, revised_title, revised_description
    )


@mcp_server.tool()
def get_synthesis_history(
    request_id: str,
) -> List[Dict[str, Any]]:
    """Retrieves previous synthesis runs and configuration snapshots for reproducibility (Phase 4)."""
    return tool_get_synthesis_history(request_id)


# ==========================================
# Phase 5 MCP Tools: Explicit Counterevidence Retrieval
# ==========================================

@mcp_server.tool()
def generate_counterevidence_queries(
    gap_id: str,
) -> Dict[str, Any]:
    """Decomposes a candidate gap into empirical claims and generates multi-perspective counterevidence queries (Phase 5)."""
    return tool_generate_counterevidence_queries(gap_id)


@mcp_server.tool()
async def search_counterevidence(
    gap_id: str,
    request_id: str,
    databases: Optional[List[str]] = None,
    max_results: int = 10,
) -> Dict[str, Any]:
    """Runs autonomous counterevidence retrieval, relevance classification, and profile generation for a gap (Phase 5)."""
    return await tool_search_counterevidence(gap_id, request_id, databases, max_results)


@mcp_server.tool()
def get_counterevidence_search_status(
    run_id: str,
) -> Dict[str, Any]:
    """Retrieves the status, metrics, and error logs of a counterevidence search execution (Phase 5)."""
    return tool_get_counterevidence_search_status(run_id)


@mcp_server.tool()
def get_counterevidence_publications(
    gap_id: str,
) -> List[Dict[str, Any]]:
    """Retrieves publications discovered through counterevidence queries targeting a candidate gap (Phase 5)."""
    return tool_get_counterevidence_publications(gap_id)


@mcp_server.tool()
def assess_counterevidence_relevance(
    gap_id: str,
    paper_id: str,
) -> Dict[str, Any]:
    """Assesses whether an individual paper directly, partially, or weakly challenges a candidate gap (Phase 5)."""
    return tool_assess_counterevidence_relevance(gap_id, paper_id)


@mcp_server.tool()
def extract_counterevidence_evidence(
    gap_id: str,
) -> List[Dict[str, Any]]:
    """Retrieves inspectable verbatim source passages and page numbers supporting counterevidence claims (Phase 5)."""
    return tool_extract_counterevidence_evidence(gap_id)


@mcp_server.tool()
def get_counterevidence_profile(
    gap_id: str,
) -> Dict[str, Any]:
    """Retrieves the aggregated counterevidence impact assessment profile for a candidate gap (Phase 5)."""
    return tool_get_counterevidence_profile(gap_id)


# ==========================================
# Phase 6 MCP Tools: Evidence-Graph Claim Verification
# ==========================================

@mcp_server.tool()
def decompose_research_gap_into_claims(
    gap_id: str,
) -> Dict[str, Any]:
    """Decomposes a candidate research gap into atomic, independently verifiable claims (Phase 6)."""
    return tool_decompose_research_gap_into_claims(gap_id)


@mcp_server.tool()
def retrieve_claim_evidence_from_graph(
    claim_id: str,
    max_depth: int = 2,
) -> Dict[str, Any]:
    """Retrieves relevant evidence candidates for an atomic claim via bounded Phase 3 evidence graph traversal (Phase 6)."""
    return tool_retrieve_claim_evidence_from_graph(claim_id, max_depth)


@mcp_server.tool()
def get_claim_evidence_relationships(
    claim_id: str,
    classification: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Retrieves persisted evidence relationships, source hierarchy levels, and quotations for a claim (Phase 6)."""
    return tool_get_claim_evidence_relationships(claim_id, classification)


@mcp_server.tool()
def classify_claim_evidence(
    claim_id: str,
    max_depth: int = 2,
) -> Dict[str, Any]:
    """Classifies retrieved evidence items against an atomic claim with transparent strength assessments (Phase 6)."""
    return tool_classify_claim_evidence(claim_id, max_depth)


@mcp_server.tool()
def identify_claim_contradictions(
    claim_id: str,
) -> List[Dict[str, Any]]:
    """Identifies cross-paper contradictions and methodological/dataset context differences for a claim (Phase 6)."""
    return tool_identify_claim_contradictions(claim_id)


@mcp_server.tool()
def compare_cross_paper_findings(
    claim_id: str,
) -> Dict[str, Any]:
    """Compares methodologies, datasets, evaluation metrics, and findings across papers relevant to a claim (Phase 6)."""
    return tool_compare_cross_paper_findings(claim_id)


@mcp_server.tool()
def verify_research_claim(
    claim_id: str,
    max_depth: int = 2,
) -> Dict[str, Any]:
    """Runs full evidence-graph claim verification for an atomic claim and stores its outcome (Phase 6)."""
    return tool_verify_research_claim(claim_id, max_depth)


@mcp_server.tool()
def get_claim_verification_status(
    claim_id: str,
) -> Dict[str, Any]:
    """Retrieves the current claim verification outcome, strength, evidence level, and review status (Phase 6)."""
    return tool_get_claim_verification_status(claim_id)


@mcp_server.tool()
def get_claim_verification_report(
    gap_id: str,
) -> Dict[str, Any]:
    """Retrieves the aggregated claim verification report for a candidate research gap (Phase 6)."""
    return tool_get_claim_verification_report(gap_id)


# ==========================================
# Phase 7 MCP Tools: Coverage-Aware Gap Assessment & Prioritization
# ==========================================

@mcp_server.tool()
def assess_literature_coverage(
    request_id: str,
    gap_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Evaluates 8-dimension literature coverage completeness and confidence (Phase 7)."""
    return tool_assess_literature_coverage(request_id, gap_id)


@mcp_server.tool()
def evaluate_database_coverage(
    request_id: str,
    gap_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Evaluates academic database breadth and provider failure impacts (Phase 7)."""
    return tool_evaluate_database_coverage(request_id, gap_id)


@mcp_server.tool()
def evaluate_search_query_coverage(
    request_id: str,
    gap_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Evaluates keyword diversity, synonym expansion, and query angle breadth (Phase 7)."""
    return tool_evaluate_search_query_coverage(request_id, gap_id)


@mcp_server.tool()
def evaluate_temporal_coverage(
    request_id: str,
    gap_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Evaluates publication timeframe coverage vs search currency (Phase 7)."""
    return tool_evaluate_temporal_coverage(request_id, gap_id)


@mcp_server.tool()
def evaluate_methodological_coverage(
    request_id: str,
    gap_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Evaluates diversity of competing methodologies and models (Phase 7)."""
    return tool_evaluate_methodological_coverage(request_id, gap_id)


@mcp_server.tool()
def evaluate_claim_coverage(
    request_id: str,
    gap_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Evaluates Phase 6 claim verification completeness per gap or request (Phase 7)."""
    return tool_evaluate_claim_coverage(request_id, gap_id)


@mcp_server.tool()
def assess_candidate_research_gap(
    gap_id: str,
) -> Dict[str, Any]:
    """Runs complete coverage-aware assessment, residual gap refinement, and direction generation (Phase 7)."""
    return tool_assess_candidate_research_gap(gap_id)


@mcp_server.tool()
def identify_residual_research_gap(
    gap_id: str,
) -> Dict[str, Any]:
    """Identifies addressed vs unexplored components and produces a refined residual gap description (Phase 7)."""
    return tool_identify_residual_research_gap(gap_id)


@mcp_server.tool()
def classify_research_gap(
    gap_id: str,
) -> Dict[str, Any]:
    """Evaluates and returns the decision-gated 6-category final gap classification (Phase 7)."""
    return tool_classify_research_gap(gap_id)


@mcp_server.tool()
def score_research_gap_dimensions(
    gap_id: str,
) -> Dict[str, Any]:
    """Returns transparent 0-100 multidimensional assessment scores with calculation rules (Phase 7)."""
    return tool_score_research_gap_dimensions(gap_id)


@mcp_server.tool()
def rank_research_opportunities(
    request_id: str,
    sort_by: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Generates prioritized research opportunity rankings with explanations (Phase 7)."""
    return tool_rank_research_opportunities(request_id, sort_by)


@mcp_server.tool()
def generate_research_direction(
    gap_id: str,
) -> Dict[str, Any]:
    """Generates evidence-grounded actionable research directions for a candidate gap (Phase 7)."""
    return tool_generate_research_direction(gap_id)


@mcp_server.tool()
def get_gap_assessment_report(
    gap_id: str,
) -> Dict[str, Any]:
    """Retrieves full current Phase 7 coverage, residual gap, dimensions & classification report (Phase 7)."""
    return tool_get_gap_assessment_report(gap_id)


@mcp_server.tool()
def prepare_research_report_context(request_id: str) -> Dict[str, Any]:
    """Prepares normalized Phases 1–7 context prior to report authoring (Phase 8)."""
    return tool_prepare_research_report_context(request_id)


@mcp_server.tool()
def validate_report_prerequisites(request_id: str) -> Dict[str, Any]:
    """Audits Phases 1–7 data readiness and warnings for a research project (Phase 8)."""
    return tool_validate_report_prerequisites(request_id)


@mcp_server.tool()
def generate_research_report_outline(
    request_id: str,
    report_scope: str = "complete_report",
    report_depth: str = "standard",
    citation_style: str = "APA",
    title: Optional[str] = None,
) -> Dict[str, Any]:
    """Creates a versioned report draft and editable outline mapped to evidence availability (Phase 8)."""
    return tool_generate_research_report_outline(request_id, report_scope, report_depth, citation_style, title)


@mcp_server.tool()
def review_research_report_outline(
    report_id: str,
    sections_spec: List[Dict[str, Any]],
    approve: bool = True,
    approved_by: str = "mcp_agent",
) -> Dict[str, Any]:
    """Updates and optionally approves a report outline before section generation (Phase 8)."""
    return tool_review_research_report_outline(report_id, sections_spec, approve, approved_by)


@mcp_server.tool()
def generate_research_report_section(
    report_id: str,
    section_key: str,
    use_llm: bool = False,
) -> Dict[str, Any]:
    """Generates one evidence-grounded academic report section cleanly (Phase 8)."""
    return tool_generate_research_report_section(report_id, section_key, use_llm)


@mcp_server.tool()
def generate_complete_research_report(
    report_id: str,
    use_llm: bool = False,
) -> Dict[str, Any]:
    """Generates all sections, citations, provenance links, and quality checks for a report (Phase 8)."""
    return tool_generate_complete_research_report(report_id, use_llm)


@mcp_server.tool()
def regenerate_research_report_section(
    report_id: str,
    section_key: str,
    use_llm: bool = False,
) -> Dict[str, Any]:
    """Regenerates a specific report section preserving previous revisions (Phase 8)."""
    return tool_regenerate_research_report_section(report_id, section_key, use_llm)


@mcp_server.tool()
def validate_report_citations(report_id: str) -> Dict[str, Any]:
    """Validates in-text citations, unresolved markers, and bibliography correspondence (Phase 8)."""
    return tool_validate_report_citations(report_id)


@mcp_server.tool()
def validate_report_evidence_grounding(report_id: str) -> Dict[str, Any]:
    """Validates claim-to-evidence grounding, counterevidence integration, and provenance (Phase 8)."""
    return tool_validate_report_evidence_grounding(report_id)


@mcp_server.tool()
def validate_report_references(report_id: str) -> Dict[str, Any]:
    """Checks completeness of bibliography metadata and uncited references (Phase 8)."""
    return tool_validate_report_references(report_id)


@mcp_server.tool()
def assess_report_quality(report_id: str) -> Dict[str, Any]:
    """Runs all 12 transparent academic quality dimensions and finalization gates (Phase 8)."""
    return tool_assess_report_quality(report_id)


@mcp_server.tool()
def get_report_generation_status(report_id: str) -> Dict[str, Any]:
    """Returns real backend report status, stage, staleness, and section states (Phase 8)."""
    return tool_get_report_generation_status(report_id)


@mcp_server.tool()
def get_research_report(report_id: str) -> Dict[str, Any]:
    """Retrieves full structured Phase 8 report sections, citations & validation summary."""
    return tool_get_research_report(report_id)


@mcp_server.tool()
def get_research_report_history(request_id: str) -> List[Dict[str, Any]]:
    """Lists all historical and current report versions for a research project (Phase 8)."""
    return tool_get_research_report_history(request_id)


@mcp_server.tool()
def finalize_research_report(
    report_id: str,
    reviewer_id: str = "mcp_agent",
    comment: Optional[str] = None,
) -> Dict[str, Any]:
    """Finalizes a validated report cleanly after passing all evidence & citation gates (Phase 8)."""
    return tool_finalize_research_report(report_id, reviewer_id, comment)


@mcp_server.tool()
def export_research_report(
    report_id: str,
    export_format: str = "markdown",
    citation_style: Optional[str] = None,
) -> Dict[str, Any]:
    """Renders & stores an exported report in pdf, docx, markdown, html, audit_pdf, audit_markdown, or audit_json format (Phase 8)."""
    return tool_export_research_report(report_id, export_format, citation_style)


@mcp_server.tool()
def get_report_export_status(export_id: str) -> Dict[str, Any]:
    """Retrieves export job status, SHA-256 checksum, size, and safe download path (Phase 8)."""
    return tool_get_report_export_status(export_id)


@mcp_server.tool()
def get_canonical_report_snapshot(request_id: str) -> Dict[str, Any]:
    """Returns canonical Phase 1-7 population counts, readiness status, and evidence adequacy snapshot (Phase 8)."""
    return tool_get_canonical_report_snapshot(request_id)


@mcp_server.tool()
def create_benchmark_dataset(
    name: str,
    domain: str,
    research_topic: str,
    corpus_payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Registers a new frozen benchmark dataset for reproducible Phase 9 evaluation."""
    return tool_create_benchmark_dataset(name, domain, research_topic, corpus_payload)


@mcp_server.tool()
def validate_benchmark_dataset(dataset_id: str) -> Dict[str, Any]:
    """Validates benchmark dataset schema, frozen status, and annotation presence (Phase 9)."""
    return tool_validate_benchmark_dataset(dataset_id)


@mcp_server.tool()
def create_experiment(
    name: str,
    experiment_type: str = "comparative_benchmark",
    dataset_id: Optional[str] = None,
    repetitions: int = 1,
) -> Dict[str, Any]:
    """Creates a reproducible evaluation experiment configuration (Phase 9)."""
    return tool_create_experiment(name, experiment_type, dataset_id, repetitions)


@mcp_server.tool()
def run_benchmark_experiment(experiment_id: str) -> Dict[str, Any]:
    """Executes configured benchmark experiment, baselines, ablations & statistics (Phase 9)."""
    return tool_run_benchmark_experiment(experiment_id)


@mcp_server.tool()
def run_baseline_evaluation(dataset_id: Optional[str] = None) -> Dict[str, Any]:
    """Executes full comparative benchmark against Baselines B, C, and D (Phase 9)."""
    return tool_run_baseline_evaluation(dataset_id)


@mcp_server.tool()
def run_ablation_study(dataset_id: Optional[str] = None) -> Dict[str, Any]:
    """Executes controlled component ablation studies isolating CE, Verification, Coverage & Graph (Phase 9)."""
    return tool_run_ablation_study(dataset_id)


@mcp_server.tool()
def evaluate_literature_discovery(dataset_id: str = "ds-cs-ai-graphs") -> Dict[str, Any]:
    """Evaluates Phase 1 discovery coverage & citation metrics over a benchmark corpus (Phase 9)."""
    return tool_evaluate_literature_discovery(dataset_id)


@mcp_server.tool()
def evaluate_evidence_extraction(dataset_id: str = "ds-cs-ai-graphs") -> Dict[str, Any]:
    """Evaluates Phase 2 extraction & full-text passage grounding over a benchmark corpus (Phase 9)."""
    return tool_evaluate_evidence_extraction(dataset_id)


@mcp_server.tool()
def evaluate_evidence_graph(dataset_id: str = "ds-cs-ai-graphs") -> Dict[str, Any]:
    """Evaluates Phase 3 graph connectivity & provenance grounding metrics (Phase 9)."""
    return tool_evaluate_evidence_graph(dataset_id)


@mcp_server.tool()
def evaluate_counterevidence_retrieval(dataset_id: str = "ds-cs-ai-graphs") -> Dict[str, Any]:
    """Evaluates Phase 5 counterevidence precision, recall & omission safety (Phase 9)."""
    return tool_evaluate_counterevidence_retrieval(dataset_id)


@mcp_server.tool()
def evaluate_claim_verification(dataset_id: str = "ds-cs-ai-graphs") -> Dict[str, Any]:
    """Evaluates Phase 6 atomic claim verification accuracy & traceability (Phase 9)."""
    return tool_evaluate_claim_verification(dataset_id)


@mcp_server.tool()
def evaluate_research_gap_assessment(dataset_id: str = "ds-cs-ai-graphs") -> Dict[str, Any]:
    """Evaluates Phase 7 gap accuracy, Macro-F1, False Gap Rate, nDCG & ECE calibration (Phase 9)."""
    return tool_evaluate_research_gap_assessment(dataset_id)


@mcp_server.tool()
def evaluate_research_report(dataset_id: str = "ds-cs-ai-graphs") -> Dict[str, Any]:
    """Evaluates Phase 8 report grounding rate, citation precision & unsupported claim rate (Phase 9)."""
    return tool_evaluate_research_report(dataset_id)


@mcp_server.tool()
def compare_experiments(experiment_ids: List[str]) -> Dict[str, Any]:
    """Compares stored EvaluationResult metrics across multiple experiments (Phase 9)."""
    return tool_compare_experiments(experiment_ids)


@mcp_server.tool()
def perform_statistical_analysis(values_a: List[float], values_b: List[float]) -> Dict[str, Any]:
    """Runs descriptive bootstrap CIs, Cohen's d & paired permutation test via NumPy (Phase 9)."""
    return tool_perform_statistical_analysis(values_a, values_b)


@mcp_server.tool()
def benchmark_mcp_orchestration() -> Dict[str, Any]:
    """Benchmarks FastMCP catalog discovery, serialization latency overhead & error recovery (Phase 9)."""
    return tool_benchmark_mcp_orchestration()


@mcp_server.tool()
def get_experiment_status(experiment_id: str) -> Dict[str, Any]:
    """Returns real execution stage, status, runs count & limitations of an experiment (Phase 9)."""
    return tool_get_experiment_status(experiment_id)


@mcp_server.tool()
def get_experiment_results(experiment_id: str) -> Dict[str, Any]:
    """Returns complete Phase 9 evaluation metrics, statistical comparisons & calibration bins."""
    return tool_get_experiment_results(experiment_id)


@mcp_server.tool()
def get_live_llm_status() -> Dict[str, Any]:
    """Returns non-secret Live LLM configuration status and application request budgets (Phase 9)."""
    return tool_get_live_llm_status()


@mcp_server.tool()
def estimate_live_llm_experiment(
    dataset_id: Optional[str] = None,
    selected_configurations: Optional[List[str]] = None,
    repetitions: int = 1,
    execution_profile: str = "economical_pilot",
) -> Dict[str, Any]:
    """Estimates Live LLM request and token consumption before authorizing execution (Phase 9)."""
    return tool_estimate_live_llm_experiment(dataset_id, selected_configurations, repetitions, execution_profile)


@mcp_server.tool()
def validate_live_llm_configuration(
    provider: str,
    model: str,
    allow_paid_usage: bool = False,
    base_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Validates Live LLM endpoint safety and free-usage billing policy without external calls (Phase 9)."""
    return tool_validate_live_llm_configuration(provider, model, allow_paid_usage, base_url)


@mcp_server.tool()
def run_live_llm_benchmark(
    name: str,
    provider: str,
    model: str,
    dataset_id: Optional[str] = None,
    selected_configurations: Optional[List[str]] = None,
    execution_profile: str = "economical_pilot",
    repetitions: int = 1,
    confirm_free_tier_or_authorized: bool = False,
    confirm_data_sharing: bool = False,
) -> Dict[str, Any]:
    """Executes an explicitly authorized Live LLM benchmark experiment subject to request budgets (Phase 9)."""
    return tool_run_live_llm_benchmark(
        name, provider, model, dataset_id, selected_configurations, execution_profile,
        repetitions, confirm_free_tier_or_authorized, confirm_data_sharing,
    )


@mcp_server.tool()
def get_live_llm_experiment_results(experiment_id: str) -> Dict[str, Any]:
    """Returns Live LLM summary metrics and case-by-case comparison details (Phase 9)."""
    return tool_get_live_llm_experiment_results(experiment_id)


@mcp_server.tool()
def resume_live_llm_experiment(experiment_id: str) -> Dict[str, Any]:
    """Resumes an interrupted or quota-paused Live LLM experiment preserving completed cases (Phase 9)."""
    return tool_resume_live_llm_experiment(experiment_id)


@mcp_server.tool()
async def execute_workflow_stage(
    request_id: str, run_id: str, stage_key: str, worker_owner: str, stage_attempt: int
) -> Dict[str, Any]:
    """Executes a Phase 1–8 autonomous workflow stage over genuine MCP protocol (Phase 10)."""
    return await tool_execute_workflow_stage_mcp(
        request_id, run_id, stage_key, worker_owner=worker_owner, stage_attempt=stage_attempt
    )


def _register_stage_mcp_tool(tool_name: str, fixed_stage_key: str, doc_text: str) -> None:
    async def _stage_tool(request_id: str, run_id: str, worker_owner: str, stage_attempt: int) -> Dict[str, Any]:
        return await tool_execute_workflow_stage_mcp(
            request_id, run_id, fixed_stage_key, worker_owner=worker_owner, stage_attempt=stage_attempt
        )

    _stage_tool.__name__ = tool_name
    _stage_tool.__doc__ = doc_text
    mcp_server.tool()(_stage_tool)


for _sk in (
    "plan_strategy",
    "retrieve_literature",
    "screen_literature",
    "retrieve_documents",
    "extract_evidence",
    "build_evidence_graph",
    "synthesize_literature",
    "retrieve_counterevidence",
    "verify_claims",
    "assess_gaps",
    "generate_report",
):
    _register_stage_mcp_tool(
        f"workflow_{_sk}",
        _sk,
        f"Executes persistent Phase 10 workflow stage '{_sk}' via MCP protocol.",
    )


if __name__ == "__main__":
    # Protect stdio JSON-RPC frames from diagnostic log lines on stdout
    from backend.app.core.logging import switch_logging_to_stderr
    from backend.app.services.persistence.database import init_db

    switch_logging_to_stderr()
    init_db()
    mcp_server.run()

