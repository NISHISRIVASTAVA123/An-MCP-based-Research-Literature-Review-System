# MCP-Based Multi-Agent Framework for Autonomous Scientific Literature Review & Research Gap Assessment

> **Academic Capstone Research Project** | B.Tech Computer Science (Team of 3)  
> **12-Week Roadmap Target**: Autonomous Evidence Graph & Counterevidence Gap Verification System  
> **Current Status**: **Phases 1 through 9 Complete (All 9 Phases Delivered — Retrieval, Screening, Evidence Extraction, Knowledge Graph, Synthesis, Counterevidence, Claim Verification, Coverage-Aware Gap Assessment, Traceable Report Export, & Experimental Benchmarking / Ablations)**

#### Phase 5: Explicit Counterevidence Retrieval (7 Tools)
33. `generate_counterevidence_queries`
34. `search_counterevidence`
35. `get_counterevidence_search_status`
36. `get_counterevidence_publications`
37. `assess_counterevidence_relevance`
38. `extract_counterevidence_evidence`
39. `get_counterevidence_profile`

#### Phase 6: Evidence-Graph-Based Claim Verification (9 Tools)
40. `decompose_research_gap_into_claims`: Break candidate gaps into atomic, independently verifiable claims.
41. `retrieve_claim_evidence_from_graph`: Bounded traversal over the Phase 3 Evidence Graph & Phase 5 counterevidence.
42. `get_claim_evidence_relationships`: Retrieve mapped evidence relationships, source levels, and verbatim passages.
43. `classify_claim_evidence`: Classify support/contradiction/qualifying/insufficient evidence with strength tiers.
44. `identify_claim_contradictions`: Identify pairwise contradictions and dataset/methodological context differences.
45. `compare_cross_paper_findings`: Side-by-side comparison matrix across papers relevant to a claim.
46. `verify_research_claim`: Verify an atomic claim and store historical verdict assessment.
47. `get_claim_verification_status`: Inspect current verification outcome, strength, level, and review state.
48. `get_claim_verification_report`: Retrieve the gap-level claim verification summary report.

---

## 1. Research Overview & Hypothesis

This application investigates the following central research hypothesis:

> *"Does an integrated framework combining explicit counterevidence retrieval, evidence-graph-based claim verification, and coverage-aware research-gap classification reduce the false research-gap rate compared with conventional LLM-based and existing agentic literature-review approaches?"*

### 12-Week Roadmap Status

| Phase | Milestone Description | Status |
|---|---|---|
| **Phase 1** | **Research input, search strategy & academic literature retrieval** | 🟢 **COMPLETED** |
| **Phase 2** | **Paper screening and structured evidence extraction** | 🟢 **COMPLETED** |
| **Phase 3** | **Structured evidence database & evidence graph construction** | 🟢 **COMPLETED** |
| **Phase 4** | **Literature synthesis & baseline candidate research-gap generation** | 🟢 **COMPLETED** |
| **Phase 5** | **Explicit counterevidence retrieval & evidence traceability** | 🟢 **COMPLETED** |
| **Phase 6** | **Evidence-graph-based claim verification & contradiction analysis** | 🟢 **COMPLETED** |
| **Phase 7** | **Coverage-aware gap assessment, residual refinement & opportunity ranking** | 🟢 **COMPLETED** |
| **Phase 8** | **Comprehensive evidence-traceable report generation & PDF/DOCX/MD/HTML export** | 🟢 **COMPLETED** |
| **Phase 9** | **Experimental evaluation, ablations, MCP overhead & benchmark comparisons** | 🟢 **COMPLETED** |

#### Phase 5: Explicit Counterevidence Retrieval (7 Tools)
33. `generate_counterevidence_queries`
34. `search_counterevidence`
35. `get_counterevidence_search_status`
36. `get_counterevidence_publications`
37. `assess_counterevidence_relevance`
38. `extract_counterevidence_evidence`
39. `get_counterevidence_profile`

#### Phase 6: Evidence-Graph-Based Claim Verification (9 Tools)
40. `decompose_research_gap_into_claims`: Break candidate gaps into atomic, independently verifiable claims.
41. `retrieve_claim_evidence_from_graph`: Bounded traversal over the Phase 3 Evidence Graph & Phase 5 counterevidence.
42. `get_claim_evidence_relationships`: Retrieve mapped evidence relationships, source levels, and verbatim passages.
43. `classify_claim_evidence`: Classify support/contradiction/qualifying/insufficient evidence with strength tiers.
44. `identify_claim_contradictions`: Identify pairwise contradictions and dataset/methodological context differences.
45. `compare_cross_paper_findings`: Side-by-side comparison matrix across papers relevant to a claim.
46. `verify_research_claim`: Verify an atomic claim and store historical verdict assessment.
47. `get_claim_verification_status`: Inspect current verification outcome, strength, level, and review state.
48. `get_claim_verification_report`: Retrieve the gap-level claim verification summary report.

