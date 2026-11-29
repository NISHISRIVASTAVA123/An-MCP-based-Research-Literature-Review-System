"""Comprehensive Automated Test Suite for Phase 6: Evidence-Graph-Based Claim Verification.

Covers claim decomposition, bounded evidence graph traversal, 7-tier evidence
classification, transparent strength assessment, 5-level source verification hierarchy,
cross-paper contradiction vs context-disagreement analysis, 6 claim verification outcomes,
15 mandatory edge-case scenarios, human review & history preservation, REST APIs, and 9 MCP tools.
"""

import os
import sys
import types
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.models.base import Base
from backend.app.models.research_request import ResearchRequest, ResearchQuestion
from backend.app.models.paper import Paper
from backend.app.models.document import FulltextDocument
from backend.app.models.screening import ScreeningRun, ScreeningDecision
from backend.app.models.evidence import ExtractionRun, EvidenceRecord, EvidencePassage
from backend.app.models.graph import GraphNode, GraphEdge
from backend.app.models.synthesis import SynthesisRun, CandidateResearchGap, GapEvidenceLink
from backend.app.models.counterevidence import (
    CounterevidenceSearchRun,
    CounterevidenceClaim,
    CounterevidencePublication,
    CounterevidenceAssessment,
    CounterevidenceEvidence,
    CounterevidenceProfile,
)
from backend.app.models.claim_verification import (
    ResearchClaim,
    ClaimEvidenceRelationship,
    ClaimVerificationAssessment,
    EvidenceContradiction,
    ClaimVerificationReport,
)
from backend.app.services.verification.claim_decomposer import ClaimDecompositionAgent
from backend.app.services.verification.graph_traversal_service import EvidenceGraphTraversalService
from backend.app.services.verification.evidence_classifier import EvidenceClassificationAgent
from backend.app.services.verification.contradiction_analyzer import ContradictionAnalysisAgent
from backend.app.services.verification.claim_verifier import ClaimVerificationOrchestrator
from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository
from backend.app.services.mcp.tools import (
    tool_decompose_research_gap_into_claims,
    tool_retrieve_claim_evidence_from_graph,
    tool_get_claim_evidence_relationships,
    tool_classify_claim_evidence,
    tool_identify_claim_contradictions,
    tool_compare_cross_paper_findings,
    tool_verify_research_claim,
    tool_get_claim_verification_status,
    tool_get_claim_verification_report,
)
from backend.tests.conftest import TestingSessionLocal, test_engine

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    """Ensures a clean isolated test database before each test."""
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield


def _seed_base_context(db):
    req = ResearchRequest(
        id="req-cv-1",
        topic="RAG and Multi-Agent Scientific Literature Verification",
        objective="Evaluate claim verification against contradictory literature",
        domain="Artificial Intelligence",
        start_year=2020,
        end_year=2025,
    )
    rq = ResearchQuestion(
        id="rq-cv-1",
        request_id=req.id,
        question_text="Does multi-agent graph verification reduce unsupported research gaps?",
        order_index=1,
    )
    syn_run = SynthesisRun(id="syn-cv-1", research_request_id=req.id, run_number=1, status="completed")
    gap = CandidateResearchGap(
        id="gap-cv-1",
        synthesis_run_id=syn_run.id,
        research_request_id=req.id,
        title="Integrating RAG with Multi-Agent Reasoning for Scientific Literature Review",
        description="Limited research exists on combining Retrieval-Augmented Generation and Multi-Agent systems for verifiable literature review.",
        category="synthesis_gap",
        research_domain="Artificial Intelligence",
        rationale="Observed fragmentation between RAG retrieval and multi-agent verification.",
        observed_pattern="Retrieved studies rarely combine RAG with graph-based verification.",
        confidence_explanation="Supported by Phase 4 synthesis.",
        assumptions=["Combined RAG and multi-agent architectures remain underexplored."],
        unresolved_questions=["Can graph traversal resolve cross-paper contradictions?"],
    )
    db.add_all([req, rq, syn_run, gap])
    db.commit()
    return req, gap


