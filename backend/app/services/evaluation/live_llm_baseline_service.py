"""Live LLM Baseline Execution & Independent Evidence Validation Service (Phase 9 Extension).

Executes Baseline E (`live_llm_single_pass`) and Baseline F (`live_llm_structured`)
over leakage-free shared inputs, scores citations/quotations/counterevidence independently
without leaking Phase 6/7 conclusions, and supports quota-paused resumption.
"""

import asyncio
import re
import unicodedata
from typing import Dict, Any, List, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.models.evaluation import BenchmarkDataset, BenchmarkAnnotation, LiveLLMPrediction
from backend.app.services.evaluation.benchmark_input_builder import BenchmarkInputBuilder
from backend.app.services.evaluation.metrics_service import MetricsService
from backend.app.services.evaluation.live_llm.client import LiveLLMClient
from backend.app.services.evaluation.live_llm.prompt_templates import build_prompt
from backend.app.services.evaluation.live_llm.quota_manager import RequestQuotaManager
from backend.app.services.evaluation.live_llm.schemas import LiveLLMConfigInput, LiveLLMGapPrediction

LIVE_LLM_CONFIGURATIONS = ("live_llm_single_pass", "live_llm_structured")


def normalize_quote_text(text: str) -> str:
    """Normalizes Unicode variants, line-end hyphenation, PDF line breaks, and whitespace."""
    if not text:
        return ""
    s = unicodedata.normalize("NFKC", text)
    s = re.sub(r"-\s*\r?\n\s*", "", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def validate_prediction_evidence(
    pred: LiveLLMGapPrediction,
    shared_input: Dict[str, Any],
    ce_expected_refs: set,
) -> Dict[str, Any]:
    """Independently checks paper citation validity, verbatim quotation matching & CE detection."""
    papers = shared_input.get("papers", [])
    paper_map: Dict[str, Dict[str, Any]] = {p["paper_id"]: p for p in papers}
    corpus_text_by_paper: Dict[str, str] = {}
    passage_text_by_id: Dict[str, Tuple[str, str]] = {}

    for p in papers:
        pid = p["paper_id"]
        parts = [p.get("title") or "", p.get("abstract") or ""]
        for pas in p.get("passages", []):
            q = pas.get("quote") or ""
            parts.append(q)
            if pas.get("passage_id"):
                passage_text_by_id[pas["passage_id"]] = (pid, normalize_quote_text(q))
        corpus_text_by_paper[pid] = normalize_quote_text(" ".join(parts))

    # 1. Citation Validity (do cited paper IDs exist in permitted corpus?)
    cited_ids = [str(cid).strip() for cid in (pred.cited_paper_ids or []) if str(cid).strip()]
    valid_cited = [cid for cid in cited_ids if cid in paper_map]
    invalid_cited = [cid for cid in cited_ids if cid not in paper_map]
    citation_validity = round(len(valid_cited) / len(cited_ids), 4) if cited_ids else None

    # 2. Passage Validity (verbatim normalized quotation inside attributed paper_id)
    all_ev_items = list(pred.supporting_evidence or []) + list(pred.counterevidence or [])
    supplied_quotes = [ev for ev in all_ev_items if (ev.quote or "").strip()]
    valid_quotes = 0
    wrong_paper_quotes = 0
    fabricated_quotes = 0

    for ev in supplied_quotes:
        norm_q = normalize_quote_text(ev.quote)
        pid = ev.paper_id.strip()
        matched_pid = False
        if pid in corpus_text_by_paper and norm_q and norm_q in corpus_text_by_paper[pid]:
            # If passage_id supplied and exists, verify it also belongs to same paper
            if ev.passage_id and ev.passage_id in passage_text_by_id:
                pas_owner, pas_norm = passage_text_by_id[ev.passage_id]
                if pas_owner == pid and (norm_q in pas_norm or pas_norm in norm_q):
                    matched_pid = True
            else:
                matched_pid = True

        if matched_pid:
            valid_quotes += 1
        else:
            # Check whether quotation exists in another paper (misattributed)
            in_other = any(
                opid != pid and norm_q in otxt
                for opid, otxt in corpus_text_by_paper.items()
            )
            if in_other:
                wrong_paper_quotes += 1
            else:
                fabricated_quotes += 1

    passage_validity = round(valid_quotes / len(supplied_quotes), 4) if supplied_quotes else None

    # 3. Counterevidence Paper Identification against reference annotations
    pred_ce_pairs = set()
    for ce in pred.counterevidence or []:
        if ce.paper_id and ce.paper_id.strip():
            pred_ce_pairs.add(f"{pred.candidate_gap_id}:{ce.paper_id.strip()}")

    # Evidence completeness (whether citations + quotes were supplied; semantic correctness remains unverified without annotations)
    evidence_completeness = 1.0 if (cited_ids and supplied_quotes) else (0.5 if cited_ids else 0.0)

    return {
        "cited_total": len(cited_ids),
        "cited_valid": len(valid_cited),
        "cited_invalid": invalid_cited,
        "citation_validity": citation_validity,
        "quotes_total": len(supplied_quotes),
        "quotes_valid": valid_quotes,
        "quotes_wrong_paper": wrong_paper_quotes,
        "quotes_fabricated": fabricated_quotes,
        "passage_validity": passage_validity,
        "evidence_completeness": evidence_completeness,
        "semantic_correctness_status": "unverified_requires_human_or_annotated_rel",
        "predicted_ce_pairs": sorted(pred_ce_pairs),
    }


class LiveLLMBaselineService:
    """Runs Baseline E and Baseline F safely with quota pause, resume & objective scoring."""

    def __init__(self, db: Session, quota_manager: Optional[RequestQuotaManager] = None):
        self.db = db
        self.quota = quota_manager or RequestQuotaManager()
        self.client = LiveLLMClient(db=db, quota_manager=self.quota)
        self.input_builder = BenchmarkInputBuilder()
        self.metrics = MetricsService()

    def execute_dataset_configuration(
        self,
        *,
        experiment_id: str,
        dataset: BenchmarkDataset,
        annotations: List[BenchmarkAnnotation],
        config_name: str,
        repetition_number: int,
        llm_cfg: LiveLLMConfigInput,
        cancel_checker: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Executes one live LLM baseline configuration across all candidate gaps in one dataset."""
        cases = self.input_builder.build_dataset_case_inputs(
            dataset, max_input_tokens=settings.LLM_MAX_INPUT_TOKENS_PER_REQUEST
        )
        gap_anns = [a for a in annotations if a.target_entity_type == "gap"]
        ce_anns = {a.target_ref for a in annotations if a.target_entity_type == "counterevidence"}

        # Existing completed predictions for this experiment/run/config/dataset (safe resume without duplicates!)
        existing_rows = list(
            self.db.scalars(
                select(LiveLLMPrediction).where(
                    LiveLLMPrediction.experiment_id == experiment_id,
                    LiveLLMPrediction.dataset_id == dataset.id,
                    LiveLLMPrediction.configuration_name == config_name,
                    LiveLLMPrediction.repetition_number == repetition_number,
                    LiveLLMPrediction.status == "completed",
                )
            ).all()
        )
        completed_by_gap: Dict[str, LiveLLMPrediction] = {r.candidate_gap_id: r for r in existing_rows}

        total_latency_ms = 0.0
        total_in_tok = 0
        total_out_tok = 0
        total_tok = 0
        api_requests = 0
        retries = 0
        completed_count = 0
        failed_count = 0
        quota_paused = False
        cancelled = False
        pred_rows_by_gap: Dict[str, LiveLLMPrediction] = dict(completed_by_gap)

        for case in cases:
            if cancel_checker and cancel_checker():
                cancelled = True
                break

            gid = case["candidate_gap_id"]
            if gid in completed_by_gap:
                # Re-use already completed case from interrupted experiment without re-billing!
                completed_count += 1
                continue

            sys_p, usr_p, p_ver, p_hash = build_prompt(config_name, case["shared_input"])
            gap_obj = case["shared_input"]["candidate_gap"]
            gap_content = f"{gap_obj['title']}|{gap_obj['description']}"

            res = asyncio.run(
                self.client.execute_gap_prediction(
                    cfg=llm_cfg,
                    experiment_id=experiment_id,
                    candidate_gap_id=gid,
                    gap_content=gap_content,
                    baseline_configuration=config_name,
                    system_prompt=sys_p,
                    user_prompt=usr_p,
                    prompt_version=p_ver,
                    prompt_hash=p_hash,
                    input_corpus_hash=case["input_corpus_hash"],
                )
            )

            api_requests += res.attempts
            retries += res.retries
            total_latency_ms += res.latency_ms
            if res.input_tokens:
                total_in_tok += res.input_tokens
            if res.output_tokens:
                total_out_tok += res.output_tokens
            if res.total_tokens:
                total_tok += res.total_tokens

            val_summary: Dict[str, Any] = {}
            cls_label = None
            conf_val = None
            pred_payload: Dict[str, Any] = {}
            if res.status == "completed" and res.prediction is not None:
                completed_count += 1
                cls_label = res.prediction.classification
                conf_val = res.prediction.confidence
                pred_payload = res.prediction.model_dump()
                val_summary = validate_prediction_evidence(res.prediction, case["shared_input"], ce_anns)
            else:
                failed_count += 1
                if res.status == "quota_limited":
                    quota_paused = True

            row = LiveLLMPrediction(
                experiment_id=experiment_id,
                dataset_id=dataset.id,
                configuration_name=config_name,
                repetition_number=repetition_number,
                candidate_gap_id=gid,
                provider=res.provider,
                requested_model=res.requested_model,
                provider_reported_model=res.provider_reported_model,
                prompt_version=p_ver,
                prompt_hash=p_hash,
                input_corpus_hash=case["input_corpus_hash"],
                context_limited=case["context_limited"],
                status=res.status,
                error_category=res.error_category,
                error_message=res.error_message,
                classification=cls_label,
                confidence=conf_val,
                prediction_payload=pred_payload,
                validation_summary=val_summary,
                input_tokens=res.input_tokens,
                output_tokens=res.output_tokens,
                total_tokens=res.total_tokens,
                latency_ms=res.latency_ms,
                attempts=res.attempts,
                retries=res.retries,
                from_cache=res.from_cache,
                pricing_status=res.pricing_status,
                cost_usd=res.cost_usd,
            )
            self.db.add(row)
            self.db.commit()
            self.db.refresh(row)
            pred_rows_by_gap[gid] = row

            if quota_paused:
                break

        # Score independently across planned & valid completed cases
        planned_total = len(gap_anns)
        y_true_valid: List[str] = []
        y_pred_valid: List[str] = []
        exp_is_gap_valid: List[bool] = []
        confs_valid: List[float] = []
        corr_flags_all: List[bool] = []
        paired_labels_all: List[Optional[str]] = []
        cit_vals: List[float] = []
        pas_vals: List[float] = []
        comp_vals: List[float] = []
        pred_ce_pairs_all: set = set()
        gap_preds_map: Dict[str, Optional[str]] = {}
        case_details: List[Dict[str, Any]] = []

        for ann in gap_anns:
            gref = ann.target_ref
            row = pred_rows_by_gap.get(gref)
            is_ok = bool(row and row.status == "completed" and row.classification)
            gap_preds_map[gref] = row.classification if is_ok else None
            paired_labels_all.append(row.classification if is_ok else None)

            if is_ok:
                assert row is not None
                y_true_valid.append(ann.expected_label)
                y_pred_valid.append(row.classification or "")
                exp_is_gap_valid.append(bool((ann.expected_metadata or {}).get("expected_is_gap", False)))
                confs_valid.append(float(row.confidence if row.confidence is not None else 0.5))
                is_match = (row.classification == ann.expected_label)
                corr_flags_all.append(is_match)

                vs = row.validation_summary or {}
                if vs.get("citation_validity") is not None:
                    cit_vals.append(float(vs["citation_validity"]))
                if vs.get("passage_validity") is not None:
                    pas_vals.append(float(vs["passage_validity"]))
                if vs.get("evidence_completeness") is not None:
                    comp_vals.append(float(vs["evidence_completeness"]))
                for pair in vs.get("predicted_ce_pairs", []):
                    pred_ce_pairs_all.add(pair)
            else:
                corr_flags_all.append(False)

            case_details.append({
                "candidate_gap_id": gref,
                "expected_classification": ann.expected_label,
                "predicted_classification": row.classification if row else None,
                "confidence": row.confidence if row else None,
                "status": row.status if row else ("cancelled" if cancelled else "pending"),
                "error_category": row.error_category if row else None,
                "error_message": row.error_message if row else None,
                "validation": row.validation_summary if row else {},
                "from_cache": row.from_cache if row else False,
            })

        cls_metrics = self.metrics.classification_accuracy_and_macro_f1(y_true_valid, y_pred_valid) if y_true_valid else {"accuracy": None, "macro_f1": None}
        fg_metrics = self.metrics.false_gap_rate(exp_is_gap_valid, y_pred_valid) if y_true_valid else {"false_gap_rate": None}
        genuine_metrics = self.metrics.genuine_gap_recall_and_precision(exp_is_gap_valid, y_pred_valid) if y_true_valid else {"genuine_gap_recall": None, "genuine_gap_precision": None}
        ce_prf = self.metrics.precision_recall_f1(pred_ce_pairs_all, ce_anns) if (ce_anns and y_true_valid) else {"precision": None, "recall": None}
        cal_metrics = self.metrics.calibration_metrics(confs_valid, [1 if a == b else 0 for a, b in zip(y_true_valid, y_pred_valid)], n_bins=5) if y_true_valid else {"brier_score": None, "ece": None, "bins": []}

        overall_acc_planned = round(sum(1 for x in corr_flags_all if x) / planned_total, 4) if planned_total > 0 else None
        valid_rate = round(len(y_true_valid) / planned_total, 4) if planned_total > 0 else None
        completion_rate = valid_rate
        abstention_rate = round(sum(1 for p in y_pred_valid if p == "inconclusive_due_to_insufficient_coverage") / len(y_pred_valid), 4) if y_pred_valid else None

        mean_cit = round(sum(cit_vals) / len(cit_vals), 4) if cit_vals else None
        mean_pas = round(sum(pas_vals) / len(pas_vals), 4) if pas_vals else None
        mean_comp = round(sum(comp_vals) / len(comp_vals), 4) if comp_vals else None

        run_status = "cancelled" if cancelled else ("paused_quota_limit" if quota_paused else ("partially_completed" if (failed_count > 0 and completed_count > 0) else ("failed" if completed_count == 0 and planned_total > 0 else "completed")))

        return {
            "status": run_status,
            "duration_ms": round(total_latency_ms, 2),
            "memory_mb_delta": 0.0,
            "db_query_count": 0,
            "payload_token_estimate": total_in_tok,
            "llm_tokens_used": total_tok if total_tok > 0 else None,
            "input_tokens": total_in_tok if total_in_tok > 0 else None,
            "output_tokens": total_out_tok if total_out_tok > 0 else None,
            "api_request_count": api_requests,
            "retry_count": retries,
            "llm_cost_usd": None,
            "metrics": {
                "gap_accuracy": cls_metrics["accuracy"],
                "overall_planned_accuracy": overall_acc_planned,
                "gap_macro_f1": cls_metrics["macro_f1"],
                "false_gap_rate": fg_metrics["false_gap_rate"],
                "genuine_gap_recall": genuine_metrics["genuine_gap_recall"],
                "genuine_gap_precision": genuine_metrics["genuine_gap_precision"],
                "counterevidence_recall": ce_prf["recall"],
                "counterevidence_precision": ce_prf["precision"],
                "citation_validity": mean_cit,
                "passage_validity": mean_pas,
                "evidence_completeness": mean_comp,
                "evidence_grounding_rate": mean_pas,
                "citation_precision": mean_cit,
                "abstention_rate": abstention_rate,
                "valid_response_rate": valid_rate,
                "completion_rate": completion_rate,
                "brier_score": cal_metrics["brier_score"],
                "ece": cal_metrics["ece"],
            },
            "calibration_bins": cal_metrics["bins"],
            "paired_gap_correct": corr_flags_all,
            "paired_gap_labels": paired_labels_all,
            "sample_size_gaps": planned_total,
            "completed_cases": len(y_true_valid),
            "failed_cases": planned_total - len(y_true_valid),
            "raw_outputs": {
                "predicted_gaps": gap_preds_map,
                "expected_gaps": {a.target_ref: a.expected_label for a in gap_anns},
                "case_details": case_details,
            },
        }
