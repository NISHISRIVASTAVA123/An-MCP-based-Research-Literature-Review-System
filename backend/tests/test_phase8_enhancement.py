"""Comprehensive Regression, Unit, Snapshot & PDF Layout Tests for Phase 8 Enhancement.

Covers:
1. Canonical report snapshot population isolation & denominator reconciliation.
2. Evidence adequacy & report readiness state assessment.
3. Upstream fixes (candidate gap title cleanup, RuleBasedEvidenceExtractor modalities/tables,
   CounterevidenceRelevanceAssessor domain gating, Recommendation domain propagation & eligibility).
4. Attached v5 (147-paper / 1-included-study / Healthcare) structural regression fixture.
5. PyMuPDF PDF layout bounding-box checks (zero clipped columns, bookmarks, Unicode, long DOIs).
6. DOCX, HTML, Markdown, and Supplementary Evidence Audit (audit_json / audit_markdown / audit_pdf) exports.
7. Phase 8 MCP snapshot & audit export tools.
"""

import asyncio
import json
import os
import re
import uuid

import pymupdf
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.app.models.base import Base
import backend.app.models  # noqa: F401
from backend.app.models.research_request import ResearchRequest, ResearchQuestion
from backend.app.models.search_execution import SearchExecution
from backend.app.models.paper import Paper
from backend.app.models.screening import ScreeningRun, ScreeningDecision
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import ExtractionRun, EvidenceRecord, EvidencePassage
from backend.app.models.synthesis import SynthesisRun, LiteratureTheme, CandidateResearchGap
from backend.app.models.counterevidence import (
    CounterevidenceSearchRun,
    CounterevidenceClaim,
    CounterevidencePublication,
    CounterevidenceAssessment,
)
from backend.app.models.claim_verification import (
    ClaimVerificationRun,
    ResearchClaim,
    ClaimVerificationAssessment,
)
from backend.app.models.gap_assessment import (
    LiteratureCoverageAssessment,
    CoverageDimension,
    ResearchGapAssessment,
    ResearchOpportunityRanking,
    ResearchDirectionRecommendation,
)
from backend.app.services.extraction.rule_extractor import RuleBasedEvidenceExtractor
from backend.app.services.synthesis.gap_generator import CandidateResearchGapGenerator
from backend.app.services.counterevidence.relevance_assessor import CounterevidenceRelevanceAssessor
from backend.app.services.reporting.citation_service import (
    CitationService,
    _format_authors_short,
    _format_authors_apa,
)
from backend.app.services.reporting.export_service import _compute_col_widths_pct
from backend.app.services.reporting.snapshot_and_readiness_service import (
    CanonicalSnapshotAndReadinessService,
)
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
from backend.app.services.mcp.tools import (
    tool_get_canonical_report_snapshot,
    tool_export_research_report,
)


def _uid() -> str:
    return str(uuid.uuid4())


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = Session()
    try:
        yield session
    finally:
        session.close()


