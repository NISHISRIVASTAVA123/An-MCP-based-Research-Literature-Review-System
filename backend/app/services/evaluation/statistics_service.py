"""Transparent Statistical Analysis Service using NumPy (Phase 9).

Provides descriptive statistics, bootstrap confidence intervals, Cohen's d
effect sizes, exact McNemar's test for paired categorical verdicts, paired
permutation p-values, and explicit low-statistical-power warnings when sample
sizes are small. Never manufactures statistical significance.
"""

import math
from typing import Dict, Any, List, Optional
import numpy as np


class StatisticalAnalysisService:
    """Zero-SciPy, reproducible statistical comparator backed by NumPy."""

    def descriptive_stats(self, values: List[float], seed: int = 42, n_boot: int = 500) -> Dict[str, Any]:
        if not values:
            return {
                "n": 0,
                "mean": None,
                "median": None,
                "std": None,
                "min": None,
                "max": None,
                "ci95_low": None,
                "ci95_high": None,
            }
        arr = np.array(values, dtype=float)
        n = len(arr)
        mean = float(np.mean(arr))
        med = float(np.median(arr))
        std = float(np.std(arr, ddof=1)) if n > 1 else 0.0
        vmin = float(np.min(arr))
        vmax = float(np.max(arr))

        if n > 1 and std > 0:
            norm_seed = 42 if seed is None else int(seed)
            rng = np.random.default_rng(norm_seed)
            boot_means = [
                float(np.mean(rng.choice(arr, size=n, replace=True)))
                for _ in range(n_boot)
            ]
            ci_low = float(np.percentile(boot_means, 2.5))
            ci_high = float(np.percentile(boot_means, 97.5))
        else:
            ci_low = mean
            ci_high = mean

        return {
            "n": n,
            "mean": round(mean, 4),
            "median": round(med, 4),
            "std": round(std, 4),
            "min": round(vmin, 4),
            "max": round(vmax, 4),
            "ci95_low": round(ci_low, 4),
            "ci95_high": round(ci_high, 4),
        }

    def cohens_d_paired(self, a: List[float], b: List[float]) -> Optional[float]:
        if len(a) != len(b) or len(a) < 2:
            return None
        diff = np.array(a, dtype=float) - np.array(b, dtype=float)
        sd = float(np.std(diff, ddof=1))
        if sd < 1e-9:
            return 0.0 if abs(float(np.mean(diff))) < 1e-9 else None
        return round(float(np.mean(diff) / sd), 4)

    def exact_mcnemar_test(self, paired_correct_a: List[bool], paired_correct_b: List[bool]) -> Dict[str, Any]:
        """Exact two-sided binomial McNemar test on paired binary correctness outcomes."""
        n = min(len(paired_correct_a), len(paired_correct_b))
        if n == 0:
            return {"b": 0, "c": 0, "n": 0, "p_value": None, "low_power_warning": True}
        # b = A right & B wrong; c = A wrong & B right
        b = sum(1 for i in range(n) if paired_correct_a[i] and not paired_correct_b[i])
        c = sum(1 for i in range(n) if not paired_correct_a[i] and paired_correct_b[i])
        disc = b + c
        if disc == 0:
            return {"b": b, "c": c, "n": n, "p_value": 1.0, "low_power_warning": n < 15}
        k = min(b, c)
        prob_sum = sum(math.comb(disc, i) * (0.5 ** disc) for i in range(k + 1))
        p_val = min(1.0, 2.0 * prob_sum)
        return {
            "b_full_only_correct": b,
            "c_baseline_only_correct": c,
            "discordant_pairs": disc,
            "n": n,
            "p_value": round(p_val, 4),
            "low_power_warning": n < 15,
            "note": "Exact binomial McNemar test; low sample size limits statistical power." if n < 15 else "Exact binomial McNemar test.",
        }

    def paired_permutation_test(self, a: List[float], b: List[float], seed: int = 42, n_perm: int = 1000) -> Dict[str, Any]:
        """Non-parametric paired permutation test suitable when parametric normality isn't justified."""
        if len(a) != len(b) or not a:
            return {"n": 0, "mean_diff": None, "p_value": None, "low_power_warning": True}
        diff = np.array(a, dtype=float) - np.array(b, dtype=float)
        obs = abs(float(np.mean(diff)))
        n = len(diff)
        if np.all(diff == 0):
            return {"n": n, "mean_diff": 0.0, "p_value": 1.0, "low_power_warning": n < 15}
        norm_seed = 42 if seed is None else int(seed)
        rng = np.random.default_rng(norm_seed)
        exceed = 0
        for _ in range(n_perm):
            signs = rng.choice([-1.0, 1.0], size=n)
            if abs(float(np.mean(diff * signs))) >= obs - 1e-12:
                exceed += 1
        return {
            "n": n,
            "mean_diff": round(float(np.mean(diff)), 4),
            "p_value": round((exceed + 1) / (n_perm + 1), 4),
            "low_power_warning": n < 15,
        }

    def bonferroni_adjust(self, p_values: List[float]) -> List[float]:
        m = max(len(p_values), 1)
        return [round(min(1.0, p * m), 4) for p in p_values]

    def classification_consistency(self, rep_label_lists: List[List[Optional[str]]]) -> Optional[float]:
        """Computes cross-repetition agreement per candidate gap (same verdict across all reps)."""
        if len(rep_label_lists) < 2 or not rep_label_lists[0]:
            return None
        n_gaps = min(len(lst) for lst in rep_label_lists)
        if n_gaps == 0:
            return None
        consistent = 0
        evaluated = 0
        for gi in range(n_gaps):
            vals = [lst[gi] for lst in rep_label_lists if lst[gi] is not None]
            if len(vals) >= 2:
                evaluated += 1
                if len(set(vals)) == 1:
                    consistent += 1
        return round(consistent / evaluated, 4) if evaluated > 0 else None
