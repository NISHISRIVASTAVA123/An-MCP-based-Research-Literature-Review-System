"""Phase 12 Track 12E (REV-L02): Coverage Methodology Boundary & Sensitivity Tests (13 scenarios)."""

from pathlib import Path
from typing import List

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.models.claim_verification import ClaimVerificationAssessment, ClaimVerificationRun, ResearchClaim
from backend.app.models.counterevidence import (
    CounterevidenceSearchQuery,
    CounterevidenceSearchRun,
)
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import EvidencePassage, EvidenceRecord, ExtractionRun
from backend.app.models.graph import GraphNode
from backend.app.models.paper import Paper, PaperSource
from backend.app.models.research_request import ResearchRequest
from backend.app.models.screening import ScreeningDecision, ScreeningRun
from backend.app.models.search_execution import SearchExecution
from backend.app.models.search_strategy import SearchStrategy, StrategyQuery
from backend.app.models.synthesis import CandidateResearchGap, SynthesisRun
from backend.app.services.assessment.coverage_service import (
    COVERAGE_METHODOLOGY_VERSION,
    SYSTEMIC_CE_FAILURE_RATIO_THRESHOLD,
    SYSTEMIC_MIN_INCLUDED_STUDIES_CAP_THRESHOLD,
    SYSTEMIC_MODERATE_SCORE_CAP,
    SMALL_CORPUS_CONFIDENCE_CAP,
    LiteratureCoverageService,
)
from backend.app.services.persistence.database import init_db


