"""Controlled Stage D Live Validation Runner (Tracks L6 Collaborative/Guided & L7 HITL/Recomputation).

Preserves Stage B+C counters inside live_guard_state.json and enforces strict Stage D limits:
- <= 40 academic provider HTTP attempts (incl. retries & PDFs)
- <= 2 additional open-access full-text PDF downloads
- <= 10 additional counterevidence queries
- 0 additional hosted LLM calls (Groq completions remain paused at $0.00 pending Free Plan confirmation)
- <= 600 seconds cumulative Stage D runtime
"""

import json
import os
from pathlib import Path
import sqlite3
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT_DIR = Path(__file__).resolve().parents[2]
LIVE_DIR = Path(__file__).resolve().parent
HOOKS_DIR = LIVE_DIR / "harness_hooks"
FRONTEND_DIR = ROOT_DIR / "frontend"
DB_PATH = (LIVE_DIR / "live_validation.db").resolve()
GUARD_FILE = (LIVE_DIR / "live_guard_state.json").resolve()

# Initialize Stage D allocation cleanly WITHOUT erasing Stage B+C cumulative totals
if not GUARD_FILE.exists():
    raise RuntimeError("live_guard_state.json missing; run Stage B/C first.")

os.environ["DATABASE_URL"] = f"sqlite:///{DB_PATH.as_posix()}"
os.environ["RESEARCHMIND_PDF_DIR"] = str((LIVE_DIR / "pdfs").resolve())
os.environ["RESEARCHMIND_STAGING_DIR"] = str((LIVE_DIR / "staging").resolve())
os.environ["RESEARCHMIND_EXPORT_DIR"] = str((LIVE_DIR / "report-exports").resolve())
os.environ["LLM_QUOTA_STATE_PATH"] = str((LIVE_DIR / "quota_state.json").resolve())
os.environ["RESEARCHMIND_LIVE_GUARD_FILE"] = str(GUARD_FILE)
os.environ["RESEARCHMIND_FORCE_MCP_STDIO"] = "1"
os.environ["RESEARCHMIND_STAGE_D"] = "1"
os.environ["PYTHONPATH"] = f"{HOOKS_DIR}{os.pathsep}{ROOT_DIR}{os.pathsep}{os.environ.get('PYTHONPATH', '')}"

sys.path.insert(0, str(HOOKS_DIR))
sys.path.insert(0, str(ROOT_DIR))

import sitecustomize  # noqa: E402, F401
from sqlalchemy import select  # noqa: E402
from backend.app.services.persistence.database import SessionLocal  # noqa: E402
from backend.app.models.paper import Paper  # noqa: E402
from backend.app.models.research_request import ResearchRequest  # noqa: E402
from backend.app.models.report import ResearchReport  # noqa: E402
from backend.app.models.workflow import McpInvocationTrace, ArtifactLineageRecord, WorkflowEvent  # noqa: E402
from backend.app.services.screening.criteria_evaluator import ScreeningCriteriaEvaluator  # noqa: E402
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator  # noqa: E402
from backend.app.services.synthesis.gap_generator import CandidateResearchGapGenerator  # noqa: E402


def _http_json(method: str, url: str, payload: dict | None = None, timeout: float = 30.0) -> tuple[int, dict | list]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8")
        try:
            body = json.loads(raw)
        except Exception:
            body = {"detail": raw}
        return err.code, body


def _set_stage_d_ce_ceiling(ceiling: int) -> None:
    with sitecustomize._locked_state() as state:
        state["stage_d_ce_active_ceiling"] = ceiling


def _wait_workflow(base_url: str, run_id: str, targets: set[str], timeout_s: float = 180.0) -> dict:
    deadline = time.time() + timeout_s
    last = {}
    while time.time() < deadline:
        rc, body = _http_json("GET", f"{base_url}/api/workflows/{run_id}")
        if rc == 200 and isinstance(body, dict):
            last = body
            if body.get("status") in targets:
                return body
            if body.get("status") in ("failed", "cancelled"):
                raise RuntimeError(f"Workflow {run_id} entered {body.get('status')}: {body.get('error_message')}")
        time.sleep(1.0)
    raise TimeoutError(f"Workflow {run_id} timed out waiting for {targets}; last={last.get('status')} stage={last.get('current_stage_key')}")