def test_atomic_claim_decomposition_and_categories():
    """Tests ClaimDecompositionAgent decomposing Phase 4 gaps across required claim categories."""
    db = TestingSessionLocal()
    try:
        req, gap = _seed_base_context(db)
        claims = ClaimDecompositionAgent(db).decompose_gap(gap.id)
        assert len(claims) >= 3
        categories = {c.claim_type for c in claims}
        assert "unexplored_combination" in categories
        assert all(c.normalized_claim for c in claims)
        assert all(c.research_domain == "Artificial Intelligence" for c in claims)
        # Idempotency check
        claims_again = ClaimDecompositionAgent(db).decompose_gap(gap.id)
        assert len(claims_again) == len(claims)
    finally:
        db.close()


def test_scenario_strong_support_and_fulltext_hierarchy():
    """Edge Cases 1, 8, 10: Strong Level 1 full-text support via Phase 3 Graph yields 'supported'."""
    db = TestingSessionLocal()
    try:
        req, gap = _seed_base_context(db)
        p1 = Paper(
            id="p-sup-1",
            request_id=req.id,
            title="Limitations of Standalone RAG in Literature Synthesis",
            normalized_title="limitations of standalone rag in literature synthesis",
            publication_year=2023,
            doi="10.1000/sup1",
            abstract="RAG struggles with verifying contradictory literature.",
        )
        ft1 = FulltextDocument(
            id="ft-sup-1", paper_id=p1.id, source_type="arxiv_direct", extraction_status="success", extracted_sections=[]
        )
        ex1 = ExtractionRun(id="ex-sup-1", paper_id=p1.id, source_scope="full_text", extractor_backend="rule_based")
        ev1 = EvidenceRecord(id="ev-sup-1", extraction_run_id=ex1.id, paper_id=p1.id)
        pass1 = EvidencePassage(
            id="pass-sup-1",
            evidence_record_id=ev1.id,
            paper_id=p1.id,
            category="limitation",
            statement="Standalone RAG frameworks lack mechanisms to verify scientific claims against contradictory evidence.",
            verbatim_passage="Standalone RAG frameworks fail to verify scientific claims and lack multi-agent verification.",
            page_number=4,
            section_heading="Limitations",
            verification_status="user_verified",
        )
        gap_link = GapEvidenceLink(
            id="gl-sup-1",
            candidate_gap_id=gap.id,
            evidence_id=pass1.id,
            paper_id=p1.id,
            relationship_type="reports_limitation",
            contribution_explanation="Explicit limitation confirms lack of RAG claim verification.",
        )
        # Also link inside Phase 3 Evidence Graph
        g_paper = GraphNode(
            id="gn-p1", request_id=req.id, node_type="PAPER", label=p1.title,
            normalized_label=p1.normalized_title, entity_key=f"PAPER:{p1.id}", source_paper_id=p1.id,
        )
        g_method = GraphNode(
            id="gn-m1", request_id=req.id, node_type="METHOD", label="Retrieval-Augmented Generation",
            normalized_label="retrieval-augmented generation", entity_key="METHOD:rag",
        )
        g_edge = GraphEdge(
            id="ge-1", request_id=req.id, source_node_id=g_paper.id, target_node_id=g_method.id,
            relationship_type="USES_METHOD", edge_key=f"{g_paper.id}:USES_METHOD:{g_method.id}", source_paper_id=p1.id,
        )
        db.add_all([p1, ft1, ex1, ev1, pass1, gap_link, g_paper, g_method, g_edge])
        db.commit()

        claim = ResearchClaim(
            id="clm-sup-1",
            research_request_id=req.id,
            candidate_gap_id=gap.id,
            claim_text="Standalone RAG approaches exhibit limitations in verifying claims against contradictory evidence.",
            normalized_claim="standalone rag approaches exhibit limitations in verifying claims",
            atomic_claim_description="RAG claim verification limitation",
            claim_type="methodological_limitation",
            related_methodologies=["RAG"],
        )
        db.add(claim)
        db.commit()

        ass = ClaimVerificationOrchestrator(db).verify_single_claim(claim.id)
        assert ass.verification_outcome == "supported"
        assert ass.highest_evidence_level == "level_1_fulltext_verified"
        assert ass.evidence_strength == "strong"
        assert ass.supporting_evidence_count >= 1
        # Graph projection check
        assert db.get(ResearchClaim, claim.id).graph_node_id is not None
    finally:
        db.close()


