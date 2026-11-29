"""FastAPI REST Endpoints for Phase 9 Experimental Evaluation, Benchmarking & Ablations."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from backend.app.services.persistence.database import get_db
from backend.app.services.persistence.evaluation_repository import EvaluationRepository
from backend.app.services.evaluation.dataset_service import BenchmarkDatasetService
from backend.app.services.evaluation.metrics_service import METRIC_REGISTRY
from backend.app.services.evaluation.experiment_runner import ExperimentRunner, HUMAN_EVAL_DIMENSIONS
from backend.app.services.evaluation.mcp_and_robustness_service import McpAndRobustnessEvaluator
from backend.app.schemas.evaluation import (
    BenchmarkDatasetCreateRequest,
    BenchmarkAnnotationCreateRequest,
    ExperimentCreateRequest,
    HumanEvaluationSubmitRequest,
    BenchmarkDatasetResponse,
    BenchmarkAnnotationResponse,
    ExperimentSummaryResponse,
    ExperimentDetailResponse,
    ExperimentRunResponse,
    EvaluationResultResponse,
    Phase9ComparisonReportResponse,
    HumanEvaluationResponse,
)

router = APIRouter(prefix="/api/evaluation", tags=["Experimental Evaluation & Benchmarking (Phase 9)"])


def _serialize_dataset(ds, repo: EvaluationRepository) -> BenchmarkDatasetResponse:
    resp = BenchmarkDatasetResponse.model_validate(ds)
    resp.annotations_count = len(repo.list_annotations(ds.id))
    resp.papers_count = len((ds.corpus_payload or {}).get("papers", []))
    return resp


def _serialize_exp_detail(exp) -> ExperimentDetailResponse:
    summary = ExperimentSummaryResponse.model_validate(exp)
    det = ExperimentDetailResponse(
        **summary.model_dump(),
        system_configuration=exp.system_configuration or {},
        baseline_configurations=exp.baseline_configurations or [],
        ablation_configurations=exp.ablation_configurations or [],
        model_configuration=exp.model_configuration or {},
        runs=[ExperimentRunResponse.model_validate(r) for r in (exp.runs or [])],
        results=[EvaluationResultResponse.model_validate(er) for er in (exp.results or [])],
        comparison_reports=[Phase9ComparisonReportResponse.model_validate(cr) for cr in (exp.comparison_reports or [])],
    )
    return det


# ==========================================
# 1. Benchmark Datasets & Annotations
# ==========================================

@router.get("/datasets", response_model=List[BenchmarkDatasetResponse], summary="List benchmark datasets (initializes 4-domain frozen suite)")
def list_datasets(db: Session = Depends(get_db)):
    svc = BenchmarkDatasetService(db)
    svc.ensure_default_benchmarks()
    repo = EvaluationRepository(db)
    return [_serialize_dataset(d, repo) for d in repo.list_datasets()]


@router.post("/datasets", response_model=BenchmarkDatasetResponse, status_code=status.HTTP_201_CREATED, summary="Register a custom frozen benchmark dataset")
def create_dataset(payload: BenchmarkDatasetCreateRequest, db: Session = Depends(get_db)):
    repo = EvaluationRepository(db)
    ds = repo.create_dataset(payload.model_dump())
    return _serialize_dataset(ds, repo)


@router.post("/datasets/snapshot/{request_id}", response_model=BenchmarkDatasetResponse, status_code=status.HTTP_201_CREATED, summary="Create a leakage-isolated snapshot from an existing ResearchRequest")
def snapshot_dataset(request_id: str, name: Optional[str] = Query(None), db: Session = Depends(get_db)):
    try:
        ds = BenchmarkDatasetService(db).snapshot_existing_request(request_id, name=name)
        return _serialize_dataset(ds, EvaluationRepository(db))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/datasets/{dataset_id}/validate", summary="Validate benchmark dataset schema, freeze flag & annotations")
def validate_dataset(dataset_id: str, db: Session = Depends(get_db)):
    try:
        return BenchmarkDatasetService(db).validate_dataset(dataset_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/datasets/{dataset_id}/annotations", response_model=BenchmarkAnnotationResponse, status_code=status.HTTP_201_CREATED, summary="Add ground-truth annotation to a benchmark dataset")
def add_annotation(dataset_id: str, payload: BenchmarkAnnotationCreateRequest, db: Session = Depends(get_db)):
    repo = EvaluationRepository(db)
    if not repo.get_dataset(dataset_id):
        raise HTTPException(status_code=404, detail=f"BenchmarkDataset '{dataset_id}' not found.")
    ann = repo.add_annotation(dataset_id, payload.model_dump())
    return BenchmarkAnnotationResponse.model_validate(ann)


@router.get("/datasets/{dataset_id}/annotations", response_model=List[BenchmarkAnnotationResponse], summary="List annotations for a benchmark dataset")
def list_annotations(dataset_id: str, db: Session = Depends(get_db)):
    return [BenchmarkAnnotationResponse.model_validate(a) for a in EvaluationRepository(db).list_annotations(dataset_id)]


# ==========================================
# 2. Experiments, Baselines & Ablations
# ==========================================

@router.get("/metrics/registry", summary="List formal metric definitions, formulas & interpretations")
def get_metric_registry():
    return {"metrics": METRIC_REGISTRY, "human_rubric_dimensions": HUMAN_EVAL_DIMENSIONS}


@router.post("/experiments", response_model=ExperimentDetailResponse, status_code=status.HTTP_201_CREATED, summary="Create a reproducible evaluation experiment")
def create_experiment(payload: ExperimentCreateRequest, db: Session = Depends(get_db)):
    try:
        exp = ExperimentRunner(db).create_experiment(**payload.model_dump())
        return _serialize_exp_detail(exp)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/experiments/{experiment_id}/run", response_model=ExperimentDetailResponse, summary="Execute configured experiment, baselines, ablations & statistical analysis")
def run_experiment(experiment_id: str, db: Session = Depends(get_db)):
    try:
        exp = ExperimentRunner(db).run_experiment(experiment_id)
        return _serialize_exp_detail(exp)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/experiments/{experiment_id}/cancel", response_model=ExperimentSummaryResponse, summary="Cancel an experiment safely preserving completed runs")
def cancel_experiment(experiment_id: str, db: Session = Depends(get_db)):
    try:
        return ExperimentSummaryResponse.model_validate(ExperimentRunner(db).cancel_experiment(experiment_id))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/experiments", response_model=List[ExperimentSummaryResponse], summary="List evaluation experiments")
def list_experiments(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    return [ExperimentSummaryResponse.model_validate(e) for e in EvaluationRepository(db).list_experiments(limit, offset)]


@router.get("/experiments/{experiment_id}", response_model=ExperimentDetailResponse, summary="Retrieve full experiment runs, metric breakdown, statistics & calibration")
def get_experiment(experiment_id: str, db: Session = Depends(get_db)):
    exp = EvaluationRepository(db).get_experiment(experiment_id)
    if not exp:
        raise HTTPException(status_code=404, detail=f"Experiment '{experiment_id}' not found.")
    return _serialize_exp_detail(exp)


@router.get("/experiments/{experiment_id}/export", summary="Export experiment results in JSON, CSV, Markdown, or PDF")
def export_experiment(experiment_id: str, format: str = Query("json"), db: Session = Depends(get_db)):
    try:
        out = ExperimentRunner(db).export_experiment_results(experiment_id, export_format=format)
        return Response(
            content=out["bytes"],
            media_type=out["media_type"],
            headers={"Content-Disposition": f'attachment; filename="{out["filename"]}"'},
        )
    except ValueError as e:
        code = 404 if "not found" in str(e).lower() else 400
        raise HTTPException(status_code=code, detail=str(e))


# ==========================================
# 3. MCP Architecture, Robustness & Human Eval
# ==========================================

@router.post("/mcp-benchmark", summary="Execute live MCP orchestration vs direct service call benchmark")
def run_mcp_benchmark():
    return McpAndRobustnessEvaluator().benchmark_mcp_architecture()


@router.post("/robustness-stress", summary="Execute automated failure-injection & fail-closed robustness tests")
def run_robustness_stress():
    return McpAndRobustnessEvaluator().run_robustness_stress_suite()


@router.post("/human-evaluations", response_model=HumanEvaluationResponse, status_code=status.HTTP_201_CREATED, summary="Submit genuine blinded human reviewer rubric scores (1–5 scale)")
def submit_human_evaluation(payload: HumanEvaluationSubmitRequest, db: Session = Depends(get_db)):
    vals = [float(v) for v in (payload.scores or {}).values()]
    mean_sc = round(sum(vals) / len(vals), 3) if vals else 0.0
    rec = EvaluationRepository(db).save_human_evaluation({
        **payload.model_dump(),
        "overall_mean": mean_sc,
    })
    return HumanEvaluationResponse.model_validate(rec)


@router.get("/human-evaluations/summary", summary="Get human evaluation summary & Cohen's/Fleiss' inter-rater Kappa")
def get_human_eval_summary(experiment_id: Optional[str] = Query(None), db: Session = Depends(get_db)):
    return {
        "summary": ExperimentRunner(db).compute_human_evaluation_summary(experiment_id=experiment_id),
        "records": [
            HumanEvaluationResponse.model_validate(r)
            for r in EvaluationRepository(db).list_human_evaluations(experiment_id=experiment_id)
        ],
    }
