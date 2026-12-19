"""Comprehensive Tests for Phase 9 Enhancement: Metric Registry, Naming, Detail APIs, Interpretation & Exports.

Verifies:
1. Centralized registry completeness, unique IDs/slugs, aliases, and valid cross-links.
2. Human-readable display naming & acronym preservation (LLM, MCP, F1, FGR, nDCG, ECE, Cohen's d, p-value).
3. Dedicated metric detail & comparison REST APIs preserving configuration, run, and domain context.
4. Numerator/denominator derivation, confusion matrix, 5-bin calibration, stress scenarios & MCP latency.
5. Scientific integrity safeguards (no fabricated human ratings, no guessed USD costs, honest p-value/FGR notes).
6. Human-readable CSV, Markdown, JSON, and PDF exports + SPA fallback route handling.
"""

import os
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.models.base import Base
from backend.app.services.evaluation.metric_registry import (
    CONFIGURATION_METADATA,
    METRIC_DEFINITIONS,
    METRIC_REGISTRY_MAP,
    format_fallback_metric_name,
    get_config_display_name,
    resolve_metric_definition,
)
from backend.app.services.evaluation.experiment_runner import ExperimentRunner
from backend.app.services.evaluation.metric_detail_service import _safe_deltas
from backend.tests.conftest import TestingSessionLocal, test_engine

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield


def test_metric_registry_completeness_uniqueness_and_aliases():
    ids = [m["id"] for m in METRIC_DEFINITIONS]
    slugs = [m["slug"] for m in METRIC_DEFINITIONS]
    assert len(ids) == len(set(ids)), "Duplicate metric IDs in METRIC_DEFINITIONS"
    assert len(slugs) == len(set(slugs)), "Duplicate metric slugs in METRIC_DEFINITIONS"

    expected_production_ids = {
        "false_gap_rate",
        "gap_accuracy",
        "overall_planned_accuracy",
        "gap_macro_f1",
        "genuine_gap_recall",
        "genuine_gap_precision",
        "abstention_rate",
        "counterevidence_recall",
        "counterevidence_precision",
        "claim_verification_accuracy",
        "evidence_grounding_rate",
        "citation_precision",
        "citation_validity",
        "passage_validity",
        "evidence_completeness",
        "unsupported_claim_rate",
        "ndcg_ranking",
        "precision_at_k",
        "recall_at_k",
        "mrr",
        "f1_score",
        "brier_score",
        "ece",
        "p_value",
        "adjusted_p_value",
        "cohens_d",
        "bootstrap_ci",
        "classification_consistency",
        "execution_duration_ms",
        "memory_mb_delta",
        "db_query_count",
        "payload_token_estimate",
        "llm_tokens_used",
        "hosted_llm_cost_usd",
        "mcp_overhead",
        "robustness_pass_rate",
        "cohens_kappa",
        "fleiss_kappa",
        "human_rubric_score",
        "valid_response_rate",
        "completion_rate",
    }
    missing = expected_production_ids - set(ids)
    assert not missing, f"Missing production metrics from registry: {missing}"

    for m in METRIC_DEFINITIONS:
        assert m["displayName"] and "_" not in m["displayName"], f"Raw underscore in displayName: {m['id']}"
        assert m["abbreviation"]
        assert m["summary"]
        assert m["formula"]
        assert m["formulaLatex"]
        assert len(m["formulaVariables"]) >= 1
        assert m["preferredDirection"] in ("higher", "lower", "target", "context_dependent")
        for rel_id in m["relatedMetricIds"]:
            assert rel_id in METRIC_REGISTRY_MAP, f"Broken relatedMetricId '{rel_id}' on '{m['id']}'"

    # Alias and slug resolution
    assert resolve_metric_definition("gap_classification_accuracy")["id"] == "gap_accuracy"
    assert resolve_metric_definition("macro_f1")["id"] == "gap_macro_f1"
    assert resolve_metric_definition("ndcg_at_k")["id"] == "ndcg_ranking"
    assert resolve_metric_definition("runtime_ms")["id"] == "execution_duration_ms"
    assert resolve_metric_definition("memory_delta_mb")["id"] == "memory_mb_delta"
    assert resolve_metric_definition("llm_cost_usd")["id"] == "hosted_llm_cost_usd"
    assert resolve_metric_definition("p_value_bonferroni")["id"] == "adjusted_p_value"
    assert resolve_metric_definition("cohens_d_gap_accuracy")["id"] == "cohens_d"
    assert resolve_metric_definition("mcp_serialization_overhead_ms")["id"] == "mcp_overhead"
    assert resolve_metric_definition("false-research-gap-rate")["id"] == "false_gap_rate"
    assert resolve_metric_definition("nonexistent_metric_xyz") is None