def _seed_v5_like_project(db):
    """Builds a clean structural replica of the attached 147-paper / 1-included v5 corpus."""
    req = ResearchRequest(
        id=_uid(),
        topic="Federated Learning for Privacy-Preserving Clinical Diagnostics",
        objective="Evaluate convergence stability and privacy-utility trade-offs on non-IID clinical cohorts.",
        domain="Healthcare & Biomedical Informatics",
        start_year=2019,
        end_year=2025,
        citation_style="APA",
        inclusion_criteria=["Peer-reviewed clinical or biomedical federated learning studies (2019-2025)."],
        exclusion_criteria=["Non-empirical opinion notes or unrelated IoT benchmarks."],
        preferred_databases=["arxiv", "openalex", "crossref", "semantic_scholar"],
    )
    db.add(req)
    db.flush()

    db.add_all([
        ResearchQuestion(
            id=_uid(), request_id=req.id, order_index=0,
            question_text="RQ1: How does federated learning perform on non-IID clinical EHR cohorts compared to centralized training?",
        ),
        ResearchQuestion(
            id=_uid(), request_id=req.id, order_index=1,
            question_text="RQ2: What privacy-utility trade-offs arise under formal differential privacy budgets?",
        ),
    ])

    db.add(SearchExecution(
        id=_uid(),
        request_id=req.id,
        status="partial_failure",
        total_raw_retrieved=30,
        total_unique_papers=24,
        total_duplicates_removed=6,
        provider_statuses={
            "arxiv": {"status": "success", "count": 12},
            "openalex": {"status": "success", "count": 8},
            "crossref": {"status": "partial", "count": 4, "failed_queries": 1},
            "semantic_scholar": {"status": "failed", "count": 0, "error": "HTTP 429 rate limited"},
        },
        queries_executed=[{"provider": "arxiv", "query": "federated learning clinical EHR"}],
    ))
    db.flush()

    # 24 Initial Corpus Papers: 1 included, 22 excluded, 1 needs_review
    inc_paper = Paper(
        id=_uid(),
        request_id=req.id,
        title="Privacy-Preserving FedAvg for Multi-Hospital ICU Mortality Prediction",
        normalized_title="privacy-preserving fedavg for multi-hospital icu mortality prediction",
        authors=["García-López, María", "Müller, Hans", "Chen, Wei"],
        publication_year=2023,
        venue="Journal of Biomedical Informatics",
        doi="10.1016/j.jbi.2023.104321",
        abstract=(
            "We evaluate FedAvg with Differential Privacy on MIMIC-III ICU cohorts across "
            "five simulated hospitals achieving AUROC 0.91 ± 0.02 and F1-Score 84.5%."
        ),
        has_abstract=True,
        has_pdf=True,
        has_doi=True,
        paper_origin="initial_search",
        in_timeframe=True,
        is_research_article=True,
    )
    db.add(inc_paper)
    db.flush()

    scr_run = ScreeningRun(
        id=_uid(), request_id=req.id, run_number=1,
        total_papers=24, included_count=1, excluded_count=22, review_needed_count=1,
    )
    db.add(scr_run)
    db.flush()

    db.add(ScreeningDecision(
        id=_uid(), run_id=scr_run.id, paper_id=inc_paper.id,
        decision="included", stage="full_text",
        reason="Matches clinical federated learning scope and reported empirical AUROC metrics.",
        confidence_score=0.94,
    ))

    for i in range(22):
        ep = Paper(
            id=_uid(),
            request_id=req.id,
            title=f"Excluded Non-Clinical Federated IoT Study #{i+1}",
            normalized_title=f"excluded non-clinical federated iot study {i+1}",
            authors=[f"Author{i}, Test"],
            publication_year=2022,
            venue="Workshop Proceedings",
            abstract="Industrial sensor scheduling without clinical data.",
            has_abstract=True,
            paper_origin="initial_search",
            in_timeframe=True,
            is_research_article=True,
        )
        db.add(ep)
        db.flush()
        db.add(ScreeningDecision(
            id=_uid(), run_id=scr_run.id, paper_id=ep.id,
            decision="excluded", stage="metadata_abstract",
            reason="Outside healthcare domain",
            confidence_score=0.91,
        ))

    rev_p = Paper(
        id=_uid(),
        request_id=req.id,
        title="Pending Review Clinical Federated Prototype",
        normalized_title="pending review clinical federated prototype",
        authors=["Patel, R."],
        publication_year=2024,
        paper_origin="initial_search",
        in_timeframe=True,
        is_research_article=True,
    )
    db.add(rev_p)
    db.flush()
    db.add(ScreeningDecision(
        id=_uid(), run_id=scr_run.id, paper_id=rev_p.id,
        decision="needs_human_review", stage="metadata_abstract",
        reason="Metadata incomplete",
        confidence_score=0.51,
    ))

    # 123 Counterevidence Papers (so total DB rows = 147)
    ce_papers = []
    for i in range(123):
        is_relevant = i == 0
        cp = Paper(
            id=_uid(),
            request_id=req.id,
            title=(
                "Adaptive Personalized FedProx on Multi-Center EHR Cohorts"
                if is_relevant
                else f"Unrelated Graph Neural Traffic Forecasting Benchmark #{i}"
            ),
            normalized_title=(
                "adaptive personalized fedprox on multi-center ehr cohorts"
                if is_relevant
                else f"unrelated graph neural traffic forecasting benchmark {i}"
            ),
            authors=["Sato, K."] if is_relevant else [f"TrafficAuthor{i}, A."],
            publication_year=2024 if is_relevant else 2021,
            venue="IEEE TMI" if is_relevant else "Transportation Letters",
            doi=f"10.1109/test.{i}" if is_relevant else None,
            has_doi=bool(is_relevant),
            abstract=(
                "Evaluates FedProx on multi-center hospital EHR data addressing non-IID convergence drift."
                if is_relevant
                else "Traffic speed graph convolution on highway loop sensors."
            ),
            has_abstract=True,
            paper_origin="counterevidence",
            in_timeframe=True,
            is_research_article=True,
        )
        db.add(cp)
        ce_papers.append(cp)
    db.flush()

    # 1 Fulltext + 1 Extraction + Passages
    ft = FulltextDocument(
        id=_uid(),
        paper_id=inc_paper.id,
        source_type="arxiv_direct",
        extraction_status="success",
        page_count=10,
        extracted_sections=[
            {"page_number": 3, "section_name": "Methods", "text": "We apply FedAvg with epsilon=2.0 Differential Privacy on MIMIC-III."},
            {"page_number": 5, "section_name": "Results", "text": "FedAvg achieved AUROC 0.91 on non-IID ICU partitions."},
        ],
    )
    db.add(ft)
    db.flush()

    ext_run = ExtractionRun(
        id=_uid(), paper_id=inc_paper.id, document_id=ft.id,
        source_scope="full_text", extractor_backend="rule_based", status="completed",
    )
    db.add(ext_run)
    db.flush()

    ev_rec = EvidenceRecord(
        id=_uid(), extraction_run_id=ext_run.id, paper_id=inc_paper.id,
        research_objective={"problem_statement": "Multi-hospital ICU mortality modeling cannot centralize raw patient EHR data."},
        methodology={"approach": "FedAvg with client-level differential privacy", "algorithms": ["FedAvg", "Differential Privacy"]},
        datasets=[{"name": "MIMIC-III", "modality": "ehr_tabular"}],
        evaluation_metrics=[{"metric": "AUROC", "value": "0.91 ± 0.02"}],
        findings=[{"statement": "Preserves patient privacy with bounded 2.1% utility drop on MIMIC-III."}],
        limitations=[{"statement": "Single-benchmark evaluation; lacks prospective multi-hospital external validation."}],
        future_work=[{"statement": "Evaluate personalized aggregation across heterogeneous clinical EHR schemas."}],
    )
    db.add(ev_rec)
    db.flush()

    for idx in range(5):
        db.add(EvidencePassage(
            id=_uid(),
            evidence_record_id=ev_rec.id,
            paper_id=inc_paper.id,
            category="finding" if idx % 2 == 0 else "methodology",
            statement=f"Clinical passage {idx+1}: FedAvg reached AUROC 0.91 ± 0.02 on MIMIC-III.",
            verbatim_passage=f"Clinical passage {idx+1}: FedAvg reached AUROC 0.91 ± 0.02 on MIMIC-III.",
            page_number=idx + 1,
            section_heading="Results" if idx % 2 == 0 else "Methods",
        ))
    db.flush()

    # Two Synthesis Runs (1 superseded, 1 current) creating duplicate + malformed rows
    old_syn = SynthesisRun(id=_uid(), research_request_id=req.id, run_number=1, is_current=False, status="completed")
    cur_syn = SynthesisRun(id=_uid(), research_request_id=req.id, run_number=2, is_current=True, status="completed")
    db.add_all([old_syn, cur_syn])
    db.flush()

    theme = LiteratureTheme(
        id=_uid(),
        synthesis_run_id=cur_syn.id,
        name="Differential Privacy & Non-IID Clinical Generalization",
        description="Single-study observation on DP-FedAvg convergence over clinical EHR.",
        associated_paper_ids=[inc_paper.id],
    )
    db.add(theme)

    canonical_id_1 = _uid()
    canonical_id_2 = _uid()
    old_g1 = CandidateResearchGap(
        id=_uid(), synthesis_run_id=old_syn.id, research_request_id=req.id,
        title="Limited Multi-Center Non-IID Clinical EHR Generalization",
        description="Superseded duplicate gap from run 1.",
        category="generalisation_gap", research_domain="Healthcare & Biomedical Informatics",
        rationale="Derived from single-hospital retrospective limitation.",
        observed_pattern="Single-institution EHR benchmark only.",
        confidence_explanation="Machine-extracted limitation.",
        supporting_paper_ids=[inc_paper.id], canonical_gap_id=canonical_id_1, is_current=False,
    )
    cur_g1 = CandidateResearchGap(
        id=canonical_id_1, synthesis_run_id=cur_syn.id, research_request_id=req.id,
        title="Limited Multi-Center Non-IID Clinical EHR Generalization",
        description="Single-study limitation: lacks prospective external validation across heterogeneous hospital EHRs.",
        category="generalisation_gap", research_domain="Healthcare & Biomedical Informatics",
        rationale="Derived from single-hospital retrospective limitation.",
        observed_pattern="Single-institution EHR benchmark only.",
        confidence_explanation="Machine-extracted limitation.",
        supporting_paper_ids=[inc_paper.id], canonical_gap_id=canonical_id_1, is_current=True,
    )
    cur_g2 = CandidateResearchGap(
        id=canonical_id_2, synthesis_run_id=cur_syn.id, research_request_id=req.id,
        title="Privacy-Utility Calibration Under Strict Clinical DP Budgets",
        description="Formal DP budgets degrade subgroup sensitivity across rare clinical cohorts.",
        category="methodological_gap", research_domain="Healthcare & Biomedical Informatics",
        rationale="Privacy epsilon trade-offs observed on clinical cohort.",
        observed_pattern="Utility degradation under strict DP budget.",
        confidence_explanation="Evidence-grounded methodological limitation.",
        supporting_paper_ids=[inc_paper.id], canonical_gap_id=canonical_id_2, is_current=True,
    )
    malformed_g = CandidateResearchGap(
        id=_uid(), synthesis_run_id=cur_syn.id, research_request_id=req.id,
        title="Investigating The study concludes with future research directions on hospital privacy",
        description="Raw boilerplate string",
        category="empirical_gap", research_domain="Healthcare & Biomedical Informatics",
        rationale="Boilerplate phrase",
        observed_pattern="Boilerplate",
        confidence_explanation="Low quality artifact",
        supporting_paper_ids=[inc_paper.id], is_current=False,
    )
    db.add_all([old_g1, cur_g1, cur_g2, malformed_g])
    db.flush()

    # Counterevidence run: 1 relevant partial, 1 irrelevant
    ce_run = CounterevidenceSearchRun(id=_uid(), research_request_id=req.id, status="completed")
    db.add(ce_run)
    db.flush()

    ce_claim = CounterevidenceClaim(
        id=_uid(),
        candidate_gap_id=cur_g1.id, claim_text="Multi-center non-IID clinical EHR generalization remains unvalidated.",
    )
    db.add(ce_claim)
    db.flush()

    db.add(CounterevidencePublication(
        id=_uid(), candidate_gap_id=cur_g1.id, search_run_id=ce_run.id,
        paper_id=ce_papers[0].id, discovery_source="arxiv", screening_status="unscreened",
    ))
    db.add(CounterevidencePublication(
        id=_uid(), candidate_gap_id=cur_g1.id, search_run_id=ce_run.id,
        paper_id=ce_papers[1].id, discovery_source="arxiv", screening_status="unscreened",
    ))

    db.add(CounterevidenceAssessment(
        id=_uid(), candidate_gap_id=cur_g1.id, paper_id=ce_papers[0].id,
        claim_id=ce_claim.id, search_run_id=ce_run.id,
        relevance_classification="partial_counterevidence", impact_classification="partially_challenged",
        explanation="Partially addresses non-IID drift via FedProx regularization (abstract-level only).",
        actual_contribution_identified="Evaluated FedProx across multi-center EHR partitions.",
        research_problem_addressed="Non-IID client drift on multi-center hospital EHRs.",
        evidence_level="level_2_abstract_supported", is_abstract_based=True,
        verification_status="abstract_supported",
    ))
    db.add(CounterevidenceAssessment(
        id=_uid(), candidate_gap_id=cur_g1.id, paper_id=ce_papers[1].id,
        claim_id=ce_claim.id, search_run_id=ce_run.id,
        relevance_classification="not_relevant", impact_classification="no_counterevidence_retrieved",
        explanation="Highway traffic graph model outside healthcare domain.",
        actual_contribution_identified="Highway sensor speed prediction.",
        research_problem_addressed="Traffic forecasting.",
        evidence_level="level_3_metadata_only", is_abstract_based=False,
        verification_status="metadata_only",
    ))
    db.flush()

    # Claim verification
    cv_run = ClaimVerificationRun(id=_uid(), research_request_id=req.id, status="completed")
    db.add(cv_run)
    db.flush()

    rc1 = ResearchClaim(
        id=_uid(), research_request_id=req.id, candidate_gap_id=cur_g1.id,
        claim_text="Prospective multi-hospital EHR external validation is not reported in included study.",
        normalized_claim="prospective multi-hospital ehr external validation is not reported in included study",
        atomic_claim_description="Included study lacks multi-center prospective clinical validation.",
        claim_type="research_problem", research_domain="Healthcare & Biomedical Informatics",
    )
    db.add(rc1)
    db.flush()

    db.add(ClaimVerificationAssessment(
        id=_uid(), claim_id=rc1.id, candidate_gap_id=cur_g1.id, verification_run_id=cv_run.id,
        verification_outcome="partially_supported", original_automated_outcome="partially_supported",
        explanation="Supported by 1 included study; qualified by 1 abstract-level FedProx work.",
        supporting_evidence_count=1, qualifying_evidence_count=1,
        evidence_strength="moderate", highest_evidence_level="level_1_fulltext_passage",
    ))
    db.flush()

    # Coverage Assessment & Phase 7 Gap Assessments (canonical)
    cov = LiteratureCoverageAssessment(
        id=_uid(), research_request_id=req.id,
        coverage_status="low_coverage",
        overall_coverage_score=38.5,
        coverage_confidence=0.45,
        coverage_confidence_label="low",
        assessable_dimensions_count=7,
        missing_dimensions_count=1,
        limitations=["Single included study (1/24); Semantic Scholar rate-limited."],
    )
    db.add(cov)
    db.flush()

    for d_name, d_score in [
        ("database_coverage", 50.0),
        ("application_domain_coverage", 24.7),
        ("evidence_coverage", 25.6),
    ]:
        db.add(CoverageDimension(
            id=_uid(), coverage_assessment_id=cov.id,
            dimension_name=d_name, dimension_score=d_score,
            dimension_status="low_coverage",
            calculation_method="Verified ratio across initial screened corpus",
            explanation=f"{d_name} scored {d_score}/100 based on initial corpus denominator (24 works, 1 included).",
        ))

    ga1 = ResearchGapAssessment(
        id=_uid(), research_request_id=req.id,
        candidate_gap_id=cur_g1.id, coverage_assessment_id=cov.id,
        final_classification="partially_addressed_research_gap",
        original_automated_classification="partially_addressed_research_gap",
        classification_confidence=0.52,
        composite_decision_indicator=0.58,
        coverage_gate_applied="single_study_caution_gate",
        residual_gap_description="Within Healthcare & Biomedical Informatics, multi-center FedProx exists at abstract tier, while prospective hospital validation remains open.",
        evidence_support_summary="1 included clinical full-text study supports non-IID drift concerns.",
        counterevidence_summary="1 abstract-level partial counterevidence study (FedProx); 1 irrelevant traffic study excluded.",
        claim_consistency_summary="1 assessed claim partially supported within clinical EHR scope.",
        research_significance="High clinical relevance for multi-hospital deployment.",
        research_feasibility="Feasible using public multi-site EHR benchmarks.",
        assessment_explanation="Conservative gate due to single included study + partial abstract CE.",
        limitations=["Only 1 included study analyzed in full text."],
        is_current=True,
    )
    ga2 = ResearchGapAssessment(
        id=_uid(), research_request_id=req.id,
        candidate_gap_id=cur_g2.id, coverage_assessment_id=cov.id,
        final_classification="insufficiently_supported_research_gap",
        original_automated_classification="insufficiently_supported_research_gap",
        classification_confidence=0.41,
        composite_decision_indicator=0.44,
        coverage_gate_applied="insufficient_independent_evidence_gate",
        residual_gap_description="Requires deeper full-text clinical cohort retrieval before strong opportunity classification.",
        evidence_support_summary="Observed in 1 included study only.",
        counterevidence_summary="No direct full-text counterevidence verified.",
        claim_consistency_summary="Insufficient corroboration across independent studies.",
        research_significance="Moderate clinical DP calibration importance.",
        research_feasibility="Requires additional retrieval.",
        assessment_explanation="Insufficient independent full-text corroboration.",
        limitations=["No independent corroborating clinical cohorts parsed."],
        is_current=True,
    )
    db.add_all([ga1, ga2])
    db.flush()

    db.add(ResearchOpportunityRanking(
        id=_uid(), research_request_id=req.id, candidate_gap_id=cur_g1.id, assessment_id=ga1.id,
        ranking_position=1, ranking_score=0.58, final_classification="partially_addressed_research_gap",
        ranking_explanation="Prioritized canonical assessment with single-study caveat.", is_current=True,
    ))
    db.add(ResearchOpportunityRanking(
        id=_uid(), research_request_id=req.id, candidate_gap_id=cur_g2.id, assessment_id=ga2.id,
        ranking_position=2, ranking_score=0.44, final_classification="insufficiently_supported_research_gap",
        ranking_explanation="Ineligible for immediate experimental execution pending broader screening.", is_current=True,
    ))

    rec_superseded = ResearchDirectionRecommendation(
        id=_uid(), research_request_id=req.id, candidate_gap_id=cur_g1.id, assessment_id=ga1.id,
        research_problem="Old Stale Recommendation",
        accomplished_in_existing_work="Legacy",
        remaining_unresolved="Legacy",
        why_it_matters="Legacy",
        proposed_methodology="Legacy",
        evaluation_strategy="AUROC",
        potential_datasets=["MIMIC-III"],
        expected_contribution="Legacy",
        feasibility_notes="Legacy",
        is_eligible=False, eligibility_status="ineligible_superseded", is_current=False,
    )
    rec_current = ResearchDirectionRecommendation(
        id=_uid(), research_request_id=req.id, candidate_gap_id=cur_g1.id, assessment_id=ga1.id,
        research_problem="Acquire Prospective Multi-Hospital Clinical EHR Benchmarks for Non-IID DP-FedAvg",
        accomplished_in_existing_work="Single-hospital FedAvg baseline demonstrated.",
        remaining_unresolved="Cross-institutional EHR generalization under differential privacy budgets.",
        why_it_matters="Critical for safe clinical deployment in Healthcare & Biomedical Informatics.",
        proposed_methodology="Cross-silo DP-FedProx ablation across multi-center clinical cohorts",
        evaluation_strategy="Evaluate AUROC and subgroup calibration error across stratified sites.",
        potential_datasets=["MIMIC-III", "PhysioNet ECG"],
        expected_contribution="Clarifies privacy-utility frontier under realistic clinical heterogeneity.",
        feasibility_notes="Requires multi-site benchmark access.",
        is_eligible=True, eligibility_status="eligible_with_caveats", is_current=True,
    )
    db.add_all([rec_superseded, rec_current])
    db.commit()
    return req, cur_g1, cur_g2, ga1, ga2


