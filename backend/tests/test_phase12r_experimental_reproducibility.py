"""Phase 12R Stage E/F (P12-R05..R07): Experimental Reproducibility Manifest, Resume Compatibility & Seed=0 Tests."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.app.models.evaluation import BenchmarkAnnotation, BenchmarkDataset, Experiment
from backend.app.services.evaluation.benchmark_input_builder import BenchmarkInputBuilder
from backend.app.services.evaluation.dataset_service import BenchmarkDatasetService
from backend.app.services.evaluation.experiment_runner import ExperimentRunner
from backend.app.services.evaluation.reproducibility import capture_code_identity
from backend.app.services.evaluation.statistics_service import StatisticalAnalysisService
from backend.app.services.persistence.database import init_db


def _setup_eval_db(tmp_path: Path, name: str = "repro.db"):
    eng = create_engine(f"sqlite:///{(tmp_path / name).as_posix()}", connect_args={"check_same_thread": False})
    init_db(eng)
    db = sessionmaker(bind=eng, autoflush=False, autocommit=False)()
    BenchmarkDatasetService(db).ensure_default_benchmarks()
    return eng, db


def test_p12_r07_random_seed_zero_preservation_and_stats(tmp_path: Path):
    """Covers P12-R07: seed=0 is never coerced to 42 in DB, manifest, summary, or statistics."""
    eng, db = _setup_eval_db(tmp_path, "seed0.db")
    try:
        runner = ExperimentRunner(db)
        ds = db.scalars(select(BenchmarkDataset).where(BenchmarkDataset.id == "ds-cs-ai-graphs")).first()
        assert ds is not None
        exp = runner.create_experiment(
            name="Seed Zero Run",
            dataset_ids=[ds.id],
            selected_configurations=["full_framework", "baseline_d_summary"],
            repetitions=1,
            random_seed=0,
        )
        assert exp.random_seed == 0
        manifest = exp.system_configuration["reproducibility_manifest"]
        assert manifest["random_seed"] == 0
        assert "rng_isolation_note" in manifest

        exp = runner.run_experiment(exp.id)
        rep = exp.comparison_reports[-1]
        assert rep.statistical_summary["random_seed"] == 0
        assert exp.system_configuration["reproducibility_manifest"]["random_seed"] == 0

        # StatisticsService seed=0 deterministic and distinct from seed=42 on synthetic variance
        stats = StatisticalAnalysisService()
        vals = [1.0, 2.0, 3.0, 5.0, 8.0, 13.0]
        s0_a = stats.descriptive_stats(vals, seed=0, n_boot=200)
        s0_b = stats.descriptive_stats(vals, seed=0, n_boot=200)
        s42 = stats.descriptive_stats(vals, seed=42, n_boot=200)
        assert s0_a == s0_b
        assert (s0_a["ci95_low"], s0_a["ci95_high"]) != (s42["ci95_low"], s42["ci95_high"])
    finally:
        db.close()
        eng.dispose()


def test_p12_r05_experiment_corpus_cap_enforcement_and_manifest_cross_db_determinism(tmp_path: Path):
    """Covers P12-R05 experiment guards & P12-R06 deterministic cross-DB config_digest + secret stripping."""
    eng1, db1 = _setup_eval_db(tmp_path, "db1.db")
    eng2, db2 = _setup_eval_db(tmp_path, "db2.db")
    try:
        r1 = ExperimentRunner(db1)
        r2 = ExperimentRunner(db2)

        # Reject silently disabling declared/fixed_corpus cap
        with pytest.raises(ValueError, match="enforce_global_canonical_cap"):
            r1.create_experiment(
                name="Uncapped Fixed Corpus",
                dataset_ids=["ds-cs-ai-graphs"],
                evaluation_mode="fixed_corpus",
                system_configuration={"enforce_global_canonical_cap": False},
            )
        with pytest.raises(ValueError, match="enforce_global_canonical_cap"):
            r1.create_experiment(
                name="Uncapped Declared Limit",
                dataset_ids=["ds-cs-ai-graphs"],
                evaluation_mode="live_retrieval",
                system_configuration={"max_papers": 15, "enforce_global_canonical_cap": False},
            )

        # Cross-DB equivalent experiments produce identical canonical content digests (no timestamp pollution)
        e1 = r1.create_experiment(
            name="Cross DB Equal",
            dataset_ids=["ds-cs-ai-graphs"],
            selected_configurations=["full_framework", "baseline_d_summary"],
            include_live_llm=True,
            llm_config={"provider": "groq", "model": "openai/gpt-oss-120b", "api_key": "gsk-secret-value", "max_requests_per_experiment": 5},
            repetitions=1,
            random_seed=7,
        )
        e2 = r2.create_experiment(
            name="Cross DB Equal",
            dataset_ids=["ds-cs-ai-graphs"],
            selected_configurations=["full_framework", "baseline_d_summary"],
            include_live_llm=True,
            llm_config={"provider": "groq", "model": "openai/gpt-oss-120b", "api_key": "gsk-different-secret", "max_requests_per_experiment": 5},
            repetitions=1,
            random_seed=7,
        )
        m1 = e1.system_configuration["reproducibility_manifest"]
        m2 = e2.system_configuration["reproducibility_manifest"]
        assert "gsk-secret-value" not in json.dumps(e1.model_configuration)
        assert "gsk-secret-value" not in json.dumps(m1)
        assert m1["enforce_global_canonical_cap"] is True
        assert m1["dataset_corpus_sha256"] == m2["dataset_corpus_sha256"]
        assert m1["annotation_reference_sha256"] == m2["annotation_reference_sha256"]
        assert m1["model_configuration_digest"] == m2["model_configuration_digest"]
        assert m1["config_digest"] == m2["config_digest"]
        assert m1["observed_usage"] == "pending_execution"
        assert m1["resource_budgets"]["max_requests_per_experiment"] == 5

        #Tampered cap in DB rejected at run_experiment time
        e1_bad_cfg = dict(e1.system_configuration)
        e1_bad_cfg["enforce_global_canonical_cap"] = False
        e1.system_configuration = e1_bad_cfg
        db1.commit()
        with pytest.raises(ValueError, match="enforce_global_canonical_cap"):
            r1.run_experiment(e1.id)
    finally:
        db1.close()
        eng1.dispose()
        db2.close()
        eng2.dispose()


def test_p12_r06_resume_compatibility_tamper_guards_code_digest_and_export(tmp_path: Path):
    """Covers P12-R06: dataset, annotation, methodology, config, seed, source-tree checks, dirty git & exports."""
    # Source digest changes on any service code modification
    svc_copy = tmp_path / "svc_tree"
    svc_copy.mkdir()
    f1 = svc_copy / "alpha.py"
    f1.write_text("VALUE = 1\n", encoding="utf-8")
    cid1 = capture_code_identity(services_root=svc_copy)
    f1.write_text("VALUE = 2\n", encoding="utf-8")
    cid2 = capture_code_identity(services_root=svc_copy)
    assert cid1["source_tree_sha256"] != cid2["source_tree_sha256"]
    assert cid1["git_commit"] != "unavailable"
    assert isinstance(cid1["git_is_dirty"], bool)

    eng, db = _setup_eval_db(tmp_path, "resume_checks.db")
    try:
        runner = ExperimentRunner(db)
        exp = runner.create_experiment(
            name="Resume Validation Study",
            dataset_ids=["ds-cs-ai-graphs"],
            selected_configurations=["full_framework", "baseline_d_summary"],
            repetitions=1,
            random_seed=0,
        )
        # No ground-truth leakage into BenchmarkInputBuilder
        ds = db.get(BenchmarkDataset, "ds-cs-ai-graphs")
        inputs_json = json.dumps(BenchmarkInputBuilder().build_dataset_case_inputs(ds))
        assert "expected_label" not in inputs_json
        assert "expected_metadata" not in inputs_json

        # Complete once, check observed_usage populated and config_digest preserved
        orig_digest = exp.system_configuration["reproducibility_manifest"]["config_digest"]
        exp = runner.run_experiment(exp.id)
        m_after = exp.system_configuration["reproducibility_manifest"]
        assert m_after["config_digest"] == orig_digest
        assert m_after["observed_usage"]["hosted_llm_tokens"] == "not_applicable_offline"
        assert m_after["observed_usage"]["hosted_cost_usd"] == "0.00_offline"

        # Exports surface reproducibility metadata
        exp_json = json.loads(runner.export_experiment_results(exp.id, "json")["bytes"].decode("utf-8"))
        assert exp_json["summary"]["reproducibility_manifest"]["config_digest"] == orig_digest

        # Seed / config mutation blocked on resume
        exp.random_seed = 99
        db.commit()
        with pytest.raises(ValueError, match="random_seed changed"):
            runner.resume_experiment(exp.id)
        exp.random_seed = 0
        db.commit()

        # Methodology mismatch blocked on resume
        with patch(
            "backend.app.services.evaluation.reproducibility.current_methodology_versions",
            return_value={"coverage": "cov-v9.9"},
        ):
            with pytest.raises(ValueError, match="methodology or prompt versions changed"):
                runner.resume_experiment(exp.id)

        # Source tree code mismatch blocked on resume
        with patch(
            "backend.app.services.evaluation.reproducibility.capture_code_identity",
            return_value={"git_commit": "abc", "git_branch": "main", "git_is_dirty": True, "source_tree_sha256": "deadbeef"},
        ):
            with pytest.raises(ValueError, match="backend service code modified"):
                runner.resume_experiment(exp.id)

        # Reference annotation change blocked on resume
        ann = db.scalars(select(BenchmarkAnnotation).where(BenchmarkAnnotation.dataset_id == "ds-cs-ai-graphs")).first()
        orig_lbl = ann.expected_label
        ann.expected_label = "already_addressed_or_substantially_resolved" if orig_lbl != "already_addressed_or_substantially_resolved" else "strong_research_opportunity"
        db.commit()
        with pytest.raises(ValueError, match="reference annotations"):
            runner.resume_experiment(exp.id)
        ann.expected_label = orig_lbl
        db.commit()

        # Dataset corpus change blocked on resume
        orig_payload = dict(ds.corpus_payload)
        ds.corpus_payload = {**orig_payload, "tampered": True}
        db.commit()
        with pytest.raises(ValueError, match="corpus content changed"):
            runner.resume_experiment(exp.id)
        ds.corpus_payload = orig_payload
        db.commit()

        # Legacy pre-P12R manifest compatibility preserves resume cleanly
        legacy_cfg = dict(exp.system_configuration)
        legacy_cfg["reproducibility_manifest"] = {"random_seed": 0, "dataset_versions": {ds.id: ds.version}}
        exp.system_configuration = legacy_cfg
        db.commit()
        resumed = runner.resume_experiment(exp.id)
        assert "legacy_manifest_without_checksums" in (resumed.known_limitations or [])
    finally:
        db.close()
        eng.dispose()
