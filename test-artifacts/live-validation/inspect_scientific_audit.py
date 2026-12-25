"""Local read-only + export scientific integrity & L10 readiness audit against live_validation.db."""

import json
import os
from pathlib import Path
import sqlite3
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
LIVE_DIR = Path(__file__).resolve().parent
DB_PATH = (LIVE_DIR / "live_validation.db").resolve()

os.environ["DATABASE_URL"] = f"sqlite:///{DB_PATH.as_posix()}"
os.environ["RESEARCHMIND_PDF_DIR"] = str((LIVE_DIR / "pdfs").resolve())
os.environ["RESEARCHMIND_STAGING_DIR"] = str((LIVE_DIR / "staging").resolve())
os.environ["RESEARCHMIND_EXPORT_DIR"] = str((LIVE_DIR / "report-exports").resolve())
os.environ["LLM_QUOTA_STATE_PATH"] = str((LIVE_DIR / "quota_state.json").resolve())

sys.path.insert(0, str(ROOT_DIR))

from sqlalchemy import select
from backend.app.services.persistence.database import SessionLocal
from backend.app.models.research_request import ResearchRequest
from backend.app.models.paper import Paper
from backend.app.models.screening import ScreeningDecision
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import ExtractionRun, EvidencePassage
from backend.app.models.synthesis import SynthesisRun, LiteratureTheme, CandidateResearchGap
from backend.app.models.counterevidence import (
    CounterevidenceSearchRun,
    CounterevidenceSearchQuery,
    CounterevidenceAssessment,
)
from backend.app.models.claim_verification import ResearchClaim, ClaimEvidenceRelationship, ClaimVerificationAssessment
from backend.app.models.gap_assessment import LiteratureCoverageAssessment, CoverageDimension, ResearchGapAssessment, ResidualResearchGap
from backend.app.models.report import ResearchReport, ReportSection, ReportCitation, ReportValidationResult
from backend.app.models.workflow import ResearchWorkflowRun, WorkflowStageExecution
from backend.app.models.workflow_budget import WorkflowBudgetPolicy
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
from backend.app.services.evaluation.dataset_service import BenchmarkDatasetService, _build_default_benchmarks