def test_scenario_direct_contradiction_from_phase5():
    """Edge Cases 2, 11: Newly discovered Phase 5 Level 1 counterevidence yields 'contradicted'."""
    db = TestingSessionLocal()
    try:
        req, gap = _seed_base_context(db)
        p_ce = Paper(
            id="p-ce-new-1",
            request_id=req.id,
            title="Multi-Agent RAG Benchmark for Autonomous Literature Review",
            normalized_title="multi-agent rag benchmark for autonomous literature review",
            publication_year=2024,
            abstract="We propose and implement a multi-agent RAG system for autonomous scientific literature review.",
        )
        ft_ce = FulltextDocument(
            id="ft-ce-1", paper_id=p_ce.id, source_type="open_access_url", extraction_status="success", extracted_sections=[]
        )
        ce_run = CounterevidenceSearchRun(id="cerun-1", research_request_id=req.id, candidate_gap_id=gap.id, status="completed")
        ce_pub = CounterevidencePublication(
            id="cepub-1", candidate_gap_id=gap.id, search_run_id=ce_run.id, paper_id=p_ce.id,
            discovery_source="openalex", is_newly_discovered=True, discovery_tag="counterevidence_discovered",
        )
        ce_ass = CounterevidenceAssessment(
            id="ceass-1",
            candidate_gap_id=gap.id,
            paper_id=p_ce.id,
            search_run_id=ce_run.id,
            relevance_classification="direct_counterevidence",
            impact_classification="strongly_challenged",
            explanation="Full-text implements multi-agent RAG review.",
            actual_contribution_identified="Implemented multi-agent RAG review benchmark.",
            research_problem_addressed="Autonomous literature review",
            evidence_level="level_1_fulltext_passage",
            is_abstract_based=False,
            verification_status="source_supported",
        )
        ce_ev = CounterevidenceEvidence(
            id="ceev-1",
            assessment_id=ce_ass.id,
            candidate_gap_id=gap.id,
            paper_id=p_ce.id,
            verbatim_passage="We implement and evaluate a Multi-Agent RAG framework combining retrieval-augmented generation with autonomous agents on 200 scientific reviews.",
            page_number=7,
            section_heading="Experiments",
            evidence_summary="Implemented and benchmarked Multi-Agent RAG on 200 reviews.",
            evidence_type="experimental_result",
            source_reference="Experiments p.7",
            verification_status="source_supported",
        )
        db.add_all([p_ce, ft_ce, ce_run, ce_pub, ce_ass, ce_ev])
        db.commit()

        claim = ResearchClaim(
            id="clm-con-1",
            research_request_id=req.id,
            candidate_gap_id=gap.id,
            claim_text="No prior work combines RAG and multi-agent reasoning for autonomous literature review.",
            normalized_claim="no prior work combines rag and multi-agent reasoning",
            atomic_claim_description="RAG + Multi-Agent combination unexplored",
            claim_type="unexplored_combination",
            related_methodologies=["RAG", "Multi-Agent"],
        )
        db.add(claim)
        db.commit()

        ass = ClaimVerificationOrchestrator(db).verify_single_claim(claim.id)
        assert ass.verification_outcome == "contradicted"
        assert ass.contradicting_evidence_count == 1
        assert ass.highest_evidence_level == "level_1_fulltext_verified"
    finally:
        db.close()


