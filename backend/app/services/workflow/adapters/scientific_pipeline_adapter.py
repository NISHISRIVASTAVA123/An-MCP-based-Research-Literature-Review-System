"""Unified Phase 1–8 Scientific Stage Adapters with Insufficient-Evidence Branching.

Wraps existing Phases 1–8 services cleanly without replacing scientific logic or
bypassing non-compensatory scientific gates. Supports both direct adapter invocation
and genuine MCP ClientSession dispatch (configured via Milestone 10E).
"""

import hashlib
import json
from typing import Any, Awaitable, Callable, Dict, List
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.logging import logger
from backend.app.models.paper import Paper
from backend.app.models.research_request import ResearchRequest
from backend.app.models.synthesis import CandidateResearchGap
from backend.app.models.workflow import WorkflowStageExecution
from backend.app.services.assessment.coverage_service import LiteratureCoverageService
from backend.app.services.assessment.ranking_and_direction_service import GapAssessmentOrchestrator
from backend.app.services.counterevidence.counterevidence_orchestrator import CounterevidenceOrchestrator
from backend.app.services.document.downloader import DocumentDownloader
from backend.app.services.document.pdf_processor import ScientificPdfProcessor
from backend.app.services.extraction.extraction_service import EvidenceExtractionService
from backend.app.services.graph.graph_builder import EvidenceGraphBuilder
from backend.app.services.graph.graph_validation_service import GraphValidationService
from backend.app.services.literature.search_service import LiteratureSearchService
from backend.app.services.persistence.document_repository import DocumentRepository
from backend.app.services.persistence.repositories import ResearchRequestRepository, StrategyRepository
from backend.app.services.persistence.screening_repository import ScreeningRepository
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.planner.strategy_generator import strategy_planner
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
from backend.app.services.screening.screening_service import ScreeningService
from backend.app.services.synthesis.synthesis_orchestrator import SynthesisOrchestrator
from backend.app.services.verification.claim_verifier import ClaimVerificationOrchestrator
from backend.app.services.workflow.budget_manager import BudgetExceededError
from backend.app.services.workflow.llm_gateway import active_workflow_db, active_workflow_run_id