# ==============================================================================
# A. Unit Tests
# ==============================================================================

def test_canonical_snapshot_population_isolation_and_denominators(db_session):
    req, _, _, _, _ = _seed_v5_like_project(db_session)
    snap = CanonicalSnapshotAndReadinessService(db_session).build_snapshot_and_readiness(req.id)

    pops = snap["population_counts"]
    assert pops["initial_unique_papers"] == 24
    assert pops["counterevidence_only_papers"] == 123
    assert pops["total_db_paper_rows"] == 147
    assert pops["included_papers"] == 1
    assert pops["excluded_papers"] == 22
    assert pops["needs_review_papers"] == 1
    assert (
        pops["included_papers"] + pops["excluded_papers"] + pops["needs_review_papers"]
        == pops["initial_unique_papers"]
    )
    assert pops["canonical_gaps_count"] == 3
    assert pops["duplicate_gaps_superseded"] == 1
    assert pops["malformed_canonical_gaps_count"] == 1
    ce_rel = pops["ce_relevance_counts"]
    assert ce_rel.get("partial_counterevidence") == 1
    assert ce_rel.get("not_relevant") == 1

    dist = pops["gap_classification_distribution"]
    assert len(dist) == 6
    assert sum(dist.values()) == 2  # Two assessed canonical gaps; malformed gap unassessed

    readiness = snap["readiness"]
    assert readiness["single_study_mode"] is True
    assert readiness["evidence_adequacy_status"] == "single_study_only"
    assert readiness["readiness_status"] == "preliminary_assessment"


