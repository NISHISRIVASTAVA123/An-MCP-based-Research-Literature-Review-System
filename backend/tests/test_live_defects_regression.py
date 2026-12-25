"""Targeted regressions for the controlled live validation campaign."""

import asyncio
from types import SimpleNamespace

from backend.app.models.base import Base
from backend.app.models.research_request import ResearchRequest, ResearchQuestion
from backend.app.models.paper import Paper, PaperSource
from backend.app.models.screening import ScreeningRun, ScreeningDecision
from backend.app.models.evidence import ExtractionRun, EvidenceRecord, EvidencePassage
from backend.app.models.graph import GraphEdge, GraphNode
from backend.app.models.synthesis import SynthesisRun, CandidateResearchGap
from backend.app.models.counterevidence import CounterevidenceSearchRun, CounterevidenceSearchQuery
from backend.app.models.claim_verification import ClaimVerificationRun, ResearchClaim, ClaimVerificationAssessment
from backend.app.services.screening.criteria_evaluator import ScreeningCriteriaEvaluator
from backend.app.services.extraction.llm_extractor import LLMEvidenceExtractor
from backend.app.services.graph.normalization_service import is_placeholder_entity
from backend.app.services.synthesis.gap_generator import CandidateResearchGapGenerator
from backend.app.services.synthesis.pattern_analysis_service import PatternAnalysisService
from backend.app.services.synthesis.theme_service import ResearchThemeService
from backend.app.services.assessment.coverage_service import LiteratureCoverageService
from backend.app.services.reporting.snapshot_and_readiness_service import is_malformed_gap_title
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
from backend.app.services.reporting.writing_agent import AcademicWritingAgent
from backend.app.services.workflow.llm_gateway import ScientificLLMGateway
from backend.tests.conftest import TestingSessionLocal, test_engine


def test_live_def_01_off_domain_paper_not_auto_included():
    evaluator = ScreeningCriteriaEvaluator()
    req = ResearchRequest(
        id="req-def-01",
        topic="Explainable AI for federated clinical prediction",
        objective=(
            "Investigate limitations in the robustness, calibration and clinical generalizability "
            "of explainable federated learning methods for clinical prediction tasks, "
            "while identifying and evaluating evidence that existing research may already address candidate gaps."
        ),
        domain="Artificial Intelligence",
        start_year=2020,
        end_year=2026,
    )
    req.questions = [
        ResearchQuestion(question_text="Which explainability techniques are used in federated clinical prediction?", order_index=0)
    ]

    finance_paper = Paper(
        id="p-finance",
        request_id=req.id,
        title="Artificial Intelligence in Finance: A Systematic Review of Applications, Challenges, and Future Research Directions (2010–2025)",
        normalized_title="artificial intelligence in finance",
        authors=["Author A"],
        abstract=(
            "Artificial intelligence transforms banking, credit scoring, fraud detection, algorithmic trading, "
            "market prediction, portfolio management, and explainable artificial intelligence (XAI) in finance. "
            "Persistent challenges remain regarding regulatory compliance and limited cross-context validation."
        ),
        publication_year=2026,
        publication_type="review",
        keywords=["finance", "xai", "credit scoring"],
    )
    clinical_paper = Paper(
        id="p-fed-clinical",
        request_id=req.id,
        title="Federated Explainable AI for Privacy-Preserving Clinical Risk Prediction",
        normalized_title="federated explainable ai clinical risk prediction",
        authors=["Author B"],
        abstract=(
            "We evaluate SHAP and LIME explanations in federated clinical risk prediction across multi-hospital "
            "cohorts, assessing calibration and generalizability under non-IID clinical shift."
        ),
        publication_year=2025,
        publication_type="journal-article",
        keywords=["federated learning", "clinical", "explainable AI"],
    )

    dec_fin, _, _, _, unsat_fin, _, _ = evaluator.evaluate_paper(finance_paper, req)
    dec_clin, _, _, _, _, _, _ = evaluator.evaluate_paper(clinical_paper, req)

    assert dec_fin != "included"
    assert dec_fin == "excluded"
    assert "topic_domain_alignment" in unsat_fin
    assert dec_clin == "included"


