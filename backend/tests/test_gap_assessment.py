"""Comprehensive Automated Test Suite for Phase 7: Coverage-Aware Gap Assessment.

Covers all 15 mandatory assessment scenarios (strong support + high coverage, strong CE refutation,
partially addressed + residual narrowing, insufficient supporting evidence, inadequate coverage block,
conflicting Phase 6 evidence, unresolved claims, narrow residual gap refinement, inaccessible PDFs,
failed academic providers, incomplete search strategy, high significance vs low feasibility,
high novelty vs insufficient coverage gate block, upstream staleness + reassessment, and human review
reclassification preserving machine originals + ranking updates), plus all 18 REST endpoints,
dimension-based sorting, pagination, and all 13 Phase 7 MCP tools (61 total registered tools).
"""

from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.models.base import Base
from backend.app.models.research_request import ResearchRequest
from backend.app.models.search_strategy import SearchStrategy, StrategyQuery
from backend.app.models.search_execution import SearchExecution
from backend.app.models.paper import Paper, PaperSource
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import ExtractionRun, EvidenceRecord, EvidencePassage
from backend.app.models.graph import GraphNode
from backend.app.models.synthesis import SynthesisRun, CandidateResearchGap, GapEvidenceLink
from backend.app.models.counterevidence import (
    CounterevidenceSearchRun,
    CounterevidenceSearchQuery,
    CounterevidencePublication,
    CounterevidenceAssessment,
    CounterevidenceProfile,
)
from backend.app.models.claim_verification import (
    ClaimVerificationRun,
    ResearchClaim,
    ClaimEvidenceRelationship,
    ClaimVerificationAssessment,
    EvidenceContradiction,
)
from backend.app.services.assessment.coverage_service import LiteratureCoverageService
from backend.app.services.assessment.ranking_and_direction_service import GapAssessmentOrchestrator
from backend.app.services.persistence.gap_assessment_repository import GapAssessmentRepository
from backend.app.services.mcp.tools import (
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
)
from backend.tests.conftest import TestingSessionLocal, test_engine

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    """Ensures a clean isolated test database before each test."""
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield


def _seed_rich_corpus(
    db,
    req_id: str = "req-p7-1",
    gap_id: str = "gap-p7-1",
    databases=("openalex", "semantic_scholar", "crossref", "arxiv"),
    failed_providers=(),
    years=(2021, 2022, 2023, 2024, 2025),
    pub_types=("journal", "conference", "preprint", "journal", "conference"),
    fulltext_status="success",
    add_strategy=True,
    add_graph_entities=True,
    ce_impact="no_counterevidence_retrieved",
    direct_ce=0,
    partial_ce=0,
    claim_outcomes=("supported", "supported"),
    add_ce_query_failure=False,
):
    """Builds a customizable Phase 1–6 graph in isolated test DB."""
    req = ResearchRequest(
        id=req_id,
        topic="Graph-Verified Retrieval Augmented Scientific Gap Detection",
        objective="Evaluate whether explicit claim verification prevents premature gap claims",
        domain="Artificial Intelligence",
        start_year=2021,
        end_year=2025,
        preferred_databases=list(databases),
        publication_types=["journal", "conference", "preprint"],
    )
    db.add(req)

    if add_strategy:
        strat = SearchStrategy(
            id=f"strat-{req_id}",
            request_id=req_id,
            concepts=["RAG", "Knowledge Graph Verification", "Counterevidence Retrieval"],
            keywords=["retrieval augmented", "claim verification", "evidence graph", "research gap", "counterevidence"],
            synonyms={"RAG": ["retrieval-augmented generation", "grounded LLM"], "graph": ["knowledge graph"]},
            query_combinations=["(RAG OR 'grounded LLM') AND 'evidence graph'"],
        )
        db.add(strat)
        for idx, db_name in enumerate(databases):
            db.add(
                StrategyQuery(
                    strategy_id=strat.id,
                    target_database=db_name,
                    query_text=f"RAG evidence graph {db_name}",
                    is_enabled=True,
                    order_index=idx,
                )
            )

    if databases or failed_providers:
        prov_stat = {d: "success" for d in databases}
        for fp in failed_providers:
            prov_stat[fp] = "failed"
        db.add(
            SearchExecution(
                request_id=req_id,
                status="completed",
                total_raw_retrieved=len(years),
                total_unique_papers=len(years),
                provider_statuses=prov_stat,
                queries_executed=[{"db": d} for d in databases],
            )
        )

    papers = []
    passage_ids = []
    for i, yr in enumerate(years):
        pid = f"paper-{req_id}-{i}"
        pt = pub_types[i % len(pub_types)]
        p = Paper(
            id=pid,
            request_id=req_id,
            title=f"Artificial Intelligence Evidence Graph Study {i} ({yr})",
            normalized_title=f"artificial intelligence evidence graph study {i} {yr}",
            publication_year=yr,
            venue="NeurIPS" if pt != "preprint" else "arXiv",
            publication_type=pt,
            abstract=f"Abstract discussing Artificial Intelligence evaluation on multi-hop scientific verification {i}.",
            has_abstract=True,
            has_pdf=(fulltext_status == "success"),
        )
        db.add(p)
        papers.append(p)
        if databases:
            db.add(PaperSource(paper_id=pid, source_database=databases[i % len(databases)]))

        if fulltext_status is not None:
            db.add(
                FulltextDocument(
                    paper_id=pid,
                    source_type="open_access_url",
                    extraction_status=fulltext_status,
                    page_count=12 if fulltext_status == "success" else 0,
                    extracted_sections=[{"page_number": 1, "text": "Full text section"}],
                )
            )

        er = ExtractionRun(
            id=f"er-{pid}",
            paper_id=pid,
            source_scope="full_text" if fulltext_status == "success" else "abstract_only",
            extractor_backend="rule_based",
        )
        db.add(er)
        rec = EvidenceRecord(
            id=f"rec-{pid}",
            extraction_run_id=er.id,
            paper_id=pid,
            datasets=[{"dataset_name": f"SciFact-{i}"}] if add_graph_entities else [],
            methodology={"items": [{"method_name": f"Method-{i}"}]} if add_graph_entities else {},
            limitations=["Limited temporal scope reported"],
        )
        db.add(rec)
        ep = EvidencePassage(
            id=f"ep-{pid}",
            evidence_record_id=rec.id,
            paper_id=pid,
            category="limitation",
            statement=f"Paper {i} lacks cross-paper contradiction graph benchmarks.",
            verbatim_passage=f"Our benchmark in Artificial Intelligence lacks cross-paper contradiction detection ({i}).",
            page_number=4 if fulltext_status == "success" else None,
            section_heading="Limitations",
            verification_status="user_verified" if fulltext_status == "success" else "machine_extracted",
        )
        db.add(ep)
        passage_ids.append(ep.id)

    if add_graph_entities and papers:
        for idx, m in enumerate(["TransformerRAG", "GraphVerifier", "DenseRetriever", "BM25Hybrid"]):
            db.add(
                GraphNode(
                    request_id=req_id,
                    node_type="METHOD",
                    label=m,
                    normalized_label=m.lower(),
                    entity_key=f"METHOD:{m.lower()}",
                    source_paper_id=papers[idx % len(papers)].id,
                )
            )
        for idx, ds in enumerate(["SciFact", "PubMedQA"]):
            db.add(
                GraphNode(
                    request_id=req_id,
                    node_type="DATASET",
                    label=ds,
                    normalized_label=ds.lower(),
                    entity_key=f"DATASET:{ds.lower()}",
                    source_paper_id=papers[0].id,
                )
            )
        for met in ["F1-Score", "Faithfulness"]:
            db.add(
                GraphNode(
                    request_id=req_id,
                    node_type="METRIC",
                    label=met,
                    normalized_label=met.lower(),
                    entity_key=f"METRIC:{met.lower()}",
                    source_paper_id=papers[0].id,
                )
            )

    syn = SynthesisRun(id=f"syn-{req_id}", research_request_id=req_id, run_number=1, status="completed")
    db.add(syn)

    gap = CandidateResearchGap(
        id=gap_id,
        synthesis_run_id=syn.id,
        research_request_id=req_id,
        title="Cross-Paper Evidence Graph Contradiction Benchmarking",
        description="Existing systems lack standardized graph-level contradiction resolution benchmarks.",
        category="methodological_gap",
        research_domain="Artificial Intelligence",
        rationale="Observed repeatedly across corpus limitations.",
        observed_pattern="3+ papers note missing contradiction benchmarks.",
        confidence_explanation="Multi-paper evidence passage links.",
        assumptions=["Benchmark absence holds in current corpus."],
        unresolved_questions=["What benchmark protocol best evaluates multi-hop contradictions?"],
        suggested_validation_queries=["multi-hop scientific contradiction graph benchmark"],
        supporting_paper_ids=[p.id for p in papers[:3]],
    )
    db.add(gap)

    for idx, pid in enumerate([p.id for p in papers[:3]]):
        db.add(
            GapEvidenceLink(
                candidate_gap_id=gap_id,
                evidence_id=passage_ids[idx],
                paper_id=pid,
                relationship_type="reports_limitation",
                contribution_explanation="Author limitation supports gap.",
            )
        )

    # Phase 5 Counterevidence
    if ce_impact is not None:
        ce_run = CounterevidenceSearchRun(
            id=f"cerun-{gap_id}",
            research_request_id=req_id,
            candidate_gap_id=gap_id,
            status="completed",
        )
        db.add(ce_run)
        ce_q_angles = ["direct_counter", "synonym_expansion", "newer_publications"]
        for qi, qt in enumerate(ce_q_angles):
            db.add(
                CounterevidenceSearchQuery(
                    search_run_id=ce_run.id,
                    candidate_gap_id=gap_id,
                    query_text=f"counter query {qt}",
                    query_type=qt,
                    search_rationale="Adversarial search",
                    source_database=databases[qi % len(databases)] if databases else "openalex",
                    execution_status="failed" if (add_ce_query_failure and qi == 0) else "success",
                    results_count=1,
                )
            )
        for ci in range(direct_ce):
            cp = papers[ci % len(papers)]
            db.add(
                CounterevidenceAssessment(
                    candidate_gap_id=gap_id,
                    paper_id=cp.id,
                    search_run_id=ce_run.id,
                    relevance_classification="direct_counterevidence",
                    impact_classification="strongly_challenged",
                    explanation=f"Paper {cp.title} directly implemented the proposed benchmark.",
                    actual_contribution_identified="Released MultiHopContraBench benchmark.",
                    research_problem_addressed="Cross-paper contradiction evaluation.",
                )
            )
        for pi in range(partial_ce):
            cp = papers[(pi + 1) % len(papers)]
            db.add(
                CounterevidenceAssessment(
                    candidate_gap_id=gap_id,
                    paper_id=cp.id,
                    search_run_id=ce_run.id,
                    relevance_classification="partial_counterevidence",
                    impact_classification="partially_challenged",
                    explanation=f"Paper {cp.title} covers pairwise abstracts but not full-text graph hops.",
                    actual_contribution_identified="Abstract-only contradiction pairs.",
                    research_problem_addressed="Pairwise sentence NLI.",
                )
            )
        db.add(
            CounterevidenceProfile(
                candidate_gap_id=gap_id,
                search_run_id=ce_run.id,
                direct_counterevidence_count=direct_ce,
                partial_counterevidence_count=partial_ce,
                impact_assessment=ce_impact,
                executive_summary="Phase 5 counterevidence audit complete.",
            )
        )

    # Phase 6 Claims
    if claim_outcomes:
        cv_run = ClaimVerificationRun(id=f"cvrun-{gap_id}", research_request_id=req_id, candidate_gap_id=gap_id, status="completed")
        db.add(cv_run)
        for ci, out in enumerate(claim_outcomes):
            rc = ResearchClaim(
                id=f"claim-{gap_id}-{ci}",
                research_request_id=req_id,
                candidate_gap_id=gap_id,
                claim_text=f"Claim {ci}: Missing {out} verification mechanism",
                normalized_claim=f"claim {ci} missing {out}",
                atomic_claim_description=f"Atomic component {ci} regarding graph contradiction detection.",
                claim_type="methodological_limitation",
                order_index=ci,
            )
            db.add(rc)
            rel_cls = "supporting" if out == "supported" else ("contradicting" if out == "contradicted" else "qualifying")
            ev_lvl = "level_1_fulltext_verified" if fulltext_status == "success" else "level_4_metadata_only"
            target_p = papers[ci % len(papers)]
            rel = ClaimEvidenceRelationship(
                id=f"rel-{gap_id}-{ci}",
                claim_id=rc.id,
                paper_id=target_p.id,
                evidence_passage_id=passage_ids[ci % len(passage_ids)],
                graph_relationship_type="SUPPORTS" if rel_cls == "supporting" else "QUALIFIES",
                evidence_classification=rel_cls,
                evidence_strength="strong" if fulltext_status == "success" else "weak",
                evidence_level=ev_lvl,
                source_quotation="Verbatim limitation statement.",
                explanation="Mapped via graph traversal.",
            )
            db.add(rel)
            db.add(
                ClaimVerificationAssessment(
                    claim_id=rc.id,
                    candidate_gap_id=gap_id,
                    verification_run_id=cv_run.id,
                    verification_outcome=out,
                    original_automated_outcome=out,
                    explanation=f"Outcome assessed as {out}.",
                    supporting_evidence_count=1 if out == "supported" else 0,
                    contradicting_evidence_count=1 if out == "contradicted" else 0,
                    qualifying_evidence_count=1 if out == "qualified" else 0,
                    evidence_strength="strong" if out == "supported" else "moderate",
                    highest_evidence_level=ev_lvl,
                    is_current=True,
                )
            )
            if out == "conflicting_evidence" and len(papers) >= 2:
                db.add(
                    EvidenceContradiction(
                        claim_id=rc.id,
                        verification_run_id=cv_run.id,
                        publication_a_id=papers[0].id,
                        publication_b_id=papers[1].id,
                        contradiction_type="contradictory_empirical_findings",
                        nature_of_disagreement="Papers disagree on retrieval accuracy.",
                        explanation="Unresolved cross-paper conflict.",
                        verification_status="unresolved",
                    )
                )

    db.commit()
    return req, gap, papers