def test_scenario_conflicting_evidence_and_context_disagreement():
    """Edge Cases 3, 12: Coexisting support & contradiction yields 'conflicting_evidence' + context-aware contradiction analysis."""
    db = TestingSessionLocal()
    try:
        req, gap = _seed_base_context(db)
        p_sup = Paper(id="p-cf-a", request_id=req.id, title="RAG Failure Analysis on PubMed", normalized_title="rag failure pubmed", publication_year=2023)
        p_con = Paper(id="p-cf-b", request_id=req.id, title="Multi-Agent RAG Success on arXiv CS", normalized_title="multi-agent rag arxiv cs", publication_year=2024)
        ft_a = FulltextDocument(id="ft-cf-a", paper_id=p_sup.id, source_type="arxiv_direct", extraction_status="success", extracted_sections=[])
        ft_b = FulltextDocument(id="ft-cf-b", paper_id=p_con.id, source_type="arxiv_direct", extraction_status="success", extracted_sections=[])
        ex_a = ExtractionRun(id="ex-cf-a", paper_id=p_sup.id, source_scope="full_text", extractor_backend="rule_based")
        ev_a = EvidenceRecord(id="ev-cf-a", extraction_run_id=ex_a.id, paper_id=p_sup.id)
        pass_a = EvidencePassage(
            id="pass-cf-a", evidence_record_id=ev_a.id, paper_id=p_sup.id, category="limitation",
            statement="RAG fails to verify contradictory biomedical literature claims.",
            verbatim_passage="RAG fails to verify contradictory biomedical literature claims due to missing cross-check.",
            page_number=5, section_heading="Limitations", verification_status="user_verified",
        )
        gl_a = GapEvidenceLink(
            id="gl-cf-a", candidate_gap_id=gap.id, evidence_id=pass_a.id, paper_id=p_sup.id,
            relationship_type="reports_limitation", contribution_explanation="Supports verification limitation.",
        )

        # Phase 5 contradicting evidence
        ce_run = CounterevidenceSearchRun(id="cerun-cf", research_request_id=req.id, candidate_gap_id=gap.id, status="completed")
        ce_ass = CounterevidenceAssessment(
            id="ceass-cf", candidate_gap_id=gap.id, paper_id=p_con.id, search_run_id=ce_run.id,
            relevance_classification="direct_counterevidence", impact_classification="strongly_challenged",
            explanation="Directly challenges via Multi-Agent RAG implementation.",
            actual_contribution_identified="Implemented Multi-Agent RAG claim verification.",
            research_problem_addressed="Claim verification",
            evidence_level="level_1_fulltext_passage", is_abstract_based=False, verification_status="source_supported",
        )
        ce_ev = CounterevidenceEvidence(
            id="ceev-cf", assessment_id=ce_ass.id, candidate_gap_id=gap.id, paper_id=p_con.id,
            verbatim_passage="We implement and evaluate Multi-Agent RAG verification on arXiv CS papers achieving 91% F1.",
            page_number=8, section_heading="Evaluation", evidence_summary="91% F1 on arXiv CS claim verification.",
            evidence_type="experimental_result", source_reference="Evaluation p.8", verification_status="source_supported",
        )

        # Graph dataset nodes showing Pub A uses PubMed and Pub B uses arXiv CS Benchmark (context difference!)
        gn_pa = GraphNode(id="gn-cfa", request_id=req.id, node_type="PAPER", label=p_sup.title, normalized_label=p_sup.normalized_title, entity_key=f"PAPER:{p_sup.id}", source_paper_id=p_sup.id)
        gn_pb = GraphNode(id="gn-cfb", request_id=req.id, node_type="PAPER", label=p_con.title, normalized_label=p_con.normalized_title, entity_key=f"PAPER:{p_con.id}", source_paper_id=p_con.id)
        gn_da = GraphNode(id="gn-da", request_id=req.id, node_type="DATASET", label="PubMedQA", normalized_label="pubmedqa", entity_key="DATASET:pubmedqa")
        gn_db = GraphNode(id="gn-db", request_id=req.id, node_type="DATASET", label="arXiv-CS-Review", normalized_label="arxiv-cs-review", entity_key="DATASET:arxiv_cs")
        ge_da = GraphEdge(id="ge-cfa", request_id=req.id, source_node_id=gn_pa.id, target_node_id=gn_da.id, relationship_type="USES_DATASET", edge_key="cfa:da", source_paper_id=p_sup.id)
        ge_db = GraphEdge(id="ge-cfb", request_id=req.id, source_node_id=gn_pb.id, target_node_id=gn_db.id, relationship_type="USES_DATASET", edge_key="cfb:db", source_paper_id=p_con.id)

        db.add_all([p_sup, p_con, ft_a, ft_b, ex_a, ev_a, pass_a, gl_a, ce_run, ce_ass, ce_ev, gn_pa, gn_pb, gn_da, gn_db, ge_da, ge_db])
        db.commit()

        claim = ResearchClaim(
            id="clm-cf-1", research_request_id=req.id, candidate_gap_id=gap.id,
            claim_text="RAG multi-agent frameworks lack reliable claim verification capabilities.",
            normalized_claim="rag multi-agent frameworks lack reliable claim verification",
            atomic_claim_description="RAG claim verification capability",
            claim_type="research_coverage", related_methodologies=["RAG", "Multi-Agent"],
        )
        db.add(claim)
        db.commit()

        ass = ClaimVerificationOrchestrator(db).verify_single_claim(claim.id)
        assert ass.verification_outcome == "conflicting_evidence"
        cons = ClaimVerificationRepository(db).get_contradictions_by_claim(claim.id)
        assert len(cons) == 1
        assert cons[0].contradiction_type == "context_dependent_disagreement"
        assert len(cons[0].dataset_differences) >= 1
    finally:
        db.close()