def test_live_def_02_placeholder_entities_excluded_from_synthesis():
    assert is_placeholder_entity("Unspecified Dataset") is True
    assert is_placeholder_entity("Unspecified Study Design (No specific algorithm extracted)") is True
    assert is_placeholder_entity("MIMIC-IV") is False

    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    try:
        req = ResearchRequest(
            id="req-def-02",
            topic="Federated Clinical XAI",
            objective="Evaluate federated clinical models",
            domain="Artificial Intelligence",
            start_year=2020,
            end_year=2026,
        )
        p1 = Paper(id="p-d2-1", request_id=req.id, title="Fed Clinical Study 1", normalized_title="fed clinical study 1", publication_year=2025)
        p2 = Paper(id="p-d2-2", request_id=req.id, title="Fed Clinical Study 2", normalized_title="fed clinical study 2", publication_year=2025)
        db.add_all([req, p1, p2])
        db.flush()
        db.add_all([
            GraphNode(id="d2-paper", request_id=req.id, node_type="PAPER", label=p2.title, normalized_label=p2.normalized_title, entity_key="PAPER:d2", source_paper_id=p2.id),
            GraphNode(request_id=req.id, node_type="METHOD", label="DenseNet", normalized_label="densenet", entity_key="METHOD:densenet", source_paper_id=p1.id),
            GraphNode(id="d2-method", request_id=req.id, node_type="METHOD", label="Unspecified Study Design (No specific algorithm extracted)", normalized_label="unspecified study design", entity_key="METHOD:unspec", source_paper_id=p2.id),
            GraphNode(id="d2-dataset", request_id=req.id, node_type="DATASET", label="Unspecified Dataset", normalized_label="unspecified dataset", entity_key="DATASET:unspec", source_paper_id=p2.id),
            GraphNode(id="d2-named", request_id=req.id, node_type="DATASET", label="MIMIC-IV", normalized_label="mimic-iv", entity_key="DATASET:mimic", source_paper_id=p2.id),
        ])
        db.flush()
        db.add_all([
            GraphEdge(request_id=req.id, source_node_id="d2-paper", target_node_id="d2-method", relationship_type="USES_METHOD", edge_key="d2:method"),
            GraphEdge(request_id=req.id, source_node_id="d2-paper", target_node_id="d2-dataset", relationship_type="USES_DATASET", edge_key="d2:dataset"),
            GraphEdge(request_id=req.id, source_node_id="d2-paper", target_node_id="d2-named", relationship_type="USES_DATASET", edge_key="d2:named"),
        ])
        db.commit()

        themes = ResearchThemeService(db).identify_themes(req.id, min_paper_threshold=1)
        theme_names = [t["name"] for t in themes]
        assert any("MIMIC-IV" in n for n in theme_names)
        assert all("Unspecified Dataset" not in n for n in theme_names)
        assert all("Unspecified Study Design" not in n for n in theme_names)

        patterns = {p["pattern_type"]: p for p in PatternAnalysisService(db).analyze_patterns(req.id)}
        method_data = patterns["methodology"]["observed_data"]
        dataset_data = patterns["dataset"]["observed_data"]
        assert not method_data["method_frequencies"]
        assert list(dataset_data["dataset_frequencies"]) == ["MIMIC-IV"]
        assert not dataset_data["co_occurrence_with_methods"]
        assert "MIMIC-IV (1/2)" in patterns["dataset"]["interpretation"]

        gen = CandidateResearchGapGenerator(db)
        bench_gaps = gen._generate_from_method_dataset_intersections(
            request_id=req.id,
            run_id="syn-def-02",
            methods_by_paper={"DenseNet": [p1.id]},
            datasets_by_paper={"Unspecified Dataset": [p2.id]},
            target_paper_ids=[p1.id, p2.id],
            claims=[],
            total_papers=2,
        )
        assert bench_gaps == []
    finally:
        db.close()