def test_historical_candidate_does_not_make_current_report_stale(db_session):
    req, _, _, current_assessment, _ = _seed_v5_like_project(db_session)
    old_run = db_session.scalar(select(SynthesisRun).where(
        SynthesisRun.research_request_id == req.id, SynthesisRun.is_current.is_(False)
    ))
    retired = CandidateResearchGap(
        synthesis_run_id=old_run.id, research_request_id=req.id, is_current=False,
        title="Retired hypothesis about synthetic measurements", description="Historical finding.",
        category="empirical_gap", research_domain="Healthcare", rationale="Earlier run.",
        observed_pattern="Retired candidate.", confidence_explanation="No longer current.",
    )
    db_session.add(retired)
    db_session.flush()
    old_assessment = ResearchGapAssessment(
        research_request_id=req.id, candidate_gap_id=retired.id,
        coverage_assessment_id=current_assessment.coverage_assessment_id,
        final_classification=current_assessment.final_classification, classification_confidence=0.5,
        original_automated_classification=current_assessment.original_automated_classification,
        residual_gap_description="Historical.", evidence_support_summary="Historical.",
        counterevidence_summary="Historical.", claim_consistency_summary="Historical.",
        research_significance="Historical.", research_feasibility="Historical.",
        research_contribution_potential="Historical.", assessment_explanation="Historical.",
        is_stale=True,
    )
    db_session.add(old_assessment)
    db_session.commit()

    snapshot = CanonicalSnapshotAndReadinessService(db_session).build_snapshot_and_readiness(req.id)
    assert retired.id not in snapshot["upstream_versions"]["canonical_gap_ids"]
    assert snapshot["readiness"]["stale_gap_assessments_count"] == 0
    assert snapshot["population_counts"]["duplicate_gaps_superseded"] == 1
    assert db_session.get(ResearchGapAssessment, old_assessment.id).is_stale


