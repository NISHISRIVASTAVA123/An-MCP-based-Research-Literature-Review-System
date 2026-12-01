"""Comprehensive Automated Test Suite for Phase 9: Evaluation, Benchmarking & Ablations.

Tests multi-domain frozen benchmark datasets, metric calculations, statistical tests,
ECE calibration, comparative baselines (B/C/D vs Full Framework), 4+ controlled
ablation configurations, MCP overhead vs direct calls, robustness stress suite,
human reviewer Kappa calculations, REST APIs + CSV/JSON/MD/PDF exports, and
all 18 Phase 9 MCP tools (96 total registered tools).
"""

import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.models.base import Base
from backend.app.models.research_request import ResearchRequest
from backend.app.models.paper import Paper
from backend.app.services.evaluation.metrics_service import MetricsService
from backend.app.services.evaluation.statistics_service import StatisticalAnalysisService
from backend.app.services.evaluation.dataset_service import BenchmarkDatasetService
from backend.app.services.evaluation.experiment_runner import ExperimentRunner
from backend.app.services.evaluation.mcp_and_robustness_service import McpAndRobustnessEvaluator
from backend.app.services.mcp.tools import (
    tool_create_benchmark_dataset,
    tool_validate_benchmark_dataset,
    tool_create_experiment,
    tool_run_benchmark_experiment,
    tool_run_baseline_evaluation,
    tool_run_ablation_study,
    tool_evaluate_literature_discovery,
    tool_evaluate_evidence_extraction,
    tool_evaluate_evidence_graph,
    tool_evaluate_counterevidence_retrieval,
    tool_evaluate_claim_verification,
    tool_evaluate_research_gap_assessment,
    tool_evaluate_research_report,
    tool_compare_experiments,
    tool_perform_statistical_analysis,
    tool_benchmark_mcp_orchestration,
    tool_get_experiment_status,
    tool_get_experiment_results,
)
from backend.tests.conftest import TestingSessionLocal, test_engine

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    """Ensures a clean isolated test database before each test."""
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield


def test_metrics_calibration_and_statistical_suite():
    ms = MetricsService()
    pk = ms.precision_recall_at_k(["a", "b", "c", "d"], {"a", "c", "e"}, k=4)
    assert pk["precision_at_k"] == 0.5
    assert pk["recall_at_k"] == round(2 / 3, 4)

    mrr = ms.mean_reciprocal_rank([["x", "a", "b"], ["a", "x"]], [{"a"}, {"a"}])
    assert mrr == 0.75

    ndcg = ms.ndcg_at_k(["a", "b", "c"], {"a": 3.0, "b": 2.0, "c": 1.0})
    assert ndcg == 1.0

    cm = ms.classification_accuracy_and_macro_f1(["s", "s", "r"], ["s", "r", "r"])
    assert 0.6 < cm["accuracy"] < 0.7

    fgr = ms.false_gap_rate([True, False, False], ["strong_research_opportunity", "strong_research_opportunity", "already_addressed_or_substantially_resolved"])
    assert fgr["false_gap_rate"] == 0.5

    cal = ms.calibration_metrics([0.9, 0.85, 0.4, 0.2], [1, 1, 0, 0], n_bins=5)
    assert cal["brier_score"] < 0.1
    assert cal["ece"] is not None

    kappa2 = ms.cohens_kappa([4, 5, 3, 4], [4, 5, 3, 4])
    assert kappa2 == 1.0

    fk = ms.fleiss_kappa([[0, 0, 0, 2, 0], [0, 0, 0, 0, 2], [0, 0, 2, 0, 0]])
    assert fk == 1.0

    st = StatisticalAnalysisService()
    ds = st.descriptive_stats([0.8, 0.9, 1.0, 0.7])
    assert ds["n"] == 4 and ds["mean"] == 0.85
    mcn = st.exact_mcnemar_test([True, True, True, False], [False, False, True, False])
    assert mcn["b_full_only_correct"] == 2 and mcn["low_power_warning"] is True