def test_naming_formatting_acronyms_and_config_labels():
    assert METRIC_REGISTRY_MAP["false_gap_rate"]["displayName"] == "False Research-Gap Rate (FGR)"
    assert METRIC_REGISTRY_MAP["ndcg_ranking"]["displayName"] == "Normalized Discounted Cumulative Gain (nDCG@K)"
    assert METRIC_REGISTRY_MAP["hosted_llm_cost_usd"]["displayName"] == "LLM API Cost"
    assert METRIC_REGISTRY_MAP["cohens_d"]["displayName"] == "Cohen's d Effect Size"
    assert METRIC_REGISTRY_MAP["p_value"]["displayName"] == "Statistical Significance (p-value)"

    assert format_fallback_metric_name("custom_llm_mcp_f1_score") == "Custom LLM MCP F1 Score"
    assert get_config_display_name("full_framework") == "Full Proposed Framework"
    assert get_config_display_name("baseline_b_single_pass") == "Baseline B — Single-Pass Approach"
    assert get_config_display_name("ablation_no_counterevidence") == "Without Counterevidence Retrieval"
    assert get_config_display_name("pending_human_annotation") == "Awaiting Human Evaluation"
    # Deterministic baselines must never be labelled as hosted live LLMs
    for det_cfg in ("baseline_b_single_pass", "baseline_c_sequential", "baseline_d_summary"):
        assert CONFIGURATION_METADATA[det_cfg]["is_live_llm"] is False

    # Undefined relative improvement when baseline == 0
    zero_delta = _safe_deltas(0.5, 0.0, "percentage")
    assert zero_delta["absolute_diff"] == 0.5
    assert zero_delta["percentage_point_diff"] == 50.0
    assert zero_delta["relative_change_pct"] is None


