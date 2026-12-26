"""Phase 12R Stage C (P12-R03): Strict Full-Text Evidence Provenance & Downstream Tests."""

from pathlib import Path
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.app.models.claim_verification import ClaimVerificationAssessment, ClaimVerificationRun, ResearchClaim
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import EvidencePassage, EvidenceRecord, ExtractionRun
from backend.app.models.graph import GraphNode
from backend.app.models.paper import Paper
from backend.app.models.research_request import ResearchRequest
from backend.app.models.screening import ScreeningDecision, ScreeningRun
from backend.app.models.synthesis import CandidateResearchGap, GapEvidenceLink, SynthesisRun
from backend.app.services.extraction.extraction_service import EvidenceExtractionService
from backend.app.services.extraction.llm_extractor import LLMEvidenceExtractor
from backend.app.services.graph.graph_builder import EvidenceGraphBuilder
from backend.app.services.persistence.database import init_db
from backend.app.services.verification.claim_verifier import ClaimVerificationOrchestrator


@pytest.mark.asyncio
async def test_p12_r03_all_13_strict_provenance_and_downstream_cases(tmp_path: Path):
    """Verifies P12-R03 Concerns A & B, multi-page ambiguity, whitespace normalization, abstract immutability, and downstream non-promotion."""
    eng = create_engine(f"sqlite:///{(tmp_path / 'prov_strict.db').as_posix()}", connect_args={"check_same_thread": False})
    init_db(eng)
    db = sessionmaker(autocommit=False, autoflush=False, bind=eng)()
    try:
        req = ResearchRequest(
            topic="Federated Clinical Explainability",
            objective="Verify strict provenance bounds",
            domain="Healthcare",
            start_year=2020,
            end_year=2026,
        )
        db.add(req)
        db.flush()

        p_ft = Paper(
            id="p-strict-ft",
            request_id=req.id,
            title="Fulltext Provenance Study",
            normalized_title="fulltext provenance study",
            abstract="Abstract text about clinical federated SHAP performance.",
            has_abstract=True,
        )
        p_abs = Paper(
            id="p-strict-abs",
            request_id=req.id,
            title="Abstract Only Study",
            normalized_title="abstract only study",
            abstract="Only abstract evidence is available for this model.",
            has_abstract=True,
        )
        db.add_all([p_ft, p_abs])
        db.flush()

        # First extract p_ft as abstract_only so we can later verify historical abstract record immutability
        abs_payload = {
            "research_objective": {
                "problem_statement": "Evaluate clinical federated SHAP",
                "supporting_passage": "Abstract text about clinical federated SHAP performance.",
                "page_number": 4,
                "section_heading": "Methods",
            },
            "methodologies": [], "datasets": [], "evaluation_metrics": [],
            "findings": [], "limitations": [], "future_work": [],
            "contributions": [], "uncertainties": [],
        }
        with patch(
            "backend.app.services.workflow.llm_gateway.ScientificLLMGateway.execute_json_task",
            return_value={"parsed": abs_payload, "cached": False, "provider": "groq", "model": "m", "input_tokens": 10, "output_tokens": 10, "total_tokens": 20},
        ):
            svc = EvidenceExtractionService(db, extractor=LLMEvidenceExtractor(authorize_llm=True))
            rec_hist_abs = await svc.extract_paper_evidence(p_ft.id, authorize_llm=True)

        assert rec_hist_abs.passages[0].page_number is None
        assert rec_hist_abs.passages[0].section_heading == "Abstract"

        # Now attach synthetic multi-page sections covering all 13 provenance cases:
        # - Page 1 (Introduction): unique quote + whitespace variants
        # - Page 2 (None - unheaded section!): for Concern B test
        # - Page 3 & Page 4 (Body / None): identical repeated quote to test multi-page ambiguity
        # - No-page-mapping section (page_number=None, heading="Appendix"): for missing page mapping case
        sections = [
            {"page_number": 1, "heading": "Introduction", "text": "Clinical   federated SHAP models improve calibrated risk prediction."},
            {"page_number": 2, "heading": None, "text": "Observed missing cross-site calibration curve in rural cohorts."},
            {"page_number": 3, "heading": None, "text": "Repeated benchmark statement appears identically on multiple pages."},
            {"page_number": 4, "heading": None, "text": "Repeated benchmark statement appears identically on multiple pages."},
            {"page_number": None, "heading": "Appendix", "text": "Unpaged appendix sensitivity observation without page index."},
        ]
        ft_doc = FulltextDocument(
            paper_id=p_ft.id,
            source_type="manual_upload",
            file_path=str(tmp_path / "strict.pdf"),
            extraction_status="success",
            page_count=4,
            extracted_sections=sections,
            raw_text=" ".join(s["text"] for s in sections),
        )
        db.add(ft_doc)
        db.commit()

        ft_payload = {
            # Case 1 + Case 10 (whitespace normalization): correct quote & correct page
            "research_objective": {
                "problem_statement": "Claim 1: Correct page & whitespace match",
                "supporting_passage": "Clinical federated SHAP models\nimprove calibrated risk prediction.",
                "page_number": 1,
                "section_heading": "Introduction",
            },
            "methodologies": [
                # Case 2: Correct quote with incorrect proposed page (claims page 4, lives on page 1) -> reconciled to 1
                {
                    "approach_name": "FedSHAP",
                    "approach_type": "empirical",
                    "baselines_compared": [],
                    "supporting_passage": "Clinical federated SHAP models improve calibrated risk prediction.",
                    "page_number": 4,
                    "section_heading": "FakeSectionShouldBeOverridden",
                }
            ],
            "datasets": [],
            "evaluation_metrics": [],
            "findings": [
                # Case 3: Fabricated quotation -> quote, page, and heading ALL stripped, claim preserved!
                {
                    "finding_statement": "Claim 3: Fabricated quote preserved as unverified claim",
                    "supporting_passage": "Completely invented accuracy 99.9% never written in paper.",
                    "page_number": 1,
                    "section_heading": "Introduction",
                },
                # Case 4: Concern A — Missing quotation with VALID page number 2 -> page MUST be stripped!
                {
                    "finding_statement": "Claim 4: Missing quote with existing page number 2",
                    "supporting_passage": None,
                    "page_number": 2,
                    "section_heading": "Results",
                },
                # Case 5: Missing quotation with INVALID page number 99 -> page MUST be stripped!
                {
                    "finding_statement": "Claim 5: Missing quote with invalid page 99",
                    "supporting_passage": "",
                    "page_number": 99,
                    "section_heading": "Discussion",
                },
                # Case 6 & 7: Concern B — Verified quote on Page 2 (parsed heading=None) + LLM invented heading "Fabricated Methods" -> page 2 kept, heading MUST be None!
                {
                    "finding_statement": "Claim 6: Verified quote on unheaded Page 2",
                    "supporting_passage": "Observed missing cross-site calibration curve in rural cohorts.",
                    "page_number": 2,
                    "section_heading": "Fabricated Methods",
                },
                # Case 8: Repeated quotation on pages 3 and 4 (unheaded) -> quote kept, page MUST be None (not arbitrarily 3 or 4)!
                {
                    "finding_statement": "Claim 8: Multi-page repeated quote",
                    "supporting_passage": "Repeated benchmark statement appears identically on multiple pages.",
                    "page_number": 3,
                    "section_heading": "Results",
                },
                # Case 9: Missing page mapping in parsed section -> quote kept, page=None, verified heading "Appendix" kept!
                {
                    "finding_statement": "Claim 9: Unpaged appendix observation",
                    "supporting_passage": "Unpaged appendix sensitivity observation without page index.",
                    "page_number": 1,
                    "section_heading": "Wrong",
                },
            ],
            "limitations": [],
            "future_work": [],
            "contributions": [],
            "uncertainties": [],
        }

        with patch(
            "backend.app.services.workflow.llm_gateway.ScientificLLMGateway.execute_json_task",
            return_value={"parsed": ft_payload, "cached": False, "provider": "groq", "model": "m", "input_tokens": 50, "output_tokens": 50, "total_tokens": 100},
        ):
            rec_ft = await svc.extract_paper_evidence(p_ft.id, authorize_llm=True)

        by_stmt = {ps.statement: ps for ps in rec_ft.passages}
        # Objective (Case 1 + 10)
        ps_obj = by_stmt["Claim 1: Correct page & whitespace match"]
        assert ps_obj.page_number == 1
        assert ps_obj.section_heading == "Introduction"
        assert ps_obj.verbatim_passage is not None

        # Methodology (Case 2 + 7)
        ps_meth = next(ps for ps in rec_ft.passages if ps.category == "methodology")
        assert ps_meth.page_number == 1
        assert ps_meth.section_heading == "Introduction"  # Fabricated heading replaced with parsed heading!

        # Fabricated quote (Case 3) -> claim preserved, provenance stripped
        ps_fab = by_stmt["Claim 3: Fabricated quote preserved as unverified claim"]
        assert ps_fab.verbatim_passage is None
        assert ps_fab.page_number is None
        assert ps_fab.section_heading is None

        # Concern A: Missing quote + valid page 2 (Case 4) & invalid page 99 (Case 5) -> BOTH stripped!
        ps_miss_valid = by_stmt["Claim 4: Missing quote with existing page number 2"]
        assert ps_miss_valid.verbatim_passage is None
        assert ps_miss_valid.page_number is None
        assert ps_miss_valid.section_heading is None

        ps_miss_inv = by_stmt["Claim 5: Missing quote with invalid page 99"]
        assert ps_miss_inv.page_number is None
        assert ps_miss_inv.section_heading is None

        # Concern B: Verified quote on unheaded Page 2 (Case 6 + 7) -> page 2 kept, fabricated heading cleared to None!
        ps_nohead = by_stmt["Claim 6: Verified quote on unheaded Page 2"]
        assert ps_nohead.verbatim_passage == "Observed missing cross-site calibration curve in rural cohorts."
        assert ps_nohead.page_number == 2
        assert ps_nohead.section_heading is None

        # Case 8: Repeated quote across pages 3 & 4 -> quote kept, page=None, heading=None!
        ps_rep = by_stmt["Claim 8: Multi-page repeated quote"]
        assert ps_rep.verbatim_passage == "Repeated benchmark statement appears identically on multiple pages."
        assert ps_rep.page_number is None
        assert ps_rep.section_heading is None

        # Case 9: Unpaged appendix section -> quote kept, page=None, parsed heading "Appendix" kept!
        ps_app = by_stmt["Claim 9: Unpaged appendix observation"]
        assert ps_app.verbatim_passage == "Unpaged appendix sensitivity observation without page index."
        assert ps_app.page_number is None
        assert ps_app.section_heading == "Appendix"

        # Case 11 & 13: Abstract-only & historical abstract record preservation
        db.expire_all()
        old_abs = db.get(EvidenceRecord, rec_hist_abs.id)
        assert old_abs.is_current is False
        assert all(ps.page_number is None for ps in old_abs.passages)

        # Case 12 & Downstream Check: Seed included ScreeningRun -> build Phase 3 Graph & run Phase 6 Claim Verification on unverified passage (ps_miss_valid)
        srun = ScreeningRun(request_id=req.id, run_number=1, total_papers=2, included_count=2, excluded_count=0, review_needed_count=0)
        db.add(srun)
        db.flush()
        db.add(ScreeningDecision(run_id=srun.id, paper_id=p_ft.id, decision="included", reason="ok", confidence_score=0.9))
        db.add(ScreeningDecision(run_id=srun.id, paper_id=p_abs.id, decision="included", reason="ok", confidence_score=0.9))
        db.commit()
        EvidenceGraphBuilder(db).build_graph(req.id, trigger_type="p12r_test")
        g_node = db.scalars(select(GraphNode).where(GraphNode.evidence_passage_id == ps_miss_valid.id)).first()
        assert g_node is not None
        assert "p.1" not in g_node.label
        assert "Body" not in g_node.label
        assert g_node.properties.get("page_number") is None

        syn = SynthesisRun(research_request_id=req.id, status="completed")
        db.add(syn)
        db.flush()
        gap = CandidateResearchGap(
            research_request_id=req.id,
            synthesis_run_id=syn.id,
            title="Rural calibration curve gap",
            description="Missing cross-site calibration in rural cohorts.",
            rationale="Rat",
            observed_pattern="Pat",
            confidence_explanation="Conf",
        )
        db.add(gap)
        db.flush()
        db.add(GapEvidenceLink(
            candidate_gap_id=gap.id,
            evidence_id=ps_miss_valid.id,
            paper_id=p_ft.id,
            relationship_type="reports_limitation",
            contribution_explanation="Linked unverified quote-less claim",
        ))
        cl = ResearchClaim(
            research_request_id=req.id,
            candidate_gap_id=gap.id,
            claim_text="Missing quote with existing page number 2",
            normalized_claim="missing quote with existing page number 2",
            atomic_claim_description="Claim supported only by quote-less extraction",
            claim_type="methodological_limitation",
        )
        db.add(cl)
        db.commit()

        from backend.app.models.claim_verification import ClaimEvidenceRelationship

        ass = ClaimVerificationOrchestrator(db).verify_single_claim(cl.id)
        db.expire_all()
        rel_miss = db.scalars(
            select(ClaimEvidenceRelationship).where(
                ClaimEvidenceRelationship.claim_id == cl.id,
                ClaimEvidenceRelationship.evidence_passage_id == ps_miss_valid.id,
            )
        ).first()
        assert rel_miss is not None
        assert rel_miss.source_quotation is None
        assert rel_miss.page_number is None
        assert rel_miss.evidence_level == "level_2_fulltext_unverified"
        assert rel_miss.evidence_strength != "strong"

        # Also test a standalone fulltext paper whose ONLY extracted claim lacks a supporting quote -> claim NEVER reaches Level 1 or strong!
        p_unq = Paper(id="p-unq-only", request_id=req.id, title="Unquoted Only Paper", normalized_title="unquoted only paper", abstract="Short unquoted abstract.")
        db.add(p_unq)
        db.flush()
        db.add(ScreeningDecision(run_id=srun.id, paper_id=p_unq.id, decision="included", reason="ok", confidence_score=0.9))
        ft_unq = FulltextDocument(
            paper_id=p_unq.id,
            source_type="manual_upload",
            file_path=str(tmp_path / "unq.pdf"),
            extraction_status="success",
            page_count=2,
            extracted_sections=[{"page_number": 1, "heading": "Body", "text": "Unrelated filler text."}],
            raw_text="Unrelated filler text.",
        )
        db.add(ft_unq)
        db.commit()
        unq_payload = {
            "research_objective": {"problem_statement": "Evaluate rural drift", "supporting_passage": None, "page_number": 1, "section_heading": "Results"},
            "methodologies": [], "datasets": [], "evaluation_metrics": [],
            "findings": [{"finding_statement": "Rural drift degrades calibration performance", "supporting_passage": None, "page_number": 1, "section_heading": "Results"}],
            "limitations": [], "future_work": [], "contributions": [], "uncertainties": [],
        }
        with patch(
            "backend.app.services.workflow.llm_gateway.ScientificLLMGateway.execute_json_task",
            return_value={"parsed": unq_payload, "cached": False, "provider": "groq", "model": "m", "input_tokens": 10, "output_tokens": 10, "total_tokens": 20},
        ):
            rec_unq = await svc.extract_paper_evidence(p_unq.id, authorize_llm=True)
        unq_ps = next(ps for ps in rec_unq.passages if ps.category == "finding")
        assert unq_ps.page_number is None and unq_ps.section_heading is None and unq_ps.verbatim_passage is None

        gap2 = CandidateResearchGap(
            research_request_id=req.id, synthesis_run_id=syn.id, title="Rural drift gap",
            description="Calibration degrades.", rationale="R", observed_pattern="P", confidence_explanation="C",
        )
        db.add(gap2)
        db.flush()
        db.add(GapEvidenceLink(candidate_gap_id=gap2.id, evidence_id=unq_ps.id, paper_id=p_unq.id, relationship_type="reports_limitation", contribution_explanation="Unquoted link"))
        cl2 = ResearchClaim(
            research_request_id=req.id, candidate_gap_id=gap2.id,
            claim_text="Rural drift degrades calibration performance",
            normalized_claim="rural drift degrades calibration performance",
            atomic_claim_description="Calibration degrades", claim_type="methodological_limitation",
        )
        db.add(cl2)
        db.commit()
        ass2 = ClaimVerificationOrchestrator(db).verify_single_claim(cl2.id)
        db.expire_all()
        assert ass2.highest_evidence_level != "level_1_fulltext_verified"
        assert ass2.evidence_strength != "strong"
    finally:
        db.close()
        eng.dispose()