---

## 2. Features Delivered Across Phases

### Phase 1: Literature Retrieval & Corpus Management
- **Research Input Interface**: Academic request form accepting topic, objective, dynamic research questions, scientific domain, publication timeframe, citation format, inclusion/exclusion criteria, and database targets with full validation.
- **Academic Strategy Generator**: Deterministic concept extraction, academic keyword expansion, synonym decomposition, and database-specific query builder (OpenAlex, Semantic Scholar, Crossref, arXiv).
- **Independent Academic Adapters**: OpenAlex Works API, Semantic Scholar Graph API, Crossref Works API, arXiv Preprints API.
- **Hierarchical Deduplication**: Multi-tier duplicate detection (exact DOI -> normalized title + publication year +/- 1 year tolerance) with provenance merging.
- **Relational Persistence**: SQLite database initialized with SQLAlchemy 2.0 ORM.

### Phase 2: Paper Screening & Evidence Extraction
- **Automated Multi-Stage Paper Screening**: 7-dimension criteria evaluator testing domain scope, timeframe, publication venue/type, methodology relevance, and empirical outcome presence.
- **Non-Destructive Human Overrides**: Complete audit trail preserving automated decisions, reviewer notes, and timestamps.
- **Legal Open-Access & arXiv Full-Text Retrieval**: Automated PDF fetching with magic-byte validation, cryptographic SHA-256 integrity, and user manual PDF upload support.
- **PyMuPDF Scientific Section Parsing**: Robust layout parser segmenting Abstract, Intro, Methodology, Experiments, Results, Discussion, Limitations, and isolating References.
- **Structured Evidence Extraction (Zero-Fabrication Principle)**: Granular extraction of objectives, methodology, datasets, evaluation metrics, findings, limitations, and epistemic uncertainties.
- **Verifiable Passage Tracking**: Source anchoring mapping every extracted scientific claim to a verbatim text passage, page number, and section heading with researcher verification workflow.
- **Model Context Protocol (MCP) Tools**: Native `screen_research_paper` and `extract_paper_evidence` tools.
- **Interactive UI**: Screening dashboard with real-time KPI metrics, criteria inspection, PDF upload, override controls, and tabbed evidence explorer.

### Phase 3: Evidence Database & Evidence Graph Construction
- **Semantic Graph Data Model**: 14 strictly typed node entities (`PAPER`, `AUTHOR`, `RESEARCH_QUESTION`, `RESEARCH_OBJECTIVE`, `METHOD`, `MODEL`, `DATASET`, `METRIC`, `FINDING`, `CLAIM`, `LIMITATION`, `FUTURE_DIRECTION`, `EVIDENCE_PASSAGE`, `RESEARCH_REQUEST`) and typed directional relationships (`AUTHORED_BY`, `USES_METHOD`, `USES_MODEL`, `EVALUATED_ON`, `REPORTS_FINDING`, `REPORTS_LIMITATION`, `SUPPORTS`, `ADDRESSES_QUESTION`, etc.).
- **Hybrid Relational Graph Storage**: Indexed SQL tables (`graph_nodes`, `graph_edges`) delivering ACID compliance, sub-millisecond graph queries, and zero-daemon deployment portability.
- **Conservative Entity Normalization**: Normalization engine with curated domain dictionaries (Methods, Models, Metrics, Datasets), space/hyphen/case-insensitive matching, and human override registry.
- **Idempotent 14-Step Graph Construction Pipeline**: Pipeline that strictly enforces Phase 2 screening gatekeeping (omitting excluded papers), creates cross-paper shared entities, and establishes bidirectional `SUPPORTS` grounding between claims/findings and verbatim evidence passages.
- **Graph Integrity Validation Service**: Automated audits reporting Claim-to-Evidence Grounding Rate, orphan nodes, and unverified aliases with structured `PASS`/`WARNING`/`FAIL` metrics.
- **14 Predefined Safe Queries & Provenance Tracing**: Complete API and service queries including multi-paper claim consensus, solitary claims, cross-paper dataset evaluations, and end-to-end claim provenance traversal (`Claim -> Evidence Passage -> Paper -> Section -> Page`).
- **Interactive SVG Visual Graph Interface**: React 19 visual canvas with force-directed physics, zoom/pan controls, dynamic node-type color coding, connected-component clustering, node inspection drawer, live claim provenance modal, and graph build trigger modal.
- **12 Phase 3 Model Context Protocol (MCP) Tools**: Total 20 autonomous tools exposed to agentic frameworks (Claude Desktop, Antigravity, LLM agents).