def test_clean_future_direction_title_strips_boilerplate(db_session):
    gen = CandidateResearchGapGenerator(db_session)
    cleaned = gen._clean_future_direction_title(
        "The study concludes with future research directions aimed at external hospital cohort validation"
    )
    assert cleaned is not None
    assert "study concludes with future research directions" not in cleaned.lower()
    assert "external hospital cohort validation" in cleaned.lower()
    assert gen._clean_future_direction_title("Future work.") == "Unresolved Future Methodological & Robustness Extensions"


def test_rule_extractor_algorithms_modalities_and_tables():
    ext = RuleBasedEvidenceExtractor()
    sample_text = (
        "This study aims to contribute to clinical AI.\n"
        "ISSN: 1234-5678\n"
        "Section 3: Methodology\n"
        "We implement FedAvg and Differential Privacy on MIMIC-III and ChestX-ray14 cohorts.\n"
        "Table 1: Performance Comparison\n"
        "Model\nDataset\nAccuracy\nAUC\n"
        "MIMIC-III 86.4 87.8 83.1 0.91\n"
        "We achieved AUC-ROC of 0.912 and F1-Score of 84.5%.\n"
        "Limitation: Evaluated only on a single retrospective hospital archive."
    )
    res = asyncio.run(
        ext.extract_evidence(
            paper_id="paper-1",
            title="Clinical Federated Evaluation",
            abstract=None,
            fulltext_sections=[{"page_number": 1, "heading": "Body", "text": sample_text}],
            source_scope="full_text",
        )
    )
    method_names = [m.approach_name for m in res.methodologies]
    assert "FedAvg" in method_names
    assert "Differential Privacy" in method_names
    assert any(m.approach_type == "algorithm_or_model" for m in res.methodologies)

    ds_map = {d.dataset_name: d.modality for d in res.datasets}
    assert ds_map.get("MIMIC-III") == "ehr_tabular"
    assert ds_map.get("ChestX-ray14") == "medical_imaging"

    finding_texts = [f.finding_statement for f in res.findings]
    assert not any("aims to contribute" in t.lower() for t in finding_texts)
    assert any("0.91" in str(m.reported_value) for m in res.evaluation_metrics if "AUC" in m.metric_name)


