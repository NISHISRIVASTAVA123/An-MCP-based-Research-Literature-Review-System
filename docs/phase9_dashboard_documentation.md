# Phase 9 Evaluation Dashboard Documentation

## 1. Navigation & Entry Points
- **Header Step**: Step `11: Benchmark` (`stepId: 'evaluation'`, active phase pill `'PHASE 9 COMPLETE'` in `frontend/src/components/Header.tsx`).
- **Roadmap Integration**: Phase `9` in `frontend/src/components/PhaseRoadmap.tsx` navigates directly to `EvaluationDashboardView`.
- **Root Component**: [`EvaluationDashboardView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/EvaluationDashboardView.tsx) (mounted in `frontend/src/App.tsx`).

## 2. Dashboard Modules & Tabs
1. **KPI Strip & Experiment Runner Bar**:
   - Displays live counts for `Frozen Datasets`, `Total Experiments`, `Completed`, `Failed`, and `Human Submissions`.
   - Allows configuring `Experiment Name`, `Study Type` (`comparative_benchmark`, `ablation_study`, `mcp_benchmark`, `robustness_stress`), `Benchmark Dataset` (`All 4 Frozen Domains (Default)` or specific dataset), `Reps` (`1–10`), and deterministic `Seed`.
   - Lists `Saved Runs` pills and provides one-click **Export Buttons** (`JSON`, `CSV`, `MARKDOWN`, `PDF`).
2. **Tab 1 — `Charts & Ablations`**:
   - Native React `<svg>` grouped bar chart comparing **Gap Classification Accuracy** (`#10b981`) vs **False Research-Gap Rate** (`#f43f5e`) across `full_framework`, baselines, and controlled ablations.
   - Full raw quantitative matrix table (`Gap Acc`, `Macro-F1`, `False Gap`, `CE Recall`, `Grounding`, `Citation`, `Runtime (ms)`, `Mem Δ MB`).
3. **Tab 2 — `Statistical & Calibration`**:
   - Displays paired comparisons vs `full_framework` (`McNemar p`, Bonferroni-adjusted p-value, `paired_permutation` mean diff & p-value, `Cohen's d`, and explicit `[Small N disclosure]`).
   - Renders `Brier Score`, `ECE`, and reliability histogram bins (`0.6–0.8`, `0.8–1.0`, etc.).
4. **Tab 3 — `Datasets`**:
   - Lists the 4 frozen curated domain datasets (`papers_count`, `annotations_count`, `version`, `dataset_source`) and provides a `Snapshot Active Project` action when a `currentRequestId` is loaded.
5. **Tab 4 — `MCP & Stress Suite`**:
   - Triggers `/api/evaluation/mcp-benchmark` and `/api/evaluation/robustness-stress` directly via `Run MCP & Stress Audit` and displays JSON telemetry.
6. **Tab 5 — `Human Evaluation`**:
   - Blinded form (`System_Alpha` / `System_Beta`) scoring all 10 rubric dimensions on a `1–5` scale, paired with live `Cohen's kappa` and `Fleiss' kappa` agreement display.