def _digest_dict(data: Dict[str, Any]) -> str:
    encoded = json.dumps(data, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _is_llm_authorized(db: Session, run_id: str) -> bool:
    budget = WorkflowRepository(db).get_budget_policy(run_id)
    if not budget or not budget.authorize_llm:
        return False
    if budget.max_llm_calls > 0 and budget.used_llm_calls >= budget.max_llm_calls:
        return False
    if budget.max_llm_calls == 0:
        return False
    return True


def _get_eligible_included_papers(db: Session, request_id: str) -> List[Paper]:
    srepo = ScreeningRepository(db)
    latest_run = srepo.get_latest_run(request_id)
    if not latest_run:
        return []
    decisions = srepo.get_decisions_for_run(latest_run.id)
    eligible_ids = {
        d.paper_id for d in decisions if d.decision in ("included", "needs_human_review")
    }
    if not eligible_ids:
        return []
    stmt = select(Paper).where(
        Paper.request_id == request_id,
        Paper.id.in_(list(eligible_ids)),
    )
    papers = list(db.scalars(stmt).all())
    return [p for p in papers if getattr(p, "paper_origin", "initial_search") != "counterevidence"]


def _get_current_gaps(db: Session, request_id: str) -> List[CandidateResearchGap]:
    stmt = (
        select(CandidateResearchGap)
        .where(
            CandidateResearchGap.research_request_id == request_id,
            CandidateResearchGap.is_current == True,
        )
        .order_by(CandidateResearchGap.created_at.asc())
    )
    return list(db.scalars(stmt).all())


async def _stage_plan_strategy(db: Session, request_id: str, run_id: str) -> Dict[str, Any]:
    req = ResearchRequestRepository(db).get_by_id(request_id)
    if not req:
        raise ValueError(f"ResearchRequest '{request_id}' not found.")

    strat_repo = StrategyRepository(db)
    existing = strat_repo.get_by_request_id(request_id)
    # Preserve user-edited strategy if already present
    if existing and existing.queries:
        return {
            "stage_status": "completed",
            "artifact_ids": [existing.id],
            "summary": {"strategy_id": existing.id, "query_count": len(existing.queries), "reused": True},
            "warnings": [],
            "input_snapshot_hash": _digest_dict({"topic": req.topic, "reused": True}),
        }

    questions = [q.question_text for q in req.questions]
    dbs = req.preferred_databases or ["openalex", "semantic_scholar", "crossref", "arxiv"]
    plan = strategy_planner.generate(
        topic=req.topic,
        objective=req.objective,
        domain=req.domain,
        research_questions=questions,
        preferred_databases=dbs,
    )
    strategy = strat_repo.create_or_update(
        request_id=req.id,
        concepts=plan["concepts"],
        keywords=plan["keywords"],
        synonyms=plan["synonyms"],
        query_combinations=plan["query_combinations"],
        queries=plan["queries"],
    )
    return {
        "stage_status": "completed",
        "artifact_ids": [strategy.id],
        "summary": {"strategy_id": strategy.id, "query_count": len(strategy.queries)},
        "warnings": [],
        "input_snapshot_hash": _digest_dict({"topic": req.topic, "dbs": dbs}),
    }


async def _stage_retrieve_literature(db: Session, request_id: str, run_id: str) -> Dict[str, Any]:
    req = ResearchRequestRepository(db).get_by_id(request_id)
    if not req:
        raise ValueError(f"ResearchRequest '{request_id}' not found.")
    search_svc = LiteratureSearchService()
    res = await search_svc.execute_search(db, req)

    db.refresh(req)
    warnings: List[str] = []
    failed_providers = [
        p for p, st in (res.get("provider_statuses") or {}).items() if st.get("status") in ("failed", "rate_limited")
    ]
    if failed_providers:
        warnings.append(f"Provider failures during retrieval: {', '.join(failed_providers)}.")

    total_papers = len(req.papers)
    insufficient = total_papers == 0
    if insufficient:
        warnings.append("Zero eligible papers discovered across academic providers; triggering low-evidence handling.")
    capped_cnt = int(res.get("capped_by_corpus_limit", 0) or 0)
    if capped_cnt > 0:
        warnings.append(
            f"Initial canonical corpus capped at global limit ({req.max_papers} papers; {capped_cnt} extra candidate(s) omitted)."
        )

    return {
        "stage_status": "completed_with_warnings" if warnings else "completed",
        "artifact_ids": [p.id for p in req.papers[:50]],
        "summary": {
            "total_retrieved": res.get("total_raw_retrieved", 0),
            "total_unique_in_batch": res.get("total_unique_in_batch", total_papers),
            "canonical_papers_count": total_papers,
            "canonical_initial_papers_count": res.get("canonical_initial_papers_count", total_papers),
            "global_initial_corpus_cap": res.get("global_initial_corpus_cap", req.max_papers),
            "capped_by_corpus_limit": capped_cnt,
            "enforce_global_canonical_cap": bool(res.get("enforce_global_canonical_cap", True)),
            "failed_providers": failed_providers,
            "insufficient_evidence": insufficient,
        },
        "warnings": warnings,
        "input_snapshot_hash": _digest_dict({"request_id": request_id, "papers_count": total_papers}),
    }


async def _stage_screen_literature(db: Session, request_id: str, run_id: str) -> Dict[str, Any]:
    req = ResearchRequestRepository(db).get_by_id(request_id)
    if not req:
        raise ValueError(f"ResearchRequest '{request_id}' not found.")
    if not req.papers:
        return {
            "stage_status": "completed_with_warnings",
            "artifact_ids": [],
            "summary": {"total_papers": 0, "included_count": 0, "insufficient_evidence": True},
            "warnings": ["No retrieved papers available to screen; continuing with insufficient-evidence disclosure."],
        }

    srun = ScreeningService(db).execute_screening_run(request_id)
    insufficient = (srun.included_count + srun.review_needed_count) == 0
    warnings = []
    if insufficient:
        warnings.append("All retrieved papers were excluded by screening criteria.")
    return {
        "stage_status": "completed_with_warnings" if warnings else "completed",
        "artifact_ids": [srun.id],
        "summary": {
            "screening_run_id": srun.id,
            "total_papers": srun.total_papers,
            "included_count": srun.included_count,
            "excluded_count": srun.excluded_count,
            "review_needed_count": srun.review_needed_count,
            "insufficient_evidence": insufficient,
        },
        "warnings": warnings,
    }


async def _stage_retrieve_documents(db: Session, request_id: str, run_id: str) -> Dict[str, Any]:
    eligible = _get_eligible_included_papers(db, request_id)
    if not eligible:
        return {
            "stage_status": "skipped",
            "artifact_ids": [],
            "summary": {"eligible_papers": 0, "fulltext_retrieved": 0, "insufficient_evidence": True},
            "warnings": ["No included papers available for document retrieval."],
        }

    doc_repo = DocumentRepository(db)
    downloader = DocumentDownloader()
    processor = ScientificPdfProcessor()

    retrieved_doc_ids: List[str] = []
    abstract_only_count = 0
    for paper in eligible:
        existing_doc = doc_repo.get_by_paper_id(paper.id)
        if existing_doc and existing_doc.extraction_status in ("success", "partial"):
            retrieved_doc_ids.append(existing_doc.id)
            continue

        if paper.pdf_url or (paper.url and "arxiv.org" in paper.url):
            ok, src_type, pdf_bytes, _, src_url = await downloader.retrieve_paper_pdf(paper)
            if ok and pdf_bytes:
                try:
                    file_path, file_size, file_hash = downloader.save_pdf(paper.id, pdf_bytes)
                    parsed = processor.process_pdf(pdf_bytes)
                    doc = doc_repo.create_document(
                        paper_id=paper.id,
                        source_type=src_type or "open_access_url",
                        file_path=file_path,
                        file_size_bytes=file_size,
                        file_hash_sha256=file_hash,
                        extraction_status=parsed["status"],
                        page_count=parsed["page_count"],
                        extracted_sections=parsed["sections"],
                        raw_text=parsed["raw_text"],
                        error_details=parsed.get("error"),
                    )
                    retrieved_doc_ids.append(doc.id)
                    continue
                except Exception as exc:
                    logger.warning(f"Document processing failed for {paper.id}: {exc}")
        abstract_only_count += 1

    warnings = []
    if abstract_only_count > 0:
        warnings.append(f"{abstract_only_count} eligible paper(s) remain abstract-only (open-access PDF unavailable).")
    return {
        "stage_status": "completed_with_warnings" if warnings else "completed",
        "artifact_ids": retrieved_doc_ids,
        "summary": {
            "eligible_papers": len(eligible),
            "fulltext_count": len(retrieved_doc_ids),
            "abstract_only_count": abstract_only_count,
        },
        "warnings": warnings,
    }


async def _stage_extract_evidence(db: Session, request_id: str, run_id: str) -> Dict[str, Any]:
    eligible = _get_eligible_included_papers(db, request_id)
    if not eligible:
        return {
            "stage_status": "skipped",
            "artifact_ids": [],
            "summary": {"extracted_count": 0, "insufficient_evidence": True},
            "warnings": ["Skipped evidence extraction: no included papers."],
        }

    authorize_llm = _is_llm_authorized(db, run_id)
    svc = EvidenceExtractionService(db)
    record_ids: List[str] = []
    for paper in eligible:
        rec = await svc.extract_paper_evidence(paper.id, authorize_llm=authorize_llm)
        record_ids.append(rec.id)

    return {
        "stage_status": "completed",
        "artifact_ids": record_ids,
        "summary": {"extracted_count": len(record_ids), "authorize_llm": authorize_llm},
        "warnings": [],
    }


async def _stage_build_evidence_graph(db: Session, request_id: str, run_id: str) -> Dict[str, Any]:
    eligible = _get_eligible_included_papers(db, request_id)
    if not eligible:
        return {
            "stage_status": "skipped",
            "artifact_ids": [],
            "summary": {"total_nodes": 0, "total_edges": 0, "insufficient_evidence": True},
            "warnings": ["Skipped graph construction: zero eligible included papers."],
        }

    builder = EvidenceGraphBuilder(db)
    build_run = builder.build_graph(request_id, trigger_type="autonomous_workflow")
    validation = GraphValidationService(db).validate_graph(request_id, build_run_id=build_run.id)
    return {
        "stage_status": "completed",
        "artifact_ids": [build_run.id, validation.id],
        "summary": {
            "build_run_id": build_run.id,
            "total_nodes": build_run.total_nodes,
            "total_edges": build_run.total_edges,
            "integrity_status": validation.integrity_status,
        },
        "warnings": [],
    }


async def _stage_synthesize_literature(db: Session, request_id: str, run_id: str) -> Dict[str, Any]:
    syn_orch = SynthesisOrchestrator(db)
    eligible = syn_orch.retrieval_service.get_eligible_papers_for_request(request_id)
    if not eligible:
        return {
            "stage_status": "skipped",
            "artifact_ids": [],
            "summary": {"candidate_gaps_count": 0, "insufficient_evidence": True},
            "warnings": ["Skipped synthesis: zero explicitly included studies (needs_human_review or excluded)."],
        }

    srun = syn_orch.execute_synthesis_run(request_id)
    gaps = _get_current_gaps(db, request_id)
    warnings = []
    if not gaps:
        warnings.append("Synthesis produced zero validated candidate research gaps.")
    return {
        "stage_status": "completed_with_warnings" if warnings else "completed",
        "artifact_ids": [srun.id] + [g.id for g in gaps],
        "summary": {
            "synthesis_run_id": srun.id,
            "candidate_gaps_count": len(gaps),
            "insufficient_evidence": len(gaps) == 0,
        },
        "warnings": warnings,
    }


async def _stage_retrieve_counterevidence(db: Session, request_id: str, run_id: str) -> Dict[str, Any]:
    gaps = _get_current_gaps(db, request_id)
    if not gaps:
        return {
            "stage_status": "skipped",
            "artifact_ids": [],
            "summary": {"gaps_checked": 0, "insufficient_evidence": True},
            "warnings": ["Skipped counterevidence search: no candidate gaps present."],
        }

    req = db.get(ResearchRequest, request_id)
    dbs = (req.preferred_databases if req and req.preferred_databases else ["openalex", "semantic_scholar", "crossref", "arxiv"])
    ce_orch = CounterevidenceOrchestrator(db)

    run_ids: List[str] = []
    warnings: List[str] = []
    for gap in gaps:
        try:
            res = await ce_orch.execute_search_for_gap(
                candidate_gap_id=gap.id,
                research_request_id=request_id,
                databases=dbs,
                max_results_per_query=5,
            )
            if isinstance(res, dict) and res.get("search_run_id"):
                run_ids.append(res["search_run_id"])
        except BudgetExceededError:
            raise
        except Exception as exc:
            warnings.append(f"Counterevidence retrieval partial error for gap '{gap.title}': {exc}")

    return {
        "stage_status": "completed_with_warnings" if warnings else "completed",
        "artifact_ids": run_ids,
        "summary": {"gaps_checked": len(gaps), "counterevidence_runs": len(run_ids)},
        "warnings": warnings,
    }


async def _stage_verify_claims(db: Session, request_id: str, run_id: str) -> Dict[str, Any]:
    gaps = _get_current_gaps(db, request_id)
    if not gaps:
        return {
            "stage_status": "skipped",
            "artifact_ids": [],
            "summary": {"claims_verified": 0, "insufficient_evidence": True},
            "warnings": ["Skipped claim verification: no candidate gaps present."],
        }

    authorize_llm = _is_llm_authorized(db, run_id)
    vrun = ClaimVerificationOrchestrator(db).verify_request(request_id, use_llm=authorize_llm)
    return {
        "stage_status": "completed",
        "artifact_ids": [vrun.id],
        "summary": {
            "verification_run_id": vrun.id,
            "total_gaps": vrun.total_gaps_processed,
            "total_claims": vrun.total_claims_verified,
            "contradictions": vrun.contradictions_detected,
        },
        "warnings": [],
    }


async def _stage_assess_gaps(db: Session, request_id: str, run_id: str) -> Dict[str, Any]:
    gaps = _get_current_gaps(db, request_id)
    authorize_llm = _is_llm_authorized(db, run_id)

    if not gaps:
        cov = LiteratureCoverageService(db).assess_coverage(request_id)
        return {
            "stage_status": "completed_with_warnings",
            "artifact_ids": [cov.id],
            "summary": {
                "coverage_id": cov.id,
                "overall_coverage_score": cov.overall_coverage_score,
                "assessed_gaps_count": 0,
                "insufficient_evidence": True,
            },
            "warnings": ["Insufficient literature/gaps for full gap ranking; coverage deficit recorded cleanly."],
        }

    assessments = GapAssessmentOrchestrator(db).assess_request(request_id, use_llm=authorize_llm)
    return {
        "stage_status": "completed",
        "artifact_ids": [a.id for a in assessments],
        "summary": {"assessed_gaps_count": len(assessments)},
        "warnings": [],
    }


async def _stage_generate_report(db: Session, request_id: str, run_id: str) -> Dict[str, Any]:
    authorize_llm = _is_llm_authorized(db, run_id)
    req = db.get(ResearchRequest, request_id)
    cit_style = req.citation_style if req and getattr(req, "citation_style", None) else "APA"
    rep_orch = ReportOrchestrator(db)
    rep = rep_orch.create_report(request_id=request_id, citation_style=cit_style)
    rep = rep_orch.generate_complete_report(rep.id, use_llm=authorize_llm)

    insufficient = (
        rep.evidence_adequacy_status == "insufficient"
        or rep.readiness_status in ("insufficient_evidence", "requires_upstream_processing")
    )
    warnings = []
    if insufficient:
        warnings.append(
            f"Report generated as preliminary/insufficient-evidence assessment (adequacy={rep.evidence_adequacy_status})."
        )
    return {
        "stage_status": "completed_with_warnings" if warnings else "completed",
        "artifact_ids": [rep.id],
        "summary": {
            "report_id": rep.id,
            "report_status": rep.status,
            "readiness_status": rep.readiness_status,
            "evidence_adequacy_status": rep.evidence_adequacy_status,
            "insufficient_evidence": insufficient,
        },
        "warnings": warnings,
    }


STAGE_HANDLER_MAP: Dict[str, Callable[[Session, str, str], Awaitable[Dict[str, Any]]]] = {
    "plan_strategy": _stage_plan_strategy,
    "retrieve_literature": _stage_retrieve_literature,
    "screen_literature": _stage_screen_literature,
    "retrieve_documents": _stage_retrieve_documents,
    "extract_evidence": _stage_extract_evidence,
    "build_evidence_graph": _stage_build_evidence_graph,
    "synthesize_literature": _stage_synthesize_literature,
    "retrieve_counterevidence": _stage_retrieve_counterevidence,
    "verify_claims": _stage_verify_claims,
    "assess_gaps": _stage_assess_gaps,
    "generate_report": _stage_generate_report,
}


async def execute_scientific_workflow_stage(
    db: Session,
    request_id: str,
    run_id: str,
    stage: WorkflowStageExecution,
) -> Dict[str, Any]:
    """Dispatches a workflow stage to its corresponding Phase 1–8 scientific pipeline adapter."""
    handler = STAGE_HANDLER_MAP.get(stage.stage_key)
    if handler is None:
        return {
            "stage_status": "completed",
            "artifact_ids": [],
            "summary": {"stage_key": stage.stage_key},
            "warnings": [],
        }
    tok_run = active_workflow_run_id.set(run_id)
    tok_db = active_workflow_db.set(db)
    try:
        return await handler(db, request_id, run_id)
    finally:
        active_workflow_db.reset(tok_db)
        active_workflow_run_id.reset(tok_run)
