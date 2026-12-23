"""Remaining Stage 2 Live Checks:
1. LIVE-RET Cross-Domain Smoke Tests (Scenarios L2, L3, L4 — deterministic, 0 LLM calls).
2. EVAL-01 Full 4-Domain Deterministic Baseline + Ablation Benchmark (8 gaps x 8 configs, 0 LLM calls).
3. EVAL-02 Multi-Gap Live LLM Baseline Comparison (`live_llm_single_pass` + `live_llm_structured` vs
   `full_framework` on Healthcare 2-gap dataset = strictly 4 Groq calls, $0 free tier).
Isolated strictly in tempfile.TemporaryDirectory() — production DB & llm_quota_state.json untouched.
"""

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy import create_engine, select

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.models.evaluation import EvaluationResult
from backend.app.models.paper import Paper, PaperSource
from backend.app.models.research_request import ResearchQuestion, ResearchRequest
from backend.app.services.evaluation.experiment_runner import ExperimentRunner
from backend.app.services.evaluation.live_llm.quota_manager import RequestQuotaManager
from backend.app.services.literature.search_service import LiteratureSearchService
from backend.app.services.persistence.database import create_isolated_session, init_db
from backend.app.services.persistence.repositories import StrategyRepository
from backend.app.services.planner.strategy_generator import strategy_planner
from backend.app.services.workflow.llm_gateway import ScientificLLMGateway


OUT_FILE = REPO_ROOT / "test-artifacts" / "phase10" / "test-results" / "phase9_and_crossdomain_live_results.json"


