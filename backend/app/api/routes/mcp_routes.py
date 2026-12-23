"""FastAPI routes exposing MCP tool definitions and server metadata."""

from fastapi import APIRouter
from backend.app.services.mcp.server import mcp_server

router = APIRouter(prefix="/api/mcp", tags=["Model Context Protocol (MCP)"])


def _live_server_tools_map() -> dict:
    try:
        return {t.name: t for t in mcp_server._tool_manager.list_tools()}
    except Exception:
        return {}


def _build_static_catalog():
    return [
            {
                "name": "search_openalex",
                "description": "Searches OpenAlex works index (250M+ scientific publications)",
                "parameters": {
                    "query": "string (required)",
                    "start_year": "integer (optional)",
                    "end_year": "integer (optional)",
                    "limit": "integer (optional, default 15)",
                },
            },
            {
                "name": "search_semantic_scholar",
                "description": "Searches Semantic Scholar academic graph with citation metadata",
                "parameters": {
                    "query": "string (required)",
                    "start_year": "integer (optional)",
                    "end_year": "integer (optional)",
                    "limit": "integer (optional, default 15)",
                },
            },
            {
                "name": "search_crossref",
                "description": "Searches Crossref registry for published DOI works",
                "parameters": {
                    "query": "string (required)",
                    "start_year": "integer (optional)",
                    "end_year": "integer (optional)",
                    "limit": "integer (optional, default 15)",
                },
            },
            {
                "name": "search_arxiv",
                "description": "Searches arXiv preprint repository with category metadata",
                "parameters": {
                    "query": "string (required)",
                    "start_year": "integer (optional)",
                    "end_year": "integer (optional)",
                    "limit": "integer (optional, default 15)",
                },
            },
            {
                "name": "retrieve_paper_by_doi",
                "description": "Resolves exact paper metadata for a specific DOI",
                "parameters": {
                    "doi": "string (required)",
                    "provider": "string (optional: crossref, openalex, semantic_scholar)",
                },
            },
            {
                "name": "generate_academic_search_strategy",
                "description": "Decomposes a research request into concepts, keywords, and database queries",
                "parameters": {
                    "topic": "string (required)",
                    "objective": "string (required)",
                    "domain": "string (required)",
                    "research_questions": "list of strings (required)",
                    "preferred_databases": "list of strings (optional)",
                },
            },
            {
                "name": "screen_research_paper",
                "description": "Evaluates paper eligibility against research scope and criteria (Phase 2)",
                "parameters": {
                    "title": "string (required)",
                    "abstract": "string (required)",
                    "topic": "string (required)",
                    "objective": "string (required)",
                    "start_year": "integer (required)",
                    "end_year": "integer (required)",
                    "publication_year": "integer (optional)",
                },
            },
            {
                "name": "extract_paper_evidence",
                "description": "Extracts structured research objectives, methodologies, datasets, findings, and limitations (Phase 2)",
                "parameters": {
                    "paper_id": "string (required)",
                    "title": "string (required)",
                    "abstract": "string (optional)",
                    "raw_text": "string (optional)",
                },
            },
            {
                "name": "build_evidence_graph",
                "description": "Constructs knowledge graph for a research request from Phase 2 evidence (Phase 3)",
                "parameters": {
                    "request_id": "string (required)",
                },
            },
            {
                "name": "synchronize_evidence_graph",
                "description": "Idempotently synchronizes newly extracted evidence into the graph (Phase 3)",
                "parameters": {
                    "request_id": "string (required)",
                },
            },
            {
                "name": "get_graph_statistics",
                "description": "Retrieves real-time counts and verification stats of the evidence graph (Phase 3)",
                "parameters": {
                    "request_id": "string (required)",
                },
            },
            {
                "name": "query_papers_by_method",
                "description": "Finds all papers utilizing a particular methodology (Phase 3)",
                "parameters": {
                    "request_id": "string (required)",
                    "method_name": "string (required)",
                },
            },
            {
                "name": "query_papers_by_dataset",
                "description": "Finds all papers evaluated on a benchmark dataset (Phase 3)",
                "parameters": {
                    "request_id": "string (required)",
                    "dataset_name": "string (required)",
                },
            },
            {
                "name": "query_papers_by_model",
                "description": "Finds all papers using a specific model architecture (Phase 3)",
                "parameters": {
                    "request_id": "string (required)",
                    "model_name": "string (required)",
                },
            },
            {
                "name": "get_paper_evidence_graph",
                "description": "Retrieves the connected neighborhood for a research paper (Phase 3)",
                "parameters": {
                    "paper_id": "string (required)",
                },
            },
            {
                "name": "get_claim_evidence",
                "description": "Retrieves exact evidence passages supporting a claim (Phase 3)",
                "parameters": {
                    "claim_id": "string (required)",
                },
            },
            {
                "name": "get_evidence_provenance",
                "description": "Retrieves full provenance chain for a claim (Phase 3)",
                "parameters": {
                    "claim_id": "string (required)",
                },
            },
            {
                "name": "get_graph_validation_report",
                "description": "Audits graph integrity and provenance consistency (Phase 3)",
                "parameters": {
                    "request_id": "string (required)",
                },
            },
            {
                "name": "find_shared_methods",
                "description": "Identifies methods used by both papers (Phase 3)",
                "parameters": {
                    "paper_id_a": "string (required)",
                    "paper_id_b": "string (required)",
                },
            },
            {
                "name": "find_shared_datasets",
                "description": "Identifies datasets evaluated in both papers (Phase 3)",
                "parameters": {
                    "paper_id_a": "string (required)",
                    "paper_id_b": "string (required)",
                },
            },
            {
                "name": "generate_literature_synthesis",
                "description": "Executes a full literature synthesis run producing themes, patterns, and candidate gaps (Phase 4)",
                "parameters": {
                    "request_id": "string (required)",
                    "selected_paper_ids": "array of strings (optional)",
                },
            },
            {
                "name": "get_literature_synthesis",
                "description": "Retrieves structured narrative literature synthesis and section overviews (Phase 4)",
                "parameters": {
                    "request_id": "string (required)",
                    "run_id": "string (optional)",
                },
            },
            {
                "name": "get_paper_comparison_matrix",
                "description": "Extracts a multidimensional comparison matrix across screened papers (Phase 4)",
                "parameters": {
                    "request_id": "string (required)",
                    "method": "string (optional)",
                    "dataset": "string (optional)",
                    "model": "string (optional)",
                    "year": "integer (optional)",
                },
            },
            {
                "name": "identify_research_themes",
                "description": "Identifies recurring methodological, empirical, and theoretical research themes (Phase 4)",
                "parameters": {
                    "request_id": "string (required)",
                },
            },
            {
                "name": "analyze_methodology_trends",
                "description": "Analyzes methodology frequencies and algorithmic combinations across literature (Phase 4)",
                "parameters": {
                    "request_id": "string (required)",
                },
            },
            {
                "name": "analyze_dataset_trends",
                "description": "Analyzes benchmark dataset usage and method-dataset cross-tabulations (Phase 4)",
                "parameters": {
                    "request_id": "string (required)",
                },
            },
            {
                "name": "analyze_research_trends",
                "description": "Analyzes empirical patterns across methods, datasets, models, metrics, and years (Phase 4)",
                "parameters": {
                    "request_id": "string (required)",
                },
            },
            {
                "name": "generate_candidate_research_gaps",
                "description": "Generates evidence-backed candidate research gaps across 10 gap categories (Phase 4)",
                "parameters": {
                    "request_id": "string (required)",
                    "synthesis_run_id": "string (optional)",
                },
            },
            {
                "name": "get_candidate_gap_details",
                "description": "Retrieves full candidate research gap description, rationale, assumptions, and validation queries (Phase 4)",
                "parameters": {
                    "gap_id": "string (required)",
                },
            },
            {
                "name": "get_candidate_gap_evidence",
                "description": "Retrieves verbatim evidence passages and grounding links backing a candidate gap (Phase 4)",
                "parameters": {
                    "gap_id": "string (required)",
                },
            },
            {
                "name": "update_candidate_gap_review",
                "description": "Records human review decisions (accept, reject, request_evidence, edit) on a candidate gap (Phase 4)",
                "parameters": {
                    "gap_id": "string (required)",
                    "action": "string (required: accept, reject, request_evidence, edit)",
                    "reviewer": "string (optional, default 'agent')",
                    "comment": "string (optional)",
                    "revised_title": "string (optional)",
                    "revised_description": "string (optional)",
                },
            },
            {
                "name": "get_synthesis_history",
                "description": "Retrieves previous synthesis runs and configuration snapshots for reproducibility (Phase 4)",
                "parameters": {
                    "request_id": "string (required)",
                },
            },
            {
                "name": "generate_counterevidence_queries",
                "description": "Decomposes a candidate gap into empirical claims and generates multi-perspective counterevidence queries (Phase 5)",
                "parameters": {
                    "gap_id": "string (required)",
                },
            },
            {
                "name": "search_counterevidence",
                "description": "Runs autonomous counterevidence retrieval, relevance classification, and profile generation for a gap (Phase 5)",
                "parameters": {
                    "gap_id": "string (required)",
                    "request_id": "string (required)",
                    "databases": "array of strings (optional)",
                    "max_results": "integer (optional, default 10)",
                },
            },
            {
                "name": "get_counterevidence_search_status",
                "description": "Retrieves the status, metrics, and error logs of a counterevidence search execution (Phase 5)",
                "parameters": {
                    "run_id": "string (required)",
                },
            },
            {
                "name": "get_counterevidence_publications",
                "description": "Retrieves publications discovered through counterevidence queries targeting a candidate gap (Phase 5)",
                "parameters": {
                    "gap_id": "string (required)",
                },
            },
            {
                "name": "assess_counterevidence_relevance",
                "description": "Assesses whether an individual paper directly, partially, or weakly challenges a candidate gap (Phase 5)",
                "parameters": {
                    "gap_id": "string (required)",
                    "paper_id": "string (required)",
                },
            },
            {
                "name": "extract_counterevidence_evidence",
                "description": "Retrieves inspectable verbatim source passages and page numbers supporting counterevidence claims (Phase 5)",
                "parameters": {
                    "gap_id": "string (required)",
                },
            },
            {
                "name": "get_counterevidence_profile",
                "description": "Retrieves the aggregated counterevidence impact assessment profile for a candidate gap (Phase 5)",
                "parameters": {
                    "gap_id": "string (required)",
                },
            },
            {
                "name": "decompose_research_gap_into_claims",
                "description": "Decomposes a candidate research gap into atomic, independently verifiable claims (Phase 6)",
                "parameters": {
                    "gap_id": "string (required)",
                },
            },
            {
                "name": "retrieve_claim_evidence_from_graph",
                "description": "Retrieves evidence candidates for an atomic claim via bounded Phase 3 evidence graph traversal (Phase 6)",
                "parameters": {
                    "claim_id": "string (required)",
                    "max_depth": "integer (optional, default 2)",
                },
            },
            {
                "name": "get_claim_evidence_relationships",
                "description": "Retrieves persisted evidence relationships, source levels, and verbatim passages for a claim (Phase 6)",
                "parameters": {
                    "claim_id": "string (required)",
                    "classification": "string (optional)",
                },
            },
            {
                "name": "classify_claim_evidence",
                "description": "Classifies retrieved evidence items against an atomic claim with transparent strength tiers (Phase 6)",
                "parameters": {
                    "claim_id": "string (required)",
                    "max_depth": "integer (optional, default 2)",
                },
            },
            {
                "name": "identify_claim_contradictions",
                "description": "Detects cross-paper contradictions and methodological/dataset context differences for a claim (Phase 6)",
                "parameters": {
                    "claim_id": "string (required)",
                },
            },
            {
                "name": "compare_cross_paper_findings",
                "description": "Compares methodologies, datasets, metrics, and findings across papers relevant to a claim (Phase 6)",
                "parameters": {
                    "claim_id": "string (required)",
                },
            },
            {
                "name": "verify_research_claim",
                "description": "Executes full evidence-graph claim verification for an atomic claim and stores its verdict (Phase 6)",
                "parameters": {
                    "claim_id": "string (required)",
                    "max_depth": "integer (optional, default 2)",
                },
            },
            {
                "name": "get_claim_verification_status",
                "description": "Retrieves current claim verification outcome, strength, evidence level, and human review status (Phase 6)",
                "parameters": {
                    "claim_id": "string (required)",
                },
            },
            {
                "name": "get_claim_verification_report",
                "description": "Retrieves the aggregated claim verification report for a candidate research gap (Phase 6)",
                "parameters": {
                    "gap_id": "string (required)",
                },
            },
            {
                "name": "assess_literature_coverage",
                "description": "Evaluates 8-dimension literature coverage completeness and confidence (Phase 7)",
                "parameters": {
                    "request_id": "string (required)",
                    "gap_id": "string (optional)",
                },
            },
            {
                "name": "evaluate_database_coverage",
                "description": "Evaluates academic database breadth and provider failure impacts (Phase 7)",
                "parameters": {
                    "request_id": "string (required)",
                    "gap_id": "string (optional)",
                },
            },
            {
                "name": "evaluate_search_query_coverage",
                "description": "Evaluates keyword diversity, synonym expansion, and query angle breadth (Phase 7)",
                "parameters": {
                    "request_id": "string (required)",
                    "gap_id": "string (optional)",
                },
            },
            {
                "name": "evaluate_temporal_coverage",
                "description": "Evaluates publication timeframe coverage vs search currency (Phase 7)",
                "parameters": {
                    "request_id": "string (required)",
                    "gap_id": "string (optional)",
                },
            },
            {
                "name": "evaluate_methodological_coverage",
                "description": "Evaluates diversity of competing methodologies and models (Phase 7)",
                "parameters": {
                    "request_id": "string (required)",
                    "gap_id": "string (optional)",
                },
            },
            {
                "name": "evaluate_claim_coverage",
                "description": "Evaluates Phase 6 claim verification completeness per gap or request (Phase 7)",
                "parameters": {
                    "request_id": "string (required)",
                    "gap_id": "string (optional)",
                },
            },
            {
                "name": "assess_candidate_research_gap",
                "description": "Runs full coverage-aware assessment, residual gap refinement & direction generation (Phase 7)",
                "parameters": {
                    "gap_id": "string (required)",
                },
            },
            {
                "name": "identify_residual_research_gap",
                "description": "Identifies addressed vs unexplored components and produces a refined residual gap (Phase 7)",
                "parameters": {
                    "gap_id": "string (required)",
                },
            },
            {
                "name": "classify_research_gap",
                "description": "Evaluates and returns the decision-gated 6-category final gap classification (Phase 7)",
                "parameters": {
                    "gap_id": "string (required)",
                },
            },
            {
                "name": "score_research_gap_dimensions",
                "description": "Returns transparent 0-100 multidimensional assessment scores with calculation rules (Phase 7)",
                "parameters": {
                    "gap_id": "string (required)",
                },
            },
            {
                "name": "rank_research_opportunities",
                "description": "Generates prioritized research opportunity rankings with explanations (Phase 7)",
                "parameters": {
                    "request_id": "string (required)",
                    "sort_by": "string (optional)",
                },
            },
            {
                "name": "generate_research_direction",
                "description": "Generates evidence-grounded actionable research directions for a candidate gap (Phase 7)",
                "parameters": {
                    "gap_id": "string (required)",
                },
            },
            {
                "name": "get_gap_assessment_report",
                "description": "Retrieves full current Phase 7 coverage, residual gap, dimensions & classification report (Phase 7)",
                "parameters": {
                    "gap_id": "string (required)",
                },
            },
            {
                "name": "prepare_research_report_context",
                "description": "Prepares normalized Phases 1–7 context prior to report authoring (Phase 8)",
                "parameters": {"request_id": "string (required)"},
            },
            {
                "name": "validate_report_prerequisites",
                "description": "Audits Phases 1–7 data readiness and warnings for a research project (Phase 8)",
                "parameters": {"request_id": "string (required)"},
            },
            {
                "name": "generate_research_report_outline",
                "description": "Creates a versioned report draft and editable outline mapped to evidence availability (Phase 8)",
                "parameters": {
                    "request_id": "string (required)",
                    "report_scope": "string (optional)",
                    "report_depth": "string (optional)",
                    "citation_style": "string (optional)",
                    "title": "string (optional)",
                },
            },
            {
                "name": "review_research_report_outline",
                "description": "Updates and optionally approves a report outline before full section writing (Phase 8)",
                "parameters": {
                    "report_id": "string (required)",
                    "sections_spec": "array of objects (required)",
                    "approve": "boolean (optional)",
                    "approved_by": "string (optional)",
                },
            },
            {
                "name": "generate_research_report_section",
                "description": "Generates one evidence-grounded academic report section cleanly (Phase 8)",
                "parameters": {
                    "report_id": "string (required)",
                    "section_key": "string (required)",
                    "use_llm": "boolean (optional)",
                },
            },
            {
                "name": "generate_complete_research_report",
                "description": "Generates all sections, citations, provenance links, and quality checks for a report (Phase 8)",
                "parameters": {
                    "report_id": "string (required)",
                    "use_llm": "boolean (optional)",
                },
            },
            {
                "name": "regenerate_research_report_section",
                "description": "Regenerates a specific report section preserving previous revisions (Phase 8)",
                "parameters": {
                    "report_id": "string (required)",
                    "section_key": "string (required)",
                    "use_llm": "boolean (optional)",
                },
            },
            {
                "name": "validate_report_citations",
                "description": "Validates in-text citations, unresolved markers, and bibliography correspondence (Phase 8)",
                "parameters": {"report_id": "string (required)"},
            },
            {
                "name": "validate_report_evidence_grounding",
                "description": "Validates claim-to-evidence grounding, counterevidence integration, and provenance (Phase 8)",
                "parameters": {"report_id": "string (required)"},
            },
            {
                "name": "validate_report_references",
                "description": "Checks completeness of bibliography metadata and uncited reference entries (Phase 8)",
                "parameters": {"report_id": "string (required)"},
            },
            {
                "name": "assess_report_quality",
                "description": "Executes all 12 transparent academic quality dimensions and mandatory finalization gates (Phase 8)",
                "parameters": {"report_id": "string (required)"},
            },
            {
                "name": "get_report_generation_status",
                "description": "Returns real backend report status, stage, staleness, and section states (Phase 8)",
                "parameters": {"report_id": "string (required)"},
            },
            {
                "name": "get_research_report",
                "description": "Retrieves full structured Phase 8 report sections, citations & validation summary (Phase 8)",
                "parameters": {"report_id": "string (required)"},
            },
            {
                "name": "get_research_report_history",
                "description": "Lists all historical and current report versions for a research project (Phase 8)",
                "parameters": {"request_id": "string (required)"},
            },
            {
                "name": "finalize_research_report",
                "description": "Finalizes a report strictly after passing citation, grounding & staleness gates (Phase 8)",
                "parameters": {
                    "report_id": "string (required)",
                    "reviewer_id": "string (optional)",
                    "comment": "string (optional)",
                },
            },
            {
                "name": "export_research_report",
                "description": "Renders & stores an exported report in pdf, docx, markdown, or html format (Phase 8)",
                "parameters": {
                    "report_id": "string (required)",
                    "export_format": "string (optional: pdf, docx, markdown, html)",
                    "citation_style": "string (optional)",
                },
            },
            {
                "name": "get_report_export_status",
                "description": "Retrieves export job status, SHA-256 hash, size, and safe download URL (Phase 8)",
                "parameters": {"export_id": "string (required)"},
            },
            {
                "name": "create_benchmark_dataset",
                "description": "Registers a new frozen benchmark dataset for reproducible Phase 9 evaluation",
                "parameters": {"name": "string (required)", "domain": "string (required)", "research_topic": "string (required)"},
            },
            {
                "name": "validate_benchmark_dataset",
                "description": "Validates benchmark dataset schema, frozen status, and annotations (Phase 9)",
                "parameters": {"dataset_id": "string (required)"},
            },
            {
                "name": "create_experiment",
                "description": "Creates a reproducible evaluation experiment configuration (Phase 9)",
                "parameters": {"name": "string (required)", "experiment_type": "string (optional)", "dataset_id": "string (optional)"},
            },
            {
                "name": "run_benchmark_experiment",
                "description": "Executes configured benchmark experiment, baselines, ablations & statistics (Phase 9)",
                "parameters": {"experiment_id": "string (required)"},
            },
            {
                "name": "run_baseline_evaluation",
                "description": "Executes full comparative benchmark against Baselines B, C, and D (Phase 9)",
                "parameters": {"dataset_id": "string (optional)"},
            },
            {
                "name": "run_ablation_study",
                "description": "Executes controlled component ablation studies isolating CE, Verification, Coverage & Graph (Phase 9)",
                "parameters": {"dataset_id": "string (optional)"},
            },
            {
                "name": "evaluate_literature_discovery",
                "description": "Evaluates Phase 1 discovery coverage & citation metrics over a benchmark corpus (Phase 9)",
                "parameters": {"dataset_id": "string (optional)"},
            },
            {
                "name": "evaluate_evidence_extraction",
                "description": "Evaluates Phase 2 extraction & full-text passage grounding over a benchmark corpus (Phase 9)",
                "parameters": {"dataset_id": "string (optional)"},
            },
            {
                "name": "evaluate_evidence_graph",
                "description": "Evaluates Phase 3 graph connectivity & provenance grounding metrics (Phase 9)",
                "parameters": {"dataset_id": "string (optional)"},
            },
            {
                "name": "evaluate_counterevidence_retrieval",
                "description": "Evaluates Phase 5 counterevidence precision, recall & omission safety (Phase 9)",
                "parameters": {"dataset_id": "string (optional)"},
            },
            {
                "name": "evaluate_claim_verification",
                "description": "Evaluates Phase 6 atomic claim verification accuracy & traceability (Phase 9)",
                "parameters": {"dataset_id": "string (optional)"},
            },
            {
                "name": "evaluate_research_gap_assessment",
                "description": "Evaluates Phase 7 gap accuracy, Macro-F1, False Gap Rate, nDCG & ECE calibration (Phase 9)",
                "parameters": {"dataset_id": "string (optional)"},
            },
            {
                "name": "evaluate_research_report",
                "description": "Evaluates Phase 8 report grounding rate, citation precision & unsupported claim rate (Phase 9)",
                "parameters": {"dataset_id": "string (optional)"},
            },
            {
                "name": "compare_experiments",
                "description": "Compares stored EvaluationResult metrics across multiple experiments (Phase 9)",
                "parameters": {"experiment_ids": "array of strings (required)"},
            },
            {
                "name": "perform_statistical_analysis",
                "description": "Runs descriptive bootstrap CIs, Cohen's d & paired permutation test via NumPy (Phase 9)",
                "parameters": {"values_a": "array of floats (required)", "values_b": "array of floats (required)"},
            },
            {
                "name": "benchmark_mcp_orchestration",
                "description": "Benchmarks FastMCP catalog discovery, serialization latency overhead & error recovery (Phase 9)",
                "parameters": {},
            },
            {
                "name": "get_experiment_status",
                "description": "Returns real execution stage, status, runs count & limitations of an experiment (Phase 9)",
                "parameters": {"experiment_id": "string (required)"},
            },
            {
                "name": "get_experiment_results",
                "description": "Returns complete Phase 9 evaluation metrics, statistical comparisons & calibration bins",
                "parameters": {"experiment_id": "string (required)"},
            },
        ]


@router.get("/tools")
def list_mcp_tools():
    """Returns live-discovered MCP server tools merged with curated parameter documentation."""
    catalog = _build_static_catalog()
    live_map = _live_server_tools_map()
    by_name = {}
    for entry in catalog:
        tname = entry["name"]
        enriched = dict(entry)
        live_obj = live_map.get(tname)
        enriched["registered_live"] = live_obj is not None
        if live_obj is not None and getattr(live_obj, "parameters", None):
            enriched["inputSchema"] = live_obj.parameters
        by_name[tname] = enriched

    for tname, live_obj in live_map.items():
        if tname not in by_name:
            props = (getattr(live_obj, "parameters", None) or {}).get("properties", {})
            by_name[tname] = {
                "name": tname,
                "description": (getattr(live_obj, "description", "") or "").strip(),
                "parameters": {k: v.get("type", "any") for k, v in props.items()},
                "inputSchema": getattr(live_obj, "parameters", None) or {},
                "registered_live": True,
            }

    tools_list = list(by_name.values())
    return {
        "mcp_server": "academic-literature-review-mcp",
        "protocol_version": "2024-11-05",
        "tool_count": len(tools_list),
        "live_registered_count": len(live_map),
        "tools": tools_list,
    }

