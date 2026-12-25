"""Controlled Live Integration Validation Runner (Stage B + Stage C) in Complete Isolation."""

import asyncio
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request

ROOT_DIR = Path(__file__).resolve().parents[2]
LIVE_DIR = Path(__file__).resolve().parent
HOOKS_DIR = LIVE_DIR / "harness_hooks"
FRONTEND_DIR = ROOT_DIR / "frontend"

# 1. Bind ALL isolated runtime paths BEFORE importing backend modules
# Clear only per-run SQLite DB/lock remnants; preserve cumulative live_guard_state.json and JSONL audit ledgers!
DB_PATH = (LIVE_DIR / "live_validation.db").resolve()
for ext in ("", "-shm", "-wal", "-journal"):
    cand = Path(str(DB_PATH) + ext)
    if cand.exists():
        cand.unlink()

GUARD_FILE = (LIVE_DIR / "live_guard_state.json").resolve()
if GUARD_FILE.with_suffix(".lock").exists():
    GUARD_FILE.with_suffix(".lock").unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{DB_PATH.as_posix()}"
os.environ["RESEARCHMIND_PDF_DIR"] = str((LIVE_DIR / "pdfs").resolve())
os.environ["RESEARCHMIND_STAGING_DIR"] = str((LIVE_DIR / "staging").resolve())
os.environ["RESEARCHMIND_EXPORT_DIR"] = str((LIVE_DIR / "report-exports").resolve())
os.environ["LLM_QUOTA_STATE_PATH"] = str((LIVE_DIR / "quota_state.json").resolve())
os.environ["RESEARCHMIND_LIVE_GUARD_FILE"] = str(GUARD_FILE)
os.environ["RESEARCHMIND_FORCE_MCP_STDIO"] = "1"
os.environ["PYTHONPATH"] = f"{HOOKS_DIR}{os.pathsep}{ROOT_DIR}{os.pathsep}{os.environ.get('PYTHONPATH', '')}"

sys.path.insert(0, str(HOOKS_DIR))
sys.path.insert(0, str(ROOT_DIR))

import sitecustomize  # noqa: E402, F401
import httpx  # noqa: E402
from backend.app.core.config import settings  # noqa: E402
from backend.app.services.evaluation.live_llm.quota_manager import RequestQuotaManager  # noqa: E402
from backend.app.services.literature.deduplication_service import DeduplicationService  # noqa: E402
from backend.app.services.literature.normalization_service import NormalizationService  # noqa: E402
from backend.app.services.persistence.database import SessionLocal, init_db  # noqa: E402
from backend.app.services.providers.openalex_provider import OpenAlexProvider  # noqa: E402
from backend.app.services.providers.semantic_scholar_provider import SemanticScholarProvider  # noqa: E402
from backend.app.services.providers.crossref_provider import CrossrefProvider  # noqa: E402
from backend.app.services.providers.arxiv_provider import ArxivProvider  # noqa: E402
from backend.app.services.document.downloader import DocumentDownloader  # noqa: E402
from backend.app.services.document.pdf_processor import ScientificPdfProcessor  # noqa: E402
from backend.app.services.mcp.client import McpProtocolClient  # noqa: E402


def _write_json(rel: str, payload: object) -> None:
    target = LIVE_DIR / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