def test_live_def_03_malformed_title_detection_and_title_cleanup():
    raw_meta = "This review examines the evolving role of AI in finance by synthesizing empirical evidence"
    cleaned = CandidateResearchGapGenerator._clean_future_direction_title(raw_meta)
    assert not cleaned.lower().endswith(" by")
    assert "this review examines" not in cleaned.lower()
    assert is_malformed_gap_title("Future Research Gap: This review examines the evolving role of AI in finance by") is True
    assert is_malformed_gap_title("Future Research Gap: Calibration under federated domain shift") is False


def test_live_def_03_rq_snippets_do_not_infer_answers_from_generic_overlap():
    matching = Paper(id="rq-matching", title="Calibration and stability", has_abstract=True,
                     abstract="Clinical models are increasingly studied. Calibration and stability improved in the held-out cohort.")
    unrelated = Paper(id="rq-generic", title="Clinical systems", has_abstract=True,
                      abstract="Clinical systems have been evaluated across specialties.")
    ctx = {
        "analyzed_papers": [matching, unrelated],
        "questions": [
            ResearchQuestion(question_text="What evidence concerns calibration and stability in clinical systems?"),
            ResearchQuestion(question_text="Which techniques have been evaluated for federated deployment?"),
        ],
        "ev_by_paper": {}, "ft_by_paper": {}, "paper_map": {}, "graph_nodes": [],
    }
    blocks, *_ = AcademicWritingAgent()._write_comparative_analysis(None, ctx, set(), "standard")
    calibration, deployment = blocks[-1]["rows"]
    assert calibration[1] == "Potentially Relevant Evidence"
    assert calibration[2] == "Calibration and stability improved in the held-out cohort. [CITE:rq-matching]"
    assert deployment[1] == "Insufficient Evidence"


def test_live_def_09_abstract_llm_evidence_never_emits_page_numbers(monkeypatch):
    parsed = {
        "research_objective": {
            "problem_statement": "Calibrate the classifier.",
            "supporting_passage": "We evaluated calibration.",
            "page_number": 1,
            "section_heading": "Methods",
        },
        "findings": [{
            "finding_statement": "Calibration improved.",
            "supporting_passage": "This quotation was invented.",
            "page_number": 6,
        }],
    }
    monkeypatch.setattr(
        ScientificLLMGateway, "execute_json_task",
        lambda **kwargs: {"parsed": parsed, "cached": True},
    )
    extractor = LLMEvidenceExtractor(authorize_llm=True)
    result = asyncio.run(extractor.extract_evidence(
        "abstract-paper", "Calibration", "We evaluated calibration.", [], "abstract_only",
    ))
    assert extractor.last_execution_meta["execution_source"] == "llm_cached"
    assert extractor.last_execution_meta["normalized"]
    assert result.source_scope == "abstract_only"
    assert result.research_objective.supporting_passage == "We evaluated calibration."
    assert result.research_objective.section_heading == "Abstract"
    assert result.research_objective.page_number is None
    assert result.findings[0].supporting_passage is None
    assert result.findings[0].page_number is None


