# Phase 9 Evaluation Dashboard Documentation

## 1. Navigation & Entry Points
- **Header Step**: Step `11: Benchmark` (`stepId: 'evaluation'`, active phase pill `'PHASE 9 COMPLETE'` in `frontend/src/components/Header.tsx`).
- **Roadmap Integration**: Phase `9` in `frontend/src/components/PhaseRoadmap.tsx` navigates directly to `EvaluationDashboardView`.
- **Root Components**: [`EvaluationDashboardView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/EvaluationDashboardView.tsx) and [`MetricDetailView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/MetricDetailView.tsx) (mounted in `frontend/src/App.tsx`).
- **Deep-Link Metric Explorer Routes** (backed by SPA fallback in `backend/app/main.py`):
  - `/evaluation` and `/evaluation/:experimentId`
  - `/evaluation/:experimentId/metrics/:metricSlug` (with optional `?config=&run_id=&domain=`)
  - `/evaluation/:experimentId/runs/:runId/metrics/:metricSlug`

## 2. Dashboard Modules & Tabs
1. **KPI Strip & Experiment Runner Bar**:
   - Displays live counts for `Frozen Datasets`, `Total Experiments`, `Completed`, `Failed`, and `Human Submissions`.
   - Allows configuring `Experiment Name`, `Study Type` (`comparative_benchmark`, `ablation_study`, `mcp_benchmark`, `robustness_stress`), `Benchmark Dataset` (`All 4 Frozen Domains (Default)` or specific dataset), `Reps` (`1–10`), and deterministic `Seed`.
   - Lists `Saved Runs` pills and provides one-click **Export Buttons** (`JSON`, `CSV`, `MARKDOWN`, `PDF`) with human-readable metric names and an **Evaluation Metric Glossary**.
2. **Tab 1 — `Charts & Ablations`**:
   - Clickable **Final Evaluation Metric Cards** with an interactive configuration switcher (`Inspect Configuration`), displaying human-readable names, abbreviations, units, preferred direction, observed values, and direct links to each dedicated metric detail page.
   - Native React `<svg>` grouped bar chart comparing **Research-Gap Classification Accuracy** (`#10b981`) vs **False Research-Gap Rate (FGR)** (`#f43f5e`) across configurations, paired with explicit accessible **View Details** links.
   - Interactive comparison matrix where both column headings and individual configuration-metric cells preserve configuration context (`?config=`) upon navigation.
3. **Tab 2 — `Metric Explorer (41)`**:
   - Searchable and category-filterable directory of all cataloged evaluation, IR, evidence reliability, calibration, statistical, performance, and human evaluation metrics linking to their dedicated detail pages.
4. **Tab 3 — `Case-by-Case Inspection`**:
   - Detailed gap classification predictions vs. gold reference labels and counterevidence trace inspection.
5. **Tab 4 — `Statistical & Calibration`**:
   - Displays paired comparisons vs. `Full Proposed Framework` (clickable links to `Statistical Significance (p-value)`, `Bonferroni-Adjusted p-value`, `Cohen's d Effect Size`, `Bootstrap Confidence Interval`, and explicit small-N statistical power disclosures).
   - Renders `Brier Score`, `Expected Calibration Error (ECE)`, and clickable calibration links.
6. **Tab 5 — `Datasets`**:
   - Lists the 4 frozen curated domain datasets (`papers_count`, `annotations_count`, `version`, `dataset_source`) and provides a `Snapshot Active Project` action when a `currentRequestId` is loaded.
7. **Tab 6 — `MCP & Stress Suite`**:
   - Triggers `/api/evaluation/mcp-benchmark` and `/api/evaluation/robustness-stress` directly via `Run MCP & Stress Audit` and links to `MCP Orchestration Overhead` and `Robustness Test Pass Rate` detail pages.
8. **Tab 7 — `Human Evaluation`**:
   - Blinded form (`System Alpha` / `System Beta`) scoring all 10 rubric dimensions on a `1–5` scale, paired with live `Cohen's κ` and `Fleiss' κ` agreement links (keeping pending states cleanly unfabricated).

## 3. Centralized Metric Registry & Dedicated Metric Detail Architecture
- **Authoritative Backend Registry**: [`metric_registry.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/evaluation/metric_registry.py) defines 33 registered metrics (plus alias mapping and deterministic fallback formatting) and human-readable configuration metadata (`CONFIGURATION_METADATA`).
- **Detail Extraction & Deterministic Interpretation**: [`metric_detail_service.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/evaluation/metric_detail_service.py) serves `/api/evaluation/metrics/definitions` and `/api/evaluation/experiments/{experiment_id}/metrics/{metric_id}` with preserved context, exact numerators/denominators, 6-class confusion matrices, 5-bin reliability diagrams, stress scenarios, MCP latency breakdowns, baseline/ablation deltas (`None` when undefined), domain breakdowns, and bounded non-fabricated interpretations.
- **Typographic LaTeX Renderer**: [`MathFormula.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/MathFormula.tsx) renders stacked fractions, binomials, summations, and subscripts/superscripts accessibly without raw TeX markup.
