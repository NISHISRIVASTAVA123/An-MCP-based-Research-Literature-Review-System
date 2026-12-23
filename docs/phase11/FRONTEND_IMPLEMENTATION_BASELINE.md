# Phase 11 Frontend Implementation Baseline (Milestone 11A)

**Inspection Date:** 2026-12-23  
**Git & Backend Baseline:** Phase 10 Closure (`181 passed, 0 failed, 0 skipped, 0 warnings` in `222.10s`; `115` live MCP tools; minimal additive Phase 11 contract fields added for `paper_origin`, `ResearchRequestSummary` workflow state, and `GET /api/research-requests/{id}/evidence-library` N+1 elimination).

---

## 1. Verified Dependencies & Scripts (`frontend/package.json`)

- **Runtime:** `react` (`^19.0.0` / `19.3.1`), `react-dom` (`^19.0.0` / `19.3.1`), `lucide-react` (`^0.475.0`), `clsx` (`^2.1.1`), `@rollup/wasm-node` (`^4.68.2`)
- **Dev / Build:** `typescript` (`^5.7.0` / `5.9.3`), `vite` (`^6.2.0` / `6.4.6`), `@vitejs/plugin-react` (`^4.3.4`), `@types/react` (`^19.0.0`), `@types/react-dom` (`^19.0.0`)
- **Installed During Milestone 11A:** `react-router-dom` (routing), `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `jsdom` (unit/component test suite)
- **Fonts (`frontend/index.html`):** Inter, Sora, JetBrains Mono

---

## 2. Build & Performance Baseline (Measured Before Redesign)

Executed `npm.cmd run build` (`tsc && vite build`):
- **Status:** Passed in `4.49s` (`1614` modules transformed)
- **`dist/index.html`:** `0.98 kB` (`gzip: 0.56 kB`)
- **`dist/assets/index-BMMYR035.css`:** `9.98 kB` (`gzip: 2.97 kB`)
- **`dist/assets/index-DYrXdaWX.js`:** **`694.62 kB` (`gzip: 164.67 kB`)** — exceeds Vite `500 kB` chunk threshold due to unsplit single-bundle architecture
- **Frontend Test Suite Baseline:** Zero test runner / zero automated frontend test scripts configured prior to 11A.

---

## 3. Existing Application Structure & Inventory

- **Entry & Shell:** `src/main.tsx`, `src/App.tsx`, `src/index.css`, `src/components/Header.tsx`, `src/components/PhaseRoadmap.tsx`
- **Phase Views (`14` components):** `ResearchForm`, `StrategyEditor`, `SearchDashboard`, `ScreeningView`, `EvidenceGraphView`, `LiteratureSynthesisView`, `CounterevidenceView`, `ClaimVerificationView`, `GapAssessmentView`, `ReportGenerationView`, `EvaluationDashboardView`, `MetricDetailView`, `WorkflowControlModal`, `MathFormula`
- **Modals (`5` components):** `HistoryModal`, `PaperModal`, `EvidenceViewModal`, `GraphBuildModal`, `McpModal`
- **API & Types (`10` files):** `src/services/api.ts` (106+ client wrappers), `src/types/{index,workflow,graph,synthesis,counterevidence,claimVerification,gapAssessment,report,evaluation}.ts`
- **Evaluation Utilities (`2` files):** `src/utils/metricFormatters.ts`, `src/utils/metricRegistry.ts`

---

## 4. Verified Pre-Redesign Defects & Architecture Gaps

1. **Rules-of-Hooks Violations (4 Modals):** `HistoryModal.tsx:L17`, `PaperModal.tsx:L18`, `EvidenceViewModal.tsx:L22`, and `McpModal.tsx:L10` invoke `if (!isOpen/paper/evidence) return null;` BEFORE `useState`/`useEffect`, causing React DevTools static-flag errors (`DEF-10-12`) and hook-order instability on mount/unmount.
2. **Broken Tooltip Fragments (`DEF-10-12`):** Malformed JSX strings in `CounterevidenceView.tsx:L531` (`title="Switch to the )} view"`), `LiteratureSynthesisView.tsx:L286`, and `ScreeningView.tsx:L294` (`title=")}"`).
3. **Phase-Oriented Navigation & Missing Project URL Persistence:** `PhaseRoadmap.tsx` hardcodes `P1..P8` done / `P9` active, renders `style={{ display: 'flex' }}` overriding tablet/mobile CSS, and `Header.tsx` clips the 11-step bar. Only `/evaluation*` routes have URL persistence; Phases 1–8 depend purely on ephemeral `App.tsx` React state.
4. **Incomplete Workflow Control Plane Integration (`api.ts`):** `frontend/src/services/api.ts` omitted `after_seq`/`limit` polling cursors, `GET /budget`, `GET /lineage`, `POST /interventions/discard`, `GET /interventions`, `POST /workflows/{id}/reports/{report_id}/finalize`, structured interventions with `expected_version_token` (`preview_snapshot_hash`), `max_llm_tokens`/`max_estimated_cost_usd` budget fields, and `PUT /research-requests/{id}`.
5. **N+1 API Pattern (`ScreeningView.tsx`):** Mounted load triggered `2N` concurrent `GET /document-status` + `GET /evidence` calls (`up to 200` requests simultaneously).
6. **Zero Error Boundaries & Mixed Aesthetic:** No React `ErrorBoundary`, severe light/dark palette mismatch and low-contrast tabs (`LiteratureSynthesisView`, `GapAssessmentView`, `CounterevidenceView`), hand-coded radial graph overlap at `89+` nodes.

---

## 5. Planned Incremental Execution Order (Milestones 11A → 11M)

1. **11A:** Fix 4 modal Rules-of-Hooks, fix `DEF-10-12` tooltips, add `ErrorBoundary` + Vitest setup, harden typed centralized `api/` client + HTTP error normalization against Phase 10 backend contracts.
2. **11B:** Establish semantic Light-first CSS token system + reusable accessible UI primitives (`Button`, `Badge`, `Card`, `Modal`, `Drawer`, `Tabs`, `Table`, `Toast`, `EmptyState`, `Skeleton`, `Tooltip`).
3. **11C:** Build collapsible responsive App Shell (`Sidebar`, `Topbar`, `MobileDrawer`) + URL router (`/`, `/research/new`, `/projects`, `/projects/:projectId/...`, `/evaluation*`, `/mcp`, `/settings`, `/help`, `404`).
4. **11D–11E:** Implement `New Research` (Perplexity-clean prompt + expandable criteria/DBs + Autonomous/Collaborative/Guided + AI Budget guard) & `My Research` + `Project Overview`.
5. **11F–11H:** Implement project-scoped `Literature` (+ Paper Detail page), `Evidence` (+ improved interactive graph canvas & claims/contradictions + LLM execution attribution), and `Research Gaps` (+ gap detail, counterevidence, 8-dim coverage, 7-dim non-compensatory gates, directions).
6. **11I–11K:** Integrate Live Workflow Activity panel (`after_seq` polling, pause/resume/cancel, checkpoints, budget, MCP traces), contextual Human Interventions (`preview` + `expected_version_token` + `409` conflict recovery + `discard` + natural-language instruction), and modernized `Report` workspace (validation blockers, workflow finalization, 7 exports).
7. **11L–11M:** Preserve & polish `Evaluation Lab` + `MetricDetailView`, build `MCP Explorer`, `Settings`, `Help`, code-split bundles via `React.lazy`, run Vitest + Browser E2E + A11y/Responsive checks + Backend Regression, and author final `docs/phase11/*.md`.