def _build_rich_request(db, *, num_included: int, num_fulltext: int, ce_total: int, ce_failed: int, empty_all: bool = False):
    req = ResearchRequest(
        topic="Federated Explainable Clinical Prediction",
        objective="Coverage boundary verification",
        domain="Healthcare",
        start_year=2020,
        end_year=2026,
        preferred_databases=["openalex", "semantic_scholar", "crossref", "arxiv"],
    )
    db.add(req)
    db.flush()
    if empty_all:
        db.commit()
        return req

    strat = SearchStrategy(request_id=req.id, concepts=["xai", "federated"], keywords=["shap", "ehr", "privacy", "clinical"], synonyms={"xai": ["interpretability"]}, query_combinations=["q1"])
    db.add(strat)
    db.flush()
    for d in ["openalex", "semantic_scholar", "crossref", "arxiv"]:
        db.add(StrategyQuery(strategy_id=strat.id, target_database=d, query_text=f"federated clinical {d}", is_enabled=True))
    db.add(SearchExecution(
        request_id=req.id,
        status="completed",
        total_raw_retrieved=num_included,
        total_unique_papers=num_included,
        total_duplicates_removed=0,
        provider_statuses={d: {"status": "success"} for d in ["openalex", "semantic_scholar", "crossref", "arxiv"]},
        queries_executed=["q1"],
    ))

    srun = ScreeningRun(request_id=req.id, run_number=1, total_papers=num_included, included_count=num_included, excluded_count=0, review_needed_count=0)
    db.add(srun)
    db.flush()

    syn = SynthesisRun(research_request_id=req.id, status="completed")
    db.add(syn)
    db.flush()
    gap = CandidateResearchGap(
        research_request_id=req.id,
        synthesis_run_id=syn.id,
        title="Gap 1",
        description="Desc",
        rationale="Rat",
        observed_pattern="Pat",
        confidence_explanation="Conf",
    )
    db.add(gap)
    db.flush()

    years = [2020, 2021, 2022, 2023, 2024, 2025, 2026]
    pub_types = ["journal-article", "proceedings-article", "preprint", "review"]
    for i in range(num_included):
        p = Paper(
            request_id=req.id,
            title=f"Healthcare Clinical Study {i}",
            normalized_title=f"healthcare clinical study {i}",
            abstract="Clinical healthcare federated evaluation abstract.",
            publication_year=years[i % len(years)],
            publication_type=pub_types[i % len(pub_types)],
            venue="Journal of Healthcare AI",
            has_abstract=True,
            paper_origin="initial_search",
        )
        db.add(p)
        db.flush()
        for src in ("openalex", "crossref", "semantic_scholar", "arxiv"):
            db.add(PaperSource(paper_id=p.id, source_database=src, external_source_id=f"{src}-{i}"))
        db.add(ScreeningDecision(run_id=srun.id, paper_id=p.id, decision="included", reason="ok", confidence_score=0.9))

        if i < num_fulltext:
            doc = FulltextDocument(paper_id=p.id, source_type="open_access_url", file_path=f"/tmp/{i}.pdf", extraction_status="success", page_count=3)
            db.add(doc)
            db.flush()
        erun = ExtractionRun(paper_id=p.id, source_scope="full_text" if i < num_fulltext else "abstract_only", extractor_backend="rule_based", status="completed")
        db.add(erun)
        db.flush()
        er = EvidenceRecord(
            extraction_run_id=erun.id,
            paper_id=p.id,
            methodology={"items": [{"approach_name": f"FedMethod{i}"}]},
            datasets=[{"dataset_name": f"EHRBench{i}"}],
        )
        db.add(er)
        db.flush()
        db.add(EvidencePassage(evidence_record_id=er.id, paper_id=p.id, category="finding", statement="f", page_number=1 if i < num_fulltext else None, verification_status="user_verified" if i < num_fulltext else "unverified"))

    for i in range(4):
        db.add(GraphNode(request_id=req.id, node_type="METHOD", label=f"Method{i}", normalized_label=f"method{i}", entity_key=f"method:method{i}", is_active=True))
        db.add(GraphNode(request_id=req.id, node_type="DATASET", label=f"Dataset{i}", normalized_label=f"dataset{i}", entity_key=f"dataset:dataset{i}", is_active=True))

    if ce_total > 0:
        cerun = CounterevidenceSearchRun(research_request_id=req.id, candidate_gap_id=gap.id, status="completed")
        db.add(cerun)
        db.flush()
        for q_i in range(ce_total):
            db.add(CounterevidenceSearchQuery(
                search_run_id=cerun.id,
                candidate_gap_id=gap.id,
                query_text=f"ce query {q_i}",
                query_type="direct_refutation" if q_i % 2 == 0 else "synonym_expansion",
                search_rationale="Test rationale",
                source_database="openalex",
                execution_status="failed" if q_i < ce_failed else "success",
            ))

    vrun = ClaimVerificationRun(research_request_id=req.id, status="completed")
    db.add(vrun)
    db.flush()
    cl = ResearchClaim(
        research_request_id=req.id,
        candidate_gap_id=gap.id,
        claim_text="Clinical FL gap exists",
        normalized_claim="clinical fl gap exists",
        atomic_claim_description="Clinical FL gap exists in multi-site studies",
    )
    db.add(cl)
    db.flush()
    db.add(
        ClaimVerificationAssessment(
            claim_id=cl.id,
            candidate_gap_id=gap.id,
            verification_run_id=vrun.id,
            verification_outcome="supported",
            explanation="ok",
            is_current=True,
        )
    )
    db.commit()
    return req


