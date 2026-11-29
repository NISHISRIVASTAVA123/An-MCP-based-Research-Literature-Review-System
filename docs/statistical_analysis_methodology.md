# Statistical Analysis Methodology

## 1. Zero-SciPy NumPy Statistical Engine
Implemented in `StatisticalAnalysisService` (`backend/app/services/evaluation/statistics_service.py`) to avoid heavyweight native dependencies (`scipy`, `pandas`) while preserving exact numerical rigor.

## 2. Implemented Statistical Procedures
1. **Descriptive Statistics & Bootstrap Confidence Intervals (`descriptive_stats`)**:
   - Computes `n`, `mean`, `median`, `std` (`ddof=1`), `min`, `max`, and reproducible 95% bootstrap confidence intervals (`seed=42`, `n_boot=500` resamples via `np.random.default_rng`).
2. **Paired Effect Size (`cohens_d_paired`)**:
   - Computes $\text{mean}(a - b) / \text{std}(a - b, \text{ddof}=1)$ across matched dataset evaluations (`N = 12` across 4 domains x 3 runs).
3. **Exact Binomial McNemar's Test (`exact_mcnemar_test`)**:
   - Computes exact two-sided binomial p-values on discordant pairs ($b$: Full right & Baseline wrong; $c$: Full wrong & Baseline right) across unique `N = 8` annotated gap items.
   - Emits explicit `low_power_warning = True` whenever $N < 15$.
4. **Non-Parametric Paired Permutation Test (`paired_permutation_test`)**:
   - Sign-flip permutation test (`n_perm = 1000`, `seed = 42`) over paired per-dataset accuracy scores (`N = 12`) without parametric normality assumptions.
5. **Multiple-Testing Correction (`bonferroni_adjust`)**:
   - Conservative $\min(1.0, p \times m)$ adjustment across simultaneous comparisons ($m = 4$ baselines/ablations).

## 3. Observed Significance Summary
- **`full_framework` vs `baseline_d_summary`**: `mean_diff = 0.5834`, `Cohen's d = 1.2899`, paired permutation `p = 0.003`, exact McNemar `p = 0.0078` (`Bonferroni p = 0.0312`, `b = 7`, `c = 0`, `low_power_warning = True` for $N=8$).
- **`full_framework` vs `ablation_no_counterevidence`**: `mean_diff = 0.3333`, `Cohen's d = 1.5636`, paired permutation `p = 0.007`, exact McNemar `p = 0.25` (`Bonferroni p = 1.0`, `b = 3`, `c = 0`).
- **`full_framework` vs `ablation_no_claim_verification`**: `mean_diff = 0.2084`, `Cohen's d = 0.9213`, paired permutation `p = 0.044`.
- **`full_framework` vs `ablation_no_coverage_gates`**: `mean_diff = 0.2500`, `Cohen's d = 0.4282`, paired permutation `p = 0.2488`.