### Phase 4: Literature Synthesis & Baseline Candidate Research-Gap Generation
- **Dynamic Paper Comparison Matrix**: 13-dimensional comparative synthesis table across eligible papers with "Not reported" defaults and instant export to JSON, CSV, and GitHub Markdown.
- **Recurring Research Theme Identification**: Automated clustering of methodological frameworks, empirical benchmark testbeds, and author-reported limitation themes with explicit sample size denominators.
- **Quantified Pattern & Trend Analysis**: Frequencies and distributions for methodologies, models, datasets, evaluation metrics, and publication year trajectories with statistical honesty.
- **Publication-Ready Academic Narrative Synthesis**: Structured 9-section synthesis covering executive summary, methodology landscape, benchmark datasets, evaluation metrics, convergent findings, contextual divergence, limitations, future work, and scope boundaries.
- **Evidence-Grounded Candidate Gap Generation**: Formulates candidate research gaps across 10 academic gap categories (`empirical_gap`, `methodological_gap`, `generalisation_gap`, `evaluation_gap`, etc.) with preliminary confidence scoring (0.60–0.88).
- **Strict Zero-Fabrication & Reference Validation**: Validates all referenced paper and passage IDs against SQLite database before persistence; strictly connects every gap to source literature via `GapEvidenceLink`.
- **Phase 5 Forward-Compatible Validation Queries**: Automated counterevidence query formulations designed for downstream refutation retrieval.
- **Human Review Workspace**: Full review lifecycle (accept, reject, edit, request evidence) with an immutable audit log (`HumanReviewRecord`) and slide-over gap detail drawer.
- **12 New Phase 4 Model Context Protocol (MCP) Tools**: Expands multi-agent tool suite to 32 tools total.

#### Phase 5: Explicit Counterevidence Retrieval (7 Tools)
33. `generate_counterevidence_queries`
34. `search_counterevidence`
35. `get_counterevidence_search_status`
36. `get_counterevidence_publications`
37. `assess_counterevidence_relevance`
38. `extract_counterevidence_evidence`
39. `get_counterevidence_profile`

#### Phase 6: Evidence-Graph-Based Claim Verification (9 Tools)
40. `decompose_research_gap_into_claims`: Break candidate gaps into atomic, independently verifiable claims.
41. `retrieve_claim_evidence_from_graph`: Bounded traversal over the Phase 3 Evidence Graph & Phase 5 counterevidence.
42. `get_claim_evidence_relationships`: Retrieve mapped evidence relationships, source levels, and verbatim passages.
43. `classify_claim_evidence`: Classify support/contradiction/qualifying/insufficient evidence with strength tiers.
44. `identify_claim_contradictions`: Identify pairwise contradictions and dataset/methodological context differences.
45. `compare_cross_paper_findings`: Side-by-side comparison matrix across papers relevant to a claim.
46. `verify_research_claim`: Verify an atomic claim and store historical verdict assessment.
47. `get_claim_verification_status`: Inspect current verification outcome, strength, level, and review state.
48. `get_claim_verification_report`: Retrieve the gap-level claim verification summary report.

---

## 3. Quick Start & Execution

### Prerequisites
- Python 3.11+ (Python 3.14 verified)
- Node.js 18+ (v24 verified)

### 3.1 Backend Setup & Startup
```powershell
# 1. Navigate to project root
cd "c:\Users\Nishi\Desktop\MCP based  Research Literature review system"

# 2. Start the FastAPI backend
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```
Once started:
- **Interactive API Documentation (Swagger)**: http://127.0.0.1:8000/docs
- **ReDoc API Reference**: http://127.0.0.1:8000/redoc
- **MCP Tools Directory**: http://127.0.0.1:8000/api/mcp/tools
- **Full Application UI** (served directly from backend): http://127.0.0.1:8000/

### 3.2 Frontend Development Server (Optional)
If working on frontend components with hot-module reload:
```powershell
cd frontend
npm run dev
```
Open **http://localhost:5173** (API calls are automatically proxied to port 8000).

#### Phase 5: Explicit Counterevidence Retrieval (7 Tools)
33. `generate_counterevidence_queries`
34. `search_counterevidence`
35. `get_counterevidence_search_status`
36. `get_counterevidence_publications`
37. `assess_counterevidence_relevance`
38. `extract_counterevidence_evidence`
39. `get_counterevidence_profile`