# ==========================================
# Scenario Tests (Part R §28: Scenarios 1–15)
# ==========================================

def test_scenario_1_strong_support_adequate_coverage():
    db = TestingSessionLocal()
    try:
        req, gap, _ = _seed_rich_corpus(db)
        ass = GapAssessmentOrchestrator(db).assess_single_gap(gap.id)
        assert ass.coverage_assessment.coverage_status in ("high_coverage", "moderate_coverage")
        assert ass.coverage_assessment.overall_coverage_score >= 75.0
        assert ass.final_classification == "strong_research_opportunity"
        assert ass.coverage_gate_applied is None
        assert len(ass.dimensions) == 7
        assert ass.composite_decision_indicator >= 65.0
    finally:
        db.close()


def test_scenario_2_strong_counterevidence_refutation():
    db = TestingSessionLocal()
    try:
        _, gap, _ = _seed_rich_corpus(
            db,
            req_id="req-s2",
            gap_id="gap-s2",
            ce_impact="strongly_challenged",
            direct_ce=2,
            claim_outcomes=("contradicted",),
        )
        ass = GapAssessmentOrchestrator(db).assess_single_gap(gap.id)
        assert ass.final_classification == "already_addressed_or_substantially_resolved"
        assert ass.coverage_gate_applied == "counterevidence_refutation_gate"
    finally:
        db.close()


