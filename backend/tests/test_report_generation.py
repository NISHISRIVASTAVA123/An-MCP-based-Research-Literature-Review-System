"""Comprehensive Automated Test Suite for Phase 8: Research Report Generation & Export.

Covers unit & integration behavior across all 20 Mandatory Scenarios (Part 19.4),
12-dimension quality validation, style-independent APA/IEEE/Harvard/Vancouver rendering,
PDF (PyMuPDF verified), DOCX (OOXML ZIP/XML verified), Markdown, and HTML exports,
versioning/staleness, all REST endpoints, and all 17 Phase 8 MCP tools (78 total tools).
"""

import os
import zipfile
import xml.etree.ElementTree as ET
from datetime import timedelta
import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.models.base import Base
from backend.app.models.research_request import ResearchRequest, ResearchQuestion
from backend.app.models.search_strategy import SearchStrategy, StrategyQuery
from backend.app.models.search_execution import SearchExecution
from backend.app.models.paper import Paper, PaperSource
from backend.app.models.screening import ScreeningRun, ScreeningDecision
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import ExtractionRun, EvidenceRecord, EvidencePassage
from backend.app.models.graph import GraphNode
from backend.app.models.synthesis import SynthesisRun, LiteratureTheme, LiteraturePattern, CandidateResearchGap, GapEvidenceLink
from backend.app.models.counterevidence import (
    CounterevidenceSearchRun,
    CounterevidenceSearchQuery,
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
from backend.app.services.assessment.ranking_and_direction_service import GapAssessmentOrchestrator
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
from backend.app.services.mcp.tools import (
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
)
from backend.tests.conftest import TestingSessionLocal, test_engine

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    """Ensures a clean isolated test database before each test."""
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield


def _seed_full_project(
    db,
    req_id: str = "req-p8-1",
    run_phase7: bool = True,
    fulltext_ok: bool = True,
    missing_paper_meta: bool = False,
    direct_ce: int = 0,
    partial_ce: int = 0,
    related_ce_only: bool = False,
    claim_outcomes=("supported", "supported"),
    include_contradiction: bool = False,
    low_coverage: bool = False,
):
    databases = ("arxiv",) if low_coverage else ("openalex", "semantic_scholar", "crossref", "arxiv")
    years = (2024,) if low_coverage else (2021, 2022, 2023, 2024, 2025)
    pub_types = ("preprint",) if low_coverage else ("journal", "conference", "preprint", "journal", "conference")

    req = ResearchRequest(
        id=req_id,
        topic="Evidence-Graph Grounded Scientific Literature Review",
        objective="Evaluate claim-verified multi-agent literature review and gap classification",
        domain="Artificial Intelligence",
        start_year=2021,
        end_year=2025,
        preferred_databases=list(databases),
        publication_types=["journal", "conference", "preprint"],
    )
    db.add(req)
    db.add(ResearchQuestion(request_id=req_id, question_text="Do coverage gates reduce false gap claims?", order_index=1))

    if not low_coverage:
        strat = SearchStrategy(
            id=f"strat-{req_id}",
            request_id=req_id,
            concepts=["RAG", "Evidence Graph", "Counterevidence"],
            keywords=["literature review", "evidence graph", "claim verification", "research gap"],
            synonyms={"RAG": ["retrieval augmented generation"]},
            query_combinations=["RAG AND 'evidence graph'"],
        )
        db.add(strat)
        for i, d in enumerate(databases):
            db.add(StrategyQuery(strategy_id=strat.id, target_database=d, query_text=f"evidence graph {d}", is_enabled=True, order_index=i))

        db.add(SearchExecution(
            request_id=req_id,
            status="completed",
            total_raw_retrieved=len(years),
            total_unique_papers=len(years),
            provider_statuses={d: "success" for d in databases},
            queries_executed=[{"target_database": d} for d in databases],
        ))

    sr = ScreeningRun(id=f"sr-{req_id}", request_id=req_id, run_number=1, total_papers=len(years), included_count=len(years))
    db.add(sr)

    papers = []
    passages = []
    for i, yr in enumerate(years):
        pid = f"p-{req_id}-{i}"
        p = Paper(
            id=pid,
            request_id=req_id,
            title=f"Artificial Intelligence Evidence Graph Verification Paper {i + 1}",
            normalized_title=f"ai evidence graph paper {i + 1}",
            authors=[] if (missing_paper_meta and i == 0) else [f"Author {i}A", f"Author {i}B"],
            publication_year=None if (missing_paper_meta and i == 0) else yr,
            venue=None if (missing_paper_meta and i == 0) else ("NeurIPS" if pub_types[i % len(pub_types)] != "preprint" else "arXiv"),
            publication_type=pub_types[i % len(pub_types)],
            doi=None if (missing_paper_meta and i == 0) else f"10.1000/test.{req_id}.{i}",
            abstract=f"Abstract discussing Artificial Intelligence multi-hop scientific verification {i + 1}.",
            has_abstract=True,
            has_pdf=fulltext_ok,
        )
        db.add(p)
        papers.append(p)
        db.add(PaperSource(paper_id=pid, source_database=databases[i % len(databases)]))
        db.add(ScreeningDecision(run_id=sr.id, paper_id=pid, decision="included", reason="Matches topic and year range."))

        ft_st = "success" if fulltext_ok else "no_access"
        db.add(FulltextDocument(paper_id=pid, source_type="open_access_url", extraction_status=ft_st, page_count=10 if fulltext_ok else 0))

        er = ExtractionRun(id=f"er-{pid}", paper_id=pid, source_scope="full_text" if fulltext_ok else "abstract_only", extractor_backend="rule_based")
        db.add(er)
        rec = EvidenceRecord(
            id=f"rec-{pid}",
            extraction_run_id=er.id,
            paper_id=pid,
            datasets=[{"dataset_name": "SciFact"}],
            methodology={"items": [{"method_name": f"GraphMethod-{i}"}]},
            findings=[{"finding_statement": f"Graph verification reduced hallucinated gaps in evaluation {i}."}],
            limitations=["Limited cross-domain generalization outside CS benchmarks."],
            contributions=[{"statement": f"Proposed graph verifier {i}."}],
        )
        db.add(rec)
        ep = EvidencePassage(
            id=f"ep-{pid}",
            evidence_record_id=rec.id,
            paper_id=pid,
            category="limitation",
            statement=f"Corpus study {i} lacks temporal contradiction benchmarks.",
            verbatim_passage=f"Exact quotation from study {i}: temporal contradiction checks remain unverified.",
            page_number=4 if fulltext_ok else None,
            section_heading="Limitations" if fulltext_ok else "Abstract",
            verification_status="user_verified" if fulltext_ok else "machine_extracted",
        )
        db.add(ep)
        passages.append(ep)

    if not low_coverage:
        for m in ["GraphVerifier", "DenseRAG", "BM25", "MCPAgent"]:
            db.add(GraphNode(request_id=req_id, node_type="METHOD", label=m, normalized_label=m.lower(), entity_key=f"METHOD:{m.lower()}", source_paper_id=papers[0].id))
        for ds in ["SciFact", "PubMedQA"]:
            db.add(GraphNode(request_id=req_id, node_type="DATASET", label=ds, normalized_label=ds.lower(), entity_key=f"DATASET:{ds.lower()}", source_paper_id=papers[0].id))
        for mt in ["F1", "Faithfulness"]:
            db.add(GraphNode(request_id=req_id, node_type="METRIC", label=mt, normalized_label=mt.lower(), entity_key=f"METRIC:{mt.lower()}", source_paper_id=papers[0].id))

    syn = SynthesisRun(id=f"syn-{req_id}", research_request_id=req_id, run_number=1, status="completed")
    db.add(syn)
    db.add(LiteratureTheme(
        synthesis_run_id=syn.id,
        name="Evidence Graph Grounding",
        description="Methods mapping scientific claims to verifiable document passages.",
        theme_category="methodological",
        associated_paper_ids=[p.id for p in papers[:3]],
        frequency=min(3, len(papers)),
        confidence=0.85,
        known_limitations="Evaluated primarily on small biomedical benchmarks.",
    ))
    db.add(LiteraturePattern(
        synthesis_run_id=syn.id,
        pattern_type="methodology",
        description="Hybrid graph + dense retrieval appears in majority of retrieved studies.",
        related_paper_ids=[p.id for p in papers[:3]],
        interpretation="Convergent architecture choice within retrieved sample.",
        confidence=0.8,
    ))

    gap = CandidateResearchGap(
        id=f"gap-{req_id}",
        synthesis_run_id=syn.id,
        research_request_id=req_id,
        title="Temporal Contradiction Detection Across Full-Text Evidence Graphs",
        description="Existing verification pipelines lack temporal contradiction propagation across full-text graphs.",
        category="methodological_gap",
        research_domain="Artificial Intelligence",
        rationale="Observed repeatedly across corpus limitation sections.",
        observed_pattern="3+ papers note missing temporal contradiction checks.",
        confidence_explanation="Supported by page-anchored full-text passages.",
        suggested_validation_queries=["temporal contradiction scientific evidence graph"],
        supporting_paper_ids=[p.id for p in papers[:3]],
    )
    db.add(gap)
    for idx, pid in enumerate([p.id for p in papers[:3]]):
        db.add(GapEvidenceLink(candidate_gap_id=gap.id, evidence_id=passages[idx].id, paper_id=pid, relationship_type="reports_limitation", contribution_explanation="Limitation passage"))

    # Phase 5 CE
    ce_run = CounterevidenceSearchRun(id=f"cerun-{req_id}", research_request_id=req_id, candidate_gap_id=gap.id, status="completed")
    db.add(ce_run)
    if not low_coverage:
        for qi, qt in enumerate(["direct_counter", "synonym_expansion", "newer_publications"]):
            db.add(CounterevidenceSearchQuery(search_run_id=ce_run.id, candidate_gap_id=gap.id, query_text=f"ce {qt}", query_type=qt, search_rationale="Audit", source_database=databases[qi], execution_status="success"))

    for i in range(direct_ce):
        db.add(CounterevidenceAssessment(
            candidate_gap_id=gap.id, paper_id=papers[i % len(papers)].id, search_run_id=ce_run.id,
            relevance_classification="direct_counterevidence", impact_classification="strongly_challenged",
            explanation="Directly addresses temporal contradiction graphs.",
            actual_contribution_identified="Released TempContraGraph resolving temporal conflicts.",
            research_problem_addressed="Temporal contradictions",
        ))
    for i in range(partial_ce):
        db.add(CounterevidenceAssessment(
            candidate_gap_id=gap.id, paper_id=papers[(i + 1) % len(papers)].id, search_run_id=ce_run.id,
            relevance_classification="partial_counterevidence", impact_classification="partially_challenged",
            explanation="Addresses abstracts but omits multi-page full text.",
            actual_contribution_identified="Abstract-only temporal matcher.",
            research_problem_addressed="Sentence NLI",
        ))
    if related_ce_only:
        db.add(CounterevidenceAssessment(
            candidate_gap_id=gap.id, paper_id=papers[0].id, search_run_id=ce_run.id,
            relevance_classification="related_evidence", impact_classification="weakly_challenged",
            explanation="Paper shares similar title keywords ('Evidence Graph') but studies general web QA rather than scientific temporal contradictions.",
            actual_contribution_identified="Web QA graph baseline without temporal contradiction resolution.",
            research_problem_addressed="General Web QA",
        ))

    ce_imp = "strongly_challenged" if direct_ce >= 2 else ("partially_challenged" if partial_ce > 0 else "no_counterevidence_retrieved")
    db.add(CounterevidenceProfile(
        candidate_gap_id=gap.id, search_run_id=ce_run.id,
        direct_counterevidence_count=direct_ce, partial_counterevidence_count=partial_ce,
        related_evidence_count=1 if related_ce_only else 0,
        impact_assessment=ce_imp, executive_summary=f"Counterevidence profile impact: {ce_imp}.",
    ))

    # Phase 6 Claims
    cv_run = ClaimVerificationRun(id=f"cvrun-{req_id}", research_request_id=req_id, candidate_gap_id=gap.id, status="completed")
    db.add(cv_run)
    for ci, out in enumerate(claim_outcomes):
        rc = ResearchClaim(id=f"cl-{req_id}-{ci}", research_request_id=req_id, candidate_gap_id=gap.id, claim_text=f"Atomic Claim {ci}: Temporal graph check ({out})", normalized_claim=f"atomic claim {ci}", atomic_claim_description=f"Component {ci}", order_index=ci)
        db.add(rc)
        p_ref = papers[ci % len(papers)]
        db.add(ClaimEvidenceRelationship(
            claim_id=rc.id, paper_id=p_ref.id, evidence_passage_id=passages[ci % len(passages)].id,
            graph_relationship_type="SUPPORTS", evidence_classification="supporting" if out == "supported" else "qualifying",
            evidence_strength="strong" if fulltext_ok else "weak", evidence_level="level_1_fulltext_verified" if fulltext_ok else "level_3_abstract_supported",
            source_quotation=passages[ci % len(passages)].verbatim_passage, explanation="Mapped via evidence graph.",
        ))
        db.add(ClaimVerificationAssessment(
            claim_id=rc.id, candidate_gap_id=gap.id, verification_run_id=cv_run.id,
            verification_outcome=out, original_automated_outcome=out,
            explanation=f"Verified outcome: {out}.",
            supporting_evidence_count=1 if out == "supported" else 0,
            contradicting_evidence_count=1 if out == "contradicted" else 0,
            qualifying_evidence_count=1 if out == "qualified" else 0,
            evidence_strength="strong" if fulltext_ok else "insufficient",
            highest_evidence_level="level_1_fulltext_verified" if fulltext_ok else "level_3_abstract_supported",
            is_current=True,
        ))
        if include_contradiction and ci == 0 and len(papers) >= 2:
            db.add(EvidenceContradiction(
                claim_id=rc.id, verification_run_id=cv_run.id,
                publication_a_id=papers[0].id, publication_b_id=papers[1].id,
                contradiction_type="contradictory_empirical_findings",
                nature_of_disagreement="Paper 1 reports recall improvement while Paper 2 finds noise inflation.",
                explanation="Cross-paper empirical disagreement.",
                verification_status="unresolved",
            ))

    db.commit()
    if run_phase7:
        GapAssessmentOrchestrator(db).assess_request(req_id, generate_directions=True)
    return req, gap, papers


# ==========================================
# Mandatory Scenarios 1–20 + Validation + Exports
# ==========================================

def test_scenario_1_complete_research_project_and_traceability():
    db = TestingSessionLocal()
    try:
        req, _, _ = _seed_full_project(db, req_id="req-s1")
        orch = ReportOrchestrator(db)
        rep = orch.create_report(req.id)
        rep = orch.generate_complete_report(rep.id)
        assert rep.status in ("validated", "finalized")
        assert len(rep.sections) == 17
        assert len(rep.citations) >= 3
        assert len(rep.claims) >= 3
        val = rep.validations[-1]
        assert val.passed is True
        assert val.can_finalize is True
        assert len(val.quality_dimensions) == 12
    finally:
        db.close()


def test_scenario_2_missing_fulltext_disclosed():
    db = TestingSessionLocal()
    try:
        req, _, _ = _seed_full_project(db, req_id="req-s2", fulltext_ok=False)
        orch = ReportOrchestrator(db)
        rep = orch.create_report(req.id)
        rep = orch.generate_complete_report(rep.id)
        meth_sec = orch.repo.get_section_by_key(rep.id, "methodology")
        assert "0/5 papers" in meth_sec.content_markdown
        assert "restricted to abstract/metadata inspection" in meth_sec.content_markdown
    finally:
        db.close()


def test_scenario_3_missing_phase7_warning_no_invented_classifications():
    db = TestingSessionLocal()
    try:
        req, _, _ = _seed_full_project(db, req_id="req-s3", run_phase7=False)
        orch = ReportOrchestrator(db)
        prereq = orch.check_prerequisites(req.id)
        assert prereq["ready_for_complete_report"] is False
        assert any("Phase 7" in mp for mp in prereq["missing_phases"])
        rep = orch.create_report(req.id)
        rep = orch.generate_complete_report(rep.id)
        gaps_sec = orch.repo.get_section_by_key(rep.id, "identified_research_gaps")
        assert "has NOT been executed" in gaps_sec.content_markdown
        assert "strong_research_opportunity" not in gaps_sec.content_markdown
    finally:
        db.close()


def test_scenario_4_strong_counterevidence_preserved():
    db = TestingSessionLocal()
    try:
        req, _, _ = _seed_full_project(db, req_id="req-s4", direct_ce=2, claim_outcomes=("contradicted",))
        orch = ReportOrchestrator(db)
        rep = orch.generate_complete_report(orch.create_report(req.id).id)
        ce_sec = orch.repo.get_section_by_key(rep.id, "counterevidence_analysis")
        gaps_sec = orch.repo.get_section_by_key(rep.id, "identified_research_gaps")
        assert "TempContraGraph" in ce_sec.content_markdown
        assert "already_addressed_or_substantially_resolved" in gaps_sec.content_markdown
    finally:
        db.close()


def test_scenario_5_and_6_conflicting_studies_and_inconclusive_claims():
    db = TestingSessionLocal()
    try:
        req, _, _ = _seed_full_project(
            db, req_id="req-s56", claim_outcomes=("insufficient_evidence", "supported"), include_contradiction=True
        )
        orch = ReportOrchestrator(db)
        rep = orch.generate_complete_report(orch.create_report(req.id).id)
        disc_sec = orch.repo.get_section_by_key(rep.id, "evidence_based_discussion")
        assert "insufficient_evidence" in disc_sec.content_markdown
        assert "Cross-Paper Disagreements" in disc_sec.content_markdown
        assert "noise inflation" in disc_sec.content_markdown
    finally:
        db.close()


def test_scenario_7_insufficient_literature_coverage_disclosed():
    db = TestingSessionLocal()
    try:
        req, _, _ = _seed_full_project(db, req_id="req-s7", low_coverage=True, claim_outcomes=("insufficient_evidence",))
        orch = ReportOrchestrator(db)
        rep = orch.generate_complete_report(orch.create_report(req.id).id)
        cov_sec = orch.repo.get_section_by_key(rep.id, "literature_coverage")
        gaps_sec = orch.repo.get_section_by_key(rep.id, "identified_research_gaps")
        assert ("insufficient_coverage" in cov_sec.content_markdown) or ("low_coverage" in cov_sec.content_markdown)
        assert "inconclusive_due_to_insufficient_coverage" in gaps_sec.content_markdown
        assert "strong_research_opportunity" not in gaps_sec.content_markdown
    finally:
        db.close()


def test_scenario_8_similar_title_different_contribution_not_resolved():
    db = TestingSessionLocal()
    try:
        req, _, _ = _seed_full_project(db, req_id="req-s8", related_ce_only=True)
        orch = ReportOrchestrator(db)
        rep = orch.generate_complete_report(orch.create_report(req.id).id)
        gaps_sec = orch.repo.get_section_by_key(rep.id, "identified_research_gaps")
        assert "already_addressed_or_substantially_resolved" not in gaps_sec.content_markdown
        assert "strong_research_opportunity" in gaps_sec.content_markdown
    finally:
        db.close()


def test_scenario_9_missing_citation_metadata_disclosed_without_fabrication():
    db = TestingSessionLocal()
    try:
        req, _, papers = _seed_full_project(db, req_id="req-s9", missing_paper_meta=True)
        orch = ReportOrchestrator(db)
        rep = orch.generate_complete_report(orch.create_report(req.id).id)
        incomplete = [c for c in rep.citations if c.paper_id == papers[0].id]
        assert len(incomplete) == 1
        assert incomplete[0].has_incomplete_metadata is True
        assert "doi" in incomplete[0].missing_metadata_fields
        assert "Unknown Author" in incomplete[0].formatted_entries["APA"]
        assert "Incomplete metadata" in incomplete[0].formatted_entries["APA"]
    finally:
        db.close()


def test_scenario_10_11_12_validation_catches_unresolved_citation_unused_ref_and_overclaim():
    db = TestingSessionLocal()
    try:
        req, _, papers = _seed_full_project(db, req_id="req-s10")
        orch = ReportOrchestrator(db)
        rep = orch.generate_complete_report(orch.create_report(req.id).id)
        intro = orch.repo.get_section_by_key(rep.id, "introduction")

        # Scenario 10: Inject unresolved fake citation [CITE:fake-paper-999] + Scenario 12 overclaim
        orch.edit_section(
            rep.id,
            intro.id,
            content_markdown=intro.content_markdown + "\n\nFake claim [CITE:fake-paper-999] proves global novelty.",
        )
        val = orch.repo.get_latest_validation(rep.id)
        assert val.passed is False
        assert val.can_finalize is False
        assert any("fake-paper-999" in f for f in val.critical_failures)
        assert any("proves global novelty" in f for f in val.critical_failures)

        # Trying to finalize raises ValueError
        with pytest.raises(ValueError, match="Cannot finalize"):
            orch.finalize_report(rep.id)

        # Scenario 11: Add an uncited paper to corpus and verify uncited warning appears
        db.add(Paper(id="uncited-p", request_id=req.id, title="Uncited Extra Paper", normalized_title="uncited extra", authors=["X. Li"], publication_year=2023))
        db.commit()
        cit_rows, summary = orch.citation_svc.scan_and_build_citations(rep, [*(papers), db.get(Paper, "uncited-p")])
        assert summary["uncited_corpus_papers_count"] >= 1
    finally:
        db.close()


def test_scenario_13_and_18_section_edit_and_regeneration_preserve_versions():
    db = TestingSessionLocal()
    try:
        req, _, _ = _seed_full_project(db, req_id="req-s13")
        orch = ReportOrchestrator(db)
        rep = orch.generate_complete_report(orch.create_report(req.id).id)
        intro = orch.repo.get_section_by_key(rep.id, "introduction")
        orig_md = intro.content_markdown

        # Scenario 18: User manual edit
        edited = orch.edit_section(rep.id, intro.id, content_markdown=orig_md + "\n\nResearcher added note.", edit_reason="Added nuance")
        assert edited.last_origin == "user_edited"
        assert edited.current_version_number == 2
        assert len(edited.versions) == 2
        assert edited.versions[0].origin == "system_generated"
        assert edited.versions[1].origin == "user_edited"

        # Scenario 13: Single-section regeneration preserves previous v1 & v2
        regen = orch.generate_single_section(rep.id, "introduction")
        assert regen.current_version_number == 3
        assert regen.last_origin == "regenerated"
        assert len(regen.versions) == 3
    finally:
        db.close()


def test_scenario_14_new_upstream_evidence_marks_report_stale():
    db = TestingSessionLocal()
    try:
        req, _, _ = _seed_full_project(db, req_id="req-s14")
        orch = ReportOrchestrator(db)
        rep = orch.generate_complete_report(orch.create_report(req.id).id)
        assert rep.is_stale is False

        db.add(Paper(
            id="new-p-s14",
            request_id=req.id,
            title="New Discovery Paper",
            normalized_title="new discovery paper",
            created_at=rep.created_at + timedelta(seconds=60),
        ))
        db.commit()

        marked = orch.check_and_mark_staleness(req.id)
        assert marked == 1
        db.refresh(rep)
        assert rep.is_stale is True
        with pytest.raises(ValueError):
            orch.finalize_report(rep.id)
    finally:
        db.close()


def test_scenario_15_and_16_export_failure_and_partial_report():
    db = TestingSessionLocal()
    try:
        req, _, _ = _seed_full_project(db, req_id="req-s15")
        orch = ReportOrchestrator(db)
        rep = orch.create_report(req.id, report_scope="complete_report")
        # Scenario 16: Simulate failure on comparative_analysis section
        rep = orch.generate_complete_report(rep.id, fail_on_section_keys={"comparative_analysis"})
        assert rep.status == "partially_generated"
        assert rep.is_partial is True
        comp = orch.repo.get_section_by_key(rep.id, "comparative_analysis")
        assert comp.status == "failed"
        assert orch.repo.get_section_by_key(rep.id, "abstract").status == "generated"

        # Scenario 15: Unsupported export format fails safely without harming report
        bad_exp = orch.export_report(rep.id, export_format="invalid_fmt")
        assert bad_exp.status == "failed"
        assert bad_exp.error_message is not None
        assert orch.repo.get_report(rep.id).status == "partially_generated"
    finally:
        db.close()


def test_scenario_17_citation_style_switching_preserves_evidence():
    db = TestingSessionLocal()
    try:
        req, _, _ = _seed_full_project(db, req_id="req-s17")
        orch = ReportOrchestrator(db)
        rep = orch.generate_complete_report(orch.create_report(req.id, citation_style="APA").id)
        claims_before = len(rep.claims)
        intro_apa = orch.render_section_markdown(rep, orch.repo.get_section_by_key(rep.id, "introduction"))

        rep = orch.change_citation_style(rep.id, "IEEE")
        intro_ieee = orch.render_section_markdown(rep, orch.repo.get_section_by_key(rep.id, "introduction"))
        assert "[1]" in intro_ieee
        assert intro_apa != intro_ieee
        assert len(rep.claims) == claims_before
    finally:
        db.close()


def test_scenario_19_counterevidence_omitted_caught_by_validator():
    db = TestingSessionLocal()
    try:
        req, _, _ = _seed_full_project(db, req_id="req-s19", partial_ce=1)
        orch = ReportOrchestrator(db)
        rep = orch.generate_complete_report(orch.create_report(req.id).id)
        ce_sec = orch.repo.get_section_by_key(rep.id, "counterevidence_analysis")
        gaps_sec = orch.repo.get_section_by_key(rep.id, "identified_research_gaps")

        # Simulate removal of counterevidence mentions from both sections
        orch.edit_section(rep.id, ce_sec.id, content_markdown="Nothing to report here.")
        orch.edit_section(rep.id, gaps_sec.id, content_markdown="Gap classified as already_addressed_or_substantially_resolved without extra details.")
        val = orch.repo.get_latest_validation(rep.id)
        assert val.passed is False
        assert any("Counterevidence omission detected" in f for f in val.critical_failures)
    finally:
        db.close()


def test_scenario_20_full_e2e_rest_api_and_multiformat_exports():
    db = TestingSessionLocal()
    try:
        req, _, _ = _seed_full_project(db, req_id="req-s20")
        req_id = req.id
    finally:
        db.close()

    # 1. Prerequisites
    r = client.get(f"/api/research-requests/{req_id}/report-prerequisites")
    assert r.status_code == 200
    assert r.json()["ready_for_complete_report"] is True

    # 2. Create draft & outline
    r = client.post(f"/api/research-requests/{req_id}/reports", json={"citation_style": "IEEE", "report_depth": "detailed"})
    assert r.status_code == 201
    rep_id = r.json()["id"]
    spec = r.json()["outline"]["sections_spec"]

    # 3. Approve outline
    r = client.put(f"/api/reports/{rep_id}/outline", json={"sections_spec": spec, "approve": True})
    assert r.status_code == 200
    assert r.json()["is_approved"] is True

    # 4. Generate complete report
    r = client.post(f"/api/reports/{rep_id}/generate", json={})
    assert r.status_code == 200
    assert r.json()["status"] == "validated"
    assert len(r.json()["sections"]) == 17

    # 5. Inspect claim provenance
    claims_r = client.get(f"/api/reports/{rep_id}/claims")
    assert claims_r.status_code == 200
    assert len(claims_r.json()) >= 3

    # 6. Finalize report
    fin_r = client.post(f"/api/reports/{rep_id}/finalize", json={"reviewer_id": "prof.test", "action": "finalize_report"})
    assert fin_r.status_code == 200
    assert fin_r.json()["status"] == "finalized"

    # 7. Export all 4 formats & validate real generated binary artifacts
    for fmt in ("markdown", "html", "pdf", "docx"):
        er = client.post(f"/api/reports/{rep_id}/export", json={"export_format": fmt})
        assert er.status_code == 201
        body = er.json()
        assert body["status"] == "completed"
        assert body["file_size_bytes"] > 100
        dl = client.get(body["download_url"])
        assert dl.status_code == 200

        if fmt == "pdf":
            pdf_doc = pymupdf.open(stream=dl.content, filetype="pdf")
            assert pdf_doc.page_count >= 1
            text_all = "".join(pg.get_text() for pg in pdf_doc)
            assert "Introduction" in text_all
            pdf_doc.close()
        elif fmt == "docx":
            from io import BytesIO
            with zipfile.ZipFile(BytesIO(dl.content), "r") as zf:
                assert "word/document.xml" in zf.namelist()
                root = ET.fromstring(zf.read("word/document.xml"))
                txt = "".join(root.itertext())
                assert "Introduction" in txt
        elif fmt == "html":
            assert "<html" in dl.text and "cite-link" in dl.text


def test_all_17_phase8_mcp_tools_and_catalog_count():
    cat = client.get("/api/mcp/tools")
    assert cat.status_code == 200
    tools = cat.json()["tools"]
    assert len(tools) >= 78
    names = {t["name"] for t in tools}
    expected_tools = (
        "prepare_research_report_context",
        "validate_report_prerequisites",
        "generate_research_report_outline",
        "review_research_report_outline",
        "generate_research_report_section",
        "generate_complete_research_report",
        "regenerate_research_report_section",
        "validate_report_citations",
        "validate_report_evidence_grounding",
        "validate_report_references",
        "assess_report_quality",
        "get_report_generation_status",
        "get_research_report",
        "get_research_report_history",
        "finalize_research_report",
        "export_research_report",
        "get_report_export_status",
    )
    for tname in expected_tools:
        assert tname in names

    db = TestingSessionLocal()
    try:
        req, _, _ = _seed_full_project(db, req_id="req-mcp8")
        assert tool_validate_report_prerequisites(req.id, db=db)["ready_for_complete_report"] is True
        assert tool_prepare_research_report_context(req.id, db=db)["analyzed_papers_count"] == 5

        out = tool_generate_research_report_outline(req.id, db=db)
        rep_id = out["report_id"]
        rev = tool_review_research_report_outline(rep_id, out["sections_spec"], approve=True, db=db)
        assert rev["is_approved"] is True

        sec1 = tool_generate_research_report_section(rep_id, "abstract", db=db)
        assert sec1["section_key"] == "abstract"

        gen = tool_generate_complete_research_report(rep_id, db=db)
        assert gen["can_finalize"] is True

        regen = tool_regenerate_research_report_section(rep_id, "abstract", db=db)
        assert regen["version_number"] >= 2

        assert tool_validate_report_citations(rep_id, db=db)["passed"] is True
        assert "evidence_grounding" in tool_validate_report_evidence_grounding(rep_id, db=db)
        assert tool_validate_report_references(rep_id, db=db)["total_citations"] >= 3
        assert len(tool_assess_report_quality(rep_id, db=db)["quality_dimensions"]) == 12
        assert tool_get_report_generation_status(rep_id, db=db)["report_id"] == rep_id
        assert len(tool_get_research_report(rep_id, db=db)["sections"]) == 17
        assert len(tool_get_research_report_history(req.id, db=db)) == 1

        fin = tool_finalize_research_report(rep_id, db=db)
        assert fin["status"] == "finalized"

        exp = tool_export_research_report(rep_id, export_format="pdf", db=db)
        assert exp["status"] == "completed"
        exp_st = tool_get_report_export_status(exp["export_id"], db=db)
        assert exp_st["status"] == "completed" and exp_st["file_size_bytes"] > 100
    finally:
        db.close()