@pytest.mark.parametrize(
    "scenario_id,num_inc,num_ft,ce_total,ce_fail,expected_status,max_score,max_conf",
    [
        # 1. Empty workspace -> not_assessable for missing dimensions
        ("COV-01-empty", 0, 0, 0, 0, "low_coverage", 100.0, 1.0),
        # 2. Exactly at <=4 included boundary -> capped at moderate_coverage / 74.0
        ("COV-02-inc4-cap", 4, 4, 4, 0, "moderate_coverage", SYSTEMIC_MODERATE_SCORE_CAP, 1.0),
        # 3. Crossing above <=4 included boundary (5 included, full text, good CE) -> high_coverage unlocked
        ("COV-03-inc5-high", 5, 5, 4, 0, "high_coverage", 100.0, 1.0),
        # 4. Zero included fulltexts on 6 included -> capped at moderate_coverage / 74.0
        ("COV-04-no-ft-cap", 6, 0, 4, 0, "moderate_coverage", SYSTEMIC_MODERATE_SCORE_CAP, 1.0),
        # 5. At least 1 included fulltext + >=5 included (e.g. 4/5 fulltext) -> high_coverage allowed
        ("COV-05-ft-present", 5, 4, 4, 0, "high_coverage", 100.0, 1.0),
        # 6. Counterevidence failure ratio 0.49 (< 0.50) -> NOT triggered by CE gate alone
        ("COV-06-ce-40pct-ok", 5, 5, 5, 2, "high_coverage", 100.0, 1.0),
        # 7. Counterevidence failure ratio exactly 0.50 (>= 0.50) -> capped at moderate_coverage / 74.0
        ("COV-07-ce-50pct-cap", 5, 5, 4, 2, "moderate_coverage", SYSTEMIC_MODERATE_SCORE_CAP, 1.0),
        # 8. Single included study -> confidence capped <= 0.42 AND score capped <= 74.0
        ("COV-08-single-study-conf", 1, 1, 2, 0, "moderate_coverage", SYSTEMIC_MODERATE_SCORE_CAP, SMALL_CORPUS_CONFIDENCE_CAP),
        # 9. Two included studies -> score still capped <= 74.0, confidence above 0.42 allowed
        ("COV-09-two-study-conf", 2, 2, 2, 0, "moderate_coverage", SYSTEMIC_MODERATE_SCORE_CAP, 1.0),
    ],
)
def test_cov01_to_cov09_methodology_boundaries(tmp_path, scenario_id, num_inc, num_ft, ce_total, ce_fail, expected_status, max_score, max_conf):
    eng = create_engine(f"sqlite:///{(tmp_path / f'{scenario_id}.db').as_posix()}", connect_args={"check_same_thread": False})
    init_db(eng)
    db = sessionmaker(bind=eng, autoflush=False, autocommit=False)()
    try:
        req = _build_rich_request(db, num_included=num_inc, num_fulltext=num_ft, ce_total=ce_total, ce_failed=ce_fail, empty_all=(num_inc == 0))
        res = LiteratureCoverageService(db).assess_coverage(req.id, persist=True)
        assert res.methodology_version == COVERAGE_METHODOLOGY_VERSION
        assert len(res.dimensions) == 8
        if num_inc == 0:
            not_ass = [d for d in res.dimensions if d.dimension_status == "not_assessable"]
            assert len(not_ass) >= 6
            assert res.coverage_confidence <= 0.30
        else:
            assert res.coverage_status == expected_status
            assert res.overall_coverage_score <= max_score
            assert res.coverage_confidence <= max_conf
            if expected_status == "high_coverage":
                assert res.overall_coverage_score >= 75.0
            if num_inc == 2:
                assert res.coverage_confidence > SMALL_CORPUS_CONFIDENCE_CAP
    finally:
        db.close()
        eng.dispose()


@pytest.mark.parametrize(
    "dim_name",
    [
        "database_coverage",
        "search_query_coverage",
        "temporal_coverage",
        "publication_type_coverage",
    ],
)
def test_cov10_to_cov13_single_dimension_dispatch_consistency(tmp_path, dim_name):
    """Covers COV-10..13: single-dimension API shares exact core evaluator and status mapping with full audit."""
    eng = create_engine(f"sqlite:///{(tmp_path / f'dim_{dim_name}.db').as_posix()}", connect_args={"check_same_thread": False})
    init_db(eng)
    db = sessionmaker(bind=eng, autoflush=False, autocommit=False)()
    try:
        req = _build_rich_request(db, num_included=5, num_fulltext=5, ce_total=4, ce_failed=0)
        svc = LiteratureCoverageService(db)
        full = svc.assess_coverage(req.id, persist=False)
        full_dim = next(d for d in full["dimensions"] if d["dimension_name"] == dim_name)
        single = svc.evaluate_single_dimension(req.id, dim_name)
        assert single["dimension_score"] == full_dim["dimension_score"]
        assert single["dimension_status"] == full_dim["dimension_status"]
    finally:
        db.close()
        eng.dispose()
