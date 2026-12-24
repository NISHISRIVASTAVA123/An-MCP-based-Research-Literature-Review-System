"""Isolated FastAPI + SQLite + built SPA server for Playwright E2E verification."""

import asyncio
import os
import sys
from pathlib import Path

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
STUBS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "e2e_stubs"))
expected_db = f"sqlite:///{(Path.cwd() / 'e2e.db').as_posix()}"
if (
    os.environ.get("DATABASE_URL") != expected_db
    or os.environ.get("LLM_ENABLED") != "false"
    or os.environ.get("RESEARCHMIND_E2E_STUB") != "1"
):
    raise RuntimeError("Start the isolated backend with e2e/run_e2e.py.")
os.environ["PYTHONPATH"] = f"{STUBS_DIR}{os.pathsep}{ROOT_DIR}{os.pathsep}{os.environ.get('PYTHONPATH', '')}"

sys.path.insert(0, STUBS_DIR)
sys.path.insert(0, ROOT_DIR)

import sitecustomize  # noqa: E402, F401
sitecustomize._install_e2e_stubs()
import uvicorn  # noqa: E402

from backend.app.main import app  # noqa: E402
from backend.app.services.persistence.database import SessionLocal, init_db  # noqa: E402
from backend.app.models.research_request import ResearchRequest, ResearchQuestion  # noqa: E402
from backend.app.models.search_strategy import SearchStrategy  # noqa: E402
from backend.app.models.paper import Paper, PaperSource  # noqa: E402
from backend.app.models.screening import ScreeningRun, ScreeningDecision  # noqa: E402
from backend.app.models.document import FulltextDocument  # noqa: E402
from backend.app.models.evidence import ExtractionRun, EvidenceRecord, EvidencePassage  # noqa: E402
from backend.app.models.graph import GraphNode, GraphEdge  # noqa: E402
from backend.app.models.synthesis import SynthesisRun, LiteratureTheme, CandidateResearchGap, GapEvidenceLink  # noqa: E402
from backend.app.models.counterevidence import (  # noqa: E402
    CounterevidenceSearchRun,
    CounterevidenceSearchQuery,
    CounterevidencePublication,
    CounterevidenceAssessment,
    CounterevidenceProfile,
)
from backend.app.models.claim_verification import (  # noqa: E402
    ClaimVerificationRun,
    ResearchClaim,
    ClaimEvidenceRelationship,
    ClaimVerificationAssessment,
    ClaimVerificationReport,
)
from backend.app.models.gap_assessment import (  # noqa: E402
    LiteratureCoverageAssessment,
    CoverageDimension,
    ResearchGapAssessment,
    GapAssessmentDimension,
)
from backend.app.models.report import (  # noqa: E402
    ResearchReport,
    ReportOutline,
    ReportSection,
    ReportSectionVersion,
    ReportClaim,
    ReportCitation,
    ReportValidationResult,
)
from backend.app.models.evaluation import Experiment, ExperimentRun, EvaluationResult  # noqa: E402
from backend.app.services.workflow.adapters.scientific_pipeline_adapter import STAGE_HANDLER_MAP  # noqa: E402


def install_browser_stage_gates():
    directory = Path(os.environ["RESEARCHMIND_E2E_STAGE_GATES"])

    def gate(stage_key, handler):
        async def gated(db, request_id, run_id):
            request = db.get(ResearchRequest, request_id)
            if request and request.topic == "Playwright Autonomous Sepsis XAI Audit":
                release = directory / f"release-{stage_key}"
                async with asyncio.timeout(30):
                    while not release.exists():
                        await asyncio.sleep(0.05)
            return await handler(db, request_id, run_id)

        return gated

    for stage in ("retrieve_literature", "extract_evidence", "synthesize_literature", "generate_report"):
        STAGE_HANDLER_MAP[stage] = gate(stage, STAGE_HANDLER_MAP[stage])