def test_counterevidence_relevance_domain_gating():
    assessor = CounterevidenceRelevanceAssessor()
    gap = CandidateResearchGap(
        id="g1", synthesis_run_id="s1", research_request_id="r1",
        title="Privacy-Preserving Federated Learning on ICU Clinical EHR Cohorts",
        description="Non-IID hospital EHR convergence remains unvalidated.",
        category="generalisation_gap", research_domain="Healthcare & Biomedical Informatics",
        rationale="Clinical cohort scope", observed_pattern="Single cohort",
        confidence_explanation="Seeded",
    )
    irrelevant_paper = Paper(
        id="p_bad", request_id="r1",
        title="An Experimental Evaluation of Highway Traffic Graph Forecasting",
        normalized_title="an experimental evaluation of highway traffic graph forecasting",
        abstract="We propose and evaluate a new graph convolution benchmark on road loop traffic sensors.",
        publication_year=2023,
    )
    out = assessor.assess_paper_against_gap(
        irrelevant_paper,
        gap,
        request_topic="Federated Learning for Clinical Diagnostics",
        request_domain="Healthcare & Biomedical Informatics",
    )
    assert out["relevance_classification"] != "direct_counterevidence"
    assert out["relevance_classification"] in ("not_relevant", "related_evidence", "insufficient_information")


