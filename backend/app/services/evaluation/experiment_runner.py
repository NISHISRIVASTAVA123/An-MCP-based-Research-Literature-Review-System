"""Phase 9 Reproducible Experiment Runner & Scientific Comparison Engine.

Coordinates benchmark datasets, repeated baseline/ablation runs, statistical
significance & calibration analysis, MCP architecture overhead audits,
robustness testing, human evaluation kappa calculations, and safe result exports.
"""

import csv
import io
import json
import random
import sys
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
import numpy as np
import pymupdf
from io import BytesIO
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.evaluation import (
    BenchmarkDataset,
    Experiment,
    ExperimentRun,
    EvaluationResult,
    Phase9ComparisonReport,
)
from backend.app.services.persistence.evaluation_repository import EvaluationRepository
from backend.app.services.evaluation.dataset_service import BenchmarkDatasetService
from backend.app.services.assessment.coverage_service import COVERAGE_METHODOLOGY_VERSION
from backend.app.services.evaluation.baselines_and_ablations import BaselineAndAblationRunner
from backend.app.services.evaluation.benchmark_input_builder import BenchmarkInputBuilder
from backend.app.services.evaluation.live_llm_baseline_service import (
    LiveLLMBaselineService,
    LIVE_LLM_CONFIGURATIONS,
)
from backend.app.services.evaluation.live_llm.quota_manager import RequestQuotaManager
from backend.app.services.evaluation.live_llm.schemas import LiveLLMConfigInput
from backend.app.services.evaluation.live_llm.token_estimator import estimate_experiment_budget
from backend.app.services.evaluation.metrics_service import MetricsService
from backend.app.services.evaluation.metric_registry import (
    CONFIGURATION_METADATA,
    METRIC_DEFINITIONS,
    METRIC_REGISTRY_MAP,
    get_config_display_name,
)
from backend.app.services.evaluation.statistics_service import StatisticalAnalysisService
from backend.app.services.evaluation.mcp_and_robustness_service import McpAndRobustnessEvaluator
from backend.app.services.evaluation.reproducibility import (
    build_reproducibility_manifest,
    validate_resume_compatibility,
)


HUMAN_EVAL_DIMENSIONS = (
    "literature_relevance",
    "thematic_synthesis",
    "study_comparison",
    "evidence_interpretation",
    "counterevidence_handling",
    "claim_verification",
    "gap_defensibility",
    "future_recommendations",
    "citation_correctness",
    "overall_usefulness",
)