#### Phase 6: Evidence-Graph-Based Claim Verification (9 Tools)
40. `decompose_research_gap_into_claims`: Break candidate gaps into atomic, independently verifiable claims.
41. `retrieve_claim_evidence_from_graph`: Bounded traversal over the Phase 3 Evidence Graph & Phase 5 counterevidence.
42. `get_claim_evidence_relationships`: Retrieve mapped evidence relationships, source levels, and verbatim passages.
43. `classify_claim_evidence`: Classify support/contradiction/qualifying/insufficient evidence with strength tiers.
44. `identify_claim_contradictions`: Identify pairwise contradictions and dataset/methodological context differences.
45. `compare_cross_paper_findings`: Side-by-side comparison matrix across papers relevant to a claim.
46. `verify_research_claim`: Verify an atomic claim and store historical verdict assessment.
47. `get_claim_verification_status`: Inspect current verification outcome, strength, level, and review state.
48. `get_claim_verification_report`: Retrieve the gap-level claim verification summary report.

---

## 4. Running the Tests & Live Verifications

### 4.1 Automated Test Suite
```powershell
backend/env/Scripts/pytest.exe backend/tests/ -q --tb=line
```
*Executes all 114 automated test cases across Phases 1–9 covering research input, query generation, deduplication, mocked academic providers, PDF layout parsing, evidence extraction, entity normalization, graph construction & queries, comparison matrices, theme clustering, pattern analysis, candidate gaps, counterevidence retrieval, atomic claim verification, contradiction analysis, 8-dimension coverage audits, residual gap narrowing, 6-way classification gates, AST-based academic report generation/export, and multi-domain benchmarking, controlled ablations, ECE calibration, MCP overhead telemetry & blinded human Kappa computation.*

### 4.2 Live End-to-End Verification Scripts
```powershell
# Phase 3 Live Graph Verification:
backend/env/Scripts/python.exe backend/scripts/phase3_live_test.py

# Phase 6 Live Claim Verification Demonstration:
backend/env/Scripts/python.exe backend/scripts/phase6_live_test.py

# Phase 7 Live Coverage-Aware Assessment Demonstration:
backend/env/Scripts/python.exe backend/scripts/phase7_live_test.py

# Phase 8 Live Research Report Generation & Export Demonstration:
backend/env/Scripts/python.exe backend/scripts/phase8_live_test.py

# Phase 9 Live Experimental Evaluation, Baselines & Ablation Benchmark:
backend/env/Scripts/python.exe backend/scripts/phase9_live_test.py
```
*Simulates a complete real-world workflow from request creation, paper screening, multi-dimensional evidence extraction, graph construction, comparison matrix generation, theme clustering, trend analysis, narrative review synthesis, candidate gap formulation, counterevidence profiling, atomic claim verification, contradiction analysis, and human review override.*

### 4.3 Frontend Production Build
```powershell
cd frontend
npm run build
```
*Verifies 100% clean TypeScript compilation and bundles production assets into `dist/` in < 3s.*

#### Phase 5: Explicit Counterevidence Retrieval (7 Tools)
33. `generate_counterevidence_queries`
34. `search_counterevidence`
35. `get_counterevidence_search_status`
36. `get_counterevidence_publications`
37. `assess_counterevidence_relevance`
38. `extract_counterevidence_evidence`
39. `get_counterevidence_profile`

#### Phase 6: Evidence-Graph-Based Claim Verification (9 Tools)
40. `decompose_research_gap_into_claims`: Break candidate gaps into atomic, independently verifiable claims.
41. `retrieve_claim_evidence_from_graph`: Bounded traversal over the Phase 3 Evidence Graph & Phase 5 counterevidence.
42. `get_claim_evidence_relationships`: Retrieve mapped evidence relationships, source levels, and verbatim passages.
43. `classify_claim_evidence`: Classify support/contradiction/qualifying/insufficient evidence with strength tiers.
44. `identify_claim_contradictions`: Identify pairwise contradictions and dataset/methodological context differences.
45. `compare_cross_paper_findings`: Side-by-side comparison matrix across papers relevant to a claim.
46. `verify_research_claim`: Verify an atomic claim and store historical verdict assessment.
47. `get_claim_verification_status`: Inspect current verification outcome, strength, level, and review state.
48. `get_claim_verification_report`: Retrieve the gap-level claim verification summary report.

---

## 5. Model Context Protocol (MCP) Integration

The server provides a native Model Context Protocol (MCP) server compatible with Claude Desktop and external LLM agents:

```json
{
  "mcpServers": {
    "academic-literature-reviewer": {
      "command": "python",
      "args": ["-m", "backend.app.services.mcp.server"],
      "env": {
        "PYTHONPATH": "."
      }
    }
  }
}
```

### Available Tools (78 Total):

#### Phase 1: Retrieval & Strategy (6 Tools)
1. `search_openalex`: Query OpenAlex for scientific works.
2. `search_semantic_scholar`: Query Semantic Scholar Graph API.
3. `search_crossref`: Query Crossref for works and DOI metadata.
4. `search_arxiv`: Query arXiv for preprints.
5. `retrieve_paper_by_doi`: Resolve DOI to canonical paper metadata.
6. `generate_academic_search_strategy`: Decompose research topic into boolean search queries.