def test_four_domain_benchmarks_and_snapshot_isolation():
    db = TestingSessionLocal()
    try:
        svc = BenchmarkDatasetService(db)
        dss = svc.ensure_default_benchmarks()
        assert len(dss) == 4
        domains = {d.domain for d in dss}
        assert len(domains) == 4  # CS/AI, Healthcare, Climate, Software Engineering

        for d in dss:
            val = svc.validate_dataset(d.id)
            assert val["is_valid"] is True
            assert val["is_frozen"] is True
            assert val["annotations_count"] > 0

        # Snapshot existing request without modifying it
        db.add(ResearchRequest(id="live-snap-src", topic="Graph Topic", objective="Test snapshot isolation", domain="Biology", start_year=2022, end_year=2025))
        db.add(Paper(id="live-snap-p1", request_id="live-snap-src", title="Bio Paper", normalized_title="bio paper", publication_year=2024))
        db.commit()

        snap = svc.snapshot_existing_request("live-snap-src")
        assert snap.dataset_source == "project_snapshot"
        assert snap.source_request_id == "live-snap-src"

        # Snapshot with 0 gaps runs gracefully without crashing
        runner = ExperimentRunner(db)
        snap_exp = runner.create_experiment(
            name="Snapshot Graceful Run",
            experiment_type="comparative_benchmark",
            dataset_id=snap.id,
            repetitions=1,
        )
        snap_exp = runner.run_experiment(snap_exp.id)
        assert snap_exp.status == "completed"
    finally:
        db.close()


def test_comparative_baselines_and_controlled_ablations():
    db = TestingSessionLocal()
    try:
        runner = ExperimentRunner(db)
        exp = runner.create_experiment(
            name="4-Domain Baselines + Ablations",
            experiment_type="comparative_benchmark",
            repetitions=1,
            random_seed=42,
        )
        exp = runner.run_experiment(exp.id)
        assert exp.status == "completed"
        rep = exp.comparison_reports[-1]
        cfgs = rep.statistical_summary["configurations"]

        # Full framework must achieve higher gap accuracy and strictly lower False Gap Rate than naive summary baseline
        full_acc = cfgs["full_framework"]["gap_accuracy"]["mean"]
        full_fgr = cfgs["full_framework"]["false_gap_rate"]["mean"]
        base_d_fgr = cfgs["baseline_d_summary"]["false_gap_rate"]["mean"]
        no_ce_fgr = cfgs["ablation_no_counterevidence"]["false_gap_rate"]["mean"]
        no_cov_fgr = cfgs["ablation_no_coverage_gates"]["false_gap_rate"]["mean"]

        assert full_acc >= 0.75
        assert full_acc > cfgs["baseline_d_summary"]["gap_accuracy"]["mean"]
        assert full_fgr == 0.0
        assert base_d_fgr > full_fgr
        assert no_ce_fgr > full_fgr
        assert no_cov_fgr > full_fgr
        assert cfgs["full_framework"]["evidence_grounding_rate"]["mean"] == 1.0
        assert cfgs["full_framework"]["citation_precision"]["mean"] == 1.0
    finally:
        db.close()


def test_mcp_orchestration_overhead_and_robustness_suite():
    ev = McpAndRobustnessEvaluator()
    mcp_res = ev.benchmark_mcp_architecture(client=client)
    assert mcp_res["catalog_discovery_ok"] is True
    assert mcp_res["registered_tools_count"] >= 96
    assert mcp_res["structured_error_recovery_ok"] is True

    rob = ev.run_robustness_stress_suite()
    assert rob["total_stress_scenarios"] == 3
    assert rob["passed_count"] == 3
    assert rob["robustness_pass_rate"] == 1.0


def test_human_evaluation_unfabricated_and_inter_rater_kappa():
    # Empty state never fabricates scores
    r0 = client.get("/api/evaluation/human-evaluations/summary")
    assert r0.status_code == 200
    assert r0.json()["summary"]["status"] == "pending_human_annotation"
    assert r0.json()["summary"]["cohens_kappa"] is None

    scores = {k: 4 for k in ["literature_relevance", "thematic_synthesis", "study_comparison", "evidence_interpretation", "counterevidence_handling", "claim_verification", "gap_defensibility", "future_recommendations", "citation_correctness", "overall_usefulness"]}
    for rev in ("reviewer_1", "reviewer_2"):
        sub = client.post("/api/evaluation/human-evaluations", json={
            "configuration_label": "System_Alpha",
            "reviewer_id": rev,
            "is_blinded": True,
            "scores": scores,
        })
        assert sub.status_code == 201

    r1 = client.get("/api/evaluation/human-evaluations/summary")
    assert r1.status_code == 200
    assert r1.json()["summary"]["submissions_count"] == 2
    assert r1.json()["summary"]["cohens_kappa"] == 1.0