async def check_groq_billing_read_only() -> dict:
    """Instruction #2: Check local policy + read-only Groq /models endpoint (0 completion tokens, $0.00)."""
    qm = RequestQuotaManager(state_path=os.environ["LLM_QUOTA_STATE_PATH"])
    policy_status = qm.check_model_pricing_policy(
        settings.LLM_PROVIDER or "groq",
        settings.LLM_MODEL or "openai/gpt-oss-120b",
        allow_paid_usage=settings.LLM_ALLOW_PAID_USAGE,
    )
    info = {
        "provider": settings.LLM_PROVIDER,
        "model": settings.LLM_MODEL,
        "allow_paid_usage": settings.LLM_ALLOW_PAID_USAGE,
        "has_api_key": bool(settings.LLM_API_KEY),
        "local_pricing_policy_status": policy_status,
        "models_endpoint_checked": False,
        "models_http_status": None,
        "rate_limit_headers": {},
        "billing_tier_confirmed_free": False,
        "decision": "PAUSED_UNVERIFIED_BILLING",
        "rationale": "",
    }
    if not settings.LLM_ENABLED or not settings.LLM_API_KEY:
        info["rationale"] = "Hosted LLM disabled or missing key."
        return info

    try:
        url = f"https://api.groq.com/openai/v1/models/{settings.LLM_MODEL}"
        resp = httpx.get(
            url,
            headers={"Authorization": f"Bearer {settings.LLM_API_KEY.strip()}"},
            timeout=15.0,
        )
        info["models_endpoint_checked"] = True
        info["models_http_status"] = resp.status_code
        rl_headers = {
            k: v for k, v in resp.headers.items()
            if "ratelimit" in k.lower() or "groq" in k.lower() or k.lower() == "retry-after"
        }
        info["rate_limit_headers"] = rl_headers
        if resp.status_code == 200:
            body = resp.json()
            info["model_active"] = body.get("active")
            info["model_owned_by"] = body.get("owned_by")
        info["rationale"] = (
            "Groq /models metadata endpoint returns model availability only and does not expose account "
            "billing plan or Free-vs-Developer tier confirmation; RequestQuotaManager classifies groq/"
            f"{settings.LLM_MODEL} as '{policy_status}'. Per Mandatory Instruction #2, pausing hosted "
            "completions cleanly (0/5 calls, $0.00 verified) until Free Plan billing is confirmed."
        )
    except Exception as exc:
        info["rationale"] = f"Groq /models check error: {type(exc).__name__}: {str(exc)[:180]}"

    with sitecustomize._locked_state() as state:
        state["hosted_llm_paused"] = True
        state["hosted_llm_pause_reason"] = info["rationale"]
    return info