def main():
    summary_file = LIVE_DIR / "validation-summary.json"
    summary = json.loads(summary_file.read_text(encoding="utf-8"))
    req_id = summary["stage_c"]["browser"]["projectId"]
    rep_id = summary["stage_c"]["report"]["id"]
    wf_id = summary["stage_c"]["workflow_id"]

    with SessionLocal() as db:
        # 1. Generate all 7 report exports properly via ReportOrchestrator
        orch = ReportOrchestrator(db)
        exports_res = []
        for fmt in ("markdown", "html", "pdf", "docx", "audit_json", "audit_markdown", "audit_pdf"):
            try:
                exp = orch.export_report(report_id=rep_id, export_format=fmt)
                p = Path(exp.file_path) if exp.file_path else None
                exports_res.append({
                    "format": fmt,
                    "status": exp.status,
                    "file_name": exp.file_name,
                    "file_size_bytes": exp.file_size_bytes,
                    "exists": bool(p and p.exists()),
                    "file_path": str(p) if p else None,
                    "error": exp.error_message,
                })
            except Exception as exc:
                exports_res.append({"format": fmt, "status": "exception", "error": f"{type(exc).__name__}: {str(exc)[:200]}"})

        # 2. Detailed paper & screening audit
        papers = list(db.scalars(select(Paper).where(Paper.request_id == req_id)).all())
        decisions = {
            d.paper_id: d
            for d in db.scalars(select(ScreeningDecision).where(ScreeningDecision.paper_id.in_([p.id for p in papers]))).all()
        } if papers else {}

        init_papers = []
        ce_papers = []
        for p in papers:
            d = decisions.get(p.id)
            row = {
                "id": p.id,
                "title": p.title,
                "year": p.publication_year,
                "doi": p.doi,
                "has_abstract": bool(p.abstract and len(p.abstract.strip()) > 0),
                "has_pdf_url": bool(p.pdf_url),
                "sources": [s.source_database for s in p.sources],
                "screening_decision": d.decision if d else None,
                "screening_reason": d.reason if d else None,
                "confidence_score": d.confidence_score if d else None,
            }
            if getattr(p, "paper_origin", "initial_search") == "counterevidence":
                ce_papers.append(row)
            else:
                init_papers.append(row)

        # 3. Full-text documents & passage audit
        docs = list(db.scalars(select(FulltextDocument).where(FulltextDocument.paper_id.in_([p.id for p in papers]))).all())
        passages = list(db.scalars(select(EvidencePassage).where(EvidencePassage.paper_id.in_([p.id for p in papers]))).all())
        ext_runs = list(db.scalars(select(ExtractionRun).where(ExtractionRun.paper_id.in_([p.id for p in papers]))).all())
        paper_by_id = {p.id: p for p in papers}
        passage_stats = {
            "total": len(passages),
            "by_category": {},
            "with_page_number": sum(1 for ps in passages if ps.page_number is not None),
            "with_section_heading": sum(1 for ps in passages if ps.section_heading),
            "by_paper_origin_and_scope": {},
            "sample_fulltext_passages": [],
            "sample_abstract_passages": [],
        }
        ext_by_paper = {er.paper_id: er for er in ext_runs}
        for ps in passages:
            passage_stats["by_category"][ps.category] = passage_stats["by_category"].get(ps.category, 0) + 1
            er = ext_by_paper.get(ps.paper_id)
            scope = er.source_scope if er else "unknown"
            passage_stats["by_paper_origin_and_scope"][scope] = passage_stats["by_paper_origin_and_scope"].get(scope, 0) + 1
            sample = {
                "paper_title": paper_by_id[ps.paper_id].title[:90] if ps.paper_id in paper_by_id else ps.paper_id,
                "category": ps.category,
                "page_number": ps.page_number,
                "section_heading": ps.section_heading,
                "verification_status": ps.verification_status,
                "statement": ps.statement[:180],
            }
            if scope == "full_text" and len(passage_stats["sample_fulltext_passages"]) < 5:
                passage_stats["sample_fulltext_passages"].append(sample)
            elif scope != "full_text" and len(passage_stats["sample_abstract_passages"]) < 5:
                passage_stats["sample_abstract_passages"].append(sample)

        # 4. Themes, Candidate Gaps, CE Queries, CE Assessments, Claims, Coverage, Assessments
        themes = list(db.scalars(
            select(LiteratureTheme)
            .join(SynthesisRun, LiteratureTheme.synthesis_run_id == SynthesisRun.id)
            .where(SynthesisRun.research_request_id == req_id)
        ).all())
        gaps = list(db.scalars(select(CandidateResearchGap).where(CandidateResearchGap.research_request_id == req_id)).all())
        ce_queries = list(db.scalars(
            select(CounterevidenceSearchQuery)
            .join(CounterevidenceSearchRun, CounterevidenceSearchQuery.search_run_id == CounterevidenceSearchRun.id)
            .where(CounterevidenceSearchRun.research_request_id == req_id)
        ).all())
        ce_ass = list(db.scalars(
            select(CounterevidenceAssessment)
            .join(CounterevidenceSearchRun, CounterevidenceAssessment.search_run_id == CounterevidenceSearchRun.id)
            .where(CounterevidenceSearchRun.research_request_id == req_id)
        ).all())
        claims = list(db.scalars(select(ResearchClaim).where(ResearchClaim.research_request_id == req_id)).all())
        rels = list(db.scalars(select(ClaimEvidenceRelationship).where(ClaimEvidenceRelationship.claim_id.in_([c.id for c in claims]))).all()) if claims else []
        cov = db.scalars(select(LiteratureCoverageAssessment).where(LiteratureCoverageAssessment.research_request_id == req_id, LiteratureCoverageAssessment.is_current == True)).first()
        cov_dims = list(db.scalars(select(CoverageDimension).where(CoverageDimension.coverage_assessment_id == cov.id)).all()) if cov else []
        gap_ass = list(db.scalars(select(ResearchGapAssessment).where(ResearchGapAssessment.research_request_id == req_id, ResearchGapAssessment.is_current == True)).all())
        residual_gaps = list(db.scalars(select(ResidualResearchGap).where(ResidualResearchGap.research_request_id == req_id)).all())

        # 5. Report & Workflow timings
        rep = db.get(ResearchReport, rep_id)
        rep_val = db.scalars(select(ReportValidationResult).where(ReportValidationResult.report_id == rep_id)).first()
        sections = list(db.scalars(select(ReportSection).where(ReportSection.report_id == rep_id).order_by(ReportSection.order_index)).all())
        citations = list(db.scalars(select(ReportCitation).where(ReportCitation.report_id == rep_id)).all())
        wf_stages = list(db.scalars(select(WorkflowStageExecution).where(WorkflowStageExecution.workflow_run_id == wf_id).order_by(WorkflowStageExecution.execution_order)).all())
        budget_pol = db.scalars(select(WorkflowBudgetPolicy).where(WorkflowBudgetPolicy.workflow_run_id == wf_id)).first()

        # 6. Track L10 Phase 9 Benchmark Readiness (read-only)
        bench_specs = _build_default_benchmarks()
        ds_summary = [
            {
                "id": d["id"],
                "name": d["name"],
                "domain": d["domain"],
                "source": d["dataset_source"],
                "version": d["version"],
                "papers_count": len(d.get("corpus_payload", {}).get("papers", [])),
            }
            for d in bench_specs
        ]

    # 7. Verify production DB untouched
    prod_db = ROOT_DIR / "literature_review.db"
    prod_req_count = None
    if prod_db.exists():
        con = sqlite3.connect(f"file:{prod_db}?mode=ro", uri=True)
        try:
            prod_req_count = con.execute("SELECT COUNT(*) FROM research_requests").fetchone()[0]
        finally:
            con.close()

    audit_payload = {
        "production_db_requests_count": prod_req_count,
        "exports": exports_res,
        "initial_papers": init_papers,
        "counterevidence_papers": ce_papers,
        "fulltext_docs": [
            {
                "id": d.id,
                "paper_id": d.paper_id,
                "title": paper_by_id[d.paper_id].title if d.paper_id in paper_by_id else None,
                "source_type": d.source_type,
                "page_count": d.page_count,
                "extraction_status": d.extraction_status,
                "file_size_bytes": d.file_size_bytes,
            }
            for d in docs
        ],
        "passage_stats": passage_stats,
        "themes_count": len(themes),
        "candidate_gaps": [
            {
                "id": g.id,
                "title": g.title,
                "category": g.category,
                "description": g.description[:280],
                "scope": g.scope,
                "supporting_paper_ids": g.supporting_paper_ids,
            }
            for g in gaps
        ],
        "ce_queries": [
            {
                "db": q.source_database,
                "type": q.query_type,
                "status": q.execution_status,
                "results": q.results_count,
                "query": q.query_text,
                "err": q.error_message,
            }
            for q in ce_queries
        ],
        "ce_assessments": [
            {
                "paper_title": paper_by_id[ca.paper_id].title[:100] if ca.paper_id in paper_by_id else ca.paper_id,
                "relevance": ca.relevance_classification,
                "impact": ca.impact_classification,
                "evidence_level": ca.evidence_level,
                "is_abstract_based": ca.is_abstract_based,
                "contribution": ca.actual_contribution_identified[:160],
            }
            for ca in ce_ass
        ],
        "claims_count": len(claims),
        "claim_relationships_by_level": {
            lvl: sum(1 for r in rels if r.evidence_level == lvl)
            for lvl in {r.evidence_level for r in rels}
        },
        "coverage_overall": {
            "score": cov.overall_coverage_score if cov else None,
            "status": cov.coverage_status if cov else None,
            "confidence": cov.coverage_confidence if cov else None,
            "confidence_label": cov.coverage_confidence_label if cov else None,
            "limitations": cov.limitations if cov else [],
        },
        "coverage_dimensions": [
            {
                "name": cd.dimension_name,
                "score": cd.dimension_score,
                "status": cd.dimension_status,
                "confidence": cd.confidence_level,
                "observed_data": cd.observed_data,
                "explanation": cd.explanation,
            }
            for cd in cov_dims
        ],
        "gap_assessments": [
            {
                "gap_id": ga.candidate_gap_id,
                "classification": ga.final_classification,
                "confidence": ga.classification_confidence,
                "composite_indicator": ga.composite_decision_indicator,
                "gate": ga.coverage_gate_applied,
                "rules": ga.decision_rule_trace,
                "limitations": ga.limitations,
            }
            for ga in gap_ass
        ],
        "residual_gaps": [
            {"orig": rg.original_gap_title, "refined": rg.refined_gap_description[:240]}
            for rg in residual_gaps
        ],
        "report": {
            "id": rep.id if rep else None,
            "status": rep.status if rep else None,
            "readiness": rep.readiness_status if rep else None,
            "adequacy": rep.evidence_adequacy_status if rep else None,
            "sections": [
                {"key": s.section_key, "title": s.title, "words": len((s.content_markdown or "").split())}
                for s in sections
            ],
            "citations_count": len(citations),
            "validation": {
                "passed": rep_val.passed if rep_val else None,
                "can_finalize": rep_val.can_finalize if rep_val else None,
                "critical_failures": rep_val.critical_failures if rep_val else [],
                "warnings": rep_val.warnings if rep_val else [],
                "dimension_mean_indicator": rep_val.dimension_mean_indicator if rep_val else None,
                "quality_dimensions": rep_val.quality_dimensions if rep_val else {},
            },
        },
        "workflow_stage_timings_ms": [
            {"stage": s.stage_key, "status": s.status, "duration_ms": s.duration_ms}
            for s in wf_stages
        ],
        "budget_policy": {
            "max_provider_queries": budget_pol.max_provider_queries if budget_pol else None,
            "used_provider_queries": budget_pol.used_provider_queries if budget_pol else None,
            "authorize_llm": budget_pol.authorize_llm if budget_pol else None,
            "max_llm_calls": budget_pol.max_llm_calls if budget_pol else None,
            "used_llm_calls": budget_pol.used_llm_calls if budget_pol else None,
            "max_llm_tokens": budget_pol.max_llm_tokens if budget_pol else None,
            "used_llm_tokens": budget_pol.used_llm_tokens if budget_pol else None,
            "elapsed_runtime_seconds": budget_pol.elapsed_runtime_seconds if budget_pol else None,
        },
        "phase9_datasets_count": len(bench_specs),
        "phase9_datasets": ds_summary,
    }

    out_path = LIVE_DIR / "scientific-samples" / "detailed_scientific_audit.json"
    out_path.write_text(json.dumps(audit_payload, indent=2, default=str), encoding="utf-8")
    print("WROTE:", out_path)
    print("PROD_DB_REQUESTS:", prod_req_count)
    print("EXPORTS:", json.dumps([(e["format"], e["status"], e.get("file_size_bytes")) for e in exports_res]))


if __name__ == "__main__":
    main()
