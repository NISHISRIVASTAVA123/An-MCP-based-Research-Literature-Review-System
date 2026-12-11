"""Structured Evaluation Metric Registry & Computation Engine (Phase 9).

Implements exact, documented formulas across Phases 1–8 without inflating scores:
- Discovery & Retrieval: Precision@K, Recall@K, F1, MRR, nDCG@K
- Classification & Gap Assessment: Accuracy, Macro-F1 (class-balanced), False Novelty Rate
- Grounding & Reporting: Evidence Grounding Rate, Citation Integrity Rate, Unsupported Rate
- Calibration: Brier Score & Expected Calibration Error (ECE)
- Agreement: Cohen's kappa (2 annotators) & Fleiss' kappa (>=2 annotators)
"""

import math
from typing import Dict, Any, List, Optional, Tuple
import numpy as np


METRIC_REGISTRY: Dict[str, Dict[str, str]] = {
    "precision_at_k": {
        "formula": "|Relevant ∩ TopK| / K",
        "range": "0.0 - 1.0",
        "interpretation": "Fraction of top-K retrieved items that match expert reference relevance.",
    },
    "recall_at_k": {
        "formula": "|Relevant ∩ TopK| / |Total Relevant|",
        "range": "0.0 - 1.0",
        "interpretation": "Fraction of all reference relevant items recovered within Top-K.",
    },
    "f1_score": {
        "formula": "2 * (P * R) / (P + R)",
        "range": "0.0 - 1.0",
        "interpretation": "Harmonic mean balancing precision and recall.",
    },
    "mrr": {
        "formula": "(1 / Q) * sum(1 / rank_first_relevant)",
        "range": "0.0 - 1.0",
        "interpretation": "Mean Reciprocal Rank measuring top-rank placement quality.",
    },
    "ndcg_at_k": {
        "formula": "DCG@K / IDCG@K",
        "range": "0.0 - 1.0",
        "interpretation": "Normalized Discounted Cumulative Gain for graded ranking agreement.",
    },
    "macro_f1": {
        "formula": "mean(F1_class for all observed reference classes)",
        "range": "0.0 - 1.0",
        "interpretation": "Class-balanced F1 preventing majority-class inflation on imbalanced gap labels.",
    },
    "false_gap_rate": {
        "formula": "FP_strong_or_promising / total_non_gap_cases",
        "range": "0.0 - 1.0 (lower is better)",
        "interpretation": "Central hypothesis metric: rate at which already-addressed or inconclusive items are falsely promoted as valid gaps.",
    },
    "genuine_gap_recall": {
        "formula": "TP_strong_or_promising / total_reference_opportunities",
        "range": "0.0 - 1.0",
        "interpretation": "Recall over genuine research opportunities ensuring low FGR is not achieved by rejecting everything.",
    },
    "genuine_gap_precision": {
        "formula": "TP_strong_or_promising / total_predicted_opportunities",
        "range": "0.0 - 1.0",
        "interpretation": "Precision among predicted research opportunities.",
    },
    "citation_validity": {
        "formula": "valid_cited_paper_ids / total_cited_paper_ids",
        "range": "0.0 - 1.0",
        "interpretation": "Fraction of cited paper IDs that actually exist in the permitted benchmark corpus.",
    },
    "passage_validity": {
        "formula": "valid_attributed_quotations / total_supplied_quotations",
        "range": "0.0 - 1.0",
        "interpretation": "Fraction of supplied quotes matching normalized text inside their attributed paper.",
    },
    "evidence_grounding_rate": {
        "formula": "verified_substantive_claims / total_substantive_claims",
        "range": "0.0 - 1.0",
        "interpretation": "Share of generated report claims directly linked to traceable evidence passages.",
    },
    "brier_score": {
        "formula": "mean((confidence_i - correct_i)^2)",
        "range": "0.0 - 1.0 (lower is better)",
        "interpretation": "Mean squared error of probability/confidence estimates against correctness.",
    },
    "ece": {
        "formula": "sum((|B_m| / N) * |acc(B_m) - conf(B_m)|)",
        "range": "0.0 - 1.0 (lower is better)",
        "interpretation": "Expected Calibration Error measuring confidence over/under-estimation across bins.",
    },
}