def test_rest_api_workflow_and_all_four_exports():
    dss = client.get("/api/evaluation/datasets")
    assert dss.status_code == 200
    assert len(dss.json()) == 4

    reg = client.get("/api/evaluation/metrics/registry")
    assert reg.status_code == 200
    assert "false_gap_rate" in reg.json()["metrics"]

    ce = client.post("/api/evaluation/experiments", json={"name": "API Benchmark", "experiment_type": "ablation_study"})
    assert ce.status_code == 201
    exp_id = ce.json()["id"]

    re = client.post(f"/api/evaluation/experiments/{exp_id}/run")
    assert re.status_code == 200
    assert re.json()["status"] == "completed"

    for fmt in ("json", "csv", "markdown", "pdf"):
        ex = client.get(f"/api/evaluation/experiments/{exp_id}/export?format={fmt}")
        assert ex.status_code == 200
        if fmt == "pdf":
            doc = pymupdf.open(stream=ex.content, filetype="pdf")
            assert doc.page_count >= 1
            doc.close()


def test_all_18_phase9_mcp_tools_and_96_catalog_count():
    cat = client.get("/api/mcp/tools")
    assert cat.status_code == 200
    tools = cat.json()["tools"]
    assert len(tools) >= 96
    names = {t["name"] for t in tools}
    for tname in (
        "create_benchmark_dataset",
        "validate_benchmark_dataset",
        "create_experiment",
        "run_benchmark_experiment",
        "run_baseline_evaluation",
        "run_ablation_study",
        "evaluate_literature_discovery",
        "evaluate_evidence_extraction",
        "evaluate_evidence_graph",
        "evaluate_counterevidence_retrieval",
        "evaluate_claim_verification",
        "evaluate_research_gap_assessment",
        "evaluate_research_report",
        "compare_experiments",
        "perform_statistical_analysis",
        "benchmark_mcp_orchestration",
        "get_experiment_status",
        "get_experiment_results",
    ):
        assert tname in names

    db = TestingSessionLocal()
    try:
        ds = tool_create_benchmark_dataset("Custom Tiny Set", "Physics", "Quantum Graph Verification", db=db)
        assert ds["is_frozen"] is True
        assert tool_validate_benchmark_dataset("ds-cs-ai-graphs", db=db)["is_valid"] is True

        ce = tool_create_experiment("MCP Exp", experiment_type="ablation_study", dataset_id="ds-cs-ai-graphs", db=db)
        eid = ce["experiment_id"]
        assert tool_run_benchmark_experiment(eid, db=db)["status"] == "completed"
        assert tool_run_baseline_evaluation("ds-cs-ai-graphs", db=db)["status"] == "completed"
        assert tool_run_ablation_study("ds-cs-ai-graphs", db=db)["status"] == "completed"

        assert "metrics" in tool_evaluate_literature_discovery(db=db)
        assert "metrics" in tool_evaluate_evidence_extraction(db=db)
        assert "metrics" in tool_evaluate_evidence_graph(db=db)
        assert "metrics" in tool_evaluate_counterevidence_retrieval(db=db)
        assert "metrics" in tool_evaluate_claim_verification(db=db)
        assert "metrics" in tool_evaluate_research_gap_assessment(db=db)
        assert "metrics" in tool_evaluate_research_report(db=db)

        assert eid in tool_compare_experiments([eid], db=db)["compared"]
        assert tool_perform_statistical_analysis([0.9, 1.0], [0.5, 0.5])["paired_permutation"]["mean_diff"] == 0.45
        assert tool_benchmark_mcp_orchestration()["registered_tools_count"] >= 96
        assert tool_get_experiment_status(eid, db=db)["status"] == "completed"
        assert "statistical_summary" in tool_get_experiment_results(eid, db=db)
    finally:
        db.close()