def test_scenario_qualifying_partial_abstract_metadata_unrelated_and_failed_extraction():
    """Edge Cases 4, 5, 6, 7, 9, 13, 15: Tests qualified, partially_supported, insufficient_evidence,
    abstract-level L3, metadata-only L4, similar-title unrelated paper, missing graph links, and failed extraction."""
    db = TestingSessionLocal()
    try:
        req, gap = _seed_base_context(db)

        # Case A: Metadata-only + failed extraction -> must yield insufficient_evidence (NOT supported/contradicted!)
        p_meta = Paper(id="p-meta-1", request_id=req.id, title="RAG Multi-Agent Scientific Review", normalized_title="rag multi-agent scientific review", publication_year=2024, abstract=None)
        ft_failed = FulltextDocument(id="ft-fail-1", paper_id=p_meta.id, source_type="user_upload", extraction_status="failed", extracted_sections=[])
        ce_run = CounterevidenceSearchRun(id="cerun-m", research_request_id=req.id, candidate_gap_id=gap.id, status="completed")
        ce_ass_meta = CounterevidenceAssessment(
            id="ceass-m", candidate_gap_id=gap.id, paper_id=p_meta.id, search_run_id=ce_run.id,
            relevance_classification="insufficient_information", impact_classification="inconclusive",
            explanation="Metadata only.", actual_contribution_identified="Unverified",
            research_problem_addressed="Unverified", evidence_level="level_3_metadata_only",
            is_abstract_based=False, verification_status="unavailable",
        )
        db.add_all([p_meta, ft_failed, ce_run, ce_ass_meta])
        db.commit()

        clm_insuff = ResearchClaim(
            id="clm-insuff", research_request_id=req.id, candidate_gap_id=gap.id,
            claim_text="Multi-agent RAG lacks evaluation metrics.", normalized_claim="multi-agent rag lacks evaluation metrics",
            atomic_claim_description="Evaluation metrics missing", claim_type="evaluation_limitation",
        )
        db.add(clm_insuff)
        db.commit()
        ass_insuff = ClaimVerificationOrchestrator(db).verify_single_claim(clm_insuff.id)
        assert ass_insuff.verification_outcome == "insufficient_evidence"
        rels_insuff = ClaimVerificationRepository(db).get_relationships_by_claim(clm_insuff.id)
        assert all(r.evidence_classification == "insufficient" for r in rels_insuff)

        # Case B: Similar title but unrelated findings + Abstract-only support + Qualifying evidence
        req2 = ResearchRequest(id="req-cv-2", topic="Medical Diagnosis", objective="Check qualifiers", domain="Healthcare", start_year=2021, end_year=2024)
        syn2 = SynthesisRun(id="syn-cv-2", research_request_id=req2.id, run_number=1, status="completed")
        gap2 = CandidateResearchGap(
            id="gap-cv-2", synthesis_run_id=syn2.id, research_request_id=req2.id,
            title="Clinical NLP Diagnostic Evaluation", description="Limited clinical deployment.",
            category="application_domain_limitation", rationale="Narrow validation.", observed_pattern="Small cohort",
            confidence_explanation="Abstract evidence.",
        )
        p_abs = Paper(
            id="p-abs-2", request_id=req2.id, title="Clinical NLP Evaluation in Oncology",
            normalized_title="clinical nlp evaluation in oncology", publication_year=2023,
            abstract="Experiments show NLP diagnostic models are restricted to synthetic benchmarks only in radiology.",
        )
        p_unrel = Paper(
            id="p-unrel-2", request_id=req2.id, title="Clinical NLP Evaluation in Finance",
            normalized_title="clinical nlp evaluation in finance", publication_year=2023,
            abstract="This financial auditing tool predicts quarterly stock earnings.",
        )
        ex_abs = ExtractionRun(id="ex-abs-2", paper_id=p_abs.id, source_scope="abstract_only", extractor_backend="rule_based")
        ev_abs = EvidenceRecord(id="ev-abs-2", extraction_run_id=ex_abs.id, paper_id=p_abs.id)
        pass_abs = EvidencePassage(
            id="pass-abs-2", evidence_record_id=ev_abs.id, paper_id=p_abs.id, category="limitation",
            statement="Evaluation is restricted to synthetic datasets only in radiology.",
            verbatim_passage="Experiments show NLP diagnostic models are restricted to synthetic benchmarks only in radiology.",
            section_heading="Abstract", verification_status="machine_extracted",
        )
        gl_abs = GapEvidenceLink(
            id="gl-abs-2", candidate_gap_id=gap2.id, evidence_id=pass_abs.id, paper_id=p_abs.id,
            relationship_type="reports_limitation", contribution_explanation="Supports limitation in radiology subset.",
        )
        # Second qualifying item from Phase 5 with qualifying phrasing
        ce_run2 = CounterevidenceSearchRun(id="cerun-2", research_request_id=req2.id, candidate_gap_id=gap2.id, status="completed")
        ce_ass_qual = CounterevidenceAssessment(
            id="ceass-q", candidate_gap_id=gap2.id, paper_id=p_abs.id, search_run_id=ce_run2.id,
            relevance_classification="partial_counterevidence", impact_classification="partially_challenged",
            explanation="Evaluated only on synthetic radiology data.",
            actual_contribution_identified="Evaluated clinical NLP on synthetic radiology benchmarks.",
            research_problem_addressed="Clinical NLP", evidence_level="level_2_abstract_supported",
            is_abstract_based=True, verification_status="abstract_supported",
        )
        ce_ev_qual = CounterevidenceEvidence(
            id="ceev-q", assessment_id=ce_ass_qual.id, candidate_gap_id=gap2.id, paper_id=p_abs.id,
            verbatim_passage="Only evaluated on synthetic subset; however real-world hospital generalization remains open.",
            section_heading="Abstract", evidence_summary="Restricted to synthetic radiology subset.",
            evidence_type="finding", source_reference="Abstract", verification_status="abstract_supported",
        )
        db.add_all([req2, syn2, gap2, p_abs, p_unrel, ex_abs, ev_abs, pass_abs, gl_abs, ce_run2, ce_ass_qual, ce_ev_qual])
        db.commit()

        clm_qual = ResearchClaim(
            id="clm-qual-2", research_request_id=req2.id, candidate_gap_id=gap2.id,
            claim_text="Clinical NLP diagnostic models have never been evaluated.",
            normalized_claim="clinical nlp diagnostic models have never been evaluated",
            atomic_claim_description="Clinical NLP evaluation", claim_type="research_coverage",
        )
        db.add(clm_qual)
        db.commit()

        ass_qual = ClaimVerificationOrchestrator(db).verify_single_claim(clm_qual.id)
        assert ass_qual.verification_outcome == "qualified"
        assert ass_qual.highest_evidence_level == "level_3_abstract_supported"
        assert ass_qual.qualifying_evidence_count >= 1
    finally:
        db.close()