def test_citation_surname_parsing_and_missing_metadata(db_session):
    req, _, _, _, _ = _seed_v5_like_project(db_session)
    short_p1 = _format_authors_short(["García-López, María", "Hans Müller"])
    assert "García-López" in short_p1
    assert "Müller" in short_p1

    apa_many = _format_authors_apa(["García-López, M.", "Müller, H.", "Chen, W."])
    assert "& Chen, W." in apa_many

    p_missing = Paper(
        id="p_missing", request_id=req.id,
        title="Incomplete Record Without Authors or Year",
        normalized_title="incomplete record without authors or year",
        authors=[], publication_year=None, venue=None,
    )
    db_session.add(p_missing)
    db_session.flush()
    orch = ReportOrchestrator(db_session)
    rep = orch.create_report(request_id=req.id, citation_style="APA", report_depth="concise")
    from backend.app.models.report import ReportSection
    sec = ReportSection(
        id=_uid(),
        report_id=rep.id,
        section_key="introduction",
        title="Introduction",
        order_index=1,
        content_markdown=f"Evidence observed [CITE:{p_missing.id}].",
    )
    db_session.add(sec)
    db_session.flush()
    db_session.refresh(rep)
    svc = CitationService(db_session)
    rows, summary = svc.scan_and_build_citations(rep, [p_missing])
    apa_entry = rows[0]["formatted_entries"]["APA"]
    assert "Unknown Author" in apa_entry
    assert "Incomplete metadata" in apa_entry
    assert summary["passed"] is True


def test_table_column_width_allocation_sums_100():
    for ncols in range(2, 10):
        headers = [f"Col_{i}" for i in range(ncols)]
        widths = _compute_col_widths_pct(headers)
        assert len(widths) == ncols
        assert sum(widths) == 100
        assert all(w >= 7 for w in widths)


# ==============================================================================
# B & C. Attached v5 Regression Fixture + Exports + PDF Bounding Boxes
# ==============================================================================

def test_v5_147_paper_single_study_end_to_end_regression(db_session, tmp_path):
    req, _, _, _, _ = _seed_v5_like_project(db_session)
    orch = ReportOrchestrator(db_session)
    orch.exporter.export_root = str(tmp_path)

    report = orch.create_report(
        request_id=req.id,
        title="Privacy-Preserving Federated Learning in Clinical Diagnostics: Evidence Audit",
        report_scope="complete_report",
        report_depth="standard",
        citation_style="APA",
    )
    report = orch.generate_complete_report(report.id, use_llm=False)
    val = orch.validate_report(report.id)

    assert len(val.critical_failures) == 0, f"Unexpected critical failures: {val.critical_failures}"
    assert report.readiness_status == "preliminary_assessment"
    assert report.evidence_adequacy_status == "single_study_only"

    combined_md = "\n\n".join(s.content_markdown for s in report.sections)
    visible_md = re.sub(r"<!--.*?-->", "", combined_md, flags=re.DOTALL)

    assert "Computer Science / AI" not in visible_md
    assert "strong_research_opportunity" not in visible_md
    assert "partial_counterevidence" not in visible_md
    assert "{'metric':" not in visible_md
    assert "Study concludes with future research directions" not in visible_md
    assert "147 included studies" not in visible_md.lower()
    assert "single-study" in visible_md.lower() or "1 included" in visible_md.lower()
    assert "Unrelated Graph Neural Traffic Forecasting Benchmark" not in visible_md

    # Test all main exports + Supplementary Evidence Audits
    for fmt in ("markdown", "html", "pdf", "docx", "audit_json", "audit_markdown", "audit_pdf"):
        exp = orch.export_report(report.id, export_format=fmt, citation_style="APA")
        assert exp.status == "completed", f"Export {fmt} failed: {exp.error_message}"
        assert exp.file_size_bytes > 0
        assert os.path.exists(exp.file_path)

    # Check Supplementary Audit JSON preserves all 147 papers and excluded/CE audit trail
    audit_json_exp = next(e for e in report.exports if e.export_format == "audit_json")
    with open(audit_json_exp.file_path, "r", encoding="utf-8") as fh:
        audit_data = json.load(fh)
    assert audit_data["population_counts"]["initial_unique_papers"] == 24
    assert audit_data["population_counts"]["counterevidence_only_papers"] == 123
    assert len(audit_data["screening_log"]) == 24
    assert len(audit_data["complete_counterevidence_audit"]) >= 1

    # Check Main PDF layout bounding boxes & bookmarks
    pdf_exp = next(e for e in report.exports if e.export_format == "pdf")
    doc = pymupdf.open(pdf_exp.file_path)
    try:
        assert 4 <= doc.page_count <= 35, f"Unexpected adaptive page count: {doc.page_count}"
        assert len(doc.get_toc()) >= 3, "PDF bookmarks (TOC) missing"
        for pno, page in enumerate(doc):
            for blk in page.get_text("blocks"):
                x0, y0, x1, y1, txt = blk[0], blk[1], blk[2], blk[3], blk[4]
                if not txt.strip():
                    continue
                assert x0 >= -2.0, f"Page {pno+1} left overflow: {x0} on '{txt[:40]}'"
                assert x1 <= page.rect.width + 2.0, (
                    f"Page {pno+1} right clipped overflow ({x1:.1f} > {page.rect.width:.1f}) on '{txt[:40]}'"
                )
    finally:
        doc.close()


