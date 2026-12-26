"""Phase 12 Track 12F (REV-L05 + LIVE-DEF-09): 14 Screening Challenge Cases & 8 Evidence Provenance Cases."""

from pathlib import Path
from unittest.mock import patch

import pymupdf
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import EvidencePassage, EvidenceRecord, ExtractionRun
from backend.app.models.paper import Paper
from backend.app.models.research_request import ResearchQuestion, ResearchRequest
from backend.app.services.document.pdf_processor import ScientificPdfProcessor
from backend.app.services.extraction.extraction_service import EvidenceExtractionService
from backend.app.services.extraction.llm_extractor import LLMEvidenceExtractor
from backend.app.services.persistence.database import init_db
from backend.app.services.screening.criteria_evaluator import ScreeningCriteriaEvaluator


def _make_req() -> ResearchRequest:
    req = ResearchRequest(
        id="req-scr-1",
        topic="Explainable AI for Federated Clinical Prediction",
        objective="Evaluate interpretable federated machine learning across multi-hospital clinical cohorts",
        domain="Healthcare",
        start_year=2020,
        end_year=2026,
        inclusion_criteria=["Empirical evaluation on clinical or hospital patient data"],
        exclusion_criteria=["animal study", "keynote summary"],
        publication_types=["journal-article", "proceedings-article", "preprint"],
    )
    req.questions = [
        ResearchQuestion(
            request_id=req.id,
            question_text="How does SHAP explainability interact with federated hospital privacy?",
            order_index=0,
        )
    ]
    return req


@pytest.mark.parametrize(
    "case_id,title,abstract,year,pub_type,expected_decisions",
    [
        # SCR-01: Strong direct match (in-domain clinical federated XAI)
        ("SCR-01-direct-clinical-fl", "Explainable Federated Learning for Clinical ICU Mortality Prediction", "Multi-hospital federated learning with SHAP explanations on ICU patient EHR cohorts.", 2024, "journal-article", {"included"}),
        # SCR-02: Cross-domain Finance trap (generic explainable prediction)
        ("SCR-02-finance-trap", "Explainable AI in Finance and Credit Scoring Prediction", "Comprehensive survey of interpretable prediction models for banking and stock markets.", 2024, "journal-article", {"excluded"}),
        # SCR-03: Cross-domain Legal NLP trap
        ("SCR-03-legal-trap", "Explainable AI for Legal Contract Risk Prediction", "Framework evaluating interpretable machine learning in judicial sentencing datasets.", 2023, "journal-article", {"excluded"}),
        # SCR-04: Cross-domain Agriculture trap
        ("SCR-04-agri-trap", "Explainable Federated Prediction of Crop Yield in Smart Agriculture", "IoT sensor networks across agricultural farms using explainable federated models.", 2024, "proceedings-article", {"excluded", "needs_human_review"}),
        # SCR-05: Synonym & hospital clinical variation
        ("SCR-05-clinical-synonym", "Decentralized Hospital Risk Prediction Using Interpretable Attribution", "Clinical decision support on multicenter hospital electronic health records with SHAP feature attribution.", 2023, "journal-article", {"included", "needs_human_review"}),
        # SCR-06: Indirect methodological relevance (objective/cohort alignment, weak topic)
        ("SCR-06-indirect-method", "Differential Privacy Bounds for Multi-Hospital Clinical EHR Cohorts", "Empirical evaluation on clinical hospital patient data evaluating privacy budgets across ICU cohorts.", 2024, "journal-article", {"needs_human_review", "included"}),
        # SCR-07: Out of timeframe (before start_year)
        ("SCR-07-too-old", "Federated Clinical Prediction With Explainable Models", "Early federated clinical prediction on hospital data.", 2018, "journal-article", {"excluded"}),
        # SCR-08: Exact boundary start_year inclusive
        ("SCR-08-boundary-start", "Federated Clinical Explainable Sepsis Prediction", "Clinical hospital cohort empirical evaluation using explainable federated learning.", 2020, "journal-article", {"included"}),
        # SCR-09: Exact boundary end_year inclusive
        ("SCR-09-boundary-end", "Clinical Explainable Federated Triage Study", "Hospital clinical prediction using SHAP and federated multi-center EHR data.", 2026, "preprint", {"included"}),
        # SCR-10: Matches explicit exclusion criterion ("animal study")
        ("SCR-10-exclusion-match", "Explainable Clinical Prediction in Rodent Animal Study", "Preclinical animal study on federated explainable neural networks.", 2024, "journal-article", {"excluded"}),
        # SCR-11: Fails mandatory publication type ("book-chapter")
        ("SCR-11-pubtype-mismatch", "Federated Clinical Explainable Prediction Chapter", "Comprehensive clinical hospital federated explainable review.", 2024, "book-chapter", {"excluded"}),
        # SCR-12: Missing abstract on plausible title
        ("SCR-12-missing-abstract", "Explainable Federated Clinical Prediction Across Hospitals", None, 2024, "journal-article", {"needs_human_review", "excluded"}),
        # SCR-13: Fails user inclusion criteria (theoretical proof only, zero clinical/hospital/patient data)
        ("SCR-13-inclusion-miss", "Theoretical Convergence of Federated Explainable Optimization", "Pure mathematical convergence proof over synthetic Gaussian vectors without empirical data.", 2024, "journal-article", {"excluded", "needs_human_review"}),
        # SCR-14: Secondary keyword overlap vs primary domain mismatch (keynote summary exclusion)
        ("SCR-14-keynote-excl", "Keynote Summary: Clinical Prediction Perspectives", "Opening keynote summary covering future federated clinical analytics.", 2025, "proceedings-article", {"excluded"}),
    ],
)
def test_scr01_to_scr14_screening_terminology_challenges(case_id, title, abstract, year, pub_type, expected_decisions):
    """Covers SCR-01..14 deterministic screening rigor across domain traps, synonyms, boundaries, and missingness."""
    req = _make_req()
    paper = Paper(
        id=f"p-{case_id}",
        request_id=req.id,
        title=title,
        normalized_title=title.lower(),
        abstract=abstract,
        publication_year=year,
        publication_type=pub_type,
        has_abstract=bool(abstract),
    )
    decision, _, _, _, _, missing_info, _ = ScreeningCriteriaEvaluator().evaluate_paper(paper, req)
    assert decision in expected_decisions, f"{case_id}: got {decision}, expected one of {expected_decisions}"
    if abstract is None:
        assert "abstract" in missing_info