#### Phase 2: Screening & Extraction (2 Tools)
7. `screen_research_paper`: Screen a paper against research scope and criteria.
8. `extract_paper_evidence`: Extract structured findings, metrics, limitations, and verbatim passages.

#### Phase 3: Evidence Graph & Normalization (12 Tools)
9. `build_evidence_graph`: Execute the 14-step idempotent pipeline to build the knowledge graph from screened literature.
10. `validate_evidence_graph`: Audit graph integrity, checking claim evidence grounding, orphan nodes, and unverified aliases.
11. `get_graph_statistics`: Return total counts of nodes and edges by semantic type.
12. `query_evidence_graph`: Run any of the 14 predefined safe graph queries (method usage, dataset evaluation, findings, limitations).
13. `trace_claim_provenance`: Deep traversal mapping a claim ID to its backing evidence passages, source papers, sections, and pages.
14. `find_papers_by_method`: Retrieve all papers employing a specific research methodology.
15. `find_papers_by_dataset`: Retrieve all papers evaluated on a specific benchmark or dataset.
16. `find_claims_supported_by_multiple_papers`: Identify consensus scientific claims supported by 2+ distinct papers.
17. `find_solitary_claims`: Identify single-paper claims that may represent research gaps or unverified findings.
18. `find_unreviewed_evidence`: Locate extracted evidence records pending researcher review.
19. `resolve_entity_alias`: Normalize a raw entity name (method, model, dataset, metric) to its canonical standard representation.
20. `add_entity_alias_override`: Register a human expert normalization override.

#### Phase 4: Literature Synthesis & Candidate Gap Generation (12 Tools)
21. `generate_literature_synthesis`: Trigger full versioned literature synthesis pipeline and candidate gap generation.
22. `get_literature_synthesis`: Retrieve structured and narrative synthesis for a run.
23. `get_paper_comparison_matrix`: Generate multidimensional paper matrix with dimensional filters.
24. `identify_research_themes`: Discover recurring methodological, empirical, and limitation themes.
25. `analyze_methodology_trends`: Compute methodology usage frequencies and cross-combinations across papers.
26. `analyze_dataset_trends`: Analyze benchmark dataset distributions and method-dataset cross-tabulations.
27. `analyze_research_trends`: Analyze comprehensive empirical, evaluation, and publication year trends.
28. `generate_candidate_research_gaps`: Formulate evidence-grounded candidate gaps across 10 academic categories.
29. `get_candidate_gap_details`: Retrieve full candidate gap description, rationale, assumptions, and validation queries.
30. `get_candidate_gap_evidence`: Retrieve verbatim evidence passages and grounding links backing a candidate gap.
31. `update_candidate_gap_review`: Submit human review decision (accept, reject, edit, request evidence) with audit log.
32. `get_synthesis_history`: List past versioned synthesis runs for reproducibility and audit comparisons.

#### Phase 5: Explicit Counterevidence Retrieval (7 Tools)
33. `generate_counterevidence_queries`
34. `search_counterevidence`
35. `get_counterevidence_search_status`
36. `get_counterevidence_publications`
37. `assess_counterevidence_relevance`
38. `extract_counterevidence_evidence`
39. `get_counterevidence_profile`

#### Phase 6: Evidence-Graph-Based Claim Verification (9 Tools)
40. `decompose_research_gap_into_claims`: Break candidate gaps into atomic, independently verifiable claims.
41. `retrieve_claim_evidence_from_graph`: Bounded traversal over the Phase 3 Evidence Graph & Phase 5 counterevidence.
42. `get_claim_evidence_relationships`: Retrieve mapped evidence relationships, source levels, and verbatim passages.
43. `classify_claim_evidence`: Classify support/contradiction/qualifying/insufficient evidence with strength tiers.
44. `identify_claim_contradictions`: Identify pairwise contradictions and dataset/methodological context differences.
45. `compare_cross_paper_findings`: Side-by-side comparison matrix across papers relevant to a claim.
46. `verify_research_claim`: Verify an atomic claim and store historical verdict assessment.
47. `get_claim_verification_status`: Inspect current verification outcome, strength, level, and review state.
48. `get_claim_verification_report`: Retrieve the gap-level claim verification summary report.

