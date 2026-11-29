"""Phase 9 Reproducible Experiment Runner & Scientific Comparison Engine.

Coordinates benchmark datasets, repeated baseline/ablation runs, statistical
significance & calibration analysis, MCP architecture overhead audits,
robustness testing, human evaluation kappa calculations, and safe result exports.
"""

import csv
import io
import json
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
import numpy as np
import pymupdf
from io import BytesIO
from sqlalchemy.orm import Session

from backend.app.models.evaluation import (
    BenchmarkDataset,
    Experiment,
    ExperimentRun,
    EvaluationResult,
    Phase9ComparisonReport,
)
from backend.app.services.persistence.evaluation_repository import EvaluationRepository
from backend.app.services.evaluation.dataset_service import BenchmarkDatasetService
from backend.app.services.evaluation.baselines_and_ablations import BaselineAndAblationRunner
from backend.app.services.evaluation.metrics_service import MetricsService
from backend.app.services.evaluation.statistics_service import StatisticalAnalysisService
from backend.app.services.evaluation.mcp_and_robustness_service import McpAndRobustnessEvaluator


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

    def __init__(self, db: Session):
        self.db = db
        self.repo = EvaluationRepository(db)
        self.ds_svc = BenchmarkDatasetService(db)
        self.runner = BaselineAndAblationRunner(db)
        self.metrics = MetricsService()
        self.stats = StatisticalAnalysisService()
        self.mcp_rob = McpAndRobustnessEvaluator()

    def create_experiment(
        self,
        name: str,
        experiment_type: str = "comparative_benchmark",
        research_question: str = "RQ1-RQ8",
        dataset_id: Optional[str] = None,
        system_configuration: Optional[Dict[str, Any]] = None,
        baseline_configurations: Optional[List[str]] = None,
        ablation_configurations: Optional[List[str]] = None,
        model_configuration: Optional[Dict[str, Any]] = None,
        repetitions: int = 1,
        random_seed: int = 42,
    ) -> Experiment:
        self.ds_svc.ensure_default_benchmarks()
        if dataset_id and not self.repo.get_dataset(dataset_id):
            raise ValueError(f"BenchmarkDataset '{dataset_id}' not found.")

        return self.repo.create_experiment({
            "name": name,
            "experiment_type": experiment_type,
            "research_question": research_question,
            "dataset_id": dataset_id,
            "system_configuration": system_configuration or {"all_phases_enabled": True},
            "baseline_configurations": baseline_configurations if baseline_configurations is not None else [
                "baseline_d_summary", "baseline_c_sequential", "baseline_b_single_pass"
            ],
            "ablation_configurations": ablation_configurations if ablation_configurations is not None else [
                "ablation_no_counterevidence", "ablation_no_claim_verification",
                "ablation_no_coverage_gates", "ablation_no_evidence_graph",
            ],
            "model_configuration": model_configuration or {
                "engine": "deterministic-v1.0",
                "llm_enabled": False,
                "external_llm_cost_note": "No live paid LLM keys configured; deterministic local engine executed.",
            },
            "repetitions": repetitions,
            "random_seed": random_seed,
            "status": "created",
            "current_stage": "validated_config",
            "known_limitations": [
                "Deterministic offline evaluation unless external LLM API keys are explicitly supplied in environment.",
                "Multi-domain curated corpus used alongside project snapshots.",
            ],
        })

    def run_experiment(self, experiment_id: str) -> Experiment:
        exp = self.repo.get_experiment(experiment_id)
        if not exp:
            raise ValueError(f"Experiment '{experiment_id}' not found.")
        if exp.status == "cancelled":
            return exp

        self.ds_svc.ensure_default_benchmarks()
        datasets = (
            [self.repo.get_dataset(exp.dataset_id)]
            if exp.dataset_id
            else [d for d in self.repo.list_datasets() if d.dataset_source == "curated_evaluation_corpus"]
        )
        datasets = [d for d in datasets if d is not None]
        if not datasets:
            raise ValueError("No valid benchmark datasets available for experiment.")

        exp.status = "running"
        exp.current_stage = "executing_configurations"
        self.db.commit()

        # Build list of configurations cleanly based on experiment_type
        configs: List[str] = ["full_framework"]
        if exp.experiment_type in ("comparative_benchmark", "e2e_validation", "phase_wise_eval"):
            configs.extend(exp.baseline_configurations or [])
        if exp.experiment_type in ("ablation_study", "comparative_benchmark", "e2e_validation"):
            configs.extend(exp.ablation_configurations or [])
        if exp.experiment_type == "mcp_benchmark":
            configs.append("ablation_no_mcp_orchestration")
        configs = list(dict.fromkeys(configs))

        # Track paired correctness across all benchmark gap items for statistical comparisons
        paired_correct_by_cfg: Dict[str, List[bool]] = {c: [] for c in configs}
        durations_by_cfg: Dict[str, List[float]] = {c: [] for c in configs}
        memories_by_cfg: Dict[str, List[float]] = {c: [] for c in configs}
        queries_by_cfg: Dict[str, List[int]] = {c: [] for c in configs}
        tokens_by_cfg: Dict[str, List[int]] = {c: [] for c in configs}
        raw_metrics_by_cfg: Dict[str, Dict[str, List[float]]] = {c: {} for c in configs}
        cal_bins_full: List[Dict[str, Any]] = []
        total_samples_gaps = 0

        try:
            for rep_idx in range(1, exp.repetitions + 1):
                for cfg_name in configs:
                    if self.repo.get_experiment(exp.id).status == "cancelled":
                        return exp

                    use_mcp = (exp.experiment_type == "mcp_benchmark" and cfg_name == "full_framework")
                    cfg_durations: List[float] = []
                    cfg_mems: List[float] = []
                    cfg_qs = 0
                    cfg_toks = 0
                    ds_gap_total = 0

                    ds_outputs: Dict[str, Any] = {}
                    for ds in datasets:
                        anns = self.repo.list_annotations(ds.id)
                        out = self.runner.execute_configuration(ds, anns, cfg_name, use_mcp_dispatch=use_mcp)
                        ds_outputs[ds.id] = out["metrics"]
                        cfg_durations.append(out["duration_ms"])
                        cfg_mems.append(out["memory_mb_delta"])
                        cfg_qs += out["db_query_count"]
                        cfg_toks += out["payload_token_estimate"]
                        ds_gap_total += out["sample_size_gaps"]

                        if rep_idx == 1:
                            paired_correct_by_cfg[cfg_name].extend([bool(x) for x in out["paired_gap_correct"]])
                            if cfg_name == "full_framework":
                                cal_bins_full = out["calibration_bins"]
                        for mk, mv in out["metrics"].items():
                            if mv is not None:
                                raw_metrics_by_cfg[cfg_name].setdefault(mk, []).append(float(mv))

                    if rep_idx == 1 and cfg_name == "full_framework":
                        total_samples_gaps = ds_gap_total

                    run_dur = round(sum(cfg_durations), 2)
                    run_mem = round(float(np.mean(cfg_mems)) if cfg_mems else 0.0, 3)
                    durations_by_cfg[cfg_name].append(run_dur)
                    memories_by_cfg[cfg_name].append(run_mem)
                    queries_by_cfg[cfg_name].append(cfg_qs)
                    tokens_by_cfg[cfg_name].append(cfg_toks)

                    run_obj = self.repo.save_run({
                        "experiment_id": exp.id,
                        "run_number": rep_idx,
                        "configuration_name": cfg_name,
                        "status": "completed",
                        "duration_ms": run_dur,
                        "memory_mb_delta": run_mem,
                        "db_query_count": cfg_qs,
                        "payload_token_estimate": cfg_toks,
                        "llm_tokens_used": None,
                        "llm_cost_usd": None,
                        "raw_outputs": ds_outputs,
                    })

                    # Save per-run unavailable telemetry honestly alongside available run latency
                    eval_rows = [
                        {
                            "experiment_id": exp.id,
                            "experiment_run_id": run_obj.id,
                            "phase_scope": "performance",
                            "configuration_name": cfg_name,
                            "metric_name": "execution_duration_ms",
                            "metric_value": run_dur,
                            "sample_size": len(datasets),
                            "metric_metadata": {"unit": "ms", "run": rep_idx},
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
                            "metric_metadata": {},
                            "is_available": False,
                            "unavailable_reason": "No hosted LLM API key configured; deterministic engine executed.",
                        },
                    ]
                    self.repo.save_results_batch(eval_rows)

            # Aggregate per-configuration metrics & run MCP + Robustness evaluations if requested
            summary_table: Dict[str, Any] = {}
            agg_rows: List[Dict[str, Any]] = []
            for cfg_name in configs:
                cfg_summary: Dict[str, Any] = {
                    "runtime_stats": self.stats.descriptive_stats(durations_by_cfg[cfg_name], seed=exp.random_seed),
                    "mean_memory_mb": round(float(np.mean(memories_by_cfg[cfg_name])), 3),
                    "mean_db_queries": round(float(np.mean(queries_by_cfg[cfg_name])), 1),
                    "mean_payload_tokens": round(float(np.mean(tokens_by_cfg[cfg_name])), 1),
                }
                for mk, vals in raw_metrics_by_cfg[cfg_name].items():
                    d_stat = self.stats.descriptive_stats(vals, seed=exp.random_seed)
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
            self.repo.save_results_batch(agg_rows)

            # Statistical Paired Comparisons against Full Framework
            stat_comparisons: Dict[str, Any] = {}
            full_corr = paired_correct_by_cfg.get("full_framework", [])
            full_acc_vals = raw_metrics_by_cfg["full_framework"].get("gap_accuracy", [])
            raw_pvals: List[float] = []
            cmp_keys: List[str] = []
            for cfg_name in configs:
                if cfg_name == "full_framework":
                    continue
                mcn = self.stats.exact_mcnemar_test(full_corr, paired_correct_by_cfg.get(cfg_name, []))
                base_acc_vals = raw_metrics_by_cfg[cfg_name].get("gap_accuracy", [])
                perm = self.stats.paired_permutation_test(full_acc_vals, base_acc_vals, seed=exp.random_seed)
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

            mcp_eval = self.mcp_rob.benchmark_mcp_architecture() if exp.experiment_type in ("comparative_benchmark", "mcp_benchmark", "e2e_validation") else {}
            rob_eval = self.mcp_rob.run_robustness_stress_suite() if exp.experiment_type in ("comparative_benchmark", "robustness_stress", "e2e_validation") else {}

            full_summary = {
                "datasets_evaluated": [d.id for d in datasets],
                "total_gap_instances": total_samples_gaps,
                "repetitions": exp.repetitions,
                "configurations": summary_table,
                "paired_comparisons_vs_full": stat_comparisons,
                "calibration_bins_full": cal_bins_full,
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

            exp.status = "completed"
            exp.current_stage = "completed"
            self.db.commit()
            self.db.refresh(exp)
            return exp

        except Exception as exc:
            exp.status = "failed"
            exp.current_stage = "failed"
            exp.error_message = str(exc)
            self.db.commit()
            raise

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
            content = json.dumps({"experiment": exp.name, "id": exp.id, "summary": summary}, indent=2).encode("utf-8")
            return {"filename": f"phase9_{exp.id[:8]}.json", "media_type": "application/json", "bytes": content}
        if fmt == "csv":
            out = io.StringIO()
            w = csv.writer(out)
            w.writerow(["Configuration", "Gap Accuracy", "Macro-F1", "False Gap Rate", "CE Recall", "Grounding Rate", "Citation Prec", "Mean Runtime (ms)"])
            for cfg, stats in (summary.get("configurations") or {}).items():
                w.writerow([
                    cfg,
                    (stats.get("gap_accuracy") or {}).get("mean", ""),
                    (stats.get("gap_macro_f1") or {}).get("mean", ""),
                    (stats.get("false_gap_rate") or {}).get("mean", ""),
                    (stats.get("counterevidence_recall") or {}).get("mean", ""),
                    (stats.get("evidence_grounding_rate") or {}).get("mean", ""),
                    (stats.get("citation_precision") or {}).get("mean", ""),
                    (stats.get("runtime_stats") or {}).get("mean", ""),
                ])
            return {"filename": f"phase9_{exp.id[:8]}.csv", "media_type": "text/csv", "bytes": out.getvalue().encode("utf-8")}
        if fmt == "markdown":
            md = rep.markdown_content if rep else f"# Experiment {exp.name}\nStatus: {exp.status}"
            return {"filename": f"phase9_{exp.id[:8]}.md", "media_type": "text/markdown", "bytes": md.encode("utf-8")}
        if fmt == "pdf":
            md = rep.markdown_content if rep else f"<h1>Experiment {exp.name}</h1><p>Status: {exp.status}</p>"
            html_str = f"<html><body style='font-family:Georgia,serif;font-size:11pt;'><pre style='white-space:pre-wrap;'>{md}</pre></body></html>"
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
            f"- **Datasets:** `{', '.join(summary['datasets_evaluated'])}` (`{summary['total_gap_instances']}` annotated gap instances across `{summary['repetitions']}` repetition(s))",
            "",
            "## Configuration Comparison Table",
            "| Configuration | Gap Acc | Macro-F1 | False Gap Rate | CE Recall | Grounding | Citation Prec | Runtime (ms) | Mem Δ (MB) |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for cfg, st in summary["configurations"].items():
            lines.append(
                f"| `{cfg}` | {(st.get('gap_accuracy') or {}).get('mean', 'n/a')} | "
                f"{(st.get('gap_macro_f1') or {}).get('mean', 'n/a')} | "
                f"{(st.get('false_gap_rate') or {}).get('mean', 'n/a')} | "
                f"{(st.get('counterevidence_recall') or {}).get('mean', 'n/a')} | "
                f"{(st.get('evidence_grounding_rate') or {}).get('mean', 'n/a')} | "
                f"{(st.get('citation_precision') or {}).get('mean', 'n/a')} | "
                f"{(st.get('runtime_stats') or {}).get('mean', 'n/a')} | {st.get('mean_memory_mb', 0)} |"
            )
        if summary.get("mcp_evaluation"):
            me = summary["mcp_evaluation"]
            lines.extend([
                "",
                "## MCP Orchestration Overhead",
                f"- Tools Registered: `{me.get('registered_tools_count')}` | Direct Mean: `{me.get('direct_mean_ms')} ms` | MCP Mean: `{me.get('mcp_mean_ms')} ms` | Overhead: `{me.get('mcp_serialization_overhead_ms')} ms` | Error Recovery: `{me.get('structured_error_recovery_ok')}`",
            ])
        if summary.get("robustness_evaluation"):
            re = summary["robustness_evaluation"]
            lines.extend([
                "",
                "## Robustness Stress Summary",
                f"- Scenarios Passed: `{re.get('passed_count')}/{re.get('total_stress_scenarios')}` (`{re.get('robustness_pass_rate')}`)",
            ])
        return "\n".join(lines)