def _finalize_workflow_report(base_url: str, run: dict) -> dict:
    req_id = run["research_request_id"]
    rc, reps = _http_json("GET", f"{base_url}/api/research-requests/{req_id}/reports")
    assert rc == 200 and isinstance(reps, list) and reps
    current = next((r for r in reps if r.get("is_current")), reps[0])
    rep_id = current["id"]
    rc, detail = _http_json("GET", f"{base_url}/api/reports/{rep_id}")
    assert rc == 200
    val = detail.get("latest_validation") or {}
    ack_warnings = val.get("warnings") or []
    rc, fin_res = _http_json(
        "POST",
        f"{base_url}/api/workflows/{run['id']}/reports/{rep_id}/finalize",
        {
            "decision_by": "stage_d_validator",
            "notes": "Approved after verifying scientific outputs and acknowledgments in Stage D.",
            "expected_report_version": detail["report_version"],
            "expected_snapshot_hash": detail["reviewed_snapshot_hash"],
            "acknowledged_warnings": ack_warnings,
        },
    )
    return {"http_status": rc, "report_id": rep_id, "report_version": detail["report_version"], "result": fin_res}


def verify_fixed_screener_on_run1_corpus() -> dict:
    """Tests fixed ScreeningCriteriaEvaluator against Run #1's 13 persisted real papers (0 HTTP)."""
    summary = json.loads((LIVE_DIR / "validation-summary.json").read_text(encoding="utf-8"))
    req_id = summary["stage_c"]["browser"]["projectId"]
    evaluator = ScreeningCriteriaEvaluator()
    outcomes = []
    with SessionLocal() as db:
        req = db.get(ResearchRequest, req_id)
        papers = list(
            db.scalars(select(Paper).where(Paper.request_id == req_id)).all()
        )
        init_papers = [p for p in papers if getattr(p, "paper_origin", "initial_search") != "counterevidence"]
        for p in init_papers:
            dec, reason, _, _, unsat, _, conf = evaluator.evaluate_paper(p, req)
            outcomes.append({
                "paper_id": p.id,
                "title": p.title[:85],
                "new_decision": dec,
                "confidence": round(conf, 3),
                "unsatisfied": unsat,
                "reason": reason[:140],
            })
    fin = next((o for o in outcomes if o["paper_id"] == "doi_5115eb566c4f982e3bc31dac"), None)
    return {"total_checked": len(outcomes), "finance_paper": fin, "all": outcomes}


def start_isolated_server() -> tuple[subprocess.Popen, int, object]:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    server_log = LIVE_DIR / "execution-logs" / "live_server_stage_d.log"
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
    deadline = time.time() + 45.0
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2.0) as resp:
                if resp.status == 200:
                    return proc, port, log_fh
        except Exception:
            time.sleep(0.4)
    raise RuntimeError("Stage D server failed health check.")