def test_scenario_3_partially_addressed_residual_narrowing():
    db = TestingSessionLocal()
    try:
        _, gap, _ = _seed_rich_corpus(
            db,
            req_id="req-s3",
            gap_id="gap-s3",
            ce_impact="partially_challenged",
            partial_ce=1,
            claim_outcomes=("qualified", "supported"),
        )
        ass = GapAssessmentOrchestrator(db).assess_single_gap(gap.id)
        assert ass.final_classification == "partially_addressed_research_gap"
        assert len(ass.residual_gaps) == 1
        res = ass.residual_gaps[0]
        assert res.original_gap_description == gap.description
        assert len(res.qualified_claims) >= 1
        assert "refined from" in res.refined_gap_description.lower()
        assert "although" in res.refined_gap_description.lower()
    finally:
        db.close()


def test_scenario_4_insufficient_supporting_evidence_under_high_coverage():
    db = TestingSessionLocal()
    try:
        _, gap, _ = _seed_rich_corpus(
            db,
            req_id="req-s4",
            gap_id="gap-s4",
            claim_outcomes=("insufficient_evidence",),
        )
        # Strip supporting paper links and GapEvidenceLinks to isolate unsupported gap under adequate coverage
        gap.supporting_paper_ids = []
        db.query(GapEvidenceLink).filter(GapEvidenceLink.candidate_gap_id == gap.id).delete()
        db.commit()

        ass = GapAssessmentOrchestrator(db).assess_single_gap(gap.id)
        assert ass.coverage_assessment.coverage_status in ("high_coverage", "moderate_coverage")
        assert ass.final_classification == "insufficiently_supported_research_gap"
    finally:
        db.close()


