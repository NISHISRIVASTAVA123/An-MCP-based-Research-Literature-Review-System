"""Phase 12 Track 12H: Phase 9 Experimental Reproducibility & Fair-Control Verification."""

from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.app.models.research_request import ResearchRequest
from backend.app.services.evaluation.dataset_service import BenchmarkDatasetService
from backend.app.services.evaluation.experiment_runner import ExperimentRunner
from backend.app.services.evaluation.metrics_service import MetricsService
from backend.app.services.persistence.database import init_db


def test_phase12_experimental_reproducibility_and_false_gap_isolation(tmp_path: Path):
    """Verifies frozen datasets, seed reproducibility, config manifests, DB isolation, and exact false_gap_rate math."""
    eng = create_engine(f"sqlite:///{(tmp_path / 'exp_ctrl.db').as_posix()}", connect_args={"check_same_thread": False})
    init_db(eng)
    db = sessionmaker(bind=eng, autoflush=False, autocommit=False)()
    try:
        ds_svc = BenchmarkDatasetService(db)
        ds_svc.ensure_default_benchmarks()
        datasets = [d for d in db.scalars(select(BenchmarkDatasetService(db).repo.list_datasets()[0].__class__)).all() if d.dataset_source == "curated_evaluation_corpus"]
        assert len(datasets) == 4
        assert all(d.version == "v1.0-frozen" for d in datasets)

        runner = ExperimentRunner(db)
        exp1 = runner.create_experiment(
            name="Repro Run 1",
            experiment_type="comparative_benchmark",
            dataset_ids=[datasets[0].id],
            selected_configurations=["full_framework", "baseline_d_summary", "ablation_no_counterevidence"],
            repetitions=1,
            random_seed=42,
        )
        manifest = (exp1.system_configuration or {}).get("reproducibility_manifest") or {}
        assert manifest.get("random_seed") == 42
        assert manifest.get("methodology_versions", {}).get("coverage") == "cov-v1.0"
        assert manifest.get("dataset_versions", {}).get(datasets[0].id) == "v1.0-frozen"

        runner.run_experiment(exp1.id)
        db.expire_all()
        exp1_runs = {r.configuration_name: r for r in exp1.runs}

        exp2 = runner.create_experiment(
            name="Repro Run 2",
            experiment_type="comparative_benchmark",
            dataset_ids=[datasets[0].id],
            selected_configurations=["full_framework", "baseline_d_summary", "ablation_no_counterevidence"],
            repetitions=1,
            random_seed=42,
        )
        runner.run_experiment(exp2.id)
        db.expire_all()
        exp2_runs = {r.configuration_name: r for r in exp2.runs}

        for cfg in ("full_framework", "baseline_d_summary", "ablation_no_counterevidence"):
            assert exp1_runs[cfg].raw_outputs == exp2_runs[cfg].raw_outputs

        # Ephemeral benchmark execution must not pollute primary DB ResearchRequest rows
        assert len(list(db.scalars(select(ResearchRequest)).all())) == 0

        # Exact MetricsService.false_gap_rate denominator check (non-gap items falsely promoted to positive gap labels)
        fg = MetricsService().false_gap_rate(
            expected_is_gap=[False, False, True, False],
            predicted_classes=[
                "strong_research_opportunity",
                "already_addressed_or_substantially_resolved",
                "strong_research_opportunity",
                "promising_requires_further_investigation",
            ],
        )
        assert fg["false_gap_rate"] == round(2 / 3, 4)
        assert fg["false_positives"] == 2
        assert fg["non_gap_cases"] == 3
    finally:
        db.close()
        eng.dispose()