#### Phase 7: Coverage-Aware Gap Assessment & Ranking (13 Tools)
49. `assess_literature_coverage`: Execute full 8-dimension coverage audit for a request or candidate gap.
50. `evaluate_database_coverage`: Evaluate academic database coverage and provider failures.
51. `evaluate_search_query_coverage`: Evaluate query diversity, synonym expansion, and query angles.
52. `evaluate_temporal_coverage`: Evaluate timeframe alignment separating publication year from search timestamp.
53. `evaluate_methodological_coverage`: Evaluate diversity of competing methods/models in extracted evidence & graph.
54. `evaluate_claim_coverage`: Evaluate Phase 6 atomic claim verification completeness.
55. `assess_candidate_research_gap`: Run complete Phase 7 coverage + residual + 7-dim scoring + classification.
56. `identify_residual_research_gap`: Identify addressed vs unresolved components non-destructively.
57. `classify_research_gap`: Evaluate and assign decision-gated 6-category final gap classification.
58. `score_research_gap_dimensions`: Compute all 7 transparent 0–100 assessment dimension scores.
59. `rank_research_opportunities`: Generate prioritized research opportunity rankings with dimension sorting.
60. `generate_research_direction`: Generate evidence-grounded methodology & evaluation recommendations.
61. `get_gap_assessment_report`: Retrieve complete current Phase 7 coverage & assessment report.

#### Phase 8: Research Report Generation, Provenance & Export (17 Tools)
62. `prepare_research_report_context`: Prepare normalized Phases 1–7 context prior to report authoring.
63. `validate_report_prerequisites`: Audit Phases 1–7 data readiness and warnings for a research project.
64. `generate_research_report_outline`: Create a versioned report draft and editable outline mapped to evidence availability.
65. `review_research_report_outline`: Update and approve a report outline before full section writing.
66. `generate_research_report_section`: Generate one evidence-grounded academic report section cleanly.
67. `generate_complete_research_report`: Generate all sections, citations, provenance links & quality checks.
68. `regenerate_research_report_section`: Regenerate a section preserving previous revisions cleanly.
69. `validate_report_citations`: Validate in-text citations and bibliography correspondence.
70. `validate_report_evidence_grounding`: Validate claim-to-evidence grounding & counterevidence integration.
71. `validate_report_references`: Check completeness of bibliography metadata & uncited references.
72. `assess_report_quality`: Evaluate 12 transparent quality dimensions and finalization gates.
73. `get_report_generation_status`: Retrieve backend stage, staleness & section states.
74. `get_research_report`: Fetch full structured report sections, citations & validation summary.
75. `get_research_report_history`: List all historical and current report versions for a project.
76. `finalize_research_report`: Finalize report strictly after passing evidence & citation gates.
77. `export_research_report`: Render & store exported report in PDF, DOCX, Markdown, or HTML.
78. `get_report_export_status`: Retrieve export status, SHA-256 hash, size & safe download URL.

#### Phase 9: Experimental Evaluation, Benchmarking & Ablations (18 Tools — `96` Total)
79. `create_benchmark_dataset`: Register a frozen benchmark dataset for reproducible Phase 9 evaluation.
80. `validate_benchmark_dataset`: Validate dataset schema, frozen flag, and reference annotations.
81. `create_experiment`: Create a reproducible comparative benchmark, ablation, or stress experiment.
82. `run_benchmark_experiment`: Execute comparative baselines, controlled ablations & statistical suite.
83. `run_baseline_evaluation`: Run `full_framework` vs Baselines B, C, and D across benchmarks.
84. `run_ablation_study`: Run controlled component ablations (`no_counterevidence`, `no_claim_verification`, `no_coverage_gates`, `no_evidence_graph`).
85. `evaluate_literature_discovery`: Evaluate Phase 1 discovery coverage & citation metrics.
86. `evaluate_evidence_extraction`: Evaluate Phase 2 extraction & passage grounding.
87. `evaluate_evidence_graph`: Evaluate Phase 3 graph connectivity & provenance grounding.
88. `evaluate_counterevidence_retrieval`: Evaluate Phase 5 counterevidence precision/recall & safety.
89. `evaluate_claim_verification`: Evaluate Phase 6 atomic claim verification accuracy.
90. `evaluate_research_gap_assessment`: Evaluate Phase 7 gap accuracy, Macro-F1, False Gap Rate, nDCG & ECE.
91. `evaluate_research_report`: Evaluate Phase 8 report grounding, citation precision & unsupported claim rate.
92. `compare_experiments`: Compare stored `EvaluationResult` rows across multiple experiments.
93. `perform_statistical_analysis`: Run NumPy bootstrap CIs, Cohen's `d` & paired permutation test.
94. `benchmark_mcp_orchestration`: Benchmark `mcp_server` discovery, wrapper latency & error recovery.
95. `get_experiment_status`: Retrieve experiment execution status, runs count & known limitations.
96. `get_experiment_results`: Retrieve full metrics, statistical comparisons, calibration bins & reports.

---

## 6. Phase Documentation Suite

Comprehensive architecture specifications, schemas, and API guides are available in the `docs/` directory and `reports/`:

- [Phase 9 Experimental Evaluation Report](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/reports/phase9_experimental_evaluation_report.md) - Full empirical evaluation, baseline/ablation results, ECE & limitations
- [Pre-Phase 9 Baseline Report](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/pre_phase9_baseline.md) - Pre-Phase 9 system snapshot & 107/107 baseline
- [Phase 9 Experimental Design](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase9_experimental_design.md) - RQ1–RQ8 research questions & evaluation architecture
- [Benchmark Dataset Methodology](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase9_dataset_methodology.md) - 4-domain frozen corpus design & leakage prevention
- [Benchmark Dataset Structure](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/benchmark_dataset_structure.md) - Schema & separation of corpus inputs vs reference annotations
- [Baseline Systems Specification](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/baseline_systems.md) - Baselines B, C, D & honest hosted Baseline E note
- [Evaluation Metrics Registry](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/evaluation_metrics.md) - Exact mathematical formulas across Phases 1–9
- [Ablation Study Methodology](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/ablation_study_methodology.md) - Controlled single-module removal experiments
- [MCP Architecture Evaluation](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/mcp_architecture_evaluation.md) - RQ6 tool overhead & structured error recovery audit
- [Robustness Testing Methodology](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/robustness_testing_methodology.md) - Fail-closed stress testing across degraded conditions
- [Human Evaluation Protocol](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/human_evaluation_protocol.md) - 10-dimension blinded Likert rubric & Kappa computation
- [Statistical Analysis Methodology](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/statistical_analysis_methodology.md) - Zero-SciPy NumPy bootstrap CIs, Cohen's `d`, McNemar & permutation tests
- [Experiment Execution Guide](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/experiment_execution_guide.md) - CLI & REST execution commands
- [Experiment Reproducibility](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/experiment_reproducibility.md) - Seed determinism, StaticPool isolation & JSON/CSV/MD/PDF exports
- [Phase 9 REST API Docs](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase9_api_documentation.md) - 17 Phase 9 `/api/evaluation/*` endpoints
- [Phase 9 MCP Tools Reference](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase9_mcp_tools.md) - 18 Phase 9 MCP tools (`96` total system tools)
- [Phase 9 Dashboard Docs](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase9_dashboard_documentation.md) - React 19 native SVG Evaluation Dashboard guide
- [Phase 9 Testing Report](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase9_testing_report.md) - `7/7` Phase 9 test results & live benchmark verification
- [Regression Testing (Phases 1–9)](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/regression_testing_phases_1_to_8.md) - Full Quiet Mode regression results (`114/114` passing)
- [Phase 9 Limitations & Threats to Validity](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase9_limitations.md) - Honest disclosure of sample size, hosted LLM & pending human panel
- [Project Progress Tracker](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/project_progress_tracker.md) - Living status of 12-week roadmap milestones
- [Pre-Phase 8 Baseline Report](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/pre_phase8_baseline.md) - Pre-Phase 8 system snapshot & 91/91 baseline
- [Phase 8 Implementation Report](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase8_implementation.md) - Phase 8 models, services, APIs, MCP tools & UI
- [Research Report Architecture](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/research_report_generation_architecture.md) - Unified AST pipeline & non-destructive upstream safeguards
- [Report Structure & Sections](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/report_structure_and_sections.md) - 17 default sections, 7 scopes, 4 depth levels & mandatory disclosures
- [Report Generation Workflow](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/report_generation_workflow.md) - 10-step authoring, review, validation & finalization lifecycle
- [Evidence Traceability in Reports](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/evidence_traceability_in_reports.md) - Claim-to-passage & page coordinate provenance chains
- [Citation & Reference Validation](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/citation_and_reference_validation.md) - Canonical `[CITE:...]` markers & APA/IEEE/Harvard/Vancouver formatting
- [Report Quality Assessment](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/report_quality_assessment.md) - 12 transparent quality dimensions & finalization block gates
- [Report Versioning & Reproducibility](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/report_versioning_and_reproducibility.md) - Report/section revision history & upstream staleness detection
- [Report Export Formats](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/report_export_formats.md) - Unified AST -> PDF (PyMuPDF), DOCX (OOXML), Markdown & HTML renderers
- [Phase 8 REST API Docs](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase8_api_documentation.md) - 17 Phase 8 REST endpoints
- [Phase 8 MCP Tools Reference](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase8_mcp_tools.md) - 17 Phase 8 MCP tools (78 total system tools)
- [Phase 8 Testing Report](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase8_testing_report.md) - Scenarios 1–20, REST/MCP/export validation & Vite build verification
- [Regression Testing (Phases 1–8)](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/regression_testing_phases_1_to_7.md) - Full Quiet Mode regression results (107/107 passing)
- [Pre-Phase 7 Baseline Report](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/pre_phase7_baseline.md) - Pre-Phase 7 system architecture & 74/74 test baseline
- [Phase 7 Implementation Report](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase7_implementation.md) - Phase 7 models, 4 assessment services, APIs, MCP tools, and UI
- [Literature Coverage Methodology](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/literature_coverage_methodology.md) - 8 coverage dimensions and `not_assessable` epistemic policy
- [Coverage Scoring Framework](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/coverage_scoring_framework.md) - Mathematical rules & confidence-vs-completeness decoupling
- [Research-Gap Assessment Methodology](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/research_gap_assessment_methodology.md) - 7 weighted dimensions & automatic staleness detection
- [Research-Gap Classification Rules](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/research_gap_classification_rules.md) - Non-compensatory decision gates across 6 final categories
- [Residual Gap Identification](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/residual_gap_identification.md) - Non-destructive refinement preserving Phase 4–6 records
- [Research Opportunity Ranking](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/research_opportunity_ranking.md) - Composite + gate ranking formula & grounded direction recommendations
- [Phase 7 API & MCP Reference](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase7_api_documentation.md) - 18 REST endpoints and 13 MCP tools (61 system total)
- [Phase 7 Testing Report](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase7_testing_report.md) - 15 edge-case test scenarios, live E2E script, and Vite build verification
- [Regression Testing (Phases 1–7)](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/regression_testing_phases_1_to_6.md) - Full Quiet Mode regression results (91/91 passing)
- [Pre-Phase 6 Baseline Report](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/pre_phase6_baseline.md) - Pre-Phase 6 system architecture & baseline test snapshot
- [Phase 6 Implementation Report](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase6_implementation.md) - Claim verification architecture, 5 agents, and deliverables
- [Claim Verification Methodology](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/claim_verification_methodology.md) - 9 claim categories, 5 source hierarchy levels, 6 verification outcomes
- [Evidence Graph Verification Architecture](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/evidence_graph_verification_architecture.md) - Bounded traversal, `RESEARCH_CLAIM` node projection, history preservation
- [Evidence Relationship Classification](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/evidence_relationship_classification.md) - 7 classification tiers and transparent strength criteria
- [Contradiction Analysis Methodology](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/contradiction_analysis_methodology.md) - Cross-paper comparison and context-dependent disagreement handling
- [Claim Verification API & MCP Docs](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/claim_verification_api_documentation.md) - 16 REST endpoints and 9 MCP verification tools
- [Phase 6 Testing Report](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase6_testing_report.md) - 15 edge-case test results and live end-to-end demonstration
- [Regression Testing (Phases 1–5)](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/regression_testing_phases_1_to_5.md) - Full Quiet Mode regression results (74/74 passing)
- [Phase 4 Implementation Report](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase4_implementation.md) - Full Phase 4 architectural overview, validation results, and review guide
- [Literature Synthesis Architecture](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/literature_synthesis_architecture.md) - Pipeline sequence, orchestrator, and 9 academic narrative sections
- [Paper Comparison Matrix Specification](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/paper_comparison_matrix.md) - 13 comparative dimensions and JSON/CSV/Markdown export formats
- [Research Theme Identification Specification](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/research_theme_identification.md) - Methodological, empirical, and limitation theme discovery
- [Research Pattern Analysis Specification](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/research_pattern_analysis.md) - Methodology, dataset, and evaluation metric distributions
- [Candidate Research Gap Generation](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/candidate_research_gap_generation.md) - 10-category gap formulation and zero-hallucination validation
- [Candidate Gap Evidence Traceability](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/candidate_gap_evidence_traceability.md) - Bidirectional passage provenance chain traversal
- [Synthesis REST API Documentation](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/synthesis_api_documentation.md) - 10 REST endpoints with example payloads and schemas
- [Phase 4 MCP Tools Guide](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase4_mcp_tools.md) - 12 Model Context Protocol tools for autonomous synthesis agents
- [Synthesis Reproducibility & Versioning](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/synthesis_reproducibility.md) - Parameter snapshots, graph version linking, and run comparisons
- [Phase 4 Testing & Validation Suite](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase4_testing.md) - Pytest suite and live test instructions
- [Phase 3 Implementation Report](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase3_implementation.md) - Evidence graph construction overview
- [Evidence Graph Schema Specification](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/evidence_graph_schema.md) - 14 node types and relationship definitions
- [Entity Normalization Guide](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/entity_normalization.md) - Normalization rules, dictionary catalog, and human override registry
- [Graph Construction Pipeline](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/graph_construction_pipeline.md) - 14-step idempotent pipeline and screening gatekeeping
- [Evidence Provenance Model](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/evidence_provenance.md) - Verifiable passage tracking and provenance chain traversal
- [Graph Query Reference](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/graph_query_reference.md) - Reference for the 14 safe predefined graph queries
- [Phase 3 REST API Reference](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/docs/phase3_api_documentation.md) - Swagger/REST endpoint specifications and payload schemas