def _make_multipage_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text((72, 72), "Introduction\nFederated clinical prediction improves cross-hospital robustness.")
    p2 = doc.new_page()
    p2.insert_text((72, 72), "Methods\nWe evaluated FedAvg-SHAP across three ICU cohorts using AUROC.")
    p3 = doc.new_page()
    p3.insert_text((72, 72), "Limitations\nCross-site feature shift limits calibration generalization.")
    raw = doc.tobytes()
    doc.close()
    return raw


@pytest.mark.asyncio
async def test_prov01_to_prov08_abstract_and_fulltext_extraction_provenance(tmp_path):
    """Covers PROV-01..08: abstract vs fulltext quote/page validation, page reconciliation, historical immutability, human edit preservation."""
    eng = create_engine(f"sqlite:///{(tmp_path / 'prov.db').as_posix()}", connect_args={"check_same_thread": False})
    init_db(eng)
    db = sessionmaker(bind=eng, autoflush=False, autocommit=False)()
    try:
        req = ResearchRequest(topic="Federated Clinical XAI", objective="Provenance validation", domain="Healthcare", start_year=2020, end_year=2026)
        db.add(req)
        db.flush()
        paper = Paper(
            id="paper-prov-1",
            request_id=req.id,
            title="Federated Clinical XAI Study",
            normalized_title="federated clinical xai study",
            abstract="FedAvg-SHAP achieves 0.89 AUROC in clinical ICU triage.",
            has_abstract=True,
        )
        db.add(paper)
        db.commit()

        # PROV-01 & PROV-02: abstract_only retains verbatim abstract quote without page numbers & drops fabricated quotes
        abs_payload = {
            "research_objective": {
                "problem_statement": "Evaluate FedAvg-SHAP on ICU triage",
                "supporting_passage": "FedAvg-SHAP achieves 0.89 AUROC in clinical ICU triage.",
                "page_number": 2,
                "section_heading": "Methods",
            },
            "methodologies": [],
            "datasets": [],
            "evaluation_metrics": [],
            "findings": [
                {
                    "finding_statement": "Hallucinated finding",
                    "supporting_passage": "Totally invented sentence not in abstract.",
                    "page_number": 5,
                    "section_heading": "Results",
                }
            ],
            "limitations": [],
            "future_work": [],
            "contributions": [],
            "uncertainties": [],
        }
        with patch(
            "backend.app.services.workflow.llm_gateway.ScientificLLMGateway.execute_json_task",
            return_value={"parsed": abs_payload, "cached": False, "provider": "groq", "model": "mock-gpt", "input_tokens": 100, "output_tokens": 50, "total_tokens": 150},
        ):
            svc = EvidenceExtractionService(db, extractor=LLMEvidenceExtractor(authorize_llm=True))
            rec_abs = await svc.extract_paper_evidence(paper.id, authorize_llm=True)

        obj_p = next(ps for ps in rec_abs.passages if ps.category == "objective")
        find_p = next(ps for ps in rec_abs.passages if ps.category == "finding")
        assert obj_p.verbatim_passage == "FedAvg-SHAP achieves 0.89 AUROC in clinical ICU triage."
        assert obj_p.page_number is None  # PROV-01: no invented page on abstract-only
        assert obj_p.section_heading == "Abstract"
        assert find_p.verbatim_passage is None  # PROV-02: fabricated quote cleared
        assert find_p.page_number is None
        assert find_p.section_heading is None

        # PROV-03..07: Now attach genuine multi-page PDF -> full_text extraction reconciles pages & keeps historical abstract_only intact
        pdf_bytes = _make_multipage_pdf_bytes()
        parsed_pdf = ScientificPdfProcessor().process_pdf(pdf_bytes)
        ft_doc = FulltextDocument(
            paper_id=paper.id,
            source_type="manual_upload",
            file_path=str(tmp_path / "study.pdf"),
            file_size_bytes=len(pdf_bytes),
            extraction_status=parsed_pdf["status"],
            page_count=parsed_pdf["page_count"],
            extracted_sections=parsed_pdf["sections"],
            raw_text=parsed_pdf["raw_text"],
        )
        db.add(ft_doc)
        db.commit()

        ft_payload = {
            "research_objective": {
                "problem_statement": "Improve robustness",
                "supporting_passage": "Federated clinical prediction improves cross-hospital robustness.",
                "page_number": 1,
                "section_heading": "Introduction",
            },
            "methodologies": [
                {
                    "approach_name": "FedAvg-SHAP",
                    "approach_type": "empirical",
                    "baselines_compared": [],
                    # PROV-04: LLM wrongly claims page 1, actual quote resides on page 2!
                    "supporting_passage": "We evaluated FedAvg-SHAP across three ICU cohorts using AUROC.",
                    "page_number": 1,
                    "section_heading": "Introduction",
                }
            ],
            "datasets": [],
            "evaluation_metrics": [],
            "findings": [
                {
                    # PROV-05: Out-of-range page 99 & fabricated quote must be cleared cleanly
                    "finding_statement": "Fabricated fulltext result",
                    "supporting_passage": "This sentence does not exist on page 99.",
                    "page_number": 99,
                    "section_heading": "Appendix Z",
                }
            ],
            "limitations": [
                {
                    "limitation_text": "Calibration drift",
                    "limitation_type": "author_reported",
                    "supporting_passage": "Cross-site feature shift limits calibration generalization.",
                    "page_number": 3,
                    "section_heading": "Limitations",
                }
            ],
            "future_work": [],
            "contributions": [],
            "uncertainties": [],
        }
        with patch(
            "backend.app.services.workflow.llm_gateway.ScientificLLMGateway.execute_json_task",
            return_value={"parsed": ft_payload, "cached": False, "provider": "groq", "model": "mock-gpt", "input_tokens": 120, "output_tokens": 80, "total_tokens": 200},
        ):
            rec_ft = await svc.extract_paper_evidence(paper.id, authorize_llm=True)

        assert rec_ft.id != rec_abs.id
        ft_run = db.get(ExtractionRun, rec_ft.extraction_run_id)
        assert ft_run.source_scope == "full_text"
        assert ft_run.document_id == ft_doc.id  # PROV-06

        meth_p = next(ps for ps in rec_ft.passages if ps.category == "methodology")
        fab_p = next(ps for ps in rec_ft.passages if ps.category == "finding")
        lim_p = next(ps for ps in rec_ft.passages if ps.category == "limitation")
        assert meth_p.page_number == 2  # PROV-04: reconciled to true PDF page 2
        assert lim_p.page_number == 3  # PROV-03
        assert fab_p.page_number is None  # PROV-05: out-of-range page cleared
        assert fab_p.verbatim_passage is None

        # PROV-07: Historical abstract_only record & passages remained untouched (is_current=False, page_number=None)
        db.expire_all()
        hist_rec = db.get(EvidenceRecord, rec_abs.id)
        assert hist_rec.is_current is False
        assert all(ps.page_number is None for ps in hist_rec.passages)

        # PROV-08: Human edit on current record preserved across re-extraction call
        rec_ft_cur = db.get(EvidenceRecord, rec_ft.id)
        rec_ft_cur.is_human_edited = True
        db.commit()
        reused = await svc.extract_paper_evidence(paper.id, authorize_llm=True)
        assert reused.id == rec_ft.id
    finally:
        db.close()
        eng.dispose()