def test_live_def_04_coverage_caps_high_coverage_without_fulltext_or_reliable_ce():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    try:
        req = ResearchRequest(
            id="req-def-04",
            topic="Explainable Federated Clinical Prediction",
            objective="Test coverage sensitivity on tiny abstract-only corpus",
            domain="Artificial Intelligence",
            start_year=2020,
            end_year=2026,
            preferred_databases=["openalex", "semantic_scholar", "crossref", "arxiv"],
        )
        db.add(req)
        sr = ScreeningRun(id="sr-def-04", request_id=req.id, run_number=1, total_papers=4, included_count=4)
        db.add(sr)
        db.flush()

        for i in range(4):
            pid = f"p-d4-{i}"
            db.add(Paper(
                id=pid,
                request_id=req.id,
                title=f"Artificial Intelligence Clinical Study {i}",
                normalized_title=f"artificial intelligence clinical study {i}",
                abstract="Artificial Intelligence clinical model using SHAP and LIME.",
                has_abstract=True,
                publication_year=2022 + i,
                publication_type=("journal", "conference", "review", "preprint")[i],
            ))
            db.add(PaperSource(paper_id=pid, source_database=("openalex", "crossref", "arxiv", "semantic_scholar")[i]))
            db.add(ScreeningDecision(run_id=sr.id, paper_id=pid, decision="included", reason="match"))
            er = ExtractionRun(id=f"er-d4-{i}", paper_id=pid, source_scope="abstract_only", extractor_backend="rule_based")
            db.add(er)
            db.add(EvidenceRecord(id=f"ev-d4-{i}", extraction_run_id=er.id, paper_id=pid, datasets=[{"dataset_name": "MIMIC-IV"}], methodology={"items": [{"approach_name": f"Method-{i}"}]}))

        for m in ["SHAP", "LIME", "FedAvg", "ResNet"]:
            db.add(GraphNode(request_id=req.id, node_type="METHOD", label=m, normalized_label=m.lower(), entity_key=f"METHOD:{m}", source_paper_id="p-d4-0"))
        db.add(GraphNode(request_id=req.id, node_type="DATASET", label="MIMIC-IV", normalized_label="mimic-iv", entity_key="DATASET:mimic", source_paper_id="p-d4-0"))

        ce_run = CounterevidenceSearchRun(id="ce-d4", research_request_id=req.id, candidate_gap_id="gap-d4")
        db.add(ce_run)
        db.flush()
        for j in range(4):
            db.add(CounterevidenceSearchQuery(
                search_run_id=ce_run.id,
                candidate_gap_id="gap-d4",
                query_text=f"query {j}",
                search_rationale="test",
                source_database="openalex",
                execution_status="failed" if j < 3 else "success",
            ))

        syn = SynthesisRun(id="syn-d4", research_request_id=req.id, run_number=1, status="completed")
        gap = CandidateResearchGap(
            id="gap-d4",
            synthesis_run_id=syn.id,
            research_request_id=req.id,
            title="Clinical Generalization Gap",
            description="Limited multi-site clinical calibration.",
            rationale="Repeated limitation.",
            observed_pattern="Lacks multi-site validation.",
            confidence_explanation="Abstract evidence.",
            supporting_paper_ids=["p-d4-0"],
        )
        cv = ClaimVerificationRun(id="cv-d4", research_request_id=req.id, run_number=1, status="completed")
        cl = ResearchClaim(
            id="cl-d4",
            research_request_id=req.id,
            candidate_gap_id=gap.id,
            claim_text="Multi-site calibration remains untested.",
            normalized_claim="multi-site calibration remains untested",
            atomic_claim_description="desc",
        )
        cva = ClaimVerificationAssessment(
            id="cva-d4",
            claim_id=cl.id,
            candidate_gap_id=gap.id,
            verification_run_id=cv.id,
            verification_outcome="partially_supported",
            original_automated_outcome="partially_supported",
            explanation="Partial abstract support.",
        )
        db.add_all([syn, gap, cv, cl, cva])
        db.commit()

        cov = LiteratureCoverageService(db).assess_coverage(req.id)
        assert cov.coverage_status != "high_coverage"
        assert cov.overall_coverage_score <= 74.0
    finally:
        db.close()