async def run_stage_b() -> dict:
    init_db()
    groq_file = LIVE_DIR / "usage-ledgers/groq_preflight_check.json"
    if groq_file.exists():
        groq_info = json.loads(groq_file.read_text(encoding="utf-8"))
        with sitecustomize._locked_state() as state:
            state["hosted_llm_paused"] = True
            state["hosted_llm_pause_reason"] = groq_info.get("rationale")
    else:
        groq_info = await check_groq_billing_read_only()
        _write_json("usage-ledgers/groq_preflight_check.json", groq_info)

    # Track L4 Step 1: Real stdio MCP initialize + list_tools
    l4_file = LIVE_DIR / "mcp-traces/stage_b_l4_stdio_discovery.json"
    if l4_file.exists():
        l4_discovery = json.loads(l4_file.read_text(encoding="utf-8"))
    else:
        stdio_client = McpProtocolClient(
            transport="stdio",
            database_url=os.environ["DATABASE_URL"],
            call_timeout_seconds=30.0,
        )
        async with stdio_client.open_session() as sess:
            tools_res = await sess.list_tools()
            tool_names = [t.name for t in tools_res.tools]
        l4_discovery = {
            "transport": "stdio",
            "tool_count": len(tool_names),
            "has_workflow_stage_tools": any(n.startswith("workflow_") for n in tool_names),
            "sample_tools": sorted(tool_names)[:20],
        }
        _write_json("mcp-traces/stage_b_l4_stdio_discovery.json", l4_discovery)

    # Track L1: Bounded connectivity + metadata check across all 4 academic providers (reuse if already captured!)
    l1_file = LIVE_DIR / "provider-results/stage_b_l1.json"
    normalizer = NormalizationService()
    dedup = DeduplicationService()
    providers = [
        ("openalex", OpenAlexProvider()),
        ("semantic_scholar", SemanticScholarProvider()),
        ("crossref", CrossrefProvider()),
        ("arxiv", ArxivProvider()),
    ]
    topic_query = "Explainable AI federated clinical prediction"
    unique_papers = []
    if l1_file.exists():
        l1_report = json.loads(l1_file.read_text(encoding="utf-8"))
    else:
        provider_outcomes = {}
        all_raw = []
        all_norm = []
        for name, prov in providers:
            t0 = time.perf_counter()
            outcome = {
                "provider": name,
                "query": topic_query,
                "limit": 4,
                "status": "unknown",
                "records_returned": 0,
                "latency_ms": 0.0,
                "error": None,
                "sample_records": [],
            }
            try:
                recs = await prov.search(topic_query, start_year=2020, end_year=2026, limit=4)
                outcome["status"] = "success" if recs else "zero_results"
                outcome["records_returned"] = len(recs)
                for r in recs:
                    all_raw.append(r)
                    nr = normalizer.normalize_record(r, start_year=2020, end_year=2026, paper_origin="initial_search")
                    all_norm.append(nr)
                    outcome["sample_records"].append(
                        {
                            "title": r.title,
                            "year": r.publication_year,
                            "doi": r.doi,
                            "external_id": r.external_id,
                            "has_abstract": bool(r.abstract),
                            "authors_count": len(r.authors or []),
                            "has_pdf_url": bool(r.pdf_url),
                            "url": r.url,
                        }
                    )
            except Exception as exc:
                outcome["status"] = type(exc).__name__
                outcome["error"] = str(exc)[:250]
            outcome["latency_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            provider_outcomes[name] = outcome

        unique_papers, dup_clusters = dedup.deduplicate(all_norm)
        doi_check = None
        first_doi = next((p.doi for p in unique_papers if p.doi), None)
        if first_doi:
            try:
                doi_rec = await providers[0][1].retrieve_by_doi(first_doi)
                doi_check = {"provider": "openalex", "doi": first_doi, "resolved": bool(doi_rec), "title": doi_rec.title if doi_rec else None}
            except Exception as exc:
                doi_check = {"provider": "openalex", "doi": first_doi, "resolved": False, "error": str(exc)[:180]}

        l1_report = {
            "topic": topic_query,
            "timeframe": "2020-2026",
            "providers": provider_outcomes,
            "raw_total": len(all_raw),
            "unique_canonical_total": len(unique_papers),
            "duplicate_clusters": int(dup_clusters) if isinstance(dup_clusters, int) else len(dup_clusters),
            "doi_lookup_check": doi_check,
        }
        _write_json("provider-results/stage_b_l1.json", l1_report)

    # Track L2: Download 1 accessible open-access PDF from retrieved records (cached for Stage C reuse)
    l2_file = LIVE_DIR / "scientific-samples/stage_b_l2_pdf_audit.json"
    if l2_file.exists():
        l2_report = json.loads(l2_file.read_text(encoding="utf-8"))
        return {"groq": groq_info, "l4": l4_discovery, "l1": l1_report, "l2": l2_report}

    oa_candidate = next(
        (p for p in unique_papers if p.pdf_url or (p.url and "arxiv.org" in p.url)),
        None,
    )
    if oa_candidate is None:
        # Resolve first OA paper discovered in stage_b_l1.json to conserve search HTTP budget
        for rec in l1_report.get("providers", {}).get("openalex", {}).get("sample_records", []):
            if rec.get("has_pdf_url") and rec.get("doi"):
                doi_rec = await providers[0][1].retrieve_by_doi(rec["doi"])
                if doi_rec:
                    oa_candidate = normalizer.normalize_record(doi_rec, start_year=2020, end_year=2026, paper_origin="initial_search")
                    if oa_candidate.pdf_url or (oa_candidate.url and "arxiv.org" in oa_candidate.url):
                        break
    l2_report = {"attempted": False, "candidate_title": oa_candidate.title if oa_candidate else None}
    if oa_candidate is not None:
        from backend.app.models.paper import Paper, PaperSource
        dummy_paper = Paper(
            id=oa_candidate.id,
            request_id="stage-b-smoke",
            title=oa_candidate.title,
            normalized_title=oa_candidate.normalized_title,
            doi=oa_candidate.doi,
            url=oa_candidate.url,
            pdf_url=oa_candidate.pdf_url,
            abstract=oa_candidate.abstract,
            publication_year=oa_candidate.publication_year,
        )
        dummy_paper.sources = [
            PaperSource(
                paper_id=dummy_paper.id,
                source_database=getattr(src, "source_database", None) if not isinstance(src, dict) else src.get("source_database", "unknown"),
                external_source_id=getattr(src, "external_source_id", None) if not isinstance(src, dict) else src.get("external_source_id"),
                source_url=getattr(src, "source_url", None) if not isinstance(src, dict) else src.get("source_url"),
            )
            for src in (oa_candidate.sources or [])
        ]
        downloader = DocumentDownloader()
        processor = ScientificPdfProcessor()
        ok, src_type, pdf_bytes, msg, src_url = await downloader.retrieve_paper_pdf(dummy_paper)
        l2_report.update(
            {
                "attempted": True,
                "success": ok,
                "source_type": src_type,
                "source_url": src_url,
                "message": msg,
                "bytes": len(pdf_bytes) if pdf_bytes else 0,
                "is_pdf_header": bool(pdf_bytes and pdf_bytes[:5] == b"%PDF-"),
            }
        )
        if ok and pdf_bytes:
            parsed = processor.process_pdf(pdf_bytes)
            l2_report["extraction_status"] = parsed.get("status")
            l2_report["page_count"] = parsed.get("page_count")
            secs = parsed.get("sections") or []
            if isinstance(secs, dict):
                l2_report["sections_found"] = sorted(list(secs.keys()))
            else:
                l2_report["sections_found"] = sorted(list({
                    s.get("heading", "") for s in secs if isinstance(s, dict) and s.get("heading")
                }))
            raw_txt = parsed.get("raw_text") or ""
            l2_report["raw_text_chars"] = len(raw_txt)
            l2_report["sample_excerpt"] = raw_txt[:500]
    _write_json("scientific-samples/stage_b_l2_pdf_audit.json", l2_report)
    return {"groq": groq_info, "l4": l4_discovery, "l1": l1_report, "l2": l2_report}


def run_stage_c_via_server_and_browser() -> dict:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    server_log = LIVE_DIR / "execution-logs" / "live_server.log"
    server_log.parent.mkdir(parents=True, exist_ok=True)
    server_script = LIVE_DIR / "start_live_server.py"
    server_script.write_text(
        f"""import os, sys
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import uvicorn
sys.path.insert(0, r"{HOOKS_DIR}")
sys.path.insert(0, r"{ROOT_DIR}")
import sitecustomize
from backend.app.main import app
from backend.app.services.persistence.database import init_db
init_db()
dist_dir = Path(r"{FRONTEND_DIR / 'dist'}")
if (dist_dir / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(dist_dir / "assets")), name="live-assets")
@app.get("/{{full_path:path}}", include_in_schema=False)
def spa_fallback(full_path: str):
    return FileResponse(str(dist_dir / "index.html"))
uvicorn.run(app, host="127.0.0.1", port={port}, log_level="info")
""",
        encoding="utf-8",
    )

    log_fh = open(server_log, "w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, str(server_script)],
        cwd=str(ROOT_DIR),
        env=dict(os.environ),
        stdout=log_fh,
        stderr=subprocess.STDOUT,
        text=True,
    )

    try:
        health_url = f"http://127.0.0.1:{port}/api/health"
        deadline = time.time() + 45.0
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(health_url, timeout=2.0) as resp:
                    if resp.status == 200:
                        break
            except Exception:
                time.sleep(0.4)
        else:
            raise RuntimeError("Live isolated server failed health check.")

        spec_env = dict(os.environ)
        spec_env["LIVE_VAL_BASE_URL"] = f"http://127.0.0.1:{port}"
        spec_env["LIVE_VAL_SCREENSHOT_DIR"] = str((LIVE_DIR / "screenshots").resolve())
        spec_env["LIVE_VAL_OUT_FILE"] = str((LIVE_DIR / "scientific-samples" / "browser_stage_c_result.json").resolve())
        browser_script = str((LIVE_DIR / "live_stage_c_browser.mjs").resolve())
        res = subprocess.run(
            ["node", browser_script],
            cwd=str(FRONTEND_DIR),
            env=spec_env,
            check=False,
        )
        return {"playwright_rc": res.returncode, "port": port}
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
        log_fh.close()


def collect_post_run_audit(stage_b_res: dict, stage_c_res: dict, elapsed_s: float) -> dict:
    """Extracts sanitized workflow events, MCP traces, lineage, scientific counts, and report exports."""
    from sqlalchemy import select
    from backend.app.models.research_request import ResearchRequest
    from backend.app.models.paper import Paper
    from backend.app.models.document import FulltextDocument
    from backend.app.models.evidence import ExtractionRun, EvidencePassage
    from backend.app.models.synthesis import CandidateResearchGap
    from backend.app.models.counterevidence import (
        CounterevidenceSearchRun,
        CounterevidenceSearchQuery,
        CounterevidenceAssessment,
    )
    from backend.app.models.claim_verification import ResearchClaim, ClaimVerificationAssessment
    from backend.app.models.gap_assessment import LiteratureCoverageAssessment, ResearchGapAssessment
    from backend.app.models.report import ResearchReport
    from backend.app.models.workflow import (
        ResearchWorkflowRun,
        WorkflowCheckpoint,
        WorkflowEvent,
        McpInvocationTrace,
        ArtifactLineageRecord,
    )
    from backend.app.services.reporting.export_service import ReportExportService

    browser_res = {}
    browser_file = LIVE_DIR / "scientific-samples" / "browser_stage_c_result.json"
    if browser_file.exists():
        browser_res = json.loads(browser_file.read_text(encoding="utf-8"))

    with SessionLocal() as db:
        req_id = browser_res.get("projectId")
        req = db.get(ResearchRequest, req_id) if req_id else None
        wf = db.scalars(
            select(ResearchWorkflowRun).where(ResearchWorkflowRun.research_request_id == req_id)
        ).first() if req_id else None

        events = []
        traces = []
        lineage = []
        stages = []
        checkpoints = []
        if wf:
            events = [
                {
                    "seq": e.sequence_number,
                    "event_type": e.event_type,
                    "severity": e.severity,
                    "message": e.message,
                    "created_at": str(e.created_at),
                }
                for e in db.scalars(
                    select(WorkflowEvent).where(WorkflowEvent.workflow_run_id == wf.id).order_by(WorkflowEvent.sequence_number.asc())
                ).all()
            ]
            traces = [
                {
                    "id": t.id,
                    "stage_execution_id": t.stage_execution_id,
                    "tool_name": t.tool_name,
                    "transport": t.transport,
                    "status": t.status,
                    "latency_ms": t.latency_ms,
                    "correlation_id": t.correlation_id,
                    "error_message": t.error_message,
                }
                for t in db.scalars(select(McpInvocationTrace).where(McpInvocationTrace.workflow_run_id == wf.id)).all()
            ]
            lineage = [
                {
                    "stage_key": l.stage_key,
                    "artifact_type": l.artifact_type,
                    "artifact_id": l.artifact_id,
                    "version": l.version,
                    "is_current": l.is_current,
                }
                for l in db.scalars(select(ArtifactLineageRecord).where(ArtifactLineageRecord.workflow_run_id == wf.id)).all()
            ]
            stages = [
                {
                    "stage_key": s.stage_key,
                    "status": s.status,
                    "attempt_count": s.attempt_count,
                    "warnings": s.warnings,
                    "output_summary": s.output_summary,
                }
                for s in sorted(wf.stages, key=lambda x: x.execution_order)
            ]
            checkpoints = [
                {"stage_key": c.stage_key, "status": c.status, "type": c.checkpoint_type}
                for c in wf.checkpoints
            ]

        _write_json("workflow-events/stage_c_events.json", events)
        _write_json("mcp-traces/stage_c_mcp_traces.json", traces)
        _write_json("artifact-lineage/stage_c_lineage.json", lineage)

        papers = list(db.scalars(select(Paper).where(Paper.request_id == req_id)).all()) if req_id else []
        init_papers = [p for p in papers if getattr(p, "paper_origin", "initial_search") != "counterevidence"]
        ce_papers = [p for p in papers if getattr(p, "paper_origin", "initial_search") == "counterevidence"]
        paper_ids = [p.id for p in papers]
        docs = list(db.scalars(select(FulltextDocument).where(FulltextDocument.paper_id.in_(paper_ids))).all()) if paper_ids else []
        ext_runs = list(db.scalars(select(ExtractionRun).where(ExtractionRun.paper_id.in_(paper_ids))).all()) if paper_ids else []
        passages = list(db.scalars(select(EvidencePassage).where(EvidencePassage.paper_id.in_(paper_ids))).all()) if paper_ids else []
        ce_queries = list(db.scalars(
            select(CounterevidenceSearchQuery)
            .join(CounterevidenceSearchRun, CounterevidenceSearchQuery.search_run_id == CounterevidenceSearchRun.id)
            .where(CounterevidenceSearchRun.research_request_id == req_id)
        ).all()) if req_id else []
        ce_ass = list(db.scalars(
            select(CounterevidenceAssessment)
            .join(CounterevidenceSearchRun, CounterevidenceAssessment.search_run_id == CounterevidenceSearchRun.id)
            .where(CounterevidenceSearchRun.research_request_id == req_id)
        ).all()) if req_id else []
        gaps = list(db.scalars(select(CandidateResearchGap).where(CandidateResearchGap.research_request_id == req_id)).all()) if req_id else []
        claims = list(db.scalars(
            select(ResearchClaim)
            .join(CandidateResearchGap, ResearchClaim.candidate_gap_id == CandidateResearchGap.id)
            .where(CandidateResearchGap.research_request_id == req_id)
        ).all()) if req_id else []
        claim_ass = list(db.scalars(
            select(ClaimVerificationAssessment)
            .join(ResearchClaim, ClaimVerificationAssessment.claim_id == ResearchClaim.id)
            .join(CandidateResearchGap, ResearchClaim.candidate_gap_id == CandidateResearchGap.id)
            .where(CandidateResearchGap.research_request_id == req_id)
        ).all()) if req_id else []
        cov = db.scalars(select(LiteratureCoverageAssessment).where(LiteratureCoverageAssessment.research_request_id == req_id, LiteratureCoverageAssessment.is_current == True)).first() if req_id else None
        gap_ass = list(db.scalars(select(ResearchGapAssessment).where(ResearchGapAssessment.research_request_id == req_id, ResearchGapAssessment.is_current == True)).all()) if req_id else []
        rep = db.scalars(select(ResearchReport).where(ResearchReport.research_request_id == req_id, ResearchReport.is_current == True)).first() if req_id else None

        exports_summary = []
        if rep:
            exp_svc = ReportExportService(db)
            for fmt in ("markdown", "html", "pdf", "docx", "audit_json", "audit_markdown"):
                try:
                    exp_obj = exp_svc.export_report(rep.id, fmt)
                    p = Path(exp_obj.file_path)
                    exports_summary.append({
                        "format": fmt,
                        "status": exp_obj.export_status,
                        "exists": p.exists(),
                        "bytes": p.stat().st_size if p.exists() else 0,
                        "filename": p.name,
                    })
                except Exception as exc:
                    exports_summary.append({"format": fmt, "status": "failed", "error": str(exc)[:180]})

        guard_state = json.loads(GUARD_FILE.read_text(encoding="utf-8")) if GUARD_FILE.exists() else {}
        summary = {
            "campaign_id": "live-val-20261225-ea0a7b0",
            "elapsed_seconds": round(elapsed_s, 2),
            "stage_b": stage_b_res,
            "stage_c": {
                "browser": browser_res,
                "workflow_id": wf.id if wf else None,
                "workflow_status": wf.status if wf else None,
                "stages": stages,
                "checkpoints": checkpoints,
                "mcp_traces_count": len(traces),
                "mcp_stdio_count": sum(1 for t in traces if t["transport"] == "mcp_stdio"),
                "initial_papers_count": len(init_papers),
                "counterevidence_papers_count": len(ce_papers),
                "total_paper_rows": len(papers),
                "fulltext_docs_count": len(docs),
                "extraction_backends": sorted(list({e.extractor_backend for e in ext_runs})),
                "passages_count": len(passages),
                "ce_queries_count": len(ce_queries),
                "ce_query_statuses": {s: sum(1 for q in ce_queries if q.execution_status == s) for s in {q.execution_status for q in ce_queries}},
                "ce_assessments_count": len(ce_ass),
                "candidate_gaps_count": len(gaps),
                "claims_count": len(claims),
                "claim_outcomes": {o: sum(1 for c in claim_ass if c.verification_outcome == o) for o in {c.verification_outcome for c in claim_ass}},
                "coverage": {
                    "overall_score": cov.overall_coverage_score if cov else None,
                    "status": cov.coverage_status if cov else None,
                    "confidence_label": cov.coverage_confidence_label if cov else None,
                },
                "gap_assessments": [
                    {
                        "id": ga.id,
                        "classification": ga.final_classification,
                        "confidence": ga.classification_confidence,
                        "composite_indicator": ga.composite_decision_indicator,
                        "gate": ga.coverage_gate_applied,
                    }
                    for ga in gap_ass
                ],
                "report": {
                    "id": rep.id if rep else None,
                    "version": rep.report_version if rep else None,
                    "status": rep.status if rep else None,
                    "readiness": rep.readiness_status if rep else None,
                    "adequacy": rep.evidence_adequacy_status if rep else None,
                    "exports": exports_summary,
                },
            },
            "guard_budget_final": guard_state,
        }
        _write_json("validation-summary.json", summary)
        _write_json("scientific-samples/stage_c_scientific_audit.json", summary["stage_c"])
        return summary


if __name__ == "__main__":
    t_start = time.perf_counter()
    stage_b_res = asyncio.run(run_stage_b())
    print("STAGE_B_COMPLETE:", json.dumps({
        "groq_decision": stage_b_res["groq"]["decision"],
        "l4_tools": stage_b_res["l4"]["tool_count"],
        "l1_raw": stage_b_res["l1"]["raw_total"],
        "l1_unique": stage_b_res["l1"]["unique_canonical_total"],
        "l2_pdf_ok": stage_b_res["l2"].get("success"),
    }))
    stage_c_res = run_stage_c_via_server_and_browser()
    elapsed_total = time.perf_counter() - t_start
    audit_summary = collect_post_run_audit(stage_b_res, stage_c_res, elapsed_total)
    print("STAGE_C_COMPLETE:", json.dumps({
        "playwright_rc": stage_c_res["playwright_rc"],
        "workflow_status": audit_summary["stage_c"]["workflow_status"],
        "mcp_stdio_count": audit_summary["stage_c"]["mcp_stdio_count"],
        "used_academic_http": audit_summary["guard_budget_final"].get("used_academic_http"),
        "used_llm_http": audit_summary["guard_budget_final"].get("used_llm_http"),
        "elapsed_s": audit_summary["elapsed_seconds"],
    }))
    if stage_c_res["playwright_rc"] != 0:
        raise SystemExit(stage_c_res["playwright_rc"])