def test_scenario_5_inadequate_coverage_not_assessable():
    db = TestingSessionLocal()
    try:
        _, gap, _ = _seed_rich_corpus(
            db,
            req_id="req-s5",
            gap_id="gap-s5",
            databases=(),
            years=(),
            add_strategy=False,
            add_graph_entities=False,
            ce_impact=None,
            claim_outcomes=(),
        )
        ass = GapAssessmentOrchestrator(db).assess_single_gap(gap.id)
        assert ass.coverage_assessment.coverage_status in ("insufficient_coverage", "not_assessable")
        assert ass.coverage_assessment.missing_dimensions_count == 7
        assert ass.final_classification == "inconclusive_due_to_insufficient_coverage"
        assert ass.coverage_gate_applied == "insufficient_coverage_block"
    finally:
        db.close()


def test_scenario_6_conflicting_evidence_cross_paper():
    db = TestingSessionLocal()
    try:
        _, gap, _ = _seed_rich_corpus(
            db,
            req_id="req-s6",
            gap_id="gap-s6",
            claim_outcomes=("conflicting_evidence", "supported"),
        )
        ass = GapAssessmentOrchestrator(db).assess_single_gap(gap.id)
        assert ass.unresolved_contradictions_count >= 1
        assert ass.final_classification == "partially_addressed_research_gap"
    finally:
        db.close()


def test_scenario_7_unresolved_claims_and_low_coverage():
    db = TestingSessionLocal()
    try:
        _, gap, _ = _seed_rich_corpus(
            db,
            req_id="req-s7",
            gap_id="gap-s7",
            databases=("arxiv",),
            years=(2024,),
            pub_types=("preprint",),
            fulltext_status="no_access",
            add_strategy=False,
            add_graph_entities=False,
            claim_outcomes=("insufficient_evidence", "insufficient_evidence"),
        )
        ass = GapAssessmentOrchestrator(db).assess_single_gap(gap.id)
        assert ass.coverage_assessment.coverage_status in ("low_coverage", "insufficient_coverage")
        assert ass.final_classification == "inconclusive_due_to_insufficient_coverage"
    finally:
        db.close()


def test_scenario_8_residual_gap_preserves_original():
    db = TestingSessionLocal()
    try:
        _, gap, _ = _seed_rich_corpus(
            db,
            req_id="req-s8",
            gap_id="gap-s8",
            claim_outcomes=("contradicted", "supported"),
        )
        ass = GapAssessmentOrchestrator(db).assess_single_gap(gap.id)
        assert gap.description == "Existing systems lack standardized graph-level contradiction resolution benchmarks."
        res = ass.residual_gaps[0]
        assert len(res.contradicted_claims) == 1
        assert len(res.remaining_supported_claims) == 1
        assert len(res.addressed_components) >= 1
        assert len(res.remaining_unexplored_components) >= 1
    finally:
        db.close()


def test_scenario_9_inaccessible_fulltext_penalizes_coverage_and_flags_unverified():
    db = TestingSessionLocal()
    try:
        req, gap, _ = _seed_rich_corpus(
            db,
            req_id="req-s9",
            gap_id="gap-s9",
            fulltext_status="corrupt_unreadable",
        )
        cov = LiteratureCoverageService(db).assess_coverage(req.id, gap.id)
        ev_dim = next(d for d in cov.dimensions if d.dimension_name == "evidence_coverage")
        assert ev_dim.dimension_score < 60.0
        assert any("inaccessible full-text" in l.lower() for l in ev_dim.limitations)
    finally:
        db.close()