def test_live_def_03_report_repetition_and_pdf_compression(tmp_path):
    from backend.app.services.assessment.ranking_and_direction_service import GapAssessmentOrchestrator

    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    try:
        req = ResearchRequest(
            id="req-def-03-rep",
            topic="Federated Clinical Explainable AI",
            objective="Verify non-repetitive gap sections and compact PDF export",
            domain="Artificial Intelligence",
            start_year=2020,
            end_year=2026,
            preferred_databases=["openalex"],
        )
        db.add(req)
        sr = ScreeningRun(id="sr-d3", request_id=req.id, run_number=1, total_papers=2, included_count=2)
        db.add(sr)
        db.flush()

        for i in range(2):
            pid = f"p-d3-{i}"
            db.add(Paper(
                id=pid,
                request_id=req.id,
                title=f"Federated Clinical Explanation Study {i}",
                normalized_title=f"federated clinical explanation study {i}",
                authors=[f"Author {i}"],
                abstract=f"Study {i} evaluates SHAP and LIME across federated clinical cohorts.",
                has_abstract=True,
                publication_year=2024 + i,
                publication_type="journal",
            ))
            db.add(ScreeningDecision(run_id=sr.id, paper_id=pid, decision="included", reason="match"))
            er = ExtractionRun(id=f"er-d3-{i}", paper_id=pid, source_scope="abstract_only", extractor_backend="rule_based")
            db.add(er)
            db.add(EvidenceRecord(
                id=f"ev-d3-{i}",
                extraction_run_id=er.id,
                paper_id=pid,
                datasets=[{"dataset_name": "MIMIC-IV"}],
                methodology={"items": [{"approach_name": "SHAP"}, {"approach_name": "LIME"}]},
                findings=[{"finding_statement": f"Finding {i}: calibration shifts under hospital heterogeneity."}],
            ))

        syn = SynthesisRun(id="syn-d3", research_request_id=req.id, run_number=1, status="completed")
        g1 = CandidateResearchGap(
            id="gap-d3-1",
            synthesis_run_id=syn.id,
            research_request_id=req.id,
            title="Cross-Hospital SHAP Calibration Gap",
            description="Calibration under non-IID clinical sites remains unverified.",
            rationale="Reported limitation.",
            observed_pattern="Missing multi-site calibration metrics.",
            confidence_explanation="Abstract evidence.",
            supporting_paper_ids=["p-d3-0", "p-d3-1"],
        )
        g2 = CandidateResearchGap(
            id="gap-d3-2",
            synthesis_run_id=syn.id,
            research_request_id=req.id,
            title="Communication-Constrained Federated Attribution Overhead",
            description="Per-round attribution aggregation overhead degrades convergence.",
            rationale="Communication bottleneck.",
            observed_pattern="Missing latency benchmark.",
            confidence_explanation="Abstract evidence.",
            supporting_paper_ids=["p-d3-1"],
        )
        cv = ClaimVerificationRun(id="cv-d3", research_request_id=req.id, run_number=1, status="completed")
        for idx, g in enumerate((g1, g2)):
            cl = ResearchClaim(
                id=f"cl-d3-{idx}",
                research_request_id=req.id,
                candidate_gap_id=g.id,
                claim_text=f"Claim for {g.title}",
                normalized_claim=f"claim for {g.title.lower()}",
                atomic_claim_description=g.description,
            )
            cva = ClaimVerificationAssessment(
                id=f"cva-d3-{idx}",
                claim_id=cl.id,
                candidate_gap_id=g.id,
                verification_run_id=cv.id,
                verification_outcome="partially_supported",
                original_automated_outcome="partially_supported",
                explanation="Partial support from retrieved abstracts.",
            )
            db.add_all([cl, cva])
        db.add_all([syn, g1, g2, cv])
        db.commit()

        GapAssessmentOrchestrator(db).assess_request(req.id)
        orch = ReportOrchestrator(db)
        orch.exporter.export_root = str(tmp_path)
        rep = orch.create_report(req.id, report_scope="complete_report", report_depth="standard", citation_style="APA")
        rep = orch.generate_complete_report(rep.id)
        val = orch.repo.get_latest_validation(rep.id)
        rep_score = val.quality_dimensions["repetition_control"]["score"]
        assert rep_score >= 85.0, f"Unexpected duplicate paragraphs in report: {val.quality_dimensions['repetition_control']}"
        exp = orch.export_report(rep.id, export_format="pdf")
        print(f"\nLIVE_DEF_03_METRICS: rep_score={rep_score}, pdf_bytes={exp.file_size_bytes}")
        assert exp.status == "completed"
        assert exp.file_size_bytes < 1_500_000
    finally:
        db.close()