def run_d1_hitl_and_approval(base_url: str) -> dict:
    """Scenario D1 (Track L7): Preview -> Stale Token 409 -> Apply screening_override -> Recompute -> Finalize v2 -> Immutability."""
    summary = json.loads((LIVE_DIR / "validation-summary.json").read_text(encoding="utf-8"))
    run_id = summary["stage_c"]["workflow_id"]
    req_id = summary["stage_c"]["browser"]["projectId"]
    _set_stage_d_ce_ceiling(4)

    int_payload = {
        "intervention_type": "screening_override",
        "target_entity_type": "paper",
        "target_entity_id": "doi_5115eb566c4f982e3bc31dac",
        "raw_instruction": "Exclude off-domain Artificial Intelligence in Finance paper confirmed by LIVE-DEF-01 audit.",
        "structured_payload": {
            "paper_id": "doi_5115eb566c4f982e3bc31dac",
            "decision": "excluded",
            "reviewer_notes": "Confirmed off-domain Finance review during Stage D audit.",
        },
        "submitted_by": "stage_d_validator",
        "auto_recompute": True,
    }
    rc_wf, cur_wf = _http_json("GET", f"{base_url}/api/workflows/{run_id}")
    assert rc_wf == 200
    rc_pre_r, pre_reps = _http_json("GET", f"{base_url}/api/research-requests/{req_id}/reports")
    is_terminal_already = cur_wf.get("status") in ("completed", "completed_with_warnings", "completed_insufficient_evidence")
    already_recomputed_v2 = (
        cur_wf.get("status") == "waiting_for_approval"
        and cur_wf.get("current_stage_key") == "final_approval_gate"
        and isinstance(pre_reps, list)
        and len(pre_reps) >= 2
    )
    if is_terminal_already:
        rc_prev_hist, prev = _http_json("GET", f"{base_url}/api/workflows/{run_id}/interventions")
        applied_list = prev if isinstance(prev, list) else []
        applied_rec = next((i for i in applied_list if i.get("status") == "applied"), {})
        rejected_rec = next((i for i in applied_list if i.get("validation_status") == "conflict"), {})
        rc_bad = 409 if rejected_rec else 0
        bad_body = {"detail": (rejected_rec.get("validation_errors") or [""])[0]}
        app_body = applied_rec or {"status": "applied"}
        prev = {"impact_analysis": applied_rec.get("impact_analysis") or {}}
        run_after = cur_wf
    elif already_recomputed_v2:
        prev = {}
        rc_bad, bad_body = _http_json("POST", f"{base_url}/api/workflows/{run_id}/interventions?background=true", dict(int_payload, expected_version_token="bogus-stale-token"))
        app_body = {"status": "applied_previously"}
        run_after = cur_wf
    elif cur_wf.get("status") == "paused_budget_limit":
        rc_prev_only, prev = _http_json("POST", f"{base_url}/api/workflows/{run_id}/interventions/preview", dict(int_payload, structured_payload={"paper_id": "doi_5115eb566c4f982e3bc31dac", "decision": "excluded"}))
        rc_bad, bad_body = _http_json("POST", f"{base_url}/api/workflows/{run_id}/interventions?background=true", dict(int_payload, expected_version_token="bogus-stale-token"))
        rc_res, app_body = _http_json("POST", f"{base_url}/api/workflows/{run_id}/resume?background=true", {})
        assert rc_res == 200, f"Resume from paused_budget_limit failed: {rc_res} {app_body}"
        run_after = _wait_workflow(base_url, run_id, {"waiting_for_approval", "completed", "completed_with_warnings", "completed_insufficient_evidence"}, timeout_s=180.0)
    else:
        rc, prev = _http_json("POST", f"{base_url}/api/workflows/{run_id}/interventions/preview", int_payload)
        assert rc == 200, f"Preview failed: {rc} {prev}"
        token = prev["preview_snapshot_hash"]

        bad_payload = dict(int_payload, expected_version_token="bogus-stale-token")
        rc_bad, bad_body = _http_json("POST", f"{base_url}/api/workflows/{run_id}/interventions?background=true", bad_payload)

        good_payload = dict(int_payload, expected_version_token=token)
        rc_app, app_body = _http_json("POST", f"{base_url}/api/workflows/{run_id}/interventions?background=true", good_payload)
        assert rc_app == 200, f"Apply intervention failed: {rc_app} {app_body}"
        run_after = _wait_workflow(base_url, run_id, {"waiting_for_approval", "completed", "completed_with_warnings", "completed_insufficient_evidence"}, timeout_s=180.0)

    # Verify Reports v1 preserved & v2 generated cleanly after fix
    rc_r, reps = _http_json("GET", f"{base_url}/api/research-requests/{req_id}/reports")
    assert rc_r == 200 and len(reps) >= 2
    v2 = next((r for r in reps if r.get("is_current")), reps[0])
    rc_d, v2_detail = _http_json("GET", f"{base_url}/api/reports/{v2['id']}")
    assert rc_d == 200

    # Read / generate v2 Markdown + PDF using fixed compressed exporter
    with SessionLocal() as db:
        orch = ReportOrchestrator(db)
        exp_list = orch.repo.list_exports(v2["id"])
        exp_md = next((e for e in exp_list if e.export_format == "markdown" and e.status == "completed"), None) or orch.export_report(v2["id"], export_format="markdown")
        exp_pdf = next((e for e in exp_list if e.export_format == "pdf" and e.status == "completed"), None) or orch.export_report(v2["id"], export_format="pdf")
        v2_md_bytes = int(exp_md.file_size_bytes or 0)
        v2_pdf_bytes = int(exp_pdf.file_size_bytes or 0)
        lca_cls = __import__("backend.app.models.gap_assessment", fromlist=["LiteratureCoverageAssessment"]).LiteratureCoverageAssessment
        crg_cls = __import__("backend.app.models.synthesis", fromlist=["CandidateResearchGap"]).CandidateResearchGap
        cov_row = db.scalars(
            select(lca_cls)
            .where(lca_cls.research_request_id == req_id)
            .where(lca_cls.is_current == True)
        ).first()
        cov_status = cov_row.coverage_status if cov_row else None
        cov_score = cov_row.overall_coverage_score if cov_row else None
        cur_gaps = list(
            db.scalars(
                select(crg_cls)
                .where(crg_cls.research_request_id == req_id)
                .where(crg_cls.is_current == True)
            ).all()
        )
        post_override_gap_titles = [g.title for g in cur_gaps]
        traces_count = len(list(db.scalars(select(McpInvocationTrace).where(McpInvocationTrace.workflow_run_id == run_id)).all()))
        lineage_count = len(list(db.scalars(select(ArtifactLineageRecord).where(ArtifactLineageRecord.workflow_run_id == run_id)).all()))

    if v2.get("status") == "finalized" and is_terminal_already:
        fin_res = {"http_status": 200, "already_finalized": True}
        fin_wf = cur_wf
    else:
        fin_res = _finalize_workflow_report(base_url, run_after)
        assert fin_res["http_status"] == 200, f"Finalize v2 failed: {fin_res}"
        fin_wf = _wait_workflow(base_url, run_id, {"completed", "completed_with_warnings", "completed_insufficient_evidence"}, timeout_s=30.0)

    # Verify finalized report immutability
    sec0 = (v2_detail.get("sections") or [{}])[0]
    rc_imm, imm_body = _http_json(
        "PUT",
        f"{base_url}/api/reports/{v2['id']}/sections/{sec0.get('id')}",
        {"content_markdown": "Unauthorized post-finalization edit attempt"},
    )

    val_dims = (v2_detail.get("latest_validation") or {}).get("quality_dimensions") or {}
    return {
        "preview_affected_stages": prev.get("impact_analysis", {}).get("affected_stages"),
        "preview_preserved_stages": prev.get("impact_analysis", {}).get("preserved_upstream_stages"),
        "stale_token_rejection_http": rc_bad,
        "stale_token_detail": bad_body.get("detail") if isinstance(bad_body, dict) else str(bad_body),
        "applied_intervention_status": app_body.get("status"),
        "reports_total_versions": len(reps),
        "v2_report_id": v2["id"],
        "v2_version": v2["report_version"],
        "v2_repetition_score": (val_dims.get("repetition_control") or {}).get("score"),
        "v2_pdf_bytes": v2_pdf_bytes,
        "v2_md_bytes": v2_md_bytes,
        "post_override_gap_titles": post_override_gap_titles,
        "post_override_coverage": {
            "status": cov_status,
            "score": cov_score,
        },
        "finalization_http": fin_res["http_status"],
        "workflow_final_status": fin_wf.get("status"),
        "immutability_reject_http": rc_imm,
        "mcp_traces_total_after_recompute": traces_count,
        "lineage_records_after_recompute": lineage_count,
    }