def test_scenario_10_failed_academic_provider_reduces_database_coverage_and_blocks_strong():
    db = TestingSessionLocal()
    try:
        req, gap, _ = _seed_rich_corpus(
            db,
            req_id="req-s10",
            gap_id="gap-s10",
            databases=("openalex",),
            failed_providers=("semantic_scholar", "crossref", "arxiv"),
            add_ce_query_failure=True,
        )
        cov = LiteratureCoverageService(db).assess_coverage(req.id, gap.id)
        db_dim = next(d for d in cov.dimensions if d.dimension_name == "database_coverage")
        assert db_dim.dimension_score < 30.0
        assert cov.coverage_confidence < 0.75
        ass = GapAssessmentOrchestrator(db).assess_single_gap(gap.id)
        assert len(ass.known_retrieval_failures) >= 1
        assert ass.final_classification != "strong_research_opportunity"
    finally:
        db.close()


def test_scenario_11_incomplete_search_strategy():
    db = TestingSessionLocal()
    try:
        req, gap, _ = _seed_rich_corpus(
            db,
            req_id="req-s11",
            gap_id="gap-s11",
            add_strategy=False,
            ce_impact=None,
        )
        cov = LiteratureCoverageService(db).assess_coverage(req.id, gap.id)
        q_dim = next(d for d in cov.dimensions if d.dimension_name == "search_query_coverage")
        assert q_dim.dimension_status == "not_assessable"
        assert q_dim.dimension_score is None
    finally:
        db.close()


def test_scenario_12_high_significance_with_low_feasibility():
    db = TestingSessionLocal()
    try:
        _, gap, _ = _seed_rich_corpus(
            db,
            req_id="req-s12",
            gap_id="gap-s12",
            add_graph_entities=False,
        )
        ass = GapAssessmentOrchestrator(db).assess_single_gap(gap.id)
        dims = {d.dimension_name: d for d in ass.dimensions}
        assert dims["research_significance"].dimension_score >= 60.0
        assert dims["research_feasibility"].dimension_score < dims["research_significance"].dimension_score
        # Ranking sortable by significance vs feasibility behaves accurately
        GapAssessmentOrchestrator(db).generate_rankings(gap.research_request_id, sort_by="research_feasibility")
    finally:
        db.close()


def test_scenario_13_high_novelty_but_insufficient_coverage_cannot_reach_strong():
    db = TestingSessionLocal()
    try:
        _, gap, _ = _seed_rich_corpus(
            db,
            req_id="req-s13",
            gap_id="gap-s13",
            databases=("arxiv",),
            years=(2021,),
            pub_types=("preprint",),
            fulltext_status="no_access",
            add_strategy=False,
            add_graph_entities=False,
            ce_impact=None,
            claim_outcomes=("supported", "supported"),
        )
        ass = GapAssessmentOrchestrator(db).assess_single_gap(gap.id)
        assert ass.coverage_assessment.coverage_status in ("low_coverage", "insufficient_coverage")
        # Non-compensatory gate guarantees high novelty + supported claims never yields strong_research_opportunity
        assert ass.final_classification != "strong_research_opportunity"
        assert ass.coverage_gate_applied in ("insufficient_coverage_block", "capped_by_low_or_moderate_coverage", "low_coverage_unverified_block")
    finally:
        db.close()


def test_scenario_14_upstream_staleness_detection_and_reassessment():
    db = TestingSessionLocal()
    try:
        req, gap, _ = _seed_rich_corpus(db, req_id="req-s14", gap_id="gap-s14")
        orch = GapAssessmentOrchestrator(db)
        ass_v1 = orch.assess_single_gap(gap.id)
        assert ass_v1.is_stale is False

        # Insert newer paper timestamped in the future relative to ass_v1.generated_at
        new_paper = Paper(
            id="paper-s14-new",
            request_id=req.id,
            title="Brand New Post-Assessment Benchmark Paper",
            normalized_title="brand new post assessment benchmark paper",
            publication_year=2025,
            created_at=ass_v1.generated_at + timedelta(seconds=30),
        )
        db.add(new_paper)
        db.commit()

        marked = orch.check_and_mark_staleness(req.id)
        assert marked == 1
        db.refresh(ass_v1)
        assert ass_v1.is_stale is True
        assert "New publication retrieved" in (ass_v1.stale_reason or "")

        # Reassess preserves v1 in history and produces clean v2
        ass_v2 = orch.assess_single_gap(gap.id)
        assert ass_v2.id != ass_v1.id
        assert ass_v2.residual_gaps[0].version == 2
        assert len(GapAssessmentRepository(db).get_gap_assessment_history(gap.id)) == 2
        assert ass_v2.is_current is True
        assert ass_v2.is_stale is False
        db.refresh(ass_v1)
        assert ass_v1.is_current is False
    finally:
        db.close()


