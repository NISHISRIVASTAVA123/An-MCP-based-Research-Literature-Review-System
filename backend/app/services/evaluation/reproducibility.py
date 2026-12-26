"""Experimental Reproducibility Manifest, Deterministic Checksums & Resume Validation (Phase 12R)."""

import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
from typing import Any, Dict, List, Optional

import numpy as np

from backend.app.services.assessment.coverage_service import COVERAGE_METHODOLOGY_VERSION
from backend.app.services.evaluation.benchmark_input_builder import CONTEXT_PREP_VERSION
from backend.app.services.evaluation.live_llm.prompt_templates import PROMPT_VERSIONS, TAXONOMY_VERSION

_MANIFEST_SCHEMA_VERSION = "p12r-manifest-v1.0"
_REPO_ROOT = Path(__file__).resolve().parents[4]
_SERVICES_ROOT = Path(__file__).resolve().parents[1]


def canonical_sha256(payload: Any) -> str:
    """Computes deterministic SHA-256 over canonical JSON with sorted keys."""
    serialized = json.dumps(payload, sort_keys=True, ensure_ascii=True, separators=(",", ":"), default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def compute_dataset_corpus_sha256(dataset: Any) -> str:
    """Hashes frozen dataset corpus content without timestamps or reference annotations."""
    return canonical_sha256({
        "id": dataset.id,
        "name": dataset.name,
        "domain": dataset.domain,
        "version": dataset.version,
        "dataset_source": getattr(dataset, "dataset_source", None),
        "is_frozen": bool(getattr(dataset, "is_frozen", True)),
        "research_topic": dataset.research_topic,
        "research_objective": getattr(dataset, "research_objective", ""),
        "research_questions": list(getattr(dataset, "research_questions", None) or []),
        "corpus_payload": dict(getattr(dataset, "corpus_payload", None) or {}),
        "inclusion_criteria": list(getattr(dataset, "inclusion_criteria", None) or []),
    })


def compute_annotations_reference_sha256(annotations: List[Any]) -> str:
    """Hashes reference annotations separately for tamper/resume detection without prompt leakage."""
    rows = sorted(
        [
            {
                "target_entity_type": a.target_entity_type,
                "target_ref": a.target_ref,
                "expected_label": a.expected_label,
                "expected_metadata": dict(getattr(a, "expected_metadata", None) or {}),
                "annotator_id": getattr(a, "annotator_id", ""),
                "annotator_type": getattr(a, "annotator_type", ""),
            }
            for a in annotations
        ],
        key=lambda r: (r["target_entity_type"], r["target_ref"], r["annotator_id"], r["expected_label"]),
    )
    return canonical_sha256(rows)


def capture_code_identity(repo_root: Optional[Path] = None, services_root: Optional[Path] = None) -> Dict[str, Any]:
    """Captures Git HEAD/branch/dirty state plus content hash of backend services."""
    r_root = repo_root or _REPO_ROOT
    s_root = services_root or _SERVICES_ROOT

    git_commit = "unavailable"
    git_branch = "unavailable"
    git_is_dirty: Optional[bool] = None
    try:
        head_p = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(r_root),
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if head_p.returncode == 0 and head_p.stdout.strip():
            git_commit = head_p.stdout.strip()
        br_p = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=str(r_root),
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if br_p.returncode == 0 and br_p.stdout.strip():
            git_branch = br_p.stdout.strip()
        st_p = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(r_root),
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if st_p.returncode == 0:
            git_is_dirty = bool(st_p.stdout.strip())
    except Exception:
        pass

    tree_entries: List[List[str]] = []
    if s_root.exists():
        for py_file in sorted(s_root.rglob("*.py")):
            rel = py_file.relative_to(s_root).as_posix()
            digest = hashlib.sha256(py_file.read_bytes()).hexdigest()
            tree_entries.append([rel, digest])

    return {
        "git_commit": git_commit,
        "git_branch": git_branch,
        "git_is_dirty": git_is_dirty,
        "source_tree_sha256": canonical_sha256(tree_entries),
    }


def current_methodology_versions(include_live_llm: bool = False) -> Dict[str, Any]:
    """Returns canonical methodology, prompt, and metric versions."""
    return {
        "coverage": COVERAGE_METHODOLOGY_VERSION,
        "gap_assessment": "p7-v1.0",
        "benchmark_context_prep": CONTEXT_PREP_VERSION,
        "taxonomy": TAXONOMY_VERSION,
        "metric_registry": "phase9-v1.1",
        "live_prompt_versions": dict(PROMPT_VERSIONS) if include_live_llm else None,
    }


def build_reproducibility_manifest(
    *,
    resolved_datasets: List[Any],
    annotations_by_dataset: Dict[str, List[Any]],
    experiment_type: str,
    evaluation_mode: str,
    execution_profile: str,
    selected_configurations: Optional[List[str]],
    baseline_configurations: List[str],
    ablation_configurations: List[str],
    model_configuration: Dict[str, Any],
    safe_llm_cfg: Optional[Dict[str, Any]],
    include_live_llm: bool,
    repetitions: int,
    random_seed: int,
    enforce_global_canonical_cap: bool,
    declared_corpus_limit: Optional[int],
    code_identity: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Constructs complete, secret-free reproducibility manifest excluding volatile run fields."""
    norm_seed = 42 if random_seed is None else int(random_seed)
    code_id = code_identity or capture_code_identity()
    meth = current_methodology_versions(include_live_llm=include_live_llm)

    ds_versions = {d.id: d.version for d in resolved_datasets}
    ds_corpus_hashes = {d.id: compute_dataset_corpus_sha256(d) for d in resolved_datasets}
    ds_annotation_hashes = {
        d.id: compute_annotations_reference_sha256(annotations_by_dataset.get(d.id, []))
        for d in resolved_datasets
    }

    sanitized_model_cfg = {k: v for k, v in (model_configuration or {}).items() if k != "api_key"}
    if isinstance(sanitized_model_cfg.get("live_llm_config"), dict):
        sanitized_model_cfg["live_llm_config"] = {
            k: v for k, v in sanitized_model_cfg["live_llm_config"].items() if k != "api_key"
        }
    model_cfg_digest = canonical_sha256(sanitized_model_cfg)

    resource_budgets: Any = "not_applicable_offline"
    if include_live_llm and safe_llm_cfg:
        resource_budgets = {
            "provider": safe_llm_cfg.get("provider"),
            "model": safe_llm_cfg.get("model"),
            "execution_mode": safe_llm_cfg.get("execution_mode", "fresh"),
            "execution_profile": safe_llm_cfg.get("execution_profile", execution_profile),
            "temperature": safe_llm_cfg.get("temperature", 0.0),
            "max_output_tokens": safe_llm_cfg.get("max_output_tokens"),
            "max_requests_per_experiment": safe_llm_cfg.get("max_requests_per_experiment"),
            "max_requests_per_minute": safe_llm_cfg.get("max_requests_per_minute"),
            "max_requests_per_day": safe_llm_cfg.get("max_requests_per_day"),
            "allow_paid_usage": bool(safe_llm_cfg.get("allow_paid_usage", False)),
            "use_cache": bool(safe_llm_cfg.get("use_cache", False)),
        }

    immutable_spec = {
        "schema_version": _MANIFEST_SCHEMA_VERSION,
        "experiment_type": experiment_type,
        "evaluation_mode": evaluation_mode,
        "execution_profile": execution_profile,
        "selected_configurations": selected_configurations,
        "baseline_configurations": list(baseline_configurations),
        "ablation_configurations": list(ablation_configurations),
        "repetitions": int(repetitions),
        "random_seed": norm_seed,
        "enforce_global_canonical_cap": bool(enforce_global_canonical_cap),
        "declared_corpus_limit": declared_corpus_limit,
        "methodology_versions": meth,
        "dataset_versions": ds_versions,
        "dataset_corpus_sha256": ds_corpus_hashes,
        "annotation_reference_sha256": ds_annotation_hashes,
        "model_configuration_digest": model_cfg_digest,
        "code_identity": code_id,
    }
    config_digest = canonical_sha256(immutable_spec)

    return {
        **immutable_spec,
        "config_digest": config_digest,
        "python_version": sys.version.split()[0],
        "numpy_version": np.__version__,
        "platform": platform.platform(),
        "rng_isolation_note": (
            "Sequential single-threaded RNG seeding (`random` and `np.random` seeded at run start plus "
            "isolated `np.random.default_rng(seed)` per statistical test); concurrent multi-experiment "
            "execution or external hosted LLM inference cannot guarantee bitwise RNG determinism."
        ),
        "resource_budgets": resource_budgets,
        "observed_usage": "pending_execution",
        "is_manifest_immutable": True,
    }


def validate_resume_compatibility(
    *,
    exp: Any,
    resolved_datasets: List[Any],
    annotations_by_dataset: Dict[str, List[Any]],
    code_identity: Optional[Dict[str, Any]] = None,
) -> Optional[str]:
    """Validates dataset, annotation, methodology, config, seed, and code digests before resume.

    Returns a non-blocking note if legacy manifest lacks checksums; raises ValueError on mismatch.
    """
    sys_cfg = dict(getattr(exp, "system_configuration", None) or {})
    manifest = dict(sys_cfg.get("reproducibility_manifest") or {})

    if "dataset_corpus_sha256" not in manifest:
        return "legacy_manifest_without_checksums"

    # Seed, corpus-cap flag, and config consistency checks
    manifest_seed = manifest.get("random_seed")
    expected_seed = 42 if exp.random_seed is None else int(exp.random_seed)
    if manifest_seed is not None and int(manifest_seed) != expected_seed:
        raise ValueError(
            f"Cannot resume experiment '{exp.id}': random_seed changed ({manifest_seed} -> {expected_seed})."
        )

    manifest_cap = manifest.get("enforce_global_canonical_cap")
    cfg_cap = sys_cfg.get("enforce_global_canonical_cap")
    if manifest_cap is not None and cfg_cap is not None and bool(manifest_cap) != bool(cfg_cap):
        raise ValueError(
            f"Cannot resume experiment '{exp.id}': enforce_global_canonical_cap changed ({manifest_cap} -> {cfg_cap})."
        )

    if manifest.get("evaluation_mode") and manifest.get("evaluation_mode") != sys_cfg.get("evaluation_mode"):
        raise ValueError(f"Cannot resume experiment '{exp.id}': evaluation_mode modified after creation.")
    if manifest.get("execution_profile") and manifest.get("execution_profile") != sys_cfg.get("execution_profile"):
        raise ValueError(f"Cannot resume experiment '{exp.id}': execution_profile modified after creation.")
    if manifest.get("selected_configurations") != sys_cfg.get("selected_configurations"):
        raise ValueError(f"Cannot resume experiment '{exp.id}': selected_configurations modified after creation.")
    if manifest.get("repetitions") is not None and int(manifest["repetitions"]) != int(exp.repetitions):
        raise ValueError(f"Cannot resume experiment '{exp.id}': repetitions modified after creation.")

    # Model config digest check (secret-free)
    cur_model_cfg = {k: v for k, v in dict(getattr(exp, "model_configuration", None) or {}).items() if k != "api_key"}
    if isinstance(cur_model_cfg.get("live_llm_config"), dict):
        cur_model_cfg["live_llm_config"] = {
            k: v for k, v in cur_model_cfg["live_llm_config"].items() if k != "api_key"
        }
    if manifest.get("model_configuration_digest") and canonical_sha256(cur_model_cfg) != manifest["model_configuration_digest"]:
        raise ValueError(f"Cannot resume experiment '{exp.id}': model_configuration modified after creation.")

    # Dataset versions & corpus hashes
    prev_ds_vers = manifest.get("dataset_versions") or {}
    prev_ds_hashes = manifest.get("dataset_corpus_sha256") or {}
    prev_ann_hashes = manifest.get("annotation_reference_sha256") or {}
    if set(prev_ds_hashes.keys()) != {d.id for d in resolved_datasets}:
        raise ValueError(f"Cannot resume experiment '{exp.id}': resolved dataset set differs from creation manifest.")
    for ds in resolved_datasets:
        if prev_ds_vers.get(ds.id) != ds.version:
            raise ValueError(
                f"Cannot resume experiment '{exp.id}': dataset '{ds.id}' version changed ({prev_ds_vers.get(ds.id)} -> {ds.version})."
            )
        cur_ds_hash = compute_dataset_corpus_sha256(ds)
        if prev_ds_hashes.get(ds.id) != cur_ds_hash:
            raise ValueError(
                f"Cannot resume experiment '{exp.id}': dataset '{ds.id}' corpus content changed since creation."
            )
        cur_ann_hash = compute_annotations_reference_sha256(annotations_by_dataset.get(ds.id, []))
        if prev_ann_hashes.get(ds.id) != cur_ann_hash:
            raise ValueError(
                f"Cannot resume experiment '{exp.id}': reference annotations for dataset '{ds.id}' modified since creation."
            )

    # Methodology & prompt versions
    cur_meth = current_methodology_versions(include_live_llm=bool(sys_cfg.get("include_live_llm")))
    if manifest.get("methodology_versions") != cur_meth:
        raise ValueError(f"Cannot resume experiment '{exp.id}': methodology or prompt versions changed since creation.")

    # Code identity / backend source digest
    cur_code = code_identity or capture_code_identity()
    prev_code = manifest.get("code_identity") or {}
    if prev_code.get("source_tree_sha256") and cur_code.get("source_tree_sha256") != prev_code.get("source_tree_sha256"):
        raise ValueError(f"Cannot resume experiment '{exp.id}': backend service code modified since creation.")

    return None
