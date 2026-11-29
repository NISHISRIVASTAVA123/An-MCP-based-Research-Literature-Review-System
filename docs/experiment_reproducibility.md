# Experiment Reproducibility & Isolation Architecture

## 1. Data Leakage Prevention
- `BenchmarkDataset.corpus_payload` strictly isolates raw input papers, search runs, full-text segments, and candidate topics from reference `BenchmarkAnnotation` records.
- Baseline and ablation engines inside `BaselineAndAblationRunner` (`backend/app/services/evaluation/baselines_and_ablations.py`) execute inside transient SQLAlchemy `StaticPool` in-memory SQLite databases (`sqlite:///:memory:`), guaranteeing zero state leakage across repetitions and zero mutation of `backend/literature_review.db`.

## 2. Deterministic Seed & Version Tracking
Every `Experiment` persists:
- `system_configuration`, `baseline_configurations`, `ablation_configurations`
- `model_configuration` (recording `"engine": "deterministic-v1.0"`, `"llm_enabled": false`, plus transparent `external_llm_cost_note`)
- `random_seed` (`42` default)
- `dataset_version` (`1.0.0` frozen datasets)
- Per-run timestamps, `psutil` RSS memory deltas, SQLAlchemy query counts, and estimated payload token counts.

## 3. Reproducible Export Formats
`ExperimentRunner.export_experiment_results()` supports `json`, `csv`, `markdown`, and `pdf` (built via PyMuPDF `DocumentWriter` & `Story`), persisting timestamped `Phase9ComparisonReport` records in SQLite.