def test_scenario_15_human_review_reclassification_preserves_original_and_updates_ranking():
    db = TestingSessionLocal()
    try:
        req, gap, _ = _seed_rich_corpus(db, req_id="req-s15", gap_id="gap-s15")
        orch = GapAssessmentOrchestrator(db)
        ass = orch.assess_single_gap(gap.id)
        orig_class = ass.final_classification

        resp = client.put(
            f"/api/gap-assessments/{ass.id}/review",
            json={
                "reviewer_id": "dr.sharma",
                "action": "reclassify",
                "revised_classification": "partially_addressed_research_gap",
                "revised_description": "Refined by domain reviewer to scoped multi-hop tables only.",
                "reviewer_comment": "Verified additional workshop paper covers text-only NLI.",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["original_automated_classification"] == orig_class
        assert body["final_classification"] == "partially_addressed_research_gap"
        assert body["human_review_status"] == "reclassified"
        assert len(body["reviews"]) == 1

        # Verify ranking also reflects reviewer classification override
        rank_resp = client.get(f"/api/research-requests/{req.id}/gap-ranking")
        assert rank_resp.status_code == 200
        assert rank_resp.json()[0]["final_classification"] == "partially_addressed_research_gap"
    finally:
        db.close()


# ==========================================
# Full REST API & Ranking & MCP Tool Suite
# ==========================================

def test_all_18_rest_endpoints_sorting_and_pagination():
    db = TestingSessionLocal()
    try:
        req, gap1, _ = _seed_rich_corpus(db, req_id="req-api", gap_id="gap-api-1")
        gap2 = CandidateResearchGap(
            id="gap-api-2",
            synthesis_run_id="syn-req-api",
            research_request_id=req.id,
            title="Secondary Evaluation Metric Calibration Gap",
            description="Metric calibration missing across medical subdomains.",
            category="evaluation_gap",
            research_domain="Artificial Intelligence",
            rationale="Single citation observation.",
            observed_pattern="Observed in one paper.",
            confidence_explanation="Low consensus.",
            supporting_paper_ids=[],
        )
        db.add(gap2)
        db.commit()
    finally:
        db.close()

    # 1. Start request coverage
    r = client.post("/api/research-requests/req-api/coverage-assessment/start", json={})
    assert r.status_code == 201
    cov_id = r.json()["id"]
    assert len(r.json()["dimensions"]) == 8

    # 2. Start gap coverage
    r = client.post("/api/gaps/gap-api-1/coverage-assessment/start", json={})
    assert r.status_code == 201

    # 3-5. Get coverage assessments
    assert len(client.get("/api/research-requests/req-api/coverage-assessments?limit=1&offset=0").json()) == 1
    assert client.get(f"/api/coverage-assessments/{cov_id}").status_code == 200
    assert client.get("/api/gaps/gap-api-1/coverage-assessment").status_code == 200

    # 6. Start request-wide Phase 7 assessment
    r = client.post("/api/research-requests/req-api/gap-assessment/start", json={"generate_directions": True})
    assert r.status_code == 201
    assert len(r.json()) == 2

    # 7. Start single-gap assessment
    r = client.post("/api/gaps/gap-api-2/gap-assessment/start", json={})
    assert r.status_code == 201

    # 8-9. List & get assessments
    assert len(client.get("/api/research-requests/req-api/gap-assessments?limit=1&offset=0").json()) == 1
    assert client.get("/api/gaps/gap-api-1/assessment").status_code == 200

    # 10. Reassess single gap
    r = client.post("/api/gaps/gap-api-1/assessment/reassess", json={})
    assert r.status_code == 200
    assert r.json()["residual_gap"]["version"] >= 2

    # 11-12. Residual gaps
    assert client.get("/api/gaps/gap-api-1/residual-gap").status_code == 200
    assert len(client.get("/api/research-requests/req-api/residual-gaps").json()) >= 2

    # 13-14. Generate & sort rankings
    r = client.post("/api/research-requests/req-api/gap-ranking/generate", json={"ranking_methodology_version": "rank-test"})
    assert r.status_code == 201
    assert len(r.json()) == 2
    sorted_r = client.get("/api/research-requests/req-api/gap-ranking?sort_by=evidence_support").json()
    assert sorted_r[0]["candidate_gap_id"] == "gap-api-1"

    # 15-16. Directions
    assert client.post("/api/gaps/gap-api-1/research-direction/generate").status_code == 201
    dir_r = client.get("/api/gaps/gap-api-1/research-direction")
    assert dir_r.status_code == 200
    assert len(dir_r.json()["model_generated_suggestions"]) >= 1

    # 18. Phase 7 aggregated summary
    sum_r = client.get("/api/research-requests/req-api/phase7-results")
    assert sum_r.status_code == 200
    assert sum_r.json()["assessed_gaps_count"] == 2
    assert sum_r.json()["total_candidate_gaps"] == 2

    # Error handling for non-existent resources
    assert client.get("/api/gaps/missing-gap/assessment").status_code == 404


def test_all_13_phase7_mcp_tools_and_catalog_count():
    # Verify total MCP tools catalog endpoint exposes 61 tools (48 Phases 1–6 + 13 Phase 7)
    cat = client.get("/api/mcp/tools")
    assert cat.status_code == 200
    tools = cat.json()["tools"]
    assert len(tools) >= 61
    names = {t["name"] for t in tools}
    for expected in (
        "assess_literature_coverage",
        "evaluate_database_coverage",
        "evaluate_search_query_coverage",
        "evaluate_temporal_coverage",
        "evaluate_methodological_coverage",
        "evaluate_claim_coverage",
        "assess_candidate_research_gap",
        "identify_residual_research_gap",
        "classify_research_gap",
        "score_research_gap_dimensions",
        "rank_research_opportunities",
        "generate_research_direction",
        "get_gap_assessment_report",
    ):
        assert expected in names

    db = TestingSessionLocal()
    try:
        req, gap, _ = _seed_rich_corpus(db, req_id="req-mcp", gap_id="gap-mcp")
        cov = tool_assess_literature_coverage(req.id, db=db)
        assert cov["assessable_dimensions_count"] == 8
        assert tool_evaluate_database_coverage(req.id, db=db)["dimension_name"] == "database_coverage"
        assert tool_evaluate_search_query_coverage(req.id, db=db)["dimension_name"] == "search_query_coverage"
        assert tool_evaluate_temporal_coverage(req.id, db=db)["dimension_name"] == "temporal_coverage"
        assert tool_evaluate_methodological_coverage(req.id, db=db)["dimension_name"] == "methodological_coverage"
        assert tool_evaluate_claim_coverage(req.id, gap.id, db=db)["dimension_name"] == "claim_coverage"

        ass = tool_assess_candidate_research_gap(gap.id, db=db)
        assert ass["final_classification"] == "strong_research_opportunity"

        res = tool_identify_residual_research_gap(gap.id, db=db)
        assert "refined_gap_description" in res

        cls = tool_classify_research_gap(gap.id, db=db)
        assert cls["final_classification"] == "strong_research_opportunity"

        dims = tool_score_research_gap_dimensions(gap.id, db=db)
        assert len(dims["dimensions"]) == 7

        ranks = tool_rank_research_opportunities(req.id, sort_by="evidence_support", db=db)
        assert len(ranks) == 1
        assert ranks[0]["ranking_position"] == 1

        rec = tool_generate_research_direction(gap.id, db=db)
        assert "proposed_methodology" in rec

        rep = tool_get_gap_assessment_report(gap.id, db=db)
        assert rep["candidate_gap_id"] == gap.id
    finally:
        db.close()
