"""Persistence Repository for Phase 9 Datasets, Experiments, Metrics & Human Evaluations."""

from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.models.evaluation import (
    BenchmarkDataset,
    BenchmarkAnnotation,
    Experiment,
    ExperimentRun,
    EvaluationResult,
    HumanEvaluationRecord,
    Phase9ComparisonReport,
    LiveLLMPrediction,
)


class EvaluationRepository:
    """Data-access layer for reproducible benchmarking, runs, metrics & reviewer ratings."""

    def __init__(self, db: Session):
        self.db = db

    def get_dataset(self, dataset_id: str) -> Optional[BenchmarkDataset]:
        return self.db.get(BenchmarkDataset, dataset_id)

    def list_datasets(self) -> List[BenchmarkDataset]:
        return list(
            self.db.scalars(select(BenchmarkDataset).order_by(BenchmarkDataset.created_at.desc())).all()
        )

    def create_dataset(self, payload: Dict[str, Any]) -> BenchmarkDataset:
        ds = BenchmarkDataset(**payload)
        self.db.add(ds)
        self.db.commit()
        self.db.refresh(ds)
        return ds

    def add_annotation(self, dataset_id: str, payload: Dict[str, Any]) -> BenchmarkAnnotation:
        ann = BenchmarkAnnotation(dataset_id=dataset_id, **payload)
        self.db.add(ann)
        self.db.commit()
        self.db.refresh(ann)
        return ann

    def list_annotations(self, dataset_id: str) -> List[BenchmarkAnnotation]:
        return list(
            self.db.scalars(
                select(BenchmarkAnnotation).where(BenchmarkAnnotation.dataset_id == dataset_id)
            ).all()
        )

    def create_experiment(self, payload: Dict[str, Any]) -> Experiment:
        exp = Experiment(**payload)
        self.db.add(exp)
        self.db.commit()
        self.db.refresh(exp)
        return exp

    def get_experiment(self, experiment_id: str) -> Optional[Experiment]:
        return self.db.get(Experiment, experiment_id)

    def list_experiments(self, limit: int = 50, offset: int = 0) -> List[Experiment]:
        return list(
            self.db.scalars(
                select(Experiment).order_by(desc(Experiment.created_at)).offset(offset).limit(limit)
            ).all()
        )

    def save_run(self, payload: Dict[str, Any]) -> ExperimentRun:
        run = ExperimentRun(**payload)
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return run

    def save_results_batch(self, rows: List[Dict[str, Any]]) -> List[EvaluationResult]:
        created = []
        for r in rows:
            er = EvaluationResult(**r)
            self.db.add(er)
            created.append(er)
        self.db.commit()
        return created

    def save_comparison_report(self, payload: Dict[str, Any]) -> Phase9ComparisonReport:
        rep = Phase9ComparisonReport(**payload)
        self.db.add(rep)
        self.db.commit()
        self.db.refresh(rep)
        return rep

    def save_human_evaluation(self, payload: Dict[str, Any]) -> HumanEvaluationRecord:
        rec = HumanEvaluationRecord(**payload)
        self.db.add(rec)
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def list_human_evaluations(self, experiment_id: Optional[str] = None) -> List[HumanEvaluationRecord]:
        stmt = select(HumanEvaluationRecord).order_by(desc(HumanEvaluationRecord.created_at))
        if experiment_id:
            stmt = stmt.where(HumanEvaluationRecord.experiment_id == experiment_id)
        return list(self.db.scalars(stmt).all())

    def list_live_predictions(self, experiment_id: str) -> List[LiveLLMPrediction]:
        return list(
            self.db.scalars(
                select(LiveLLMPrediction)
                .where(LiveLLMPrediction.experiment_id == experiment_id)
                .order_by(LiveLLMPrediction.repetition_number.asc(), LiveLLMPrediction.created_at.asc())
            ).all()
        )
