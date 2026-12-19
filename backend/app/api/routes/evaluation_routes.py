"""FastAPI REST Endpoints for Phase 9 Experimental Evaluation, Benchmarking & Ablations."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status, Body
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.services.persistence.database import get_db
from backend.app.services.persistence.evaluation_repository import EvaluationRepository
from backend.app.services.evaluation.dataset_service import BenchmarkDatasetService
from backend.app.services.evaluation.metrics_service import METRIC_REGISTRY
from backend.app.services.evaluation.metric_registry import (
    CONFIGURATION_METADATA,
    resolve_metric_definition,
)
from backend.app.services.evaluation.metric_detail_service import MetricDetailService
from backend.app.services.evaluation.experiment_runner import ExperimentRunner, HUMAN_EVAL_DIMENSIONS
from backend.app.services.evaluation.mcp_and_robustness_service import McpAndRobustnessEvaluator
from backend.app.services.evaluation.live_llm.provider_registry import (
    get_provider_adapter,
    list_supported_providers,
)
from backend.app.services.evaluation.live_llm.quota_manager import RequestQuotaManager
from backend.app.services.evaluation.live_llm.exceptions import LiveLLMError
from backend.app.schemas.evaluation import (
    BenchmarkDatasetCreateRequest,
    BenchmarkAnnotationCreateRequest,
    ExperimentCreateRequest,
    ExperimentEstimateRequest,
    ExperimentRunActionRequest,
    LiveLLMTestConnectionRequest,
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
    return {
        "metrics": METRIC_REGISTRY,
        "configurations": CONFIGURATION_METADATA,
        "human_rubric_dimensions": HUMAN_EVAL_DIMENSIONS,
    }


@router.get("/metrics/definitions", summary="List full structured metric definitions, slugs, aliases & configuration names")
def list_metric_definitions(db: Session = Depends(get_db)):
    return MetricDetailService(db).get_definitions_catalog()


@router.get("/metrics/definitions/{metric_id}", summary="Get structured metric metadata definition by ID, alias, or URL slug")
def get_metric_definition(metric_id: str):
    defn = resolve_metric_definition(metric_id)
    if not defn:
        raise HTTPException(status_code=404, detail=f"Metric '{metric_id}' not found in metric registry.")
    return defn


@router.get("/experiments/{experiment_id}/metrics/{metric_id}", summary="Get metric detail, observed result, formula breakdown, comparisons & interpretation")
def get_experiment_metric_detail(
    experiment_id: str,
    metric_id: str,
    config: Optional[str] = Query(None, description="Selected evaluation configuration ID"),
    run_id: Optional[str] = Query(None, description="Optional specific ExperimentRun ID"),
    domain: Optional[str] = Query(None, description="Optional benchmark domain filter"),
    db: Session = Depends(get_db),
):
    try:
        return MetricDetailService(db).get_experiment_metric_detail(
            experiment_id=experiment_id,
            metric_id_or_slug=metric_id,
            config_name=config,
            run_id=run_id,
            domain=domain,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/experiments/{experiment_id}/metrics/{metric_id}/comparisons", summary="Get baseline, ablation & domain comparisons for a specific experiment metric")
def get_experiment_metric_comparisons(
    experiment_id: str,
    metric_id: str,
    config: Optional[str] = Query(None),
    run_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    try:
        det = MetricDetailService(db).get_experiment_metric_detail(
            experiment_id=experiment_id,
            metric_id_or_slug=metric_id,
            config_name=config,
            run_id=run_id,
        )
        return {
            "experiment_id": experiment_id,
            "metric_id": det["definition"]["id"],
            "display_name": det["definition"]["displayName"],
            "selected_configuration": det["context"]["selected_configuration"],
            "comparisons": det["comparisons"],
            "domain_breakdown": det["domain_breakdown"],
            "statistical_reliability": det["statistical_reliability"],
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/experiments", response_model=ExperimentDetailResponse, status_code=status.HTTP_201_CREATED, summary="Create a reproducible evaluation experiment")
def create_experiment(payload: ExperimentCreateRequest, db: Session = Depends(get_db)):
    try:
        data = payload.model_dump()
        if payload.llm_config is not None:
            data["llm_config"] = payload.llm_config.model_dump(exclude={"api_key"})
        exp = ExperimentRunner(db).create_experiment(**data)
        return _serialize_exp_detail(exp)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/llm-status", summary="Get non-secret Live LLM evaluation availability, providers & local budget status")
def get_llm_status():
    quota = RequestQuotaManager()
    return {
        "llm_enabled": settings.LLM_ENABLED,
        "default_credentials_configured": bool(settings.LLM_API_KEY and settings.LLM_API_KEY.strip()),
        "configured_provider": settings.LLM_PROVIDER or "",
        "configured_model": settings.LLM_MODEL or "",
        "local_inference_configured": (settings.LLM_PROVIDER or "").lower() == "ollama",
        "allow_paid_usage": settings.LLM_ALLOW_PAID_USAGE,
        "supported_providers": list_supported_providers(),
        "quota_limits": {
            "max_requests_per_minute": settings.LLM_MAX_REQUESTS_PER_MINUTE,
            "max_requests_per_experiment": settings.LLM_MAX_REQUESTS_PER_EXPERIMENT,
            "max_requests_per_day": settings.LLM_MAX_REQUESTS_PER_DAY,
            "max_input_tokens_per_request": settings.LLM_MAX_INPUT_TOKENS_PER_REQUEST,
            "max_total_tokens_per_experiment": settings.LLM_MAX_TOTAL_TOKENS_PER_EXPERIMENT,
        },
        "quota_usage": quota.get_status(),
        "billing_notice": "Application request limits cannot guarantee zero provider billing; verify your provider tier and caps.",
    }


@router.post("/llm/test-connection", summary="Explicitly test connectivity with a selected Live LLM provider/model")
async def test_llm_connection(payload: LiveLLMTestConnectionRequest):
    quota = RequestQuotaManager()
    api_key = payload.api_key or (settings.LLM_API_KEY or None)
    try:
        pricing_status = quota.check_model_pricing_policy(
            payload.provider, payload.model, allow_paid_usage=payload.allow_paid_usage
        )
        quota.check_pre_request_budget(estimated_input_tokens=32)
        adapter = get_provider_adapter(payload.provider)
        res = await adapter.test_connection(
            model=payload.model,
            api_key=api_key,
            base_url=payload.base_url,
        )
        quota.record_attempt(
            succeeded=True,
            input_tokens=res.get("input_tokens"),
            output_tokens=res.get("output_tokens"),
        )
        return {**res, "pricing_status": pricing_status, "quota_usage": quota.get_status()}
    except LiveLLMError as exc:
        if exc.category not in ("invalid_configuration", "quota_exhausted"):
            quota.record_attempt(succeeded=False)
        raise HTTPException(status_code=400, detail=exc.to_dict())


@router.post("/experiments/estimate", summary="Estimate Live LLM request counts & token usage before execution")
def estimate_experiment(payload: ExperimentEstimateRequest, db: Session = Depends(get_db)):
    try:
        return ExperimentRunner(db).estimate_experiment(**payload.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/experiments/{experiment_id}/run", response_model=ExperimentDetailResponse, summary="Execute configured experiment, baselines, ablations & statistical analysis")
def run_experiment(
    experiment_id: str,
    payload: Optional[ExperimentRunActionRequest] = Body(default=None),
    db: Session = Depends(get_db),
):
    try:
        api_key = payload.api_key if payload else None
        exp = ExperimentRunner(db).run_experiment(experiment_id, transient_api_key=api_key)
        return _serialize_exp_detail(exp)
    except ValueError as e:
        code = 404 if "not found" in str(e).lower() else 400
        raise HTTPException(status_code=code, detail=str(e))


@router.post("/experiments/{experiment_id}/resume", response_model=ExperimentDetailResponse, summary="Resume a paused or partially completed experiment without duplicating finished cases")
def resume_experiment(
    experiment_id: str,
    payload: Optional[ExperimentRunActionRequest] = Body(default=None),
    db: Session = Depends(get_db),
):
    try:
        api_key = payload.api_key if payload else None
        exp = ExperimentRunner(db).resume_experiment(experiment_id, transient_api_key=api_key)
        return _serialize_exp_detail(exp)
    except ValueError as e:
        code = 404 if "not found" in str(e).lower() else 400
        raise HTTPException(status_code=code, detail=str(e))


@router.get("/experiments/{experiment_id}/cases", summary="Retrieve case-by-case Framework vs Live LLM comparison details")
def get_experiment_cases(experiment_id: str, db: Session = Depends(get_db)):
    repo = EvaluationRepository(db)
    exp = repo.get_experiment(experiment_id)
    if not exp:
        raise HTTPException(status_code=404, detail=f"Experiment '{experiment_id}' not found.")
    rep = exp.comparison_reports[-1] if exp.comparison_reports else None
    summary = rep.statistical_summary if rep else {}
    return {
        "experiment_id": exp.id,
        "status": exp.status,
        "case_comparisons": summary.get("case_comparisons", []),
        "live_predictions_count": len(repo.list_live_predictions(exp.id)),
    }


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
