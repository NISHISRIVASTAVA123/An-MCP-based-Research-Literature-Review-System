"""Phase 9 Experiment Metric Detail, Comparison & Deterministic Interpretation Service.

Extracts persisted metric values, baseline/ablation deltas, domain-wise
breakdowns, confusion/numerator/denominator breakdowns, statistical tests, and
scientifically bounded interpretations from existing Phase 9 records without
re-running experiments or fabricating missing telemetry.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from backend.app.models.evaluation import Experiment, ExperimentRun, EvaluationResult
from backend.app.services.persistence.evaluation_repository import EvaluationRepository
from backend.app.services.evaluation.metric_registry import (
    CONFIGURATION_METADATA,
    METRIC_DEFINITIONS,
    METRIC_REGISTRY_MAP,
    METRIC_SLUG_MAP,
    METRIC_ALIAS_MAP,
    get_config_display_name,
    resolve_metric_definition,
)

POSITIVE_GAP_CLASSES = {"strong_research_opportunity", "promising_requires_further_investigation"}

CANONICAL_GAP_CLASSES = (
    "strong_research_opportunity",
    "promising_requires_further_investigation",
    "partially_addressed_research_gap",
    "already_addressed_or_substantially_resolved",
    "insufficiently_supported_research_gap",
    "inconclusive_due_to_insufficient_coverage",
)


def _is_baseline_cfg(cfg_name: str) -> bool:
    return cfg_name.startswith("baseline_") or cfg_name.startswith("live_llm_")


def _is_ablation_cfg(cfg_name: str) -> bool:
    return cfg_name.startswith("ablation_")


def _safe_deltas(
    selected_val: Optional[float],
    comp_val: Optional[float],
    value_type: str,
) -> Dict[str, Optional[float]]:
    if selected_val is None or comp_val is None:
        return {"absolute_diff": None, "percentage_point_diff": None, "relative_change_pct": None}
    abs_diff = round(float(selected_val) - float(comp_val), 4)
    pp_diff = round(abs_diff * 100.0, 2) if value_type == "percentage" else None
    rel_pct: Optional[float] = None
    if abs(float(comp_val)) > 1e-12:
        rel_pct = round(((float(selected_val) - float(comp_val)) / abs(float(comp_val))) * 100.0, 2)
    return {
        "absolute_diff": abs_diff,
        "percentage_point_diff": pp_diff,
        "relative_change_pct": rel_pct,
    }


class MetricDetailService:
    """Stateless query and deterministic explanation engine for Phase 9 metrics."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = EvaluationRepository(db)

    def get_definitions_catalog(self) -> Dict[str, Any]:
        categories: List[str] = []
        for m in METRIC_DEFINITIONS:
            if m["category"] not in categories:
                categories.append(m["category"])
        return {
            "metrics": METRIC_DEFINITIONS,
            "by_id": METRIC_REGISTRY_MAP,
            "aliases": METRIC_ALIAS_MAP,
            "slugs": METRIC_SLUG_MAP,
            "categories": categories,
            "configurations": CONFIGURATION_METADATA,
            "positive_gap_classes": sorted(POSITIVE_GAP_CLASSES),
            "canonical_gap_classes": list(CANONICAL_GAP_CLASSES),
        }

    def get_experiment_metric_detail(
        self,
        experiment_id: str,
        metric_id_or_slug: str,
        config_name: Optional[str] = None,
        run_id: Optional[str] = None,
        domain: Optional[str] = None,
    ) -> Dict[str, Any]:
        exp = self.repo.get_experiment(experiment_id)
        if not exp:
            raise ValueError(f"Experiment '{experiment_id}' not found.")

        defn = resolve_metric_definition(metric_id_or_slug)
        if not defn:
            raise ValueError(f"Metric '{metric_id_or_slug}' is not registered in Phase 9 METRIC_REGISTRY.")
        metric_id = defn["id"]

        runs: List[ExperimentRun] = list(exp.runs or [])
        results: List[EvaluationResult] = list(exp.results or [])
        latest_report = exp.comparison_reports[-1] if exp.comparison_reports else None
        summary: Dict[str, Any] = (latest_report.statistical_summary if latest_report else None) or {}
        cfg_map: Dict[str, Any] = summary.get("configurations") or {}

        selected_run: Optional[ExperimentRun] = None
        if run_id:
            selected_run = next((r for r in runs if r.id == run_id), None)
            if not selected_run:
                raise ValueError(f"ExperimentRun '{run_id}' not found in experiment '{experiment_id}'.")

        available_configs = list(cfg_map.keys())
        if not available_configs and runs:
            available_configs = list(dict.fromkeys(r.configuration_name for r in runs))

        selected_config = config_name or (selected_run.configuration_name if selected_run else None)
        if not selected_config or (available_configs and selected_config not in available_configs):
            selected_config = "full_framework" if "full_framework" in available_configs else (available_configs[0] if available_configs else "full_framework")

        # Human eval loaded from SQLite only when relevant (zero side effects)
        human_summary: Optional[Dict[str, Any]] = None
        if metric_id in ("cohens_kappa", "fleiss_kappa", "human_rubric_score"):
            from backend.app.services.evaluation.experiment_runner import ExperimentRunner
            human_summary = ExperimentRunner(self.db).compute_human_evaluation_summary(experiment_id=experiment_id)

        # Build dataset ID -> Domain map from persisted datasets
        ds_domain_map: Dict[str, str] = {}
        for ds in self.repo.list_datasets():
            ds_domain_map[ds.id] = ds.domain

        # Resolve per-config scalar/stat measurements
        per_config_values: Dict[str, Dict[str, Any]] = {}
        for cname in available_configs:
            per_config_values[cname] = self._extract_config_measurement(
                metric_id=metric_id,
                cfg_name=cname,
                cfg_stats=cfg_map.get(cname) or {},
                summary=summary,
                runs=[r for r in runs if r.configuration_name == cname],
                eval_rows=[er for er in results if er.configuration_name == cname],
                human_summary=human_summary,
                ds_domain_map=ds_domain_map,
                domain_filter=domain,
            )

        selected_measurement = per_config_values.get(selected_config) or self._extract_config_measurement(
            metric_id=metric_id,
            cfg_name=selected_config,
            cfg_stats=cfg_map.get(selected_config) or {},
            summary=summary,
            runs=[selected_run] if selected_run else [],
            eval_rows=[er for er in results if er.configuration_name == selected_config],
            human_summary=human_summary,
            ds_domain_map=ds_domain_map,
            domain_filter=domain,
        )

        # If a specific single run was selected, prefer run-level value for run-scoped metrics cleanly
        if selected_run is not None:
            run_obs = self._extract_run_specific_override(metric_id, selected_run, ds_domain_map, domain)
            if run_obs is not None:
                selected_measurement = {**selected_measurement, **run_obs, "aggregation_method": f"Single run #{selected_run.run_number}"}

        # Numerator/denominator & confusion matrix ONLY from actual persisted case_comparisons
        breakdown = self._extract_verified_breakdown(
            metric_id=metric_id,
            selected_config=selected_config,
            summary=summary,
            selected_measurement=selected_measurement,
            human_summary=human_summary,
        )

        # Baseline & Ablation comparisons against selected configuration
        pref = defn["preferredDirection"]
        val_type = defn["valueType"]
        sel_val = selected_measurement.get("value")

        baseline_comparisons: List[Dict[str, Any]] = []
        ablation_comparisons: List[Dict[str, Any]] = []
        all_config_comparisons: List[Dict[str, Any]] = []

        ordered_cfgs = ["full_framework"] if "full_framework" in available_configs else []
        ordered_cfgs.extend(c for c in available_configs if c != "full_framework")

        for cname in ordered_cfgs:
            c_meas = per_config_values.get(cname, {})
            c_val = c_meas.get("value")
            # Delta of (full_or_selected vs comparator) when comparing against full_framework,
            # or comparator vs selected consistently labelled as (selected - comparator)
            deltas = _safe_deltas(sel_val, c_val, val_type)
            cmeta = CONFIGURATION_METADATA.get(cname, {})
            row = {
                "configuration_id": cname,
                "display_name": get_config_display_name(cname),
                "category": cmeta.get("category", "Configuration"),
                "is_live_llm": bool(cmeta.get("is_live_llm", False)),
                "component_removed": cmeta.get("component_removed"),
                "value": c_val,
                "ci95_low": c_meas.get("ci95_low"),
                "ci95_high": c_meas.get("ci95_high"),
                "sample_size": c_meas.get("sample_size"),
                "is_available": bool(c_meas.get("is_available", False)),
                "unavailable_reason": c_meas.get("unavailable_reason"),
                "is_selected": cname == selected_config,
                **deltas,
            }
            all_config_comparisons.append(row)
            if _is_baseline_cfg(cname):
                baseline_comparisons.append(row)
            elif _is_ablation_cfg(cname):
                ablation_comparisons.append(row)

        # Domain-wise breakdown from ExperimentRun.raw_outputs
        domain_breakdown = self._extract_domain_breakdown(
            metric_id=metric_id,
            runs=[selected_run] if selected_run else [r for r in runs if r.configuration_name == selected_config],
            ds_domain_map=ds_domain_map,
        )

        # Statistical reliability tied specifically to the experiment's paired tests
        stat_reliability = self._extract_statistical_reliability(
            metric_id=metric_id,
            selected_config=selected_config,
            summary=summary,
            exp=exp,
        )

        # Related metric definitions (summary form)
        related_metrics = [
            {
                "id": rm["id"],
                "slug": rm["slug"],
                "displayName": rm["displayName"],
                "abbreviation": rm["abbreviation"],
                "category": rm["category"],
                "preferredDirection": rm["preferredDirection"],
            }
            for rid in defn.get("relatedMetricIds", [])
            for rm in [METRIC_REGISTRY_MAP.get(rid)]
            if rm is not None
        ]

        # Deterministic context-aware interpretation
        interpretation = self._build_deterministic_interpretation(
            defn=defn,
            exp=exp,
            summary=summary,
            selected_config=selected_config,
            selected_measurement=selected_measurement,
            breakdown=breakdown,
            baseline_comparisons=baseline_comparisons,
            ablation_comparisons=ablation_comparisons,
            stat_reliability=stat_reliability,
        )

        ds_eval_ids = summary.get("datasets_evaluated") or ([exp.dataset_id] if exp.dataset_id else [])
        ds_domains = sorted({ds_domain_map.get(did, did) for did in ds_eval_ids if did})

        return {
            "definition": defn,
            "context": {
                "experiment_id": exp.id,
                "experiment_name": exp.name,
                "experiment_type": exp.experiment_type,
                "experiment_status": exp.status,
                "research_question": exp.research_question,
                "random_seed": exp.random_seed,
                "repetitions": exp.repetitions,
                "execution_profile": (exp.system_configuration or {}).get("execution_profile", "custom"),
                "evaluation_mode": summary.get("evaluation_mode", "fixed_corpus"),
                "total_gap_instances": summary.get("total_gap_instances", 0),
                "datasets_evaluated": ds_eval_ids,
                "domains_evaluated": ds_domains,
                "domain_filter": domain,
                "selected_configuration": selected_config,
                "selected_configuration_meta": CONFIGURATION_METADATA.get(
                    selected_config,
                    {"id": selected_config, "display_name": get_config_display_name(selected_config), "category": "Configuration"},
                ),
                "available_configurations": [
                    {
                        "id": c,
                        "display_name": get_config_display_name(c),
                        "category": CONFIGURATION_METADATA.get(c, {}).get("category", "Configuration"),
                    }
                    for c in available_configs
                ],
                "selected_run_id": selected_run.id if selected_run else None,
                "selected_run_number": selected_run.run_number if selected_run else None,
                "runs": [
                    {
                        "id": r.id,
                        "run_number": r.run_number,
                        "configuration_name": r.configuration_name,
                        "display_name": get_config_display_name(r.configuration_name),
                        "status": r.status,
                    }
                    for r in runs
                ],
                "is_aggregated": selected_run is None,
                "result_timestamp": (
                    latest_report.generated_at.isoformat() if latest_report and latest_report.generated_at
                    else (exp.updated_at.isoformat() if exp.updated_at else None)
                ),
            },
            "observed": selected_measurement,
            "breakdown": breakdown,
            "comparisons": {
                "all_configurations": all_config_comparisons,
                "baselines": baseline_comparisons,
                "ablations": ablation_comparisons,
            },
            "domain_breakdown": domain_breakdown,
            "statistical_reliability": stat_reliability,
            "interpretation": interpretation,
            "related_metrics": related_metrics,
        }

    # ------------------------------------------------------------------
    # Extraction Helpers (Never fabricate missing values)
    # ------------------------------------------------------------------

    def _extract_config_measurement(
        self,
        *,
        metric_id: str,
        cfg_name: str,
        cfg_stats: Dict[str, Any],
        summary: Dict[str, Any],
        runs: List[ExperimentRun],
        eval_rows: List[EvaluationResult],
        human_summary: Optional[Dict[str, Any]],
        ds_domain_map: Dict[str, str],
        domain_filter: Optional[str],
    ) -> Dict[str, Any]:
        # Optional domain filter looks strictly into persisted raw_outputs
        if domain_filter and runs:
            dom_vals: List[float] = []
            for r in runs:
                for ds_id, mdict in (r.raw_outputs or {}).items():
                    if ds_domain_map.get(ds_id) == domain_filter and isinstance(mdict, dict):
                        val = mdict.get(metric_id)
                        if val is not None:
                            dom_vals.append(float(val))
            if dom_vals:
                mean_v = round(sum(dom_vals) / len(dom_vals), 4)
                return {
                    "value": mean_v,
                    "std": None,
                    "median": None,
                    "min": min(dom_vals),
                    "max": max(dom_vals),
                    "ci95_low": None,
                    "ci95_high": None,
                    "sample_size": len(dom_vals),
                    "aggregation_method": f"Domain-filtered mean ({domain_filter}, {len(dom_vals)} dataset run(s))",
                    "is_available": True,
                    "unavailable_reason": None,
                }

        # 1. Descriptive-stats object directly inside summary.configurations[cfg][metric_id]
        stat_obj = cfg_stats.get(metric_id)
        if isinstance(stat_obj, dict) and "mean" in stat_obj:
            mean_v = stat_obj.get("mean")
            return {
                "value": mean_v,
                "median": stat_obj.get("median"),
                "std": stat_obj.get("std"),
                "min": stat_obj.get("min"),
                "max": stat_obj.get("max"),
                "ci95_low": stat_obj.get("ci95_low") if stat_obj.get("n", 0) >= 2 else None,
                "ci95_high": stat_obj.get("ci95_high") if stat_obj.get("n", 0) >= 2 else None,
                "sample_size": stat_obj.get("n", 0),
                "aggregation_method": f"Mean across {stat_obj.get('n', 0)} dataset run(s)",
                "is_available": mean_v is not None,
                "unavailable_reason": None if mean_v is not None else "Not computable on evaluated corpus subset.",
            }

        # 2. Execution time -> runtime_stats
        if metric_id == "execution_duration_ms":
            rt = cfg_stats.get("runtime_stats")
            if isinstance(rt, dict) and rt.get("mean") is not None:
                return {
                    "value": rt.get("mean"),
                    "median": rt.get("median"),
                    "std": rt.get("std"),
                    "min": rt.get("min"),
                    "max": rt.get("max"),
                    "ci95_low": rt.get("ci95_low") if rt.get("n", 0) >= 2 else None,
                    "ci95_high": rt.get("ci95_high") if rt.get("n", 0) >= 2 else None,
                    "sample_size": rt.get("n", len(runs)),
                    "aggregation_method": f"Mean wall-clock latency across {rt.get('n', len(runs))} repetition(s)",
                    "is_available": True,
                    "unavailable_reason": None,
                }
            if runs:
                durs = [r.duration_ms for r in runs if r.duration_ms is not None]
                return {
                    "value": round(sum(durs) / len(durs), 2) if durs else None,
                    "sample_size": len(durs),
                    "aggregation_method": "Mean ExperimentRun duration",
                    "is_available": bool(durs),
                    "unavailable_reason": None if durs else "No completed runs recorded.",
                }

        # 3. Run-level resource / token / cost keys
        field_map = {
            "memory_mb_delta": ("mean_memory_mb", "Mean RSS memory change across dataset runs", "MB"),
            "db_query_count": ("mean_db_queries", "Mean SQL queries per repetition", "queries"),
            "payload_token_estimate": ("mean_payload_tokens", "Mean heuristic char/4 token count", "tokens"),
            "llm_tokens_used": ("total_llm_tokens", "Total provider-reported tokens across runs", "tokens"),
            "classification_consistency": ("classification_consistency", "Exact verdict match rate across repetitions", "rate"),
        }
        if metric_id in field_map:
            key, agg_lbl, _ = field_map[metric_id]
            val = cfg_stats.get(key)
            if val is not None:
                return {
                    "value": val,
                    "sample_size": len(runs) or summary.get("repetitions", 1),
                    "aggregation_method": agg_lbl,
                    "is_available": True,
                    "unavailable_reason": None,
                }
            reason = (
                "Requires repetitions >= 2 to compute run-to-run consistency."
                if metric_id == "classification_consistency"
                else (
                    "No external LLM API invoked in deterministic configuration."
                    if metric_id == "llm_tokens_used" and not cfg_stats.get("is_live_llm")
                    else "Measurement not recorded for this configuration."
                )
            )
            return {"value": None, "sample_size": len(runs), "aggregation_method": agg_lbl, "is_available": False, "unavailable_reason": reason}

        if metric_id == "hosted_llm_cost_usd":
            cost_val = cfg_stats.get("cost_usd")
            is_live = bool(cfg_stats.get("is_live_llm", False))
            return {
                "value": cost_val,
                "sample_size": len(runs),
                "aggregation_method": "Verified USD spend (if telemetry returned)",
                "is_available": cost_val is not None,
                "unavailable_reason": (
                    cfg_stats.get("cost_note")
                    or ("Actual provider cost unverified under free-tier policy; never fabricated." if is_live else "Offline deterministic engine used; no external LLM API invoked.")
                ),
            }

        # 4. Statistical comparison metrics (paired_comparisons_vs_full)
        paired = summary.get("paired_comparisons_vs_full") or {}
        if metric_id in ("p_value", "adjusted_p_value", "cohens_d"):
            # If user is viewing a baseline/ablation, pull that comparator's paired test vs Full Framework
            target_cfg = cfg_name if cfg_name != "full_framework" else (next(iter(paired.keys()), None))
            cmp_obj = paired.get(target_cfg) if target_cfg else None
            if cmp_obj:
                if metric_id == "p_value":
                    p_val = (cmp_obj.get("mcnemar") or {}).get("p_value")
                    return {
                        "value": p_val,
                        "sample_size": (cmp_obj.get("mcnemar") or {}).get("n", 0),
                        "aggregation_method": f"Exact two-sided binomial McNemar test (Full Framework vs {get_config_display_name(target_cfg)})",
                        "is_available": p_val is not None,
                        "unavailable_reason": None if p_val is not None else "No discordant pairs or empty sample.",
                        "comparator_config": target_cfg,
                    }
                if metric_id == "adjusted_p_value":
                    ap_val = (cmp_obj.get("mcnemar") or {}).get("p_value_bonferroni")
                    return {
                        "value": ap_val,
                        "sample_size": (cmp_obj.get("mcnemar") or {}).get("n", 0),
                        "aggregation_method": f"Bonferroni-adjusted McNemar across {len(paired)} comparator(s)",
                        "is_available": ap_val is not None,
                        "unavailable_reason": None if ap_val is not None else "Adjustment not computed.",
                        "comparator_config": target_cfg,
                    }
                if metric_id == "cohens_d":
                    cd_val = cmp_obj.get("cohens_d_gap_accuracy")
                    return {
                        "value": cd_val,
                        "sample_size": (cmp_obj.get("paired_permutation") or {}).get("n", 0),
                        "aggregation_method": f"Paired Cohen's d on accuracy (Full Framework minus {get_config_display_name(target_cfg)})",
                        "is_available": cd_val is not None,
                        "unavailable_reason": "Requires >= 2 dataset observations with non-zero difference variance." if cd_val is None else None,
                        "comparator_config": target_cfg,
                    }
            return {"value": None, "sample_size": 0, "aggregation_method": "Paired test vs Full Framework", "is_available": False, "unavailable_reason": "No comparator configurations available in this experiment."}

        if metric_id == "bootstrap_ci":
            acc_stat = cfg_stats.get("gap_accuracy") or {}
            if acc_stat.get("ci95_low") is not None and acc_stat.get("ci95_high") is not None:
                return {
                    "value": acc_stat.get("mean"),
                    "ci95_low": acc_stat.get("ci95_low"),
                    "ci95_high": acc_stat.get("ci95_high"),
                    "sample_size": acc_stat.get("n", 0),
                    "aggregation_method": "500-resample percentile bootstrap on Research-Gap Classification Accuracy",
                    "is_available": True,
                    "unavailable_reason": None,
                }
            return {"value": None, "sample_size": 0, "aggregation_method": "500-resample bootstrap", "is_available": False, "unavailable_reason": "Insufficient paired samples for bootstrap interval."}

        # 5. MCP & Robustness Suite (stored in top-level summary)
        if metric_id == "mcp_overhead":
            me = summary.get("mcp_evaluation") or {}
            val = me.get("mcp_serialization_overhead_ms")
            return {
                "value": val,
                "sample_size": me.get("iterations", 0),
                "aggregation_method": "Mean difference (MCP latency - Direct call latency) over 10 paired iterations",
                "is_available": val is not None,
                "unavailable_reason": None if val is not None else "Run an MCP Benchmark or Stress Audit to populate MCP overhead telemetry.",
            }

        if metric_id == "robustness_pass_rate":
            re_obj = summary.get("robustness_evaluation") or {}
            val = re_obj.get("robustness_pass_rate")
            return {
                "value": val,
                "sample_size": re_obj.get("total_stress_scenarios", 0),
                "aggregation_method": "Fraction of fail-closed stress scenarios passed",
                "is_available": val is not None,
                "unavailable_reason": None if val is not None else "Run Comparative Benchmark or Robustness Stress Suite to populate scenario results.",
            }

        # 6. Human Evaluation metrics
        if metric_id in ("cohens_kappa", "fleiss_kappa", "human_rubric_score"):
            hs = (human_summary or {}).get("summary") or {}
            subs = hs.get("submissions_count", 0)
            if metric_id == "cohens_kappa":
                val = hs.get("cohens_kappa")
                return {
                    "value": val,
                    "sample_size": subs,
                    "aggregation_method": "Pairwise Cohen's kappa between first 2 blinded reviewers",
                    "is_available": val is not None,
                    "unavailable_reason": None if val is not None else "Awaiting >= 2 independent human reviewers scoring shared blinded items (never fabricated).",
                }
            if metric_id == "fleiss_kappa":
                val = hs.get("fleiss_kappa")
                return {
                    "value": val,
                    "sample_size": subs,
                    "aggregation_method": "Multi-rater Fleiss' kappa across 1–5 rating bins",
                    "is_available": val is not None,
                    "unavailable_reason": None if val is not None else "Awaiting >= 2 independent reviewers scoring identical blinded dimensions.",
                }
            mean_scores = hs.get("mean_scores_by_config") or {}
            mean_val = None
            if mean_scores:
                vals_h = list(mean_scores.values())
                mean_val = round(sum(vals_h) / len(vals_h), 3)
            return {
                "value": mean_val,
                "sample_size": subs,
                "aggregation_method": "Mean blinded 10-dimension Likert score (1–5)",
                "is_available": mean_val is not None,
                "unavailable_reason": None if mean_val is not None else "Awaiting genuine human reviewer submissions (pending_human_annotation).",
            }

        # 7. Fallback directly to persisted EvaluationResult rows (e.g. partial or historical experiments)
        matching_rows = [er for er in eval_rows if er.metric_name == metric_id and er.metric_value is not None]
        if matching_rows:
            vals = [float(er.metric_value) for er in matching_rows if er.metric_value is not None]
            return {
                "value": round(sum(vals) / len(vals), 4),
                "sample_size": sum(er.sample_size for er in matching_rows),
                "aggregation_method": f"Mean across {len(matching_rows)} persisted evaluation record(s)",
                "is_available": True,
                "unavailable_reason": None,
            }

        # MetricsService toolkit IR metrics (`precision_at_k`, `recall_at_k`, `mrr`, `f1_score`)
        if metric_id in ("precision_at_k", "recall_at_k", "mrr", "f1_score"):
            return {
                "value": None,
                "sample_size": 0,
                "aggregation_method": "Per-query ranked retrieval evaluation",
                "is_available": False,
                "unavailable_reason": (
                    "Available in MetricsService for top-K ranked retrieval benchmarks; fixed-corpus gap classification "
                    "experiments persist Counterevidence Recall/Precision and nDCG@K instead."
                ),
            }

        return {
            "value": None,
            "sample_size": 0,
            "aggregation_method": "Unavailable",
            "is_available": False,
            "unavailable_reason": "Metric was not recorded for the selected configuration or experiment.",
        }

    def _extract_run_specific_override(
        self,
        metric_id: str,
        run: ExperimentRun,
        ds_domain_map: Dict[str, str],
        domain_filter: Optional[str],
    ) -> Optional[Dict[str, Any]]:
        if metric_id == "execution_duration_ms":
            return {"value": run.duration_ms, "sample_size": 1, "is_available": True, "unavailable_reason": None}
        if metric_id == "memory_mb_delta":
            return {"value": run.memory_mb_delta, "sample_size": 1, "is_available": True, "unavailable_reason": None}
        if metric_id == "db_query_count":
            return {"value": run.db_query_count, "sample_size": 1, "is_available": True, "unavailable_reason": None}
        if metric_id == "payload_token_estimate":
            return {"value": run.payload_token_estimate, "sample_size": 1, "is_available": True, "unavailable_reason": None}
        if metric_id == "llm_tokens_used":
            return {
                "value": run.llm_tokens_used,
                "sample_size": 1,
                "is_available": run.llm_tokens_used is not None,
                "unavailable_reason": None if run.llm_tokens_used is not None else "No Live LLM tokens recorded for this run.",
            }
        # Per-dataset values stored in run.raw_outputs
        vals: List[float] = []
        for ds_id, mdict in (run.raw_outputs or {}).items():
            if domain_filter and ds_domain_map.get(ds_id) != domain_filter:
                continue
            if isinstance(mdict, dict) and mdict.get(metric_id) is not None:
                vals.append(float(mdict[metric_id]))
        if vals:
            return {
                "value": round(sum(vals) / len(vals), 4),
                "sample_size": len(vals),
                "is_available": True,
                "unavailable_reason": None,
            }
        return None

    def _extract_verified_breakdown(
        self,
        *,
        metric_id: str,
        selected_config: str,
        summary: Dict[str, Any],
        selected_measurement: Dict[str, Any],
        human_summary: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        cases: List[Dict[str, Any]] = summary.get("case_comparisons") or []
        out: Dict[str, Any] = {
            "numerator": None,
            "denominator": None,
            "numerator_label": None,
            "denominator_label": None,
            "confusion_matrix": None,
            "calibration_bins": None,
            "stress_scenarios": None,
            "mcp_details": None,
            "human_details": None,
        }

        if cases and metric_id in (
            "false_gap_rate", "gap_accuracy", "overall_planned_accuracy",
            "genuine_gap_recall", "genuine_gap_precision", "abstention_rate",
        ):
            y_true: List[str] = []
            y_pred: List[str] = []
            non_gap_total = 0
            fgr_fp = 0
            true_opp_total = 0
            pred_opp_total = 0
            opp_tp = 0
            abst_cnt = 0
            exact_matches = 0
            planned_cnt = len(cases)

            for cc in cases:
                ref = cc.get("reference_classification")
                vd = (cc.get("verdicts") or {}).get(selected_config) or {}
                pred = vd.get("predicted_classification") or vd.get("predicted")
                if not ref:
                    continue
                is_true_opp = ref in POSITIVE_GAP_CLASSES
                if pred:
                    y_true.append(ref)
                    y_pred.append(pred)
                    if pred == ref:
                        exact_matches += 1
                    is_pred_opp = pred in POSITIVE_GAP_CLASSES
                    if pred == "inconclusive_due_to_insufficient_coverage":
                        abst_cnt += 1
                    if not is_true_opp:
                        non_gap_total += 1
                        if is_pred_opp:
                            fgr_fp += 1
                    else:
                        true_opp_total += 1
                        if is_pred_opp:
                            opp_tp += 1
                    if is_pred_opp:
                        pred_opp_total += 1

            if metric_id == "false_gap_rate" and non_gap_total > 0:
                out.update({
                    "numerator": fgr_fp,
                    "denominator": non_gap_total,
                    "numerator_label": "False-positive strong/promising classifications",
                    "denominator_label": "Eligible reference non-gap cases",
                })
            elif metric_id == "gap_accuracy" and y_true:
                labels = sorted(set(y_true) | set(y_pred))
                matrix: Dict[str, Dict[str, int]] = {t: {p: 0 for p in labels} for t in labels}
                for t, p in zip(y_true, y_pred):
                    matrix[t][p] += 1
                out.update({
                    "numerator": exact_matches,
                    "denominator": len(y_true),
                    "numerator_label": "Exact classification matches",
                    "denominator_label": "Evaluated candidate gap cases",
                    "confusion_matrix": {"labels": labels, "matrix": matrix},
                })
            elif metric_id == "overall_planned_accuracy" and planned_cnt > 0:
                out.update({
                    "numerator": exact_matches,
                    "denominator": planned_cnt,
                    "numerator_label": "Correct completed cases",
                    "denominator_label": "Total planned benchmark cases",
                })
            elif metric_id == "genuine_gap_recall" and true_opp_total > 0:
                out.update({
                    "numerator": opp_tp,
                    "denominator": true_opp_total,
                    "numerator_label": "Genuine opportunities retained",
                    "denominator_label": "Total reference genuine opportunities",
                })
            elif metric_id == "genuine_gap_precision" and pred_opp_total > 0:
                out.update({
                    "numerator": opp_tp,
                    "denominator": pred_opp_total,
                    "numerator_label": "Correct predicted opportunities",
                    "denominator_label": "Total predicted positive opportunities",
                })
            elif metric_id == "abstention_rate" and y_pred:
                out.update({
                    "numerator": abst_cnt,
                    "denominator": len(y_pred),
                    "numerator_label": "Cases classified as Inconclusive",
                    "denominator_label": "Evaluated candidate gap cases",
                })

        if metric_id in ("ece", "brier_score") and selected_config == "full_framework":
            bins = summary.get("calibration_bins_full")
            if bins:
                out["calibration_bins"] = bins

        if metric_id == "robustness_pass_rate":
            rob = summary.get("robustness_evaluation")
            if rob:
                out["stress_scenarios"] = rob.get("scenarios") or []
                out["numerator"] = rob.get("passed_count")
                out["denominator"] = rob.get("total_stress_scenarios")
                out["numerator_label"] = "Passed adversarial stress scenarios"
                out["denominator_label"] = "Total stress scenarios tested"

        if metric_id == "mcp_overhead":
            me = summary.get("mcp_evaluation")
            if me:
                out["mcp_details"] = me

        if metric_id in ("cohens_kappa", "fleiss_kappa", "human_rubric_score") and human_summary:
            out["human_details"] = human_summary.get("summary")

        return out

    def _extract_domain_breakdown(
        self,
        *,
        metric_id: str,
        runs: List[ExperimentRun],
        ds_domain_map: Dict[str, str],
    ) -> List[Dict[str, Any]]:
        if not runs:
            return []
        by_ds: Dict[str, List[float]] = {}
        for r in runs:
            for ds_id, mdict in (r.raw_outputs or {}).items():
                if isinstance(mdict, dict) and mdict.get(metric_id) is not None:
                    by_ds.setdefault(ds_id, []).append(float(mdict[metric_id]))
        rows: List[Dict[str, Any]] = []
        for ds_id, vals in by_ds.items():
            rows.append({
                "dataset_id": ds_id,
                "domain": ds_domain_map.get(ds_id, ds_id),
                "mean_value": round(sum(vals) / len(vals), 4),
                "observations": len(vals),
            })
        return rows

    def _extract_statistical_reliability(
        self,
        *,
        metric_id: str,
        selected_config: str,
        summary: Dict[str, Any],
        exp: Experiment,
    ) -> Dict[str, Any]:
        paired = summary.get("paired_comparisons_vs_full") or {}
        if not paired:
            return {
                "available": False,
                "note": "No paired statistical comparison tests were computed for this experiment.",
                "comparisons": [],
                "significance_level": 0.05,
                "repetitions": exp.repetitions,
                "total_gap_instances": summary.get("total_gap_instances", 0),
                "applies_directly_to_metric": False,
            }

        applies_directly = metric_id in ("gap_accuracy", "p_value", "adjusted_p_value", "cohens_d", "bootstrap_ci")
        rows: List[Dict[str, Any]] = []
        for cmp_cfg, cmp_obj in paired.items():
            if selected_config != "full_framework" and cmp_cfg != selected_config:
                continue
            mcn = cmp_obj.get("mcnemar") or {}
            perm = cmp_obj.get("paired_permutation") or {}
            rows.append({
                "comparator_id": cmp_cfg,
                "comparator_name": get_config_display_name(cmp_cfg),
                "mcnemar_p_value": mcn.get("p_value"),
                "mcnemar_p_value_bonferroni": mcn.get("p_value_bonferroni"),
                "discordant_pairs": mcn.get("discordant_pairs"),
                "b_full_only_correct": mcn.get("b_full_only_correct"),
                "c_baseline_only_correct": mcn.get("c_baseline_only_correct"),
                "n_paired": mcn.get("n"),
                "low_power_warning": bool(mcn.get("low_power_warning", True)),
                "permutation_mean_diff": perm.get("mean_diff"),
                "permutation_p_value": perm.get("p_value"),
                "cohens_d": cmp_obj.get("cohens_d_gap_accuracy"),
            })

        return {
            "available": len(rows) > 0,
            "applies_directly_to_metric": applies_directly,
            "significance_level": 0.05,
            "repetitions": exp.repetitions,
            "total_gap_instances": summary.get("total_gap_instances", 0),
            "comparisons": rows,
            "note": (
                "Paired McNemar, permutation (1,000 resamples), and Cohen's d tests compare paired research-gap classification accuracy against Full Proposed Framework."
                if applies_directly
                else "Statistical comparison tests in this experiment specifically evaluate paired Research-Gap Classification Accuracy; they are shown here for experiment-level power context."
            ),
        }

    def _build_deterministic_interpretation(
        self,
        *,
        defn: Dict[str, Any],
        exp: Experiment,
        summary: Dict[str, Any],
        selected_config: str,
        selected_measurement: Dict[str, Any],
        breakdown: Dict[str, Any],
        baseline_comparisons: List[Dict[str, Any]],
        ablation_comparisons: List[Dict[str, Any]],
        stat_reliability: Dict[str, Any],
    ) -> Dict[str, Any]:
        mid = defn["id"]
        cfg_label = get_config_display_name(selected_config)
        val = selected_measurement.get("value")
        n_obs = selected_measurement.get("sample_size") or 0
        total_gaps = summary.get("total_gap_instances", 0)
        reps = exp.repetitions
        pref = defn["preferredDirection"]
        val_type = defn["valueType"]

        what_cannot: List[str] = [
            "Repeated runs across identical frozen corpora are not statistically independent discoveries; generalizability beyond the evaluated domains requires broader independent benchmarks.",
        ]
        what_can: List[str] = []

        if val is None or not selected_measurement.get("is_available", False):
            summary_txt = (
                f"No numeric observation is available for {defn['displayName']} under {cfg_label}. "
                f"Reason: {selected_measurement.get('unavailable_reason') or 'Not measured in this configuration.'}"
            )
            what_can.append("Unavailable status cleanly prevents fabricated values or misleading zero-filling.")
        else:
            if mid == "false_gap_rate":
                num, den = breakdown.get("numerator"), breakdown.get("denominator")
                ratio_note = f" ({num}/{den} eligible reference non-gap cases)" if num is not None and den else ""
                if val == 0.0:
                    summary_txt = (
                        f"{cfg_label} recorded False Research-Gap Rate = 0.00% (0.0000){ratio_note}. "
                        "No false-positive promotions into strong or promising research-opportunity tiers were "
                        "observed among the evaluated reference non-gap cases under the benchmark definition."
                    )
                    what_can.append(
                        f"Within the evaluated corpus{ratio_note}, {cfg_label} avoided falsely promoting already-addressed or unsupported hypotheses."
                    )
                else:
                    summary_txt = (
                        f"{cfg_label} recorded False Research-Gap Rate = {val * 100:.2f}% ({val:.4f}){ratio_note}, "
                        "indicating that a notable fraction of non-gap reference cases were promoted as valid research opportunities."
                    )
                    what_can.append(f"{cfg_label} promoted false-positive research gaps on {val * 100:.1f}% of evaluated negative cases.")
                what_cannot.extend([
                    "Does NOT prove that the framework never generates false research gaps or eliminates all hallucinations on unseen open-world literature.",
                    "A low FGR must be read alongside Genuine Opportunity Recall to ensure true opportunities are still retained.",
                ])

            elif mid == "gap_accuracy":
                pct = val * 100.0
                summary_txt = (
                    f"{cfg_label} correctly classified {pct:.2f}% ({val:.4f}) of evaluated candidate research-gap instances "
                    f"across all 6 canonical reference categories (n={n_obs} dataset measurement(s), {total_gaps} annotated gaps, {reps} repetition(s))."
                )
                what_can.append(f"Demonstrates {pct:.2f}% exact 6-class label agreement on the fixed benchmark suite.")
                what_cannot.append("Exact accuracy penalizes conservative downgrades (e.g., classifying a strong opportunity as promising_requires_further_investigation); inspect FGR for false-promotion risk.")

            elif mid in ("evidence_grounding_rate", "citation_precision", "citation_validity", "passage_validity"):
                pct = val * 100.0
                summary_txt = (
                    f"{cfg_label} achieved {defn['displayName']} = {pct:.2f}% ({val:.4f}). "
                    + (
                        "All evaluated outputs satisfied the implemented provenance/citation verification criteria on this benchmark."
                        if val >= 0.9999
                        else "Some evaluated statements lacked complete resolution or exact passage verification."
                    )
                )
                what_can.append("Quantifies adherence to corpus ID boundaries and passage-level text attribution under benchmark constraints.")
                what_cannot.append("Passage match or ID resolution alone does NOT verify logical entailment or guarantee scientific correctness on external studies.")

            elif mid == "ece":
                summary_txt = (
                    f"{cfg_label} observed Expected Calibration Error = {val:.4f} across 5 uniform confidence bins. "
                    + (
                        "Indicates a non-trivial gap between assigned confidence indicators and empirical classification accuracy."
                        if val >= 0.1
                        else "Indicates relatively tight alignment between predicted confidence and empirical accuracy."
                    )
                )
                what_can.append("Reveals whether confidence estimates are conservative (underconfident) or overconfident across populated bins.")
                what_cannot.append("Bin estimates on small sample counts (N <= 12) contain discretization variance; heuristic certainty is not true Bayesian probability.")

            elif mid == "p_value":
                is_lp = any(r.get("low_power_warning") for r in stat_reliability.get("comparisons", []))
                summary_txt = (
                    f"Observed exact McNemar p-value = {val:.4f} comparing {cfg_label}. "
                    "Measures compatibility of the observed discordant classification counts with a null hypothesis of equal accuracy."
                )
                what_can.append("Indicates how surprising the paired discordant outcomes would be under the null model.")
                if is_lp:
                    what_can.append("Sample size N < 15 triggers an explicit low statistical power disclosure.")
                what_cannot.extend([
                    "A p-value is NOT the probability that the research hypothesis is true or that the null hypothesis is false.",
                    "Statistical significance depends heavily on sample size and should be read with Cohen's d Effect Size.",
                ])

            elif mid == "cohens_d":
                direction_txt = "higher accuracy for Full Proposed Framework" if val > 0 else ("lower accuracy" if val < 0 else "zero paired difference")
                summary_txt = f"Paired Cohen's d = {val:+.4f}, indicating {direction_txt} relative to paired dataset variance."
                what_can.append("Measures standardized magnitude and direction of accuracy change independently of raw sample count.")
                what_cannot.append("Requires inspection alongside metric direction and variance (small SD across 4 datasets can amplify |d|).")

            elif mid == "robustness_pass_rate":
                summary_txt = f"Stress suite passed {val * 100:.1f}% ({breakdown.get('numerator')}/{breakdown.get('denominator')}) targeted fail-closed adversarial scenarios."
                what_can.append("Verifies deterministic fail-closed handling on empty corpora, failed providers, unresolved citations, and failed exports.")
                what_cannot.append("Does NOT establish universal robustness beyond the 3 tested adversarial scenarios.")

            elif val_type == "percentage":
                summary_txt = f"{cfg_label} recorded {defn['displayName']} = {val * 100:.2f}% ({val:.4f}, preferred: {pref})."
                what_can.append(f"Observed across {n_obs} dataset measurement(s).")
            elif val_type == "duration_ms":
                summary_txt = f"{cfg_label} recorded {defn['displayName']} = {val:.2f} ms across dataset orchestration."
                what_can.append("Reflects end-to-end timed execution within isolated SQLite / network conditions.")
                what_cannot.append("Lower latency alone does not justify reduced accuracy or higher False Research-Gap Rate.")
            elif val_type == "memory_mb":
                summary_txt = f"{cfg_label} observed process RSS memory delta of {val:.3f} MB."
                what_can.append("Measures net process resident working-set change during the run.")
                what_cannot.append("Process RSS delta is NOT absolute total or peak memory consumption.")
            else:
                summary_txt = f"{cfg_label} recorded {defn['displayName']} = {val} ({defn['unit']})."

            # Summarize notable baseline / ablation comparison deltas if available
            valid_base = [b for b in baseline_comparisons if b.get("value") is not None and not b.get("is_selected")]
            if valid_base and selected_config == "full_framework":
                if mid == "false_gap_rate":
                    worse_bases = [b for b in valid_base if (b["value"] or 0) > val]
                    if worse_bases:
                        b0 = worse_bases[0]
                        pp = abs(b0.get("percentage_point_diff") or 0)
                        what_can.append(
                            f"Compared with {b0['display_name']} ({b0['value'] * 100:.1f}%), Full Proposed Framework reduced False Research-Gap Rate by {pp:.1f} percentage points."
                        )

            valid_abl = [a for a in ablation_comparisons if a.get("value") is not None and not a.get("is_selected")]
            if valid_abl and selected_config == "full_framework":
                unchanged = [a["display_name"] for a in valid_abl if a.get("absolute_diff") == 0.0]
                if unchanged:
                    what_cannot.append(
                        f"Removing {', '.join(unchanged[:2])} produced zero observed delta on this fixed corpus; unchanged ablation results do not prove irrelevance on live un-curated corpora."
                    )

        return {
            "summary": summary_txt,
            "what_can_conclude": what_can,
            "what_cannot_conclude": what_cannot,
            "study_limitations_context": {
                "is_fixed_corpus": summary.get("evaluation_mode", "fixed_corpus") == "fixed_corpus",
                "total_gap_instances": total_gaps,
                "repetitions": reps,
                "low_statistical_power": total_gaps < 15,
            },
        }