async def run_all() -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "cross_domain_live_retrieval": [],
        "phase9_full_4domain_deterministic": {},
        "phase9_multigap_live_comparison": {},
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "phase9_crossdomain_verify.db")
        eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
        init_db(target_engine=eng)
        db = create_isolated_session(bind_engine=eng)
        try:
            # 1. Cross-Domain Live Retrieval Smoke (L2, L3, L4 — deterministic, bounded 2 per provider)
            scenarios = [
                (
                    "L2_cybersecurity",
                    "Federated Learning for Privacy-Preserving Intrusion Detection Systems",
                    "Assess federated intrusion detection approaches, privacy mechanisms, and non-IID challenges.",
                    "Cybersecurity",
                ),
                (
                    "L3_environmental_ai",
                    "Deep Learning for Satellite-Based Flood Detection and Mapping",
                    "Assess detection methods, cross-region generalization, and operational validation gaps.",
                    "Environmental AI",
                ),
                (
                    "L4_edtech",
                    "Large Language Models for Automated Educational Feedback",
                    "Assess feedback accuracy, pedagogical usefulness, and bias limitations.",
                    "Education Technology",
                ),
            ]
            search_svc = LiteratureSearchService()
            for sid, topic, obj, dom in scenarios:
                req = ResearchRequest(
                    id=f"req-{sid}",
                    topic=topic,
                    objective=obj,
                    domain=dom,
                    start_year=2020,
                    end_year=2026,
                    max_papers=2,
                    preferred_databases=["openalex", "arxiv"],
                )
                db.add(req)
                db.commit()
                plan = strategy_planner.generate(
                    topic=topic,
                    objective=obj,
                    domain=dom,
                    research_questions=[obj],
                    preferred_databases=["openalex", "arxiv"],
                )
                StrategyRepository(db).create_or_update(
                    request_id=req.id,
                    concepts=plan["concepts"],
                    keywords=plan["keywords"],
                    synonyms=plan["synonyms"],
                    query_combinations=plan["query_combinations"],
                    queries=plan["queries"],
                )
                db.expire_all()
                req_loaded = db.get(ResearchRequest, req.id)
                res = await search_svc.execute_search(db, req_loaded, max_papers_per_provider=2)
                papers = list(db.scalars(select(Paper).where(Paper.request_id == req.id)).all())
                out["cross_domain_live_retrieval"].append(
                    {
                        "scenario": sid,
                        "topic": topic,
                        "unique_papers": len(papers),
                        "raw_retrieved": res.get("total_raw_retrieved", 0),
                        "provider_statuses": res.get("provider_statuses", {}),
                    }
                )

            # 2. EVAL-01: Full 4-Domain (8 gaps) Deterministic Comparative + Ablation Benchmark
            quota_path = os.path.join(tmpdir, "eval_quota_stage2.json")
            qm = RequestQuotaManager(state_path=quota_path)
            runner = ExperimentRunner(db, quota_manager=qm)
            ds_list = runner.ds_svc.ensure_default_benchmarks()
            all_ds_ids = [d.id for d in ds_list]

            det_exp = runner.create_experiment(
                name="Phase 10 Verification Full 4-Domain Deterministic & Ablations",
                experiment_type="comparative_benchmark",
                dataset_ids=all_ds_ids,
                execution_profile="custom",
                selected_configurations=[
                    "full_framework",
                    "baseline_d_summary",
                    "baseline_c_sequential",
                    "baseline_b_single_pass",
                    "ablation_no_counterevidence",
                    "ablation_no_claim_verification",
                    "ablation_no_coverage_gates",
                    "ablation_no_evidence_graph",
                ],
                include_live_llm=False,
            )
            det_done = await asyncio.to_thread(runner.run_experiment, det_exp.id)
            det_metrics = _summarize_eval_results(list(det_done.results or []))
            out["phase9_full_4domain_deterministic"] = {
                "experiment_id": det_done.id,
                "status": det_done.status,
                "datasets_count": len(all_ds_ids),
                "runs_count": len(det_done.runs or []),
                "metrics_by_config": det_metrics,
            }

            # 3. EVAL-02 Multi-Gap Live LLM Comparison (Healthcare 2-gap dataset x single_pass + structured = 4 calls)
            resolved = ScientificLLMGateway.resolve_provider_config()
            if resolved:
                hc_ds = next((d for d in ds_list if "Healthcare" in d.name), ds_list[0])
                live_exp = runner.create_experiment(
                    name="Phase 10 Verification Multi-Gap Live LLM Comparison (Healthcare 2-Gap)",
                    experiment_type="comparative_benchmark",
                    dataset_id=hc_ds.id,
                    execution_profile="economical_pilot",
                    selected_configurations=[
                        "full_framework",
                        "baseline_d_summary",
                        "ablation_no_counterevidence",
                        "live_llm_single_pass",
                        "live_llm_structured",
                    ],
                    include_live_llm=True,
                    llm_config={
                        "provider": resolved[0],
                        "model": resolved[1],
                        "temperature": 0.0,
                        "max_output_tokens": 1800,
                        "max_requests_per_experiment": 8,
                        "allow_paid_usage": False,
                        "confirm_free_tier_or_authorized": True,
                        "confirm_data_sharing": True,
                        "use_cache": False,
                        "execution_mode": "fresh",
                        "execution_profile": "economical_pilot",
                    },
                )
                live_done = await asyncio.to_thread(runner.run_experiment, live_exp.id, resolved[2])
                live_metrics = _summarize_eval_results(list(live_done.results or []))
                run_telemetry = [
                    {
                        "configuration": r.configuration_name,
                        "status": r.status,
                        "duration_ms": r.duration_ms,
                        "llm_tokens_used": r.llm_tokens_used,
                        "llm_cost_usd": r.llm_cost_usd,
                    }
                    for r in (live_done.runs or [])
                ]
                out["phase9_multigap_live_comparison"] = {
                    "experiment_id": live_done.id,
                    "dataset": hc_ds.name,
                    "status": live_done.status,
                    "quota_after": qm.get_status(),
                    "runs": run_telemetry,
                    "metrics_by_config": live_metrics,
                }
        finally:
            db.close()
            eng.dispose()

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(json.dumps(out, indent=2, default=str))
    return out


def _summarize_eval_results(rows: List[EvaluationResult]) -> Dict[str, Dict[str, Any]]:
    grouped: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        cfg = row.configuration_name
        grouped.setdefault(cfg, {})[row.metric_name] = row.metric_value
    return grouped


if __name__ == "__main__":
    asyncio.run(run_all())