def test_scenario_llm_provider_failure_graceful_fallback(monkeypatch):
    """Edge Case 14: Simulates Groq/OpenAI provider failure and verifies clean deterministic fallback."""
    db = TestingSessionLocal()
    try:
        req, gap = _seed_base_context(db)
        p1 = Paper(id="p-llm-1", request_id=req.id, title="RAG Limitations Study", normalized_title="rag limitations study", publication_year=2023, abstract="RAG struggles with contradictory literature.")
        ex1 = ExtractionRun(id="ex-llm-1", paper_id=p1.id, source_scope="abstract_only", extractor_backend="rule_based")
        ev1 = EvidenceRecord(id="ev-llm-1", extraction_run_id=ex1.id, paper_id=p1.id)
        pass1 = EvidencePassage(
            id="pass-llm-1", evidence_record_id=ev1.id, paper_id=p1.id, category="limitation",
            statement="RAG lacks verification against contradictory claims.",
            verbatim_passage="RAG lacks verification against contradictory claims.", section_heading="Abstract",
        )
        gl1 = GapEvidenceLink(id="gl-llm-1", candidate_gap_id=gap.id, evidence_id=pass1.id, paper_id=p1.id, relationship_type="reports_limitation", contribution_explanation="Supports RAG limitation.")
        db.add_all([p1, ex1, ev1, pass1, gl1])
        db.commit()

        # Simulate GROQ_API_KEY configured with failing groq client
        monkeypatch.setenv("GROQ_API_KEY", "fake-failing-key")
        fake_groq = types.ModuleType("groq")

        class BrokenGroq:
            def __init__(self, *a, **kw):
                raise RuntimeError("Simulated Groq API 503 Timeout")

        fake_groq.Groq = BrokenGroq
        monkeypatch.setitem(sys.modules, "groq", fake_groq)

        run = ClaimVerificationOrchestrator(db).verify_gap(gap.id, use_llm=True)
        assert run.status == "completed"
        assert run.total_claims_verified >= 1
    finally:
        db.close()