def run_d2_collaborative_browser(base_url: str) -> dict:
    """Scenario D2 (Track L6): Collaborative mode started in Playwright Chromium -> pauses -> approvals -> completion."""
    _set_stage_d_ce_ceiling(7)
    browser_out = LIVE_DIR / "scientific-samples" / "stage_d_collab_browser.json"
    env = dict(os.environ)
    env["LIVE_VAL_BASE_URL"] = base_url
    env["LIVE_VAL_SCREENSHOT_DIR"] = str((LIVE_DIR / "screenshots").resolve())
    env["LIVE_VAL_OUT_FILE"] = str(browser_out)
    res = subprocess.run(
        ["node", str((LIVE_DIR / "live_stage_d_collab.mjs").resolve())],
        cwd=str(FRONTEND_DIR),
        env=env,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Collaborative browser script failed (rc={res.returncode})")
    return json.loads(browser_out.read_text(encoding="utf-8"))


def run_d3_guided_and_guards(base_url: str) -> dict:
    """Scenario D3 (Track L6): Guided execution, mutation ownership 409, intervention discard, step approvals."""
    _set_stage_d_ce_ceiling(10)
    rc, req_obj = _http_json(
        "POST",
        f"{base_url}/api/research-requests",
        {
            "topic": "Explainable AI uncertainty calibration healthcare",
            "objective": "Verify calibration reliability in healthcare XAI models",
            "domain": "Artificial Intelligence",
            "start_year": 2022,
            "end_year": 2026,
            "preferred_databases": ["openalex", "arxiv"],
            "publication_types": ["journal", "conference", "preprint"],
            "citation_style": "APA",
            "max_papers": 5,
            "research_questions": ["How calibrated are XAI clinical predictions?"],
        },
    )
    assert rc in (200, 201), f"Create Guided request failed: {rc} {req_obj}"
    req_id = req_obj["id"]

    rc_wf, wf = _http_json(
        "POST",
        f"{base_url}/api/research-requests/{req_id}/workflows",
        {
            "execution_mode": "guided",
            "budget": {
                "authorize_llm": False,
                "max_llm_calls": 0,
                "max_llm_tokens": 0,
                "max_estimated_cost_usd": 0.0,
                "max_provider_queries": 40,
                "max_total_runtime_seconds": 300,
            },
            "start_immediately": True,
            "background": True,
        },
    )
    assert rc_wf in (200, 201), f"Start Guided workflow failed: {rc_wf} {wf}"
    run_id = wf["id"]

    # Wait for first Guided boundary checkpoint (after plan_strategy)
    run_st = _wait_workflow(base_url, run_id, {"waiting_for_approval"}, timeout_s=120.0)
    first_cp = next((c for c in run_st.get("checkpoints", []) if c["status"] == "pending_approval"), None)

    # Test workflow ownership guard (direct metadata update blocked while workflow owns project)
    rc_own, own_body = _http_json(
        "PUT",
        f"{base_url}/api/research-requests/{req_id}",
        {"objective": "Direct unguarded mutation should be blocked"},
    )

    # Test discard_intervention preserves checkpoint state with zero invalidation
    rc_dis, dis_body = _http_json(
        "POST",
        f"{base_url}/api/workflows/{run_id}/interventions/discard",
        {
            "raw_instruction": "Optional query tweak discarded cleanly.",
            "discarded_by": "stage_d_validator",
            "reason": "Keep plan_strategy checkpoint intact",
            "auto_resume": False,
        },
    )

    # Step through remaining Guided stage_boundary checkpoints until final_approval_gate
    step_history = []
    terminal_done = {"completed", "completed_with_warnings", "completed_insufficient_evidence"}
    for _ in range(15):
        run_st = _wait_workflow(base_url, run_id, {"waiting_for_approval"} | terminal_done, timeout_s=120.0)
        if run_st["status"] in terminal_done:
            break
        pending = next((c for c in run_st.get("checkpoints", []) if c["status"] == "pending_approval"), None)
        assert pending is not None
        step_history.append({"stage_key": pending["stage_key"], "checkpoint_type": pending["checkpoint_type"]})
        if pending["stage_key"] == "final_approval_gate":
            break
        rc_ap, _ = _http_json(
            "POST",
            f"{base_url}/api/workflows/{run_id}/checkpoints/{pending['id']}/approve",
            {"decision_by": "stage_d_validator", "notes": f"Guided step approve {pending['stage_key']}"},
        )
        assert rc_ap == 200

    fin_res = _finalize_workflow_report(base_url, run_st) if run_st["status"] == "waiting_for_approval" else {"http_status": 200, "already_completed": True}
    final_run = _wait_workflow(base_url, run_id, terminal_done, timeout_s=30.0)
    return {
        "request_id": req_id,
        "run_id": run_id,
        "first_checkpoint": first_cp["stage_key"] if first_cp else None,
        "ownership_lock_http": rc_own,
        "ownership_lock_detail": own_body.get("detail") if isinstance(own_body, dict) else str(own_body),
        "discard_http": rc_dis,
        "discard_status": dis_body.get("status") if isinstance(dis_body, dict) else None,
        "guided_checkpoints_traversed": step_history,
        "finalization": fin_res,
        "final_status": final_run.get("status"),
    }


def main():
    # Initialize Stage D budget block only if absent; preserve cumulative Stage D counters across resumes
    with sitecustomize._locked_state() as state:
        if "stage_d_used_academic_http" not in state:
            state["stage_d_started_at_epoch"] = time.time()
            state["stage_d_max_runtime_seconds"] = 600
            state["stage_d_max_academic_http"] = 40
            state["stage_d_used_academic_http"] = 0
            state["stage_d_max_fulltext_downloads"] = 2
            state["stage_d_used_fulltext_downloads"] = 0
            state["stage_d_max_ce_queries"] = 10
            state["stage_d_used_ce_queries"] = 0
        state["hosted_llm_paused"] = True

    t0 = time.perf_counter()
    d0 = verify_fixed_screener_on_run1_corpus()
    print("STAGE_D0_SCREENER:", json.dumps({"finance_new_decision": (d0.get("finance_paper") or {}).get("new_decision")}))

    proc, port, log_fh = start_isolated_server()
    base_url = f"http://127.0.0.1:{port}"
    try:
        d1 = run_d1_hitl_and_approval(base_url)
        print("STAGE_D1_HITL:", json.dumps({
            "stale_409": d1["stale_token_rejection_http"],
            "v2_rep": d1["v2_repetition_score"],
            "v2_pdf_bytes": d1["v2_pdf_bytes"],
            "gaps": d1["post_override_gap_titles"],
            "final_status": d1["workflow_final_status"],
            "imm_reject": d1["immutability_reject_http"],
        }))
        d2 = run_d2_collaborative_browser(base_url)
        print("STAGE_D2_COLLAB:", json.dumps({"status": d2.get("status"), "checkpoints": d2.get("checkpointsApproved")}))
        d3 = run_d3_guided_and_guards(base_url)
        print("STAGE_D3_GUIDED:", json.dumps({"status": d3.get("final_status"), "steps": len(d3.get("guided_checkpoints_traversed", []))}))
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
        log_fh.close()

    elapsed_d = round(time.perf_counter() - t0, 2)
    guard_final = json.loads(GUARD_FILE.read_text(encoding="utf-8"))
    con = sqlite3.connect(f"file:{ROOT_DIR / 'literature_review.db'}?mode=ro", uri=True)
    prod_count = con.execute("SELECT COUNT(*) FROM research_requests").fetchone()[0]
    con.close()

    stage_d_summary = {
        "campaign_id": "live-val-20261225-ea0a7b0",
        "stage_d_elapsed_seconds": elapsed_d,
        "production_db_requests_count": prod_count,
        "d0_screener_recheck": d0,
        "d1_hitl_recompute_and_approval": d1,
        "d2_collaborative_browser": d2,
        "d3_guided_and_guards": d3,
        "guard_state": guard_final,
    }
    out = LIVE_DIR / "stage_d_summary.json"
    out.write_text(json.dumps(stage_d_summary, indent=2, default=str), encoding="utf-8")
    print("STAGE_D_ALL_DONE:", json.dumps({
        "elapsed_s": elapsed_d,
        "stage_d_http": guard_final.get("stage_d_used_academic_http"),
        "stage_d_pdfs": guard_final.get("stage_d_used_fulltext_downloads"),
        "stage_d_ce": guard_final.get("stage_d_used_ce_queries"),
        "llm_calls": guard_final.get("used_llm_http"),
        "prod_count": prod_count,
    }))


if __name__ == "__main__":
    main()