def seed_isolated_e2e_data():
    init_db()
    with SessionLocal() as db:
        # 1. Large Corpus + Rich Scientific Workspace Project (>100 papers, 75 nodes, 6 claim links, 0.5 & N/A dimensions, GFM report)
        req_large = ResearchRequest(
            id="req-e2e-large",
            topic="Federated ICU Calibration & Drift Benchmark",
            objective="Validate summary counts above 100 papers, graph expansion, PASS/REJECT claims, and report finalization.",
            domain="Healthcare & Clinical AI",
            start_year=2018,
            end_year=2026,
            max_papers=150,
            citation_style="APA",
            preferred_databases=["openalex", "arxiv"],
            publication_types=["journal", "preprint"],
        )
        db.add(req_large)
        db.add(ResearchQuestion(request_id=req_large.id, question_text="Does SHAP stability hold under multi-center EHR shift?", order_index=0))
        db.add(
            SearchStrategy(
                id="strat-e2e-large",
                request_id=req_large.id,
                concepts=["federated learning", "ICU sepsis calibration"],
                keywords=["federated icu", "calibration drift", "shap"],
                synonyms={},
                query_combinations=["(\"federated learning\" AND \"sepsis calibration\")"],
            )
        )

        sr = ScreeningRun(
            id="sr-e2e-large",
            request_id=req_large.id,
            run_number=1,
            criteria_snapshot={},
            total_papers=113,
            included_count=60,
            excluded_count=45,
            review_needed_count=8,
        )
        db.add(sr)

        for idx in range(105):
            pid = f"p-large-init-{idx:03d}"
            p = Paper(
                id=pid,
                request_id=req_large.id,
                title=f"Large Corpus ICU Study {idx:03d}",
                normalized_title=f"large corpus icu study {idx:03d}",
                authors=["Dr. A. Patel", "Dr. B. Lee"],
                abstract="Clinical SHAP evaluation across federated EHR cohorts.",
                publication_year=2024 if idx < 50 else 2021,
                doi=f"10.1000/large-{idx:03d}",
                has_abstract=True,
                has_pdf=(idx < 6),
                paper_origin="initial_search",
            )
            db.add(p)
            db.add(
                PaperSource(
                    paper_id=pid,
                    source_database="openalex" if idx % 2 == 0 else "arxiv",
                    external_source_id=pid,
                )
            )
            db.add(
                ScreeningDecision(
                    run_id=sr.id,
                    paper_id=pid,
                    decision="included" if idx < 60 else "excluded",
                    reason="Meets clinical criteria",
                )
            )
            if idx < 6:
                doc = FulltextDocument(
                    id=f"doc-large-{idx}",
                    paper_id=pid,
                    source_type="arxiv_direct",
                    extraction_status="success",
                    page_count=10,
                )
                db.add(doc)
                ext = ExtractionRun(
                    id=f"ext-large-{idx}",
                    paper_id=pid,
                    document_id=doc.id,
                    source_scope="full_text",
                    extractor_backend="rule_based",
                )
                db.add(ext)
                ev = EvidenceRecord(
                    id=f"ev-large-{idx}",
                    paper_id=pid,
                    extraction_run_id=ext.id,
                    research_objective={"problem_statement": f"Evaluate cohort shift in study {idx}"},
                )
                db.add(ev)
                db.add(
                    EvidencePassage(
                        id=f"pas-large-{idx}",
                        evidence_record_id=ev.id,
                        paper_id=pid,
                        category="finding",
                        statement=f"Finding {idx}: feature rankings shift across rural ICU sites.",
                        verbatim_passage=f"Exact verified passage {idx} from full text PDF.",
                        page_number=4,
                        section_heading="Results",
                        verification_status="machine_extracted",
                    )
                )

        for cidx in range(8):
            pid = f"p-large-ce-{cidx:02d}"
            db.add(
                Paper(
                    id=pid,
                    request_id=req_large.id,
                    title=f"Counterevidence Challenge Study {cidx:02d}",
                    normalized_title=f"counterevidence challenge study {cidx:02d}",
                    authors=["Dr. Challenger"],
                    abstract="Challenges gap claim with multi-site rural ICU benchmark.",
                    publication_year=2025,
                    doi=f"10.1000/ce-{cidx:02d}",
                    has_abstract=True,
                    paper_origin="counterevidence",
                )
            )
            db.add(
                ScreeningDecision(
                    run_id=sr.id,
                    paper_id=pid,
                    decision="needs_human_review",
                    reason="Retrieved via counterevidence search",
                )
            )

        # 75 graph nodes to verify graph subset expansion (60 -> 75)
        for nidx in range(75):
            db.add(
                GraphNode(
                    id=f"gn-large-{nidx:02d}",
                    request_id=req_large.id,
                    node_type="Concept" if nidx % 2 == 0 else "Method",
                    label=f"Clinical Feature {nidx:02d}",
                    normalized_label=f"clinical feature {nidx:02d}",
                    entity_key=f"CONCEPT:cf_{nidx:02d}",
                    is_active=True,
                )
            )
        db.add(
            GraphEdge(
                id="ge-large-1",
                request_id=req_large.id,
                source_node_id="gn-large-00",
                target_node_id="gn-large-01",
                relationship_type="EVALUATES",
                edge_key="gn-large-00:EVALUATES:gn-large-01",
            )
        )

        # Synthesis, Gap, Counterevidence, 6 Claim links, and Phase 7 Coverage/Gap Assessment (including 0.5/100 & N/A)
        syn = SynthesisRun(id="syn-e2e-large", research_request_id=req_large.id, status="completed")
        db.add(syn)
        db.add(
            LiteratureTheme(
                id="th-e2e-1",
                synthesis_run_id=syn.id,
                name="External Hospital Transferability",
                theme_category="generalisation",
                description="Transferability lags in rural hospital settings.",
                frequency=4,
                confidence=0.82,
            )
        )
        gap = CandidateResearchGap(
            id="gap-e2e-large",
            synthesis_run_id=syn.id,
            research_request_id=req_large.id,
            title="Rural ICU External Calibration Benchmark Gap",
            description="Existing federated sepsis XAI evaluations omit rural multi-hospital drift benchmarks.",
            category="empirical_gap",
            research_domain="Healthcare & Clinical AI",
            rationale="4 included cohorts focus exclusively on academic urban centers.",
            observed_pattern="Single-site urban evaluation dominance",
            scope="ICU sepsis early warning",
            preliminary_confidence=0.78,
            confidence_explanation="Supported by 4 structured extractions",
        )
        db.add(gap)

        ce_run = CounterevidenceSearchRun(
            id="cerun-e2e-1",
            research_request_id=req_large.id,
            candidate_gap_id=gap.id,
            status="completed",
            total_queries_executed=1,
            total_publications_found=1,
        )
        db.add(ce_run)
        ce_q = CounterevidenceSearchQuery(
            id="ceq-e2e-1",
            search_run_id=ce_run.id,
            candidate_gap_id=gap.id,
            query_type="direct_refutation",
            query_text="rural ICU federated sepsis SHAP external validation",
            search_rationale="Check whether any published rural ICU external validation contradicts the gap.",
            source_database="openalex",
            results_count=1,
            execution_status="completed",
        )
        db.add(ce_q)
        ce_pub = CounterevidencePublication(
            id="cepub-e2e-1",
            search_run_id=ce_run.id,
            candidate_gap_id=gap.id,
            paper_id="p-large-ce-00",
            discovery_source="openalex",
        )
        db.add(ce_pub)
        db.add(
            CounterevidenceAssessment(
                id="ceass-e2e-1",
                search_run_id=ce_run.id,
                candidate_gap_id=gap.id,
                paper_id="p-large-ce-00",
                relevance_classification="partial_counterevidence",
                impact_classification="narrows_gap_scope",
                explanation="Demonstrates rural pilot evaluation on 2 clinics but lacks full longitudinal shift audit.",
                actual_contribution_identified="Evaluated federated model on 2 rural pilot clinics.",
                research_problem_addressed="Rural ICU validation pilot",
                human_review_status="pending_review",
            )
        )
        db.add(
            CounterevidenceProfile(
                id="ceprof-e2e-1",
                candidate_gap_id=gap.id,
                search_run_id=ce_run.id,
                impact_assessment="partially_challenged",
                total_retrieved=1,
                partial_counterevidence_count=1,
                executive_summary="1 partial challenge narrowed scope to longitudinal multi-site shift.",
            )
        )

        cv_run = ClaimVerificationRun(
            id="cvrun-e2e-1",
            research_request_id=req_large.id,
            candidate_gap_id=gap.id,
            status="completed",
            total_gaps_processed=1,
            total_claims_verified=1,
        )
        db.add(cv_run)
        claim = ResearchClaim(
            id="claim-e2e-1",
            research_request_id=req_large.id,
            candidate_gap_id=gap.id,
            claim_text="Rural ICU cohorts remain unvalidated under federated SHAP feature shift.",
            normalized_claim="rural icu cohorts remain unvalidated under federated shap feature shift",
            atomic_claim_description="Claims external rural cohorts lack shift validation for SHAP.",
            claim_type="empirical_gap_claim",
        )
        db.add(claim)
        db.add(
            ClaimVerificationAssessment(
                id="cva-e2e-1",
                verification_run_id=cv_run.id,
                candidate_gap_id=gap.id,
                claim_id=claim.id,
                verification_outcome="partially_supported",
                original_automated_outcome="partially_supported",
                highest_evidence_level="level_1_fulltext_verified",
                explanation="Verified against 6 evidence passages.",
            )
        )
        for ridx in range(6):
            db.add(
                ClaimEvidenceRelationship(
                    id=f"cerel-e2e-{ridx}",
                    claim_id=claim.id,
                    evidence_passage_id=f"pas-large-{ridx}",
                    paper_id=f"p-large-init-{ridx:03d}",
                    evidence_classification="supporting",
                    evidence_level="level_1_fulltext_verified",
                    evidence_summary=f"Claim link passage summary #{ridx}",
                    explanation=f"Passage #{ridx} directly supports the rural calibration claim.",
                    is_rejected_by_reviewer=False,
                )
            )
        db.add(
            ClaimVerificationReport(
                id="cvrep-e2e-1",
                research_request_id=req_large.id,
                candidate_gap_id=gap.id,
                verification_run_id=cv_run.id,
                total_claims=1,
                partially_supported_claims=1,
                summary="Verified 1 atomic claim across 6 full-text passages.",
            )
        )

        cov = LiteratureCoverageAssessment(
            id="cov-e2e-large",
            research_request_id=req_large.id,
            candidate_gap_id=gap.id,
            coverage_status="moderate_coverage",
            overall_coverage_score=64.0,
            coverage_confidence=0.72,
            coverage_confidence_label="moderate",
            assessable_dimensions_count=7,
            missing_dimensions_count=1,
            is_current=True,
        )
        db.add(cov)
        db.add(
            CoverageDimension(
                id="cdim-e2e-1",
                coverage_assessment_id=cov.id,
                dimension_name="rural_cohort_representation",
                dimension_score=None,
                dimension_status="not_assessable",
                confidence_level="low",
                data_source="extraction",
                calculation_method="Proportion of included studies reporting non-urban hospital sites",
                explanation="Not assessable due to missing full-text clinical site metadata.",
            )
        )
        from datetime import datetime, timedelta, timezone

        future_assessed_ts = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=5)
        future_report_ts = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=10)
        g_ass = ResearchGapAssessment(
            id="ga-e2e-large",
            research_request_id=req_large.id,
            candidate_gap_id=gap.id,
            coverage_assessment_id=cov.id,
            final_classification="promising_requires_further_investigation",
            original_automated_classification="promising_requires_further_investigation",
            classification_confidence=0.75,
            composite_decision_indicator=62.5,
            residual_gap_description="Requires external longitudinal multi-clinic sepsis drift validation.",
            evidence_support_summary="6 verified full-text passages",
            counterevidence_summary="1 partial counterevidence study",
            claim_consistency_summary="1 partially supported claim",
            research_significance="High clinical impact",
            research_feasibility="Moderate",
            research_contribution_potential="Strong benchmark opportunity",
            assessment_explanation="Passed coverage gates with minor scope narrowing.",
            decision_rule_trace=["Gate 2 passed: partial challenge narrowed scope without refuting gap"],
            generated_at=future_assessed_ts,
            updated_at=future_assessed_ts,
            is_stale=False,
            is_current=True,
        )
        db.add(g_ass)
        db.add(
            GapAssessmentDimension(
                id="gdim-05",
                gap_assessment_id=g_ass.id,
                dimension_name="rural_evidence_density",
                dimension_score=0.5,
                dimension_status="insufficient",
                weight=0.14,
                calculation_rule="Rural clinic evidence ratio",
                explanation="Explicit 0.5/100 low score boundary check (never inflated to 50%).",
            )
        )
        db.add(
            GapAssessmentDimension(
                id="gdim-na",
                gap_assessment_id=g_ass.id,
                dimension_name="prospective_deployment_depth",
                dimension_score=None,
                dimension_status="not_assessable",
                weight=0.14,
                calculation_rule="Prospective cohort indicator",
                explanation="Explicit N/A boundary check.",
            )
        )

        # Report with GFM table, Outline, Claim Provenance, Version History, and Validation warnings
        rep = ResearchReport(
            id="rep-e2e-large",
            research_request_id=req_large.id,
            report_version=1,
            title="Federated Clinical XAI Gap Report",
            report_scope="complete_report",
            report_depth="standard",
            citation_style="APA",
            status="draft",
            generation_stage="completed",
            is_current=True,
            is_stale=False,
            created_at=future_report_ts,
            updated_at=future_report_ts,
            included_sections=["executive_summary", "counterevidence_analysis"],
        )
        db.add(rep)
        db.add(
            ReportOutline(
                id="out-e2e-1",
                report_id=rep.id,
                version=1,
                is_approved=False,
                sections_spec=[
                    {
                        "section_key": "executive_summary",
                        "title": "Executive Summary",
                        "order_index": 1,
                        "description": "Synthesizes corpus totals and primary gap verdict.",
                        "is_mandatory": True,
                        "included": True,
                        "evidence_availability": "complete",
                        "missing_dependencies": [],
                    },
                    {
                        "section_key": "counterevidence_analysis",
                        "title": "Counterevidence Analysis",
                        "order_index": 2,
                        "description": "Synthesizes Phase 5 counterevidence records.",
                        "is_mandatory": False,
                        "included": True,
                        "evidence_availability": "complete",
                        "missing_dependencies": [],
                    },
                ],
            )
        )
        sec = ReportSection(
            id="sec-e2e-1",
            report_id=rep.id,
            section_key="executive_summary",
            title="Executive Summary",
            order_index=1,
            status="draft",
            is_mandatory=True,
            current_version_number=1,
            last_origin="generated",
            content_markdown=(
                "## Synthesis Overview\n\n"
                "| Metric | Value |\n"
                "| --- | --- |\n"
                "| Initial Papers | 105 |\n"
                "| Rural Density Score | 0.5/100 |\n"
            ),
        )
        db.add(sec)
        sec_ce = ReportSection(
            id="sec-e2e-2",
            report_id=rep.id,
            section_key="counterevidence_analysis",
            title="Counterevidence Analysis",
            order_index=2,
            status="draft",
            is_mandatory=False,
            current_version_number=1,
            last_origin="generated",
            content_markdown=(
                "## Counterevidence Integration\n\n"
                "Counterevidence Challenge Study 00 ([cite:p-large-ce-00]) was reviewed alongside rural ICU validation records.\n"
            ),
        )
        db.add(sec_ce)
        db.add(
            ReportSectionVersion(
                id="rsv-e2e-1",
                section_id=sec.id,
                version_number=1,
                origin="generated",
                edited_by="system",
                content_markdown=sec.content_markdown,
            )
        )
        db.add(
            ReportClaim(
                id="rc-e2e-1",
                report_id=rep.id,
                section_id=sec.id,
                claim_text="Rural ICU cohorts remain unvalidated under federated SHAP shift.",
                claim_category="empirical_gap",
                verification_status="verified",
                support_status="partially_supported",
                confidence=0.88,
                paper_ids=["p-large-init-000"],
                source_locations=[
                    {
                        "paper_id": "p-large-init-000",
                        "paper_title": "Large Corpus ICU Study 000",
                        "authors": ["Dr. A. Patel"],
                        "year": 2024,
                        "passage": "Exact verified passage 0 from full text PDF.",
                        "page_number": 4,
                    }
                ],
            )
        )
        db.add(
            ReportCitation(
                id="rcit-e2e-1",
                report_id=rep.id,
                paper_id="p-large-init-000",
                citation_key="patel2024",
                bibliography_number=1,
                section_keys=["executive_summary"],
                in_text_count=1,
                is_resolved=True,
                is_cited_in_text=True,
                is_in_bibliography=True,
                formatted_entries={"APA": "Patel, A., & Lee, B. (2024). Large Corpus ICU Study 000."},
            )
        )
        db.add(
            ReportValidationResult(
                id="rval-e2e-1",
                report_id=rep.id,
                report_version=1,
                validation_type="full",
                passed=True,
                can_finalize=True,
                critical_failures=[],
                warnings=["1 counterevidence study remains under human review."],
                acknowledged_warnings=[],
                quality_dimensions={
                    "evidence_grounding": {
                        "score": 0.91,
                        "status": "strong",
                        "calculation_rule": "grounded_claims / total_claims",
                        "interpretation": "All manuscript claims map directly to persisted passages.",
                    }
                },
            )
        )

        # 2. Foreign Project for cross-project mismatch test (DEF-11-16)
        req_foreign = ResearchRequest(
            id="req-e2e-foreign",
            topic="Unrelated Quantum Materials Corpus",
            objective="Isolation canary project to test cross-project detail route rejection.",
            domain="Artificial Intelligence",
            start_year=2020,
            end_year=2026,
            max_papers=10,
            citation_style="APA",
        )
        db.add(req_foreign)
        db.add(
            Paper(
                id="paper-e2e-foreign",
                request_id=req_foreign.id,
                title="Confidential Foreign Project Paper",
                normalized_title="confidential foreign project paper",
                authors=["Dr. Foreign"],
                publication_year=2025,
                has_abstract=True,
                paper_origin="initial_search",
            )
        )

        # 3. Phase 9 Completed Experiment for Evaluation Lab & Metric Explorer deep link (Scenario 11)
        exp = Experiment(
            id="exp-e2e-1",
            name="E2E Phase 9 Benchmark Suite",
            experiment_type="comparative_benchmark",
            research_question="RQ1: False Research-Gap Rate reduction",
            status="completed",
            current_stage="completed",
            repetitions=1,
            random_seed=42,
        )
        db.add(exp)
        er_full = ExperimentRun(
            id="erun-full",
            experiment_id=exp.id,
            run_number=1,
            configuration_name="full_framework",
            status="completed",
            duration_ms=420.5,
        )
        er_base = ExperimentRun(
            id="erun-base",
            experiment_id=exp.id,
            run_number=2,
            configuration_name="baseline_d_summary",
            status="completed",
            duration_ms=110.2,
        )
        db.add(er_full)
        db.add(er_base)
        for cfg, fgr, acc in [("full_framework", 0.08, 0.88), ("baseline_d_summary", 0.55, 0.42)]:
            db.add(
                EvaluationResult(
                    experiment_id=exp.id,
                    phase_scope="end_to_end",
                    configuration_name=cfg,
                    metric_name="false_gap_rate",
                    metric_value=fgr,
                    sample_size=24,
                    is_available=True,
                )
            )
            db.add(
                EvaluationResult(
                    experiment_id=exp.id,
                    phase_scope="end_to_end",
                    configuration_name=cfg,
                    metric_name="gap_classification_accuracy",
                    metric_value=acc,
                    sample_size=24,
                    is_available=True,
                )
            )

        db.commit()


if __name__ == "__main__":
    seed_isolated_e2e_data()
    install_browser_stage_gates()
    port = int(os.environ.get("E2E_BACKEND_PORT", "8119"))
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