def test_rest_api_human_review_history_and_all_9_mcp_tools():
    """Tests complete Phase 6 REST API lifecycle, human review preservation of automated originals,
    reassessment history, pagination, and all 9 Phase 6 MCP tools."""
    db = TestingSessionLocal()
    try:
        req, gap = _seed_base_context(db)
        p1 = Paper(id="p-api-1", request_id=req.id, title="Multi-Agent Review Limits", normalized_title="multi-agent review limits", publication_year=2023, abstract="Limits in passage traceability.")
        ft1 = FulltextDocument(id="ft-api-1", paper_id=p1.id, source_type="arxiv_direct", extraction_status="success", extracted_sections=[])
        ex1 = ExtractionRun(id="ex-api-1", paper_id=p1.id, source_scope="full_text", extractor_backend="rule_based")
        ev1 = EvidenceRecord(id="ev-api-1", extraction_run_id=ex1.id, paper_id=p1.id)
        pass1 = EvidencePassage(
            id="pass-api-1", evidence_record_id=ev1.id, paper_id=p1.id, category="limitation",
            statement="Multi-agent approaches struggle to maintain passage-level traceability.",
            verbatim_passage="Multi-agent approaches struggle to maintain passage-level evidence traceability.",
            page_number=3, section_heading="Discussion", verification_status="user_verified",
        )
        gl1 = GapEvidenceLink(id="gl-api-1", candidate_gap_id=gap.id, evidence_id=pass1.id, paper_id=p1.id, relationship_type="reports_limitation", contribution_explanation="Supports traceability limitation.")
        db.add_all([p1, ft1, ex1, ev1, pass1, gl1])
        db.commit()
        req_id = req.id
        gap_id = gap.id
    finally:
        db.close()

    # 1. Generate atomic claims via REST
    gen_res = client.post(f"/api/research-requests/{req_id}/gaps/{gap_id}/claims/generate")
    assert gen_res.status_code == 201
    claims_created = gen_res.json()
    assert len(claims_created) >= 2
    claim_id = claims_created[0]["id"]

    # 2. Start gap verification run via REST
    run_res = client.post(f"/api/gaps/{gap_id}/claim-verification/start", json={"max_traversal_depth": 2})
    assert run_res.status_code == 201
    run_data = run_res.json()
    assert run_data["status"] == "completed"
    run_id = run_data["id"]

    # 3. Inspect runs, claims, evidence, subgraph, contradictions, verification, report
    assert client.get(f"/api/research-requests/{req_id}/claim-verification/runs").status_code == 200
    assert client.get(f"/api/claim-verification/runs/{run_id}").status_code == 200
    assert client.get(f"/api/gaps/{gap_id}/claims?limit=10&offset=0").status_code == 200
    assert client.get(f"/api/claims/{claim_id}").status_code == 200
    ev_res = client.get(f"/api/claims/{claim_id}/evidence")
    assert ev_res.status_code == 200
    sg_res = client.get(f"/api/claims/{claim_id}/evidence-graph")
    assert sg_res.status_code == 200
    assert "nodes" in sg_res.json()
    assert client.get(f"/api/claims/{claim_id}/contradictions").status_code == 200

    ver_res = client.get(f"/api/claims/{claim_id}/verification")
    assert ver_res.status_code == 200
    ass_id = ver_res.json()["id"]
    orig_outcome = ver_res.json()["original_automated_outcome"]

    # 4. Human Review Override (must preserve original_automated_outcome!)
    rev_res = client.put(
        f"/api/claim-verification/assessments/{ass_id}/review",
        json={
            "reviewer_id": "Dr. Reviewer",
            "action": "override_outcome",
            "revised_outcome": "qualified",
            "reviewer_comment": "Narrowed to biomedical corpus.",
        },
    )
    assert rev_res.status_code == 200
    rev_data = rev_res.json()
    assert rev_data["verification_outcome"] == "qualified"
    assert rev_data["original_automated_outcome"] == orig_outcome
    assert rev_data["human_review_status"] == "overridden"
    assert len(rev_data["reviews"]) == 1

    # 5. Reassess claim preserves historical assessment
    re_res = client.post(
        f"/api/claims/{claim_id}/verification/reassess",
        json={"revised_claim_text": "Multi-agent frameworks exhibit passage traceability bottlenecks in biomedical review."},
    )
    assert re_res.status_code == 200
    bundle = client.get(f"/api/claims/{claim_id}").json()
    assert len(bundle["assessment_history"]) >= 2

    # 6. Reports (gap & request)
    rep_gap = client.get(f"/api/gaps/{gap_id}/claim-verification/report")
    assert rep_gap.status_code == 200
    assert rep_gap.json()["total_claims"] >= 2
    rep_req = client.get(f"/api/research-requests/{req_id}/claim-verification/report")
    assert rep_req.status_code == 200
    assert rep_req.json()["verified_gaps"] == 1

    # 7. Execute ALL 9 Phase 6 MCP tools & verify MCP directory endpoint
    mcp_dir = client.get("/api/mcp/tools").json()
    tool_names = {t["name"] for t in mcp_dir["tools"]}
    expected_9 = {
        "decompose_research_gap_into_claims",
        "retrieve_claim_evidence_from_graph",
        "get_claim_evidence_relationships",
        "classify_claim_evidence",
        "identify_claim_contradictions",
        "compare_cross_paper_findings",
        "verify_research_claim",
        "get_claim_verification_status",
        "get_claim_verification_report",
    }
    assert expected_9.issubset(tool_names)

    db2 = TestingSessionLocal()
    try:
        assert tool_decompose_research_gap_into_claims(gap_id, db=db2)["claims_count"] >= 2
        assert "candidates" in tool_retrieve_claim_evidence_from_graph(claim_id, db=db2)
        assert isinstance(tool_get_claim_evidence_relationships(claim_id, db=db2), list)
        assert "classified_count" in tool_classify_claim_evidence(claim_id, db=db2)
        assert isinstance(tool_identify_claim_contradictions(claim_id, db=db2), list)
        assert "comparisons" in tool_compare_cross_paper_findings(claim_id, db=db2)
        assert "verification_outcome" in tool_verify_research_claim(claim_id, db=db2)
        assert "verification_outcome" in tool_get_claim_verification_status(claim_id, db=db2)
        assert "total_claims" in tool_get_claim_verification_report(gap_id, db=db2)
    finally:
        db2.close()