class ExperimentRunner:
    """Orchestrates reproducible Phase 9 comparative experiments and statistical reporting."""

    def __init__(self, db: Session, quota_manager: Optional[RequestQuotaManager] = None):
        self.db = db
        self.repo = EvaluationRepository(db)
        self.ds_svc = BenchmarkDatasetService(db)
        self.runner = BaselineAndAblationRunner(db)
        self.quota = quota_manager or RequestQuotaManager()
        self.live_svc = LiveLLMBaselineService(db, quota_manager=self.quota)
        self.input_builder = BenchmarkInputBuilder()
        self.metrics = MetricsService()
        self.stats = StatisticalAnalysisService()
        self.mcp_rob = McpAndRobustnessEvaluator()

    def _resolve_datasets(self, dataset_id: Optional[str], dataset_ids: Optional[List[str]]) -> List[BenchmarkDataset]:
        self.ds_svc.ensure_default_benchmarks()
        target_ids = list(dict.fromkeys([d for d in (dataset_ids or []) if d] + ([dataset_id] if dataset_id else [])))
        if target_ids:
            out = []
            for did in target_ids:
                ds = self.repo.get_dataset(did)
                if not ds:
                    raise ValueError(f"BenchmarkDataset '{did}' not found.")
                out.append(ds)
            return out
        return [d for d in self.repo.list_datasets() if d.dataset_source == "curated_evaluation_corpus"]

    def estimate_experiment(
        self,
        *,
        dataset_id: Optional[str] = None,
        dataset_ids: Optional[List[str]] = None,
        selected_configurations: Optional[List[str]] = None,
        repetitions: int = 1,
        execution_profile: str = "economical_pilot",
        max_output_tokens: int = 1200,
        max_requests_per_experiment: Optional[int] = None,
    ) -> Dict[str, Any]:
        datasets = self._resolve_datasets(dataset_id, dataset_ids)
        cfgs = selected_configurations or ["full_framework", "live_llm_single_pass", "live_llm_structured"]
        live_cfgs = [c for c in cfgs if c in LIVE_LLM_CONFIGURATIONS]
        gap_counts = [len((d.corpus_payload or {}).get("gaps", [])) for d in datasets]
        num_gaps = 1 if execution_profile == "connectivity_test" else sum(gap_counts)

        # Estimate average prompt chars from shared inputs cleanly
        char_lens: List[int] = []
        for ds in datasets:
            for c in self.input_builder.build_dataset_case_inputs(ds):
                char_lens.append(c["estimated_tokens"] * 4)
                if execution_profile == "connectivity_test":
                    break
            if execution_profile == "connectivity_test" and char_lens:
                break
        avg_chars = int(sum(char_lens) / len(char_lens)) if char_lens else 8000
        q_status = self.quota.get_status()
        return estimate_experiment_budget(
            num_gaps=num_gaps,
            num_live_baselines=len(live_cfgs),
            repetitions=repetitions,
            avg_prompt_chars=avg_chars,
            max_output_tokens=max_output_tokens,
            max_retries=settings.LLM_MAX_RETRIES,
            max_requests_per_experiment=max_requests_per_experiment,
            remaining_daily_budget=q_status["remaining_daily_application_budget"],
        )

    def create_experiment(
        self,
        name: str,
        experiment_type: str = "comparative_benchmark",
        research_question: str = "RQ1-RQ8",
        dataset_id: Optional[str] = None,
        dataset_ids: Optional[List[str]] = None,
        evaluation_mode: str = "fixed_corpus",
        execution_profile: str = "custom",
        selected_configurations: Optional[List[str]] = None,
        include_live_llm: bool = False,
        llm_config: Optional[Dict[str, Any]] = None,
        system_configuration: Optional[Dict[str, Any]] = None,
        baseline_configurations: Optional[List[str]] = None,
        ablation_configurations: Optional[List[str]] = None,
        model_configuration: Optional[Dict[str, Any]] = None,
        repetitions: int = 1,
        random_seed: int = 42,
    ) -> Experiment:
        self.ds_svc.ensure_default_benchmarks()
        resolved_datasets = self._resolve_datasets(dataset_id, dataset_ids)
        primary_ds_id = dataset_id or (resolved_datasets[0].id if (dataset_ids and len(resolved_datasets) == 1) else None)

        # NEVER store raw API key in SQLite!
        safe_llm_cfg: Optional[Dict[str, Any]] = None
        if llm_config:
            safe_llm_cfg = {k: v for k, v in llm_config.items() if k != "api_key"}

        base_list = list(
            baseline_configurations
            if baseline_configurations is not None
            else ["baseline_d_summary", "baseline_c_sequential", "baseline_b_single_pass"]
        )
        if include_live_llm:
            if selected_configurations:
                for lc in selected_configurations:
                    if lc in LIVE_LLM_CONFIGURATIONS and lc not in base_list:
                        base_list.append(lc)
            else:
                for lc in LIVE_LLM_CONFIGURATIONS:
                    if lc not in base_list:
                        base_list.append(lc)

        sys_cfg = dict(system_configuration or {"all_phases_enabled": True})
        explicit_cap = sys_cfg.get("enforce_global_canonical_cap")
        declared_corpus_limit = (
            sys_cfg.get("max_papers")
            if sys_cfg.get("max_papers") is not None
            else sys_cfg.get("global_initial_corpus_cap")
        )
        if explicit_cap is False and (evaluation_mode == "fixed_corpus" or declared_corpus_limit is not None):
            raise ValueError(
                "Controlled experiments cannot silently disable 'enforce_global_canonical_cap' "
                "when a corpus limit or fixed_corpus evaluation mode is declared."
            )
        enforce_cap = True if explicit_cap is None else bool(explicit_cap)
        norm_seed = 42 if random_seed is None else int(random_seed)

        mod_cfg = dict(model_configuration or {})
        if include_live_llm and safe_llm_cfg:
            mod_cfg.update({
                "engine": f"hybrid-offline+live:{safe_llm_cfg.get('provider')}:{safe_llm_cfg.get('model')}",
                "llm_enabled": True,
                "live_llm_config": safe_llm_cfg,
                "external_llm_cost_note": "Cost reported only if verifiable; billing depends on provider tier.",
            })
        elif not mod_cfg:
            mod_cfg = {
                "engine": "deterministic-v1.0",
                "llm_enabled": False,
                "external_llm_cost_note": "No live paid LLM keys configured; deterministic local engine executed.",
            }

        eff_ablation = ablation_configurations if ablation_configurations is not None else [
            "ablation_no_counterevidence", "ablation_no_claim_verification",
            "ablation_no_coverage_gates", "ablation_no_evidence_graph",
        ]
        anns_by_ds = {d.id: self.repo.list_annotations(d.id) for d in resolved_datasets}
        manifest = build_reproducibility_manifest(
            resolved_datasets=resolved_datasets,
            annotations_by_dataset=anns_by_ds,
            experiment_type=experiment_type,
            evaluation_mode=evaluation_mode,
            execution_profile=execution_profile,
            selected_configurations=selected_configurations,
            baseline_configurations=base_list,
            ablation_configurations=eff_ablation,
            model_configuration=mod_cfg,
            safe_llm_cfg=safe_llm_cfg,
            include_live_llm=include_live_llm,
            repetitions=repetitions,
            random_seed=norm_seed,
            enforce_global_canonical_cap=enforce_cap,
            declared_corpus_limit=declared_corpus_limit,
        )

        sys_cfg.update({
            "dataset_ids": [d.id for d in resolved_datasets] if (dataset_ids or dataset_id) else None,
            "evaluation_mode": evaluation_mode,
            "execution_profile": execution_profile,
            "include_live_llm": include_live_llm,
            "selected_configurations": selected_configurations,
            "enforce_global_canonical_cap": enforce_cap,
            "reproducibility_manifest": manifest,
        })

        lims = [
            "Multi-domain curated corpus used alongside project snapshots.",
            "Fixed-corpus evaluation measures gap classification and evidence assessment under controlled evidence, not open-world discovery.",
        ]
        if include_live_llm:
            lims.append("Live LLM outputs can vary across runs even at temperature=0.0; repeated runs on identical gaps are not independent samples.")
        else:
            lims.insert(0, "Deterministic offline evaluation unless external LLM API keys are explicitly supplied.")

        return self.repo.create_experiment({
            "name": name,
            "experiment_type": experiment_type,
            "research_question": research_question,
            "dataset_id": primary_ds_id,
            "system_configuration": sys_cfg,
            "baseline_configurations": base_list,
            "ablation_configurations": eff_ablation,
            "model_configuration": mod_cfg,
            "repetitions": repetitions,
            "random_seed": norm_seed,
            "status": "created",
            "current_stage": "validated_config",
            "known_limitations": lims,
        })

    def run_experiment(self, experiment_id: str, transient_api_key: Optional[str] = None) -> Experiment:
        exp = self.repo.get_experiment(experiment_id)
        if not exp:
            raise ValueError(f"Experiment '{experiment_id}' not found.")
        if exp.status == "cancelled":
            return exp

        sys_cfg = exp.system_configuration or {}
        ds_ids_cfg = sys_cfg.get("dataset_ids")
        datasets = self._resolve_datasets(exp.dataset_id, ds_ids_cfg)
        if not datasets:
            raise ValueError("No valid benchmark datasets available for experiment.")

        if sys_cfg.get("enforce_global_canonical_cap") is False and (
            sys_cfg.get("evaluation_mode", "fixed_corpus") == "fixed_corpus"
            or sys_cfg.get("max_papers") is not None
            or sys_cfg.get("global_initial_corpus_cap") is not None
        ):
            raise ValueError(
                "Controlled experiments cannot execute with 'enforce_global_canonical_cap=False' "
                "when a corpus limit or fixed_corpus mode is declared."
            )

        anns_by_ds_check = {d.id: self.repo.list_annotations(d.id) for d in datasets}
        if exp.runs or (sys_cfg.get("reproducibility_manifest") or {}).get("dataset_corpus_sha256"):
            compat_note = validate_resume_compatibility(
                exp=exp,
                resolved_datasets=datasets,
                annotations_by_dataset=anns_by_ds_check,
            )
            if compat_note and compat_note not in (exp.known_limitations or []):
                exp.known_limitations = list(exp.known_limitations or []) + [compat_note]

        exec_profile = sys_cfg.get("execution_profile", "custom")
        if exec_profile == "connectivity_test":
            datasets = [datasets[0]]

        # Build list of configurations cleanly based on experiment_type / selected_configurations
        sel_cfgs = sys_cfg.get("selected_configurations")
        if sel_cfgs:
            configs = list(dict.fromkeys(sel_cfgs))
        else:
            configs = ["full_framework"]
            if exp.experiment_type in ("comparative_benchmark", "e2e_validation", "phase_wise_eval"):
                configs.extend(exp.baseline_configurations or [])
            if exp.experiment_type in ("ablation_study", "comparative_benchmark", "e2e_validation"):
                configs.extend(exp.ablation_configurations or [])
            if exp.experiment_type == "mcp_benchmark":
                configs.append("ablation_no_mcp_orchestration")
            configs = list(dict.fromkeys(configs))

        has_live = any(c in LIVE_LLM_CONFIGURATIONS for c in configs)
        llm_cfg_obj: Optional[LiveLLMConfigInput] = None
        if has_live:
            raw_lcfg = (exp.model_configuration or {}).get("live_llm_config") or {}
            merged_lcfg = dict(raw_lcfg)
            if transient_api_key:
                merged_lcfg["api_key"] = transient_api_key
            llm_cfg_obj = LiveLLMConfigInput.model_validate(merged_lcfg)
            if not llm_cfg_obj.confirm_free_tier_or_authorized:
                raise ValueError("Live LLM execution requires confirming free-tier eligibility or authorized usage.")
            if not llm_cfg_obj.confirm_data_sharing:
                raise ValueError("Live LLM execution requires confirming external data-sharing authorization.")

        exp.status = "running"
        exp.current_stage = "executing_configurations"
        self.db.commit()

        # Apply deterministic seed control for reproducible statistical sampling and tie-breaking
        seed_val = 42 if exp.random_seed is None else int(exp.random_seed)
        random.seed(seed_val)
        np.random.seed(seed_val)

        # Existing runs (used when resuming an interrupted or quota-paused experiment)
        existing_runs_by_key = {
            (r.run_number, r.configuration_name): r
            for r in (exp.runs or [])
        }
        existing_completed_runs = {
            k: r for k, r in existing_runs_by_key.items() if r.status == "completed"
        }

        paired_correct_by_cfg: Dict[str, List[bool]] = {c: [] for c in configs}
        rep_labels_by_cfg: Dict[str, List[List[Optional[str]]]] = {c: [] for c in configs}
        durations_by_cfg: Dict[str, List[float]] = {c: [] for c in configs}
        memories_by_cfg: Dict[str, List[float]] = {c: [] for c in configs}
        queries_by_cfg: Dict[str, List[int]] = {c: [] for c in configs}
        tokens_by_cfg: Dict[str, List[int]] = {c: [] for c in configs}
        llm_tokens_by_cfg: Dict[str, List[int]] = {c: [] for c in configs}
        api_reqs_by_cfg: Dict[str, List[int]] = {c: [] for c in configs}
        retries_by_cfg: Dict[str, List[int]] = {c: [] for c in configs}
        raw_metrics_by_cfg: Dict[str, Dict[str, List[float]]] = {c: {} for c in configs}
        cal_bins_full: List[Dict[str, Any]] = []
        total_samples_gaps = 0
        case_outputs_by_cfg: Dict[str, Dict[str, Dict[str, Any]]] = {c: {} for c in configs}
        quota_paused_hit = False

        try:
            for rep_idx in range(1, exp.repetitions + 1):
                for cfg_name in configs:
                    if self._is_cancelled(exp.id):
                        exp.status = "cancelled"
                        return exp

                    is_live_cfg = cfg_name in LIVE_LLM_CONFIGURATIONS
                    if (rep_idx, cfg_name) in existing_completed_runs and not is_live_cfg:
                        prev_run = existing_completed_runs[(rep_idx, cfg_name)]
                        durations_by_cfg[cfg_name].append(prev_run.duration_ms)
                        memories_by_cfg[cfg_name].append(prev_run.memory_mb_delta)
                        queries_by_cfg[cfg_name].append(prev_run.db_query_count)
                        tokens_by_cfg[cfg_name].append(prev_run.payload_token_estimate)
                        for ds_id, mdict in (prev_run.raw_outputs or {}).items():
                            if isinstance(mdict, dict):
                                for mk, mv in mdict.items():
                                    if mv is not None:
                                        raw_metrics_by_cfg[cfg_name].setdefault(mk, []).append(float(mv))
                        continue

                    use_mcp = (exp.experiment_type == "mcp_benchmark" and cfg_name == "full_framework")
                    cfg_durations: List[float] = []
                    cfg_mems: List[float] = []
                    cfg_qs = 0
                    cfg_toks = 0
                    cfg_llm_toks = 0
                    cfg_api_reqs = 0
                    cfg_retries = 0
                    ds_gap_total = 0
                    rep_label_seq: List[Optional[str]] = []
                    run_status = "completed"

                    ds_outputs: Dict[str, Any] = {}
                    for ds in datasets:
                        anns = self.repo.list_annotations(ds.id)
                        if is_live_cfg:
                            assert llm_cfg_obj is not None
                            ds_for_run = ds
                            anns_for_run = anns
                            if exec_profile == "connectivity_test":
                                # Connectivity test runs strictly 1 candidate gap
                                ds_gaps = list((ds.corpus_payload or {}).get("gaps", []))[:1]
                                first_ref = ds_gaps[0]["ref"] if ds_gaps else None
                                class _TmpDS:
                                    id = ds.id
                                    name = ds.name
                                    domain = ds.domain
                                    version = ds.version
                                    research_topic = ds.research_topic
                                    research_objective = ds.research_objective
                                    research_questions = ds.research_questions
                                    inclusion_criteria = ds.inclusion_criteria
                                    corpus_payload = {**(ds.corpus_payload or {}), "gaps": ds_gaps}
                                ds_for_run = _TmpDS()  # type: ignore[assignment]
                                anns_for_run = [a for a in anns if a.target_entity_type != "gap" or a.target_ref == first_ref]

                            out = self.live_svc.execute_dataset_configuration(
                                experiment_id=exp.id,
                                dataset=ds_for_run,
                                annotations=anns_for_run,
                                config_name=cfg_name,
                                repetition_number=rep_idx,
                                llm_cfg=llm_cfg_obj,
                                cancel_checker=lambda: self._is_cancelled(exp.id),
                            )
                            cfg_llm_toks += int(out.get("llm_tokens_used") or 0)
                            cfg_api_reqs += int(out.get("api_request_count") or 0)
                            cfg_retries += int(out.get("retry_count") or 0)
                            if out["status"] == "paused_quota_limit":
                                run_status = "paused_quota_limit"
                                quota_paused_hit = True
                            elif out["status"] in ("partially_completed", "failed") and run_status == "completed":
                                run_status = out["status"]
                        else:
                            out = self.runner.execute_configuration(ds, anns, cfg_name, use_mcp_dispatch=use_mcp)

                        ds_outputs[ds.id] = out["metrics"]
                        cfg_durations.append(out["duration_ms"])
                        cfg_mems.append(out["memory_mb_delta"])
                        cfg_qs += out["db_query_count"]
                        cfg_toks += out["payload_token_estimate"]
                        ds_gap_total += out["sample_size_gaps"]
                        rep_label_seq.extend(out.get("paired_gap_labels", []))

                        # Store case-level verdicts for Case-by-Case Inspection
                        raw_out = out.get("raw_outputs") or {}
                        for gref, pred_lbl in (raw_out.get("predicted_gaps") or {}).items():
                            case_outputs_by_cfg[cfg_name][f"{ds.id}:{gref}"] = {
                                "dataset_id": ds.id,
                                "candidate_gap_id": gref,
                                "predicted": pred_lbl,
                                "expected": (raw_out.get("expected_gaps") or {}).get(gref),
                            }
                        for cdet in raw_out.get("case_details", []):
                            case_outputs_by_cfg[cfg_name][f"{ds.id}:{cdet['candidate_gap_id']}"] = {
                                "dataset_id": ds.id,
                                **cdet,
                            }

                        if rep_idx == 1:
                            paired_correct_by_cfg[cfg_name].extend([bool(x) for x in out["paired_gap_correct"]])
                            if cfg_name == "full_framework":
                                cal_bins_full = out["calibration_bins"]
                        for mk, mv in out["metrics"].items():
                            if mv is not None:
                                raw_metrics_by_cfg[cfg_name].setdefault(mk, []).append(float(mv))

                        if quota_paused_hit:
                            break

                    rep_labels_by_cfg[cfg_name].append(rep_label_seq)
                    if rep_idx == 1 and cfg_name == "full_framework":
                        total_samples_gaps = ds_gap_total

                    run_dur = round(sum(cfg_durations), 2)
                    run_mem = round(float(np.mean(cfg_mems)) if cfg_mems else 0.0, 3)
                    durations_by_cfg[cfg_name].append(run_dur)
                    memories_by_cfg[cfg_name].append(run_mem)
                    queries_by_cfg[cfg_name].append(cfg_qs)
                    tokens_by_cfg[cfg_name].append(cfg_toks)
                    llm_tokens_by_cfg[cfg_name].append(cfg_llm_toks)
                    api_reqs_by_cfg[cfg_name].append(cfg_api_reqs)
                    retries_by_cfg[cfg_name].append(cfg_retries)

                    existing_run = existing_runs_by_key.get((rep_idx, cfg_name))
                    run_payload = {
                        "experiment_id": exp.id,
                        "run_number": rep_idx,
                        "configuration_name": cfg_name,
                        "status": run_status,
                        "duration_ms": run_dur,
                        "memory_mb_delta": run_mem,
                        "db_query_count": cfg_qs,
                        "payload_token_estimate": cfg_toks,
                        "llm_tokens_used": cfg_llm_toks if is_live_cfg and cfg_llm_toks > 0 else None,
                        "llm_cost_usd": None,
                        "raw_outputs": ds_outputs,
                    }
                    if existing_run is not None:
                        for k, v in run_payload.items():
                            setattr(existing_run, k, v)
                        self.db.execute(
                            delete(EvaluationResult).where(EvaluationResult.experiment_run_id == existing_run.id)
                        )
                        self.db.commit()
                        self.db.refresh(existing_run)
                        run_obj = existing_run
                    else:
                        run_obj = self.repo.save_run(run_payload)
                        existing_runs_by_key[(rep_idx, cfg_name)] = run_obj

                    cost_note = (
                        "Actual provider cost unknown/unverified under free-tier policy; never fabricated."
                        if is_live_cfg
                        else "No hosted LLM API key configured; deterministic engine executed."
                    )
                    eval_rows = [
                        {
                            "experiment_id": exp.id,
                            "experiment_run_id": run_obj.id,
                            "phase_scope": "performance",
                            "configuration_name": cfg_name,
                            "metric_name": "execution_duration_ms",
                            "metric_value": run_dur,
                            "sample_size": len(datasets),
                            "metric_metadata": {"unit": "ms", "run": rep_idx, "api_requests": cfg_api_reqs, "retries": cfg_retries},
                            "is_available": True,
                        },
                        {
                            "experiment_id": exp.id,
                            "experiment_run_id": run_obj.id,
                            "phase_scope": "resources",
                            "configuration_name": cfg_name,
                            "metric_name": "hosted_llm_cost_usd",
                            "metric_value": None,
                            "sample_size": len(datasets),
                            "metric_metadata": {"pricing_status": llm_cfg_obj.execution_profile if llm_cfg_obj else "offline"},
                            "is_available": False,
                            "unavailable_reason": cost_note,
                        },
                    ]
                    self.repo.save_results_batch(eval_rows)

                    if quota_paused_hit:
                        break
                if quota_paused_hit:
                    break

            # Aggregate per-configuration metrics
            summary_table: Dict[str, Any] = {}
            agg_rows: List[Dict[str, Any]] = []
            for cfg_name in configs:
                if not durations_by_cfg[cfg_name]:
                    continue
                is_live_cfg = cfg_name in LIVE_LLM_CONFIGURATIONS
                cons_val = self.stats.classification_consistency(rep_labels_by_cfg[cfg_name])
                cfg_summary: Dict[str, Any] = {
                    "is_live_llm": is_live_cfg,
                    "runtime_stats": self.stats.descriptive_stats(durations_by_cfg[cfg_name], seed=seed_val),
                    "mean_memory_mb": round(float(np.mean(memories_by_cfg[cfg_name])), 3),
                    "mean_db_queries": round(float(np.mean(queries_by_cfg[cfg_name])), 1),
                    "mean_payload_tokens": round(float(np.mean(tokens_by_cfg[cfg_name])), 1),
                    "total_llm_tokens": sum(llm_tokens_by_cfg[cfg_name]) if is_live_cfg else None,
                    "api_request_count": sum(api_reqs_by_cfg[cfg_name]) if is_live_cfg else 0,
                    "retry_count": sum(retries_by_cfg[cfg_name]) if is_live_cfg else 0,
                    "classification_consistency": cons_val,
                    "cost_usd": None,
                    "cost_note": "Unknown / unverified" if is_live_cfg else "0 (offline deterministic)",
                }
                for mk, vals in raw_metrics_by_cfg[cfg_name].items():
                    d_stat = self.stats.descriptive_stats(vals, seed=seed_val)
                    cfg_summary[mk] = d_stat
                    agg_rows.append({
                        "experiment_id": exp.id,
                        "experiment_run_id": None,
                        "phase_scope": self._metric_scope(mk),
                        "configuration_name": cfg_name,
                        "metric_name": mk,
                        "metric_value": d_stat["mean"],
                        "sample_size": d_stat["n"],
                        "metric_metadata": d_stat,
                        "is_available": True,
                    })
                summary_table[cfg_name] = cfg_summary
            if agg_rows:
                self.db.execute(
                    delete(EvaluationResult).where(
                        EvaluationResult.experiment_id == exp.id,
                        EvaluationResult.experiment_run_id.is_(None),
                    )
                )
                self.db.commit()
                self.repo.save_results_batch(agg_rows)

            # Statistical Paired Comparisons against Full Framework
            stat_comparisons: Dict[str, Any] = {}
            full_corr = paired_correct_by_cfg.get("full_framework", [])
            full_acc_vals = raw_metrics_by_cfg.get("full_framework", {}).get("gap_accuracy", [])
            raw_pvals: List[float] = []
            cmp_keys: List[str] = []
            for cfg_name in configs:
                if cfg_name == "full_framework" or not paired_correct_by_cfg.get(cfg_name):
                    continue
                mcn = self.stats.exact_mcnemar_test(full_corr, paired_correct_by_cfg.get(cfg_name, []))
                base_acc_vals = raw_metrics_by_cfg[cfg_name].get("gap_accuracy", [])
                perm = self.stats.paired_permutation_test(full_acc_vals, base_acc_vals, seed=seed_val)
                cohd = self.stats.cohens_d_paired(full_acc_vals, base_acc_vals)
                stat_comparisons[cfg_name] = {
                    "mcnemar": mcn,
                    "paired_permutation": perm,
                    "cohens_d_gap_accuracy": cohd,
                }
                if mcn.get("p_value") is not None:
                    raw_pvals.append(float(mcn["p_value"]))
                    cmp_keys.append(cfg_name)

            if raw_pvals:
                adj_pvals = self.stats.bonferroni_adjust(raw_pvals)
                for k, ap in zip(cmp_keys, adj_pvals):
                    stat_comparisons[k]["mcnemar"]["p_value_bonferroni"] = ap

            # Case-by-case comparison list (Framework vs Live Baselines vs Reference)
            case_comparisons: List[Dict[str, Any]] = []
            for ds in datasets:
                anns_map = {a.target_ref: a for a in self.repo.list_annotations(ds.id) if a.target_entity_type == "gap"}
                for g in (ds.corpus_payload or {}).get("gaps", []):
                    gref = g["ref"]
                    if exec_profile == "connectivity_test" and case_comparisons:
                        continue
                    key = f"{ds.id}:{gref}"
                    row_cmp: Dict[str, Any] = {
                        "dataset_id": ds.id,
                        "candidate_gap_id": gref,
                        "gap_title": g.get("title"),
                        "reference_classification": anns_map[gref].expected_label if gref in anns_map else None,
                        "verdicts": {},
                    }
                    for cfg_name in configs:
                        if key in case_outputs_by_cfg.get(cfg_name, {}):
                            row_cmp["verdicts"][cfg_name] = case_outputs_by_cfg[cfg_name][key]
                    case_comparisons.append(row_cmp)

            mcp_eval = self.mcp_rob.benchmark_mcp_architecture() if exp.experiment_type in ("comparative_benchmark", "mcp_benchmark", "e2e_validation") else {}
            rob_eval = self.mcp_rob.run_robustness_stress_suite() if exp.experiment_type in ("comparative_benchmark", "robustness_stress", "e2e_validation") else {}

            observed_usage_summary = {
                "status": "paused_quota_limit" if quota_paused_hit else "completed",
                "total_duration_ms": round(sum(sum(v) for v in durations_by_cfg.values()), 2),
                "hosted_llm_tokens": (
                    sum(sum(llm_tokens_by_cfg[c]) for c in configs if c in LIVE_LLM_CONFIGURATIONS)
                    if has_live
                    else "not_applicable_offline"
                ),
                "api_request_count": (
                    sum(sum(api_reqs_by_cfg[c]) for c in configs if c in LIVE_LLM_CONFIGURATIONS)
                    if has_live
                    else 0
                ),
                "retry_count": (
                    sum(sum(retries_by_cfg[c]) for c in configs if c in LIVE_LLM_CONFIGURATIONS)
                    if has_live
                    else 0
                ),
                "hosted_cost_usd": "unknown_unverified" if has_live else "0.00_offline",
            }
            updated_sys_cfg = json.loads(json.dumps(sys_cfg))
            if isinstance(updated_sys_cfg.get("reproducibility_manifest"), dict):
                updated_sys_cfg["reproducibility_manifest"]["observed_usage"] = observed_usage_summary
            exp.system_configuration = updated_sys_cfg

            full_summary = {
                "datasets_evaluated": [d.id for d in datasets],
                "evaluation_mode": sys_cfg.get("evaluation_mode", "fixed_corpus"),
                "execution_profile": exec_profile,
                "total_gap_instances": total_samples_gaps,
                "repetitions": exp.repetitions,
                "random_seed": seed_val,
                "enforce_global_canonical_cap": sys_cfg.get("enforce_global_canonical_cap", True),
                "reproducibility_manifest": updated_sys_cfg.get("reproducibility_manifest"),
                "configurations": summary_table,
                "paired_comparisons_vs_full": stat_comparisons,
                "calibration_bins_full": cal_bins_full,
                "case_comparisons": case_comparisons,
                "quota_status": self.quota.get_status(experiment_id=exp.id) if has_live else None,
                "mcp_evaluation": mcp_eval,
                "robustness_evaluation": rob_eval,
            }

            md_report = self._render_comparison_markdown(exp, full_summary)
            self.repo.save_comparison_report({
                "experiment_id": exp.id,
                "report_title": f"Phase 9 Evaluation Summary: {exp.name}",
                "statistical_summary": full_summary,
                "markdown_content": md_report,
                "limitations": exp.known_limitations or [],
            })

            exp.status = "paused_quota_limit" if quota_paused_hit else "completed"
            exp.current_stage = "paused_quota_limit" if quota_paused_hit else "completed"
            self.db.commit()
            self.db.refresh(exp)
            return exp

        except Exception as exc:
            exp.status = "failed"
            exp.current_stage = "failed"
            exp.error_message = str(exc)
            self.db.commit()
            raise

    def _is_cancelled(self, experiment_id: str) -> bool:
        status = self.db.execute(
            select(Experiment.status).where(Experiment.id == experiment_id)
        ).scalar_one_or_none()
        return status == "cancelled"

    def resume_experiment(self, experiment_id: str, transient_api_key: Optional[str] = None) -> Experiment:
        """Safely resumes a paused or partially completed experiment preserving completed cases."""
        exp = self.repo.get_experiment(experiment_id)
        if not exp:
            raise ValueError(f"Experiment '{experiment_id}' not found.")
        if exp.status == "cancelled":
            raise ValueError("Cannot resume a cancelled experiment.")
        return self.run_experiment(experiment_id, transient_api_key=transient_api_key)

    def cancel_experiment(self, experiment_id: str) -> Experiment:
        exp = self.repo.get_experiment(experiment_id)
        if not exp:
            raise ValueError(f"Experiment '{experiment_id}' not found.")
        exp.status = "cancelled"
        exp.current_stage = "cancelled_by_user"
        self.db.commit()
        self.db.refresh(exp)
        return exp

    def compute_human_evaluation_summary(self, experiment_id: Optional[str] = None) -> Dict[str, Any]:
        """Aggregates ONLY genuinely submitted HumanEvaluationRecords & computes inter-rater Kappa."""
        records = self.repo.list_human_evaluations(experiment_id=experiment_id)
        if not records:
            return {
                "status": "pending_human_annotation",
                "submissions_count": 0,
                "reviewers": [],
                "cohens_kappa": None,
                "fleiss_kappa": None,
                "mean_scores_by_config": {},
                "note": "No genuine human evaluation submissions recorded yet; scores never fabricated.",
            }

        by_cfg: Dict[str, List[float]] = {}
        by_rev: Dict[str, Dict[str, int]] = {}
        for r in records:
            by_cfg.setdefault(r.configuration_label, []).append(r.overall_mean)
            rev_map = by_rev.setdefault(r.reviewer_id, {})
            for dim, val in (r.scores or {}).items():
                rev_map[f"{r.configuration_label}:{dim}"] = int(val)

        mean_cfg = {k: round(float(np.mean(v)), 3) for k, v in by_cfg.items()}
        reviewers = sorted(by_rev.keys())
        kappa = None
        if len(reviewers) >= 2:
            r1, r2 = reviewers[0], reviewers[1]
            shared = sorted(set(by_rev[r1].keys()) & set(by_rev[r2].keys()))
            if shared:
                kappa = self.metrics.cohens_kappa(
                    [by_rev[r1][k] for k in shared],
                    [by_rev[r2][k] for k in shared],
                )

        # Fleiss kappa over 1..5 bins if >= 2 reviewers cover identical items
        fleiss = None
        if len(reviewers) >= 2:
            all_keys = sorted(set.intersection(*(set(by_rev[rv].keys()) for rv in reviewers))) if all(by_rev[rv] for rv in reviewers) else []
            if all_keys:
                matrix = []
                for k in all_keys:
                    counts = [0, 0, 0, 0, 0]
                    for rv in reviewers:
                        v = max(1, min(5, int(by_rev[rv][k])))
                        counts[v - 1] += 1
                    matrix.append(counts)
                fleiss = self.metrics.fleiss_kappa(matrix)

        return {
            "status": "annotated",
            "submissions_count": len(records),
            "reviewers": reviewers,
            "cohens_kappa": kappa,
            "fleiss_kappa": fleiss,
            "mean_scores_by_config": mean_cfg,
        }

    def export_experiment_results(self, experiment_id: str, export_format: str = "json") -> Dict[str, Any]:
        exp = self.repo.get_experiment(experiment_id)
        if not exp:
            raise ValueError(f"Experiment '{experiment_id}' not found.")
        fmt = export_format.lower().strip()
        rep = exp.comparison_reports[-1] if exp.comparison_reports else None
        summary = rep.statistical_summary if rep else {}

        if fmt == "json":
            cfg_display = {}
            for cfg, st in (summary.get("configurations") or {}).items():
                cfg_display[cfg] = {
                    "configuration_id": cfg,
                    "display_name": get_config_display_name(cfg),
                    "metrics": [
                        {
                            "metric_id": mk,
                            "display_name": METRIC_REGISTRY_MAP[mk]["displayName"] if mk in METRIC_REGISTRY_MAP else mk,
                            "value": st[mk].get("mean") if isinstance(st.get(mk), dict) else st.get(mk),
                        }
                        for mk in (
                            "false_gap_rate", "gap_accuracy", "gap_macro_f1", "genuine_gap_recall",
                            "counterevidence_recall", "citation_validity", "passage_validity",
                            "evidence_grounding_rate", "citation_precision", "brier_score", "ece",
                        )
                        if mk in st
                    ],
                }
            content = json.dumps({
                "experiment": exp.name,
                "id": exp.id,
                "summary": summary,
                "configuration_labels": {c: get_config_display_name(c) for c in (summary.get("configurations") or {})},
                "human_readable_metrics": cfg_display,
            }, indent=2).encode("utf-8")
            return {"filename": f"phase9_{exp.id[:8]}.json", "media_type": "application/json", "bytes": content}
        if fmt == "csv":
            out = io.StringIO()
            w = csv.writer(out)
            w.writerow([
                "Configuration ID",
                "Configuration Display Name",
                "Research-Gap Classification Accuracy",
                "Macro-Averaged F1 Score",
                "False Research-Gap Rate (FGR)",
                "Genuine Opportunity Recall",
                "Counterevidence Recall",
                "Citation Validity Rate",
                "Passage Grounding Validity Rate",
                "Evidence Grounding Rate",
                "Citation Precision",
                "Execution Time (ms)",
                "LLM Token Consumption",
            ])
            for cfg, stats in (summary.get("configurations") or {}).items():
                w.writerow([
                    cfg,
                    get_config_display_name(cfg),
                    (stats.get("gap_accuracy") or {}).get("mean", ""),
                    (stats.get("gap_macro_f1") or {}).get("mean", ""),
                    (stats.get("false_gap_rate") or {}).get("mean", ""),
                    (stats.get("genuine_gap_recall") or {}).get("mean", ""),
                    (stats.get("counterevidence_recall") or {}).get("mean", ""),
                    (stats.get("citation_validity") or {}).get("mean", ""),
                    (stats.get("passage_validity") or {}).get("mean", ""),
                    (stats.get("evidence_grounding_rate") or {}).get("mean", ""),
                    (stats.get("citation_precision") or {}).get("mean", ""),
                    (stats.get("runtime_stats") or {}).get("mean", ""),
                    stats.get("total_llm_tokens", ""),
                ])
            return {"filename": f"phase9_{exp.id[:8]}.csv", "media_type": "text/csv", "bytes": out.getvalue().encode("utf-8")}
        if fmt == "markdown":
            md = rep.markdown_content if rep else f"# Experiment {exp.name}\nStatus: {exp.status}"
            return {"filename": f"phase9_{exp.id[:8]}.md", "media_type": "text/markdown", "bytes": md.encode("utf-8")}
        if fmt == "pdf":
            import html as html_lib
            md = rep.markdown_content if rep else f"<h1>Experiment {exp.name}</h1><p>Status: {exp.status}</p>"
            html_str = (
                "<html><body style='font-family:Georgia,serif;font-size:10.5pt;line-height:1.45;'>"
                f"<pre style='white-space:pre-wrap;font-family:Georgia,serif;'>{html_lib.escape(md)}</pre></body></html>"
            )
            mediabox = pymupdf.paper_rect("a4")
            where = mediabox + (40, 40, -40, -40)
            buf = BytesIO()
            w = pymupdf.DocumentWriter(buf)
            pymupdf.Story(html=html_str).write(w, lambda rn, filled: (mediabox, where, None))
            w.close()
            return {"filename": f"phase9_{exp.id[:8]}.pdf", "media_type": "application/pdf", "bytes": buf.getvalue()}
        raise ValueError(f"Unsupported format '{export_format}'. Supported: json, csv, markdown, pdf.")

    def _metric_scope(self, metric_name: str) -> str:
        if "counterevidence" in metric_name:
            return "phase5"
        if "claim" in metric_name:
            return "phase6"
        if "gap" in metric_name or "ndcg" in metric_name:
            return "phase7"
        if "grounding" in metric_name or "citation" in metric_name or "unsupported" in metric_name:
            return "phase8"
        if metric_name in ("brier_score", "ece"):
            return "calibration"
        return "end_to_end"

    def _render_comparison_markdown(self, exp: Experiment, summary: Dict[str, Any]) -> str:
        lines = [
            f"# Phase 9 Experimental Evaluation: {exp.name}",
            f"- **Experiment ID:** `{exp.id}` | **Type:** `{exp.experiment_type}` | **RQ:** `{exp.research_question}`",
            f"- **Datasets:** `{', '.join(summary['datasets_evaluated'])}` (`{summary['total_gap_instances']}` annotated gap instances across `{summary['repetitions']}` repetition(s), `random_seed={summary.get('random_seed')}`, `enforce_global_canonical_cap={summary.get('enforce_global_canonical_cap')}`)",
            "",
            "## Configuration Comparison Table",
            "| Configuration (`id`) | Research-Gap Classification Accuracy | Macro-Averaged F1 Score | False Research-Gap Rate (FGR) | Counterevidence Recall | Genuine Opportunity Recall | Citation Validity Rate | Evidence Grounding Rate | Execution Time (ms) | LLM Token Consumption |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
        for cfg, st in summary["configurations"].items():
            lines.append(
                f"| {get_config_display_name(cfg)} (`{cfg}`) | {(st.get('gap_accuracy') or {}).get('mean', 'Not available')} | "
                f"{(st.get('gap_macro_f1') or {}).get('mean', 'Not available')} | "
                f"{(st.get('false_gap_rate') or {}).get('mean', 'Not available')} | "
                f"{(st.get('counterevidence_recall') or {}).get('mean', 'Not available')} | "
                f"{(st.get('genuine_gap_recall') or {}).get('mean', 'Not available')} | "
                f"{(st.get('citation_validity') or {}).get('mean', 'Not available')} | "
                f"{(st.get('evidence_grounding_rate') or {}).get('mean', 'Not available')} | "
                f"{(st.get('runtime_stats') or {}).get('mean', 'Not available')} | {st.get('total_llm_tokens') or 'Not applicable (offline)'} |"
            )
        if summary.get("mcp_evaluation"):
            me = summary["mcp_evaluation"]
            lines.extend([
                "",
                "## MCP Orchestration Overhead",
                f"- Tools Registered: `{me.get('registered_tools_count')}` | Direct Call Mean: `{me.get('direct_mean_ms')} ms` | MCP Dispatch Mean: `{me.get('mcp_mean_ms')} ms` | MCP Orchestration Overhead: `{me.get('mcp_serialization_overhead_ms')} ms` | Structured Error Recovery: `{me.get('structured_error_recovery_ok')}`",
            ])
        if summary.get("robustness_evaluation"):
            re = summary["robustness_evaluation"]
            lines.extend([
                "",
                "## Robustness Stress Summary",
                f"- Stress Scenarios Passed: `{re.get('passed_count')}/{re.get('total_stress_scenarios')}` (Robustness Test Pass Rate: `{re.get('robustness_pass_rate')}`)",
            ])

        lines.extend([
            "",
            "## Evaluation Metric Glossary",
            "| Metric Name (`metric_id`) | Abbr. | Formula | Preferred | Key Limitation |",
            "|---|---|---|---|---|",
        ])
        for md_item in METRIC_DEFINITIONS[:14]:
            lim0 = (md_item.get("limitations") or ["Subject to evaluated corpus scope."])[0]
            lines.append(
                f"| {md_item['displayName']} (`{md_item['id']}`) | {md_item['abbreviation']} | "
                f"`{md_item['formula']}` | {md_item['preferredDirection']} | {lim0} |"
            )
        return "\n".join(lines)