def test_pdf_layout_stress_long_titles_wide_tables_and_unicode(db_session, tmp_path):
    req, _, _, _, _ = _seed_v5_like_project(db_session)
    long_p = Paper(
        id=_uid(),
        request_id=req.id,
        title=(
            "A Very Long Comprehensive Multi-Institutional Evaluation of Federated "
            "Differential Privacy Under Non-Independent and Identically Distributed "
            "Cardiovascular and Pulmonary Electronic Health Records Across Urban and Rural Hospitals"
        ),
        normalized_title="a very long comprehensive multi-institutional evaluation of federated dp",
        authors=["García-López, María", "Østergaard, Søren"],
        publication_year=2024,
        venue="International Conference on Medical Image Computing and Computer-Assisted Intervention (MICCAI)",
        doi="10.1007/978-3-031-99999-9_super_long_identifier_that_must_wrap_cleanly_inside_table_cells",
        abstract="Reports α = 0.05 significance with AUROC 0.93 ± 0.01 across MIMIC-III cohorts.",
        has_abstract=True,
        has_doi=True,
        paper_origin="initial_search",
        in_timeframe=True,
        is_research_article=True,
    )
    db_session.add(long_p)
    db_session.flush()
    scr_run = db_session.query(ScreeningRun).filter(ScreeningRun.request_id == req.id).first()
    db_session.add(ScreeningDecision(
        id=_uid(), run_id=scr_run.id, paper_id=long_p.id,
        decision="included", stage="full_text", reason="Meets stress-test criteria", confidence_score=0.9,
    ))
    db_session.commit()

    orch = ReportOrchestrator(db_session)
    orch.exporter.export_root = str(tmp_path)
    rep = orch.create_report(request_id=req.id, citation_style="APA", report_depth="standard")
    rep = orch.generate_complete_report(rep.id, use_llm=False)
    exp = orch.export_report(rep.id, export_format="pdf", citation_style="APA")
    assert exp.status == "completed"

    doc = pymupdf.open(exp.file_path)
    try:
        full_text = "\n".join(page.get_text("text") for page in doc)
        assert "García-López" in full_text or "Garc" in full_text
        for pno, page in enumerate(doc):
            for blk in page.get_text("blocks"):
                if not blk[4].strip():
                    continue
                assert blk[2] <= page.rect.width + 2.0, f"Clipped overflow on page {pno+1}: {blk[4][:50]}"
    finally:
        doc.close()


# ==============================================================================
# D. MCP Tool Integration
# ==============================================================================

def test_mcp_snapshot_and_audit_export_tools(db_session, tmp_path):
    req, _, _, _, _ = _seed_v5_like_project(db_session)
    snap_res = tool_get_canonical_report_snapshot(req.id, db=db_session)
    assert snap_res["readiness_status"] == "preliminary_assessment"
    assert snap_res["evidence_adequacy_status"] == "single_study_only"
    assert snap_res["population_counts"]["initial_unique_papers"] == 24

    orch = ReportOrchestrator(db_session)
    orch.exporter.export_root = str(tmp_path)
    rep = orch.create_report(request_id=req.id, report_depth="concise")
    orch.generate_complete_report(rep.id, use_llm=False)

    exp_res = tool_export_research_report(rep.id, export_format="audit_json", db=db_session)
    try:
        assert exp_res["status"] == "completed"
        assert exp_res["export_format"] == "audit_json"
        assert exp_res["file_size_bytes"] > 0
    finally:
        from backend.app.models.report import ReportExport
        exp_row = db_session.get(ReportExport, exp_res["export_id"])
        if exp_row and exp_row.file_path and os.path.exists(exp_row.file_path):
            parent = os.path.dirname(exp_row.file_path)
            os.remove(exp_row.file_path)
            try:
                os.rmdir(parent)
            except OSError:
                pass