class MetricsService:
    """Stateless, reusable quantitative evaluator with transparent formulas."""

    def precision_recall_f1(self, predicted_pos: set, true_pos: set) -> Dict[str, float]:
        tp = len(predicted_pos & true_pos)
        prec = tp / len(predicted_pos) if predicted_pos else (1.0 if not true_pos else 0.0)
        rec = tp / len(true_pos) if true_pos else 1.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        return {"precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4)}

    def precision_recall_at_k(self, ranked_ids: List[str], relevant_ids: set, k: int) -> Dict[str, float]:
        top_k = ranked_ids[: max(k, 1)]
        hits = sum(1 for item in top_k if item in relevant_ids)
        p_k = hits / len(top_k) if top_k else 0.0
        r_k = hits / len(relevant_ids) if relevant_ids else 1.0
        f1 = (2 * p_k * r_k / (p_k + r_k)) if (p_k + r_k) > 0 else 0.0
        return {"precision_at_k": round(p_k, 4), "recall_at_k": round(r_k, 4), "f1_at_k": round(f1, 4)}

    def mean_reciprocal_rank(self, ranked_lists: List[List[str]], relevant_sets: List[set]) -> float:
        if not ranked_lists:
            return 0.0
        rrs: List[float] = []
        for rlist, rel in zip(ranked_lists, relevant_sets):
            rr = 0.0
            for idx, item in enumerate(rlist, start=1):
                if item in rel:
                    rr = 1.0 / idx
                    break
            rrs.append(rr)
        return round(float(np.mean(rrs)), 4)

    def ndcg_at_k(self, predicted_order: List[str], relevance_scores: Dict[str, float], k: Optional[int] = None) -> float:
        if not predicted_order or not relevance_scores:
            return 0.0
        cutoff = k or len(predicted_order)
        pred_k = predicted_order[:cutoff]

        def _dcg(seq_scores: List[float]) -> float:
            return sum((rel / math.log2(idx + 2)) for idx, rel in enumerate(seq_scores))

        dcg = _dcg([float(relevance_scores.get(item, 0.0)) for item in pred_k])
        ideal_scores = sorted(relevance_scores.values(), reverse=True)[:cutoff]
        idcg = _dcg(ideal_scores)
        return round(dcg / idcg, 4) if idcg > 0 else 0.0

    def classification_accuracy_and_macro_f1(self, y_true: List[str], y_pred: List[str]) -> Dict[str, Any]:
        if not y_true:
            return {"accuracy": 0.0, "macro_f1": 0.0, "per_class": {}, "sample_size": 0}
        correct = sum(1 for a, b in zip(y_true, y_pred) if a == b)
        acc = correct / len(y_true)
        classes = sorted(set(y_true) | set(y_pred))
        f1s: List[float] = []
        per_class: Dict[str, Dict[str, float]] = {}
        for cls in classes:
            tp = sum(1 for a, b in zip(y_true, y_pred) if a == cls and b == cls)
            fp = sum(1 for a, b in zip(y_true, y_pred) if a != cls and b == cls)
            fn = sum(1 for a, b in zip(y_true, y_pred) if a == cls and b != cls)
            p = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            f1 = (2 * p * r / (p + r)) if (p + r) > 0 else 0.0
            per_class[cls] = {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4)}
            if cls in y_true:
                f1s.append(f1)
        macro_f1 = float(np.mean(f1s)) if f1s else 0.0
        return {
            "accuracy": round(acc, 4),
            "macro_f1": round(macro_f1, 4),
            "per_class": per_class,
            "sample_size": len(y_true),
        }

    def false_gap_rate(self, expected_is_gap: List[bool], predicted_classes: List[str]) -> Dict[str, Any]:
        """Measures false promotion of non-gap/resolved/inconclusive cases into valid research gaps."""
        positive_labels = {"strong_research_opportunity", "promising_requires_further_investigation"}
        non_gaps = [i for i, flag in enumerate(expected_is_gap) if not flag]
        if not non_gaps:
            return {"false_gap_rate": None, "false_positives": 0, "non_gap_cases": 0}
        fps = sum(1 for i in non_gaps if predicted_classes[i] in positive_labels)
        return {
            "false_gap_rate": round(fps / len(non_gaps), 4),
            "false_positives": fps,
            "non_gap_cases": len(non_gaps),
        }

    def genuine_gap_recall_and_precision(
        self, expected_is_gap: List[bool], predicted_classes: List[str]
    ) -> Dict[str, Any]:
        """Measures recall and precision over genuine reference research opportunities."""
        positive_labels = {"strong_research_opportunity", "promising_requires_further_investigation"}
        true_pos_idx = [i for i, flag in enumerate(expected_is_gap) if flag]
        pred_pos_idx = [i for i, cls in enumerate(predicted_classes) if cls in positive_labels]
        tp = sum(1 for i in true_pos_idx if predicted_classes[i] in positive_labels)
        recall = round(tp / len(true_pos_idx), 4) if true_pos_idx else None
        precision = round(tp / len(pred_pos_idx), 4) if pred_pos_idx else None
        return {
            "genuine_gap_recall": recall,
            "genuine_gap_precision": precision,
            "true_positives": tp,
            "total_reference_opportunities": len(true_pos_idx),
            "total_predicted_opportunities": len(pred_pos_idx),
        }

    def calibration_metrics(self, confidences: List[float], correctness: List[int], n_bins: int = 5) -> Dict[str, Any]:
        """Computes Brier score, Expected Calibration Error (ECE) & reliability bin diagram data."""
        if not confidences or len(confidences) != len(correctness):
            return {"brier_score": None, "ece": None, "bins": [], "sample_size": 0}
        c_arr = np.clip(np.array(confidences, dtype=float), 0.0, 1.0)
        y_arr = np.array(correctness, dtype=float)
        brier = float(np.mean((c_arr - y_arr) ** 2))

        edges = np.linspace(0.0, 1.0, n_bins + 1)
        ece = 0.0
        bins_out: List[Dict[str, Any]] = []
        n = len(c_arr)
        for bi in range(n_bins):
            lo, hi = edges[bi], edges[bi + 1]
            mask = (c_arr >= lo) & (c_arr <= hi if bi == n_bins - 1 else c_arr < hi)
            cnt = int(np.sum(mask))
            if cnt == 0:
                bins_out.append({"bin": f"{lo:.1f}-{hi:.1f}", "count": 0, "avg_conf": None, "accuracy": None})
                continue
            avg_conf = float(np.mean(c_arr[mask]))
            acc = float(np.mean(y_arr[mask]))
            ece += (cnt / n) * abs(acc - avg_conf)
            bins_out.append({
                "bin": f"{lo:.1f}-{hi:.1f}",
                "count": cnt,
                "avg_conf": round(avg_conf, 4),
                "accuracy": round(acc, 4),
            })
        return {"brier_score": round(brier, 4), "ece": round(ece, 4), "bins": bins_out, "sample_size": n}

    def cohens_kappa(self, labels_a: List[Any], labels_b: List[Any]) -> Optional[float]:
        """Cohen's kappa for 2 independent categorical raters."""
        if not labels_a or len(labels_a) != len(labels_b):
            return None
        n = len(labels_a)
        cats = sorted(set(labels_a) | set(labels_b))
        po = sum(1 for a, b in zip(labels_a, labels_b) if a == b) / n
        pe = sum((labels_a.count(c) / n) * (labels_b.count(c) / n) for c in cats)
        if abs(1.0 - pe) < 1e-9:
            return 1.0 if po == 1.0 else 0.0
        return round((po - pe) / (1.0 - pe), 4)

    def fleiss_kappa(self, ratings_matrix: List[List[int]]) -> Optional[float]:
        """Fleiss' kappa for N items x K category vote counts across multiple raters."""
        if not ratings_matrix:
            return None
        mat = np.array(ratings_matrix, dtype=float)
        n_items, n_cats = mat.shape
        n_raters_per_item = mat.sum(axis=1)
        if n_items == 0 or np.any(n_raters_per_item < 2):
            return None
        n_raters = float(n_raters_per_item[0])
        p_j = mat.sum(axis=0) / (n_items * n_raters)
        pe = float(np.sum(p_j ** 2))
        p_i = (np.sum(mat ** 2, axis=1) - n_raters) / (n_raters * (n_raters - 1.0))
        po = float(np.mean(p_i))
        if abs(1.0 - pe) < 1e-9:
            return 1.0 if po == 1.0 else 0.0
        return round((po - pe) / (1.0 - pe), 4)