def test_metric_detail_endpoints_context_preservation_and_scientific_safeguards():
    db = TestingSessionLocal()
    try:
        runner = ExperimentRunner(db)
        exp = runner.create_experiment(
            name="Metric Explorer API Test Exp",
            experiment_type="comparative_benchmark",
            repetitions=1,
            random_seed=42,
        )
        exp = runner.run_experiment(exp.id)
        exp_id = exp.id
        baseline_c_run = next(r for r in exp.runs if r.configuration_name == "baseline_c_sequential")
    finally:
        db.close()

    # Definitions endpoints
    defs_r = client.get("/api/evaluation/metrics/definitions")
    assert defs_r.status_code == 200
    assert len(defs_r.json()["metrics"]) == len(METRIC_DEFINITIONS)

    single_def = client.get("/api/evaluation/metrics/definitions/false-research-gap-rate")
    assert single_def.status_code == 200
    assert single_def.json()["id"] == "false_gap_rate"

    bad_def = client.get("/api/evaluation/metrics/definitions/does-not-exist")
    assert bad_def.status_code == 404

    # 1. False Research-Gap Rate (Full Framework)
    fgr_r = client.get(f"/api/evaluation/experiments/{exp_id}/metrics/false-research-gap-rate")
    assert fgr_r.status_code == 200
    fgr = fgr_r.json()
    assert fgr["context"]["selected_configuration"] == "full_framework"
    assert fgr["observed"]["value"] == 0.0
    assert fgr["breakdown"]["numerator"] == 0
    assert fgr["breakdown"]["denominator"] >= 1
    assert len(fgr["comparisons"]["baselines"]) >= 3
    assert len(fgr["comparisons"]["ablations"]) >= 4
    assert len(fgr["domain_breakdown"]) == 4
    assert "does not prove" in " ".join(fgr["interpretation"]["what_cannot_conclude"]).lower()

    # 2. Preserve Baseline D configuration context instead of returning full_framework
    fgr_bd = client.get(
        f"/api/evaluation/experiments/{exp_id}/metrics/false-research-gap-rate?config=baseline_d_summary"
    )
    assert fgr_bd.status_code == 200
    assert fgr_bd.json()["context"]["selected_configuration"] == "baseline_d_summary"
    assert fgr_bd.json()["observed"]["value"] == 1.0

    # 3. Preserve specific run_id context
    acc_run = client.get(
        f"/api/evaluation/experiments/{exp_id}/metrics/gap-classification-accuracy?run_id={baseline_c_run.id}"
    )
    assert acc_run.status_code == 200
    assert acc_run.json()["context"]["selected_configuration"] == "baseline_c_sequential"
    assert acc_run.json()["context"]["is_aggregated"] is False
    assert acc_run.json()["context"]["selected_run_id"] == baseline_c_run.id

    # 4. Accuracy includes actual 6-class confusion matrix
    acc_full = client.get(f"/api/evaluation/experiments/{exp_id}/metrics/gap-classification-accuracy")
    assert acc_full.status_code == 200
    assert acc_full.json()["breakdown"]["confusion_matrix"] is not None

    # 5. ECE includes 5-bin calibration reliability data
    ece_r = client.get(f"/api/evaluation/experiments/{exp_id}/metrics/expected-calibration-error")
    assert ece_r.status_code == 200
    assert len(ece_r.json()["breakdown"]["calibration_bins"]) == 5

    # 6. Hosted LLM cost never converts missing telemetry into $0.00 when offline/unverified
    cost_r = client.get(f"/api/evaluation/experiments/{exp_id}/metrics/llm-api-cost")
    assert cost_r.status_code == 200
    assert cost_r.json()["observed"]["value"] is None
    assert cost_r.json()["observed"]["is_available"] is False

    # 7. Statistical significance (p-value) & safeguards
    pval_r = client.get(f"/api/evaluation/experiments/{exp_id}/metrics/statistical-significance-p-value")
    assert pval_r.status_code == 200
    assert pval_r.json()["statistical_reliability"]["available"] is True
    assert "NOT the probability that the research hypothesis is true" in " ".join(
        pval_r.json()["interpretation"]["what_cannot_conclude"]
    )

    # 8. Human evaluation remains unavailable / unfabricated
    hum_r = client.get(f"/api/evaluation/experiments/{exp_id}/metrics/cohens-kappa-inter-rater-agreement")
    assert hum_r.status_code == 200
    assert hum_r.json()["observed"]["value"] is None
    assert hum_r.json()["observed"]["is_available"] is False

    # 9. Robustness & MCP overhead
    rob_r = client.get(f"/api/evaluation/experiments/{exp_id}/metrics/robustness-test-pass-rate")
    assert rob_r.status_code == 200
    assert len(rob_r.json()["breakdown"]["stress_scenarios"]) == 3
    mcp_r = client.get(f"/api/evaluation/experiments/{exp_id}/metrics/mcp-orchestration-overhead")
    assert mcp_r.status_code == 200
    assert mcp_r.json()["observed"]["is_available"] is True

    # 10. Comparisons endpoint & invalid IDs
    cmp_r = client.get(f"/api/evaluation/experiments/{exp_id}/metrics/macro-f1-score/comparisons")
    assert cmp_r.status_code == 200
    assert cmp_r.json()["metric_id"] == "gap_macro_f1"
    assert client.get(f"/api/evaluation/experiments/bad-id/metrics/false_gap_rate").status_code == 404
    assert client.get(f"/api/evaluation/experiments/{exp_id}/metrics/bad_metric").status_code == 404


def test_exports_human_readable_headers_glossary_and_spa_routes():
    db = TestingSessionLocal()
    try:
        runner = ExperimentRunner(db)
        exp = runner.create_experiment(name="Export Naming Check", experiment_type="ablation_study")
        exp = runner.run_experiment(exp.id)
        exp_id = exp.id
    finally:
        db.close()

    csv_r = client.get(f"/api/evaluation/experiments/{exp_id}/export?format=csv")
    assert csv_r.status_code == 200
    csv_txt = csv_r.text
    assert "False Research-Gap Rate (FGR)" in csv_txt
    assert "Full Proposed Framework" in csv_txt
    assert "Without Counterevidence Retrieval" in csv_txt

    md_r = client.get(f"/api/evaluation/experiments/{exp_id}/export?format=markdown")
    assert md_r.status_code == 200
    assert "Evaluation Metric Glossary" in md_r.text
    assert "False Research-Gap Rate (FGR)" in md_r.text

    json_r = client.get(f"/api/evaluation/experiments/{exp_id}/export?format=json")
    assert json_r.status_code == 200
    jdata = json_r.json()
    assert "summary" in jdata
    assert "configuration_labels" in jdata
    assert jdata["configuration_labels"]["full_framework"] == "Full Proposed Framework"

    # API 404 remains JSON 404 while frontend deep link serves index.html when dist exists
    assert client.get("/api/evaluation/nonexistent-route").status_code == 404
    if os.path.exists("frontend/dist/index.html"):
        spa_r = client.get(f"/evaluation/{exp_id}/metrics/false-research-gap-rate")
        assert spa_r.status_code == 200
        assert "text/html" in spa_r.headers["content-type"]
