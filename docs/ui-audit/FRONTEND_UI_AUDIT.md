# Frontend UI/UX Pre-Implementation Audit Report

**Project:** An MCP-Based Multi-Agent Framework for Autonomous Scientific Literature Review and Research Gap Assessment (`ResearchMind`)  
**Audit Date:** 2026-12-19  
**Audit Scope:** Strict read-only inspection of the existing React/TypeScript frontend, FastAPI API integration surface, database persistence capabilities, automated test/build baselines, and live multi-viewport UI screenshots. **No application source files, schemas, or evaluation records were modified.**  
**Git Working Tree Status (at audit start):** Clean (`git status --short` returned empty).

---

## Table of Contents
1. [Standalone Executive Hand-Off Summary (UI Designer & Agent Brief)](#1-standalone-executive-hand-off-summary-ui-designer--agent-brief)
2. [Frontend Technology Stack Audit](#2-frontend-technology-stack-audit)
3. [Complete Frontend Directory Structure & Core Controllers](#3-complete-frontend-directory-structure--core-controllers)
4. [Existing Application Layout Audit](#4-existing-application-layout-audit)
5. [Detailed Sidebar & Nine-Phase Timeline Analysis (Critical Priority)](#5-detailed-sidebar-and-nine-phase-timeline-analysis-critical-priority)
6. [Complete Route Inventory & Navigation Diagram](#6-complete-route-inventory--navigation-diagram)
7. [Current End-to-End User Journey (Steps 1–16)](#7-current-end-to-end-user-journey-steps-116)
8. [Individual Phase UI Audit (Phases 1–9)](#8-individual-phase-ui-audit-phases-19)
9. [Research Input & Homepage Audit](#9-research-input--homepage-audit)
10. [Research Session & Project Management Audit](#10-research-session--project-management-audit)
11. [Frontend State Management & Coupling Analysis](#11-frontend-state-management--coupling-analysis)
12. [Frontend-to-Backend API Integration Audit (106 Client Functions / 147 Backend Endpoints)](#12-frontend-to-backend-api-integration-audit-106-client-functions--147-backend-endpoints)
13. [Research Execution & Live Progress Tracking Audit](#13-research-execution--live-progress-tracking-audit)
14. [Literature Library & Paper Interface Audit](#14-literature-library--paper-interface-audit)
15. [Evidence Graph & Claim Verification Audit](#15-evidence-graph--claim-verification-audit)
16. [Research-Gap Interface Audit](#16-research-gap-interface-audit)
17. [Report Generation & Export Interface Audit](#17-report-generation--export-interface-audit)
18. [Phase 9 Evaluation Dashboard & Metric Explorer Audit](#18-phase-9-evaluation-dashboard--metric-explorer-audit)
19. [Existing Design System Audit](#19-existing-design-system-audit)
20. [Reusable Component Inventory & Code Health](#20-reusable-component-inventory--code-health)
21. [Responsiveness & Accessibility Audit (4 Viewports)](#21-responsiveness--accessibility-audit-4-viewports)
22. [Consolidated UI/UX Problem Register](#22-consolidated-uiux-problem-register)
23. [Frontend Performance & Bundle Audit](#23-frontend-performance--bundle-audit)
24. [Proposed Redesign Feasibility Matrix](#24-proposed-redesign-feasibility-matrix)
25. [Recommended Information Architecture & Page Mapping](#25-recommended-information-architecture--page-mapping)
26. [Redesign Risk Assessment & Incremental Migration Order](#26-redesign-risk-assessment--incremental-migration-order)
27. [Scientific & Functional Preservation Checklist](#27-scientific--functional-preservation-checklist)
28. [Existing Automated Test & Build Baseline](#28-existing-automated-test--build-baseline)
29. [Complete Screenshot Index (27 Captured States)](#29-complete-screenshot-index-27-captured-states)
30. [Unresolved Questions & Final Recommendations](#30-unresolved-questions--final-recommendations)

---

## 1. Standalone Executive Hand-Off Summary (UI Designer & Agent Brief)

This section provides a self-contained ~1,800-word technical brief summarizing every constraint, capability, dependency, and risk needed to plan the **Perplexity × Notion × Linear** frontend redesign without breaking any scientific workflow.

### 1.1 Current Technology Stack & Tooling
The frontend is a minimal **React 19.3.1 + TypeScript 5.9.3** single-page application bundled with **Vite 6.4.6** (`dist/assets/index-vMpm4rC7.js` = `678.66 kB`, single unsplit JS chunk; `dist/assets/index-BMMYR035.css` = `9.98 kB`). The only other runtime dependencies are **`lucide-react` (`0.475.0`)**, **`clsx` (`2.1.1`)**, and **`@rollup/wasm-node` (`4.68.2`)**. There is **no Tailwind CSS**, **no router library** (`react-router` is not installed), **no client/server state library** (no Redux/Zustand/React Query), **no charting or graph library** (SVG bar charts, reliability plots, and radial evidence graphs are hand-coded), **no KaTeX/MathJax binary** (`MathFormula.tsx` renders typographic JSX nodes), **no frontend test runner** (Vitest/Jest/Playwright are absent), and **no ESLint/Prettier**. All HTTP calls use native `fetch()` in a single `frontend/src/services/api.ts` module exposing **106 functions** mapped to Vite's `/api -> http://127.0.0.1:8000` dev proxy and FastAPI's SPA fallback in production (`backend/app/main.py`).

### 1.2 Current Layout, Navigation Architecture & Sidebar Timeline Dependency
The global shell in `frontend/src/App.tsx` renders a sticky top `<Header>` (`64px` height on desktop), a `.two-col-layout` CSS Grid (`280px 1fr`), `<main className="work-main">`, an academic `<footer>`, and 4 root-level overlays (`PaperModal`, `EvidenceViewModal`, `HistoryModal`, `McpModal`).

A critical finding of this audit is that the **9-phase sidebar (`frontend/src/components/PhaseRoadmap.tsx`) is 100% presentational plus manual step-switching, with ZERO backend execution logic or live state tracking**:
1. Its `PHASES` array hardcodes `P1`–`P8` as `{ active: false, done: true }` and `P9 Benchmark Evaluation` as `{ active: true, done: false }`, ignoring `currentRequest` completely.
2. `P9 Benchmark Evaluation` remains highlighted as active even when viewing Step 1 Intake (`ResearchForm`) or Phases 1–8.
3. Its footer still displays `"Phases 2–9 unlock as the framework is developed"` while the top header pill says `"PHASE 9 COMPLETE"`.
4. Neither `PhaseRoadmap.tsx` nor `Header.tsx` controls prerequisites, polls tasks, triggers API calls, or blocks navigation. Instead, `Header.tsx` computes green checkmarks trivially from `i < STEPS.findIndex(s => s.id === activeStep)`—meaning clicking `4 Screening` or `11 Benchmark` marks earlier steps green even when no research request exists!
5. Clicking `P2–P8` in the sidebar without a loaded `currentRequest` triggers conditional guards in `App.tsx` (`activeStep === 'screening' && currentRequest && ...`), producing a **completely blank white/lavender screen** (`27_unloaded_phase_empty_state.png`).
6. On tablet (`768x1024`) and mobile (`390x844`), `PhaseRoadmap.tsx`'s inline `style={{ display: 'flex' }}` overrides `.sidebar-col { display: none; }` in `index.css`, stacking a ~`757px` full-width navy sidebar *above* `<main>` and pushing 100% of the actual workspace off the first screen.

**Conclusion on Timeline Removal:** Removing `PhaseRoadmap.tsx` is **completely safe without refactoring backend or execution state**, provided its navigation responsibility (`navigateStep` into `dashboard`, `screening`, `graph`, `synthesis`, `counterevidence`, `verification`, `assessment`, `report`, `evaluation`) is re-housed into project-scoped workspace tabs + global navigation, and every view renders an explicit empty/project-selector state when `currentRequest === null`.

### 1.3 Routing & Persistence Reality Check
- **Routing:** Only Phase 9 Evaluation has true URL routes (`/evaluation`, `/evaluation/:experimentId`, `/evaluation/:experimentId/metrics/:metricSlug`, `/evaluation/:experimentId/runs/:runId/metrics/:metricSlug`), parsed manually via regex in `App.tsx` (`parseEvaluationLocation`) and served on hard refresh by FastAPI's SPA fallback (`backend/app/main.py`). **Phases 1–8 have zero URL routes**—they live entirely in React component state (`activeStep`, `currentRequest`), so browser refresh loses the active research project and returns to Step 1 (`/`).
- **Project Persistence & History:** The backend *already* persists full `ResearchRequest` records in SQLite (`literature_review.db`) with cascade deletion, plus versioned `ResearchReport` records (`report_version`, `is_current`, `is_stale`) and per-section immutable revisions. Currently `HistoryModal.tsx` exposes **List**, **Reopen**, and **Delete**. **Rename/Edit** (`PUT /api/research-requests/{request_id}`) is **already implemented in the backend (`research.py`)** but not yet wired in `api.ts`. **Project Duplication** and **User Authentication** do **not** exist in either frontend or backend.
- **Autonomous vs. Manual Execution:** Crucially, the backend **does NOT have a single end-to-end "run Phases 1–8 autonomously" pipeline endpoint**, nor any background worker queue (Celery/RQ/APScheduler), WebSockets, SSE streams, or numeric progress percentage columns. Every phase (`strategy -> search -> screening -> extraction -> graph -> synthesis -> counterevidence -> verification -> coverage & gap assessment -> report`) executes via discrete per-phase synchronous/`async` FastAPI POST requests returning DB-persisted run records.

### 1.4 Existing UI/UX System & Top Usability Findings
Visually, the frontend suffers from **severe aesthetic fragmentation**: Phase 1 intake/strategy/corpus and modals use light `.card` styling (`#ffffff` on `#f0f2ff`), Phases 4–7 mix bright `#f0f2ff` outer backgrounds with dark cards, Phase 8–9 render deep dark-slate cards (`#0f172a`/`#1e293b`), and **color contrast breaks in several screens**:
- **Phase 4 (`LiteratureSynthesisView.tsx`):** White `<h1>` (`#fff`) sits directly on light `#f8fafc` background (`12_phase4_synthesis_overview.png`), rendering the title nearly invisible.
- **Phase 7 (`GapAssessmentView.tsx`):** The active sub-tab renders pale lavender text on a pale lavender background (`17_phase7_gap_assessment.png`).
- **Phase 5 (`CounterevidenceView.tsx`):** Inactive sub-tabs have faint light-gray text on light background (`15_phase5_assessed_publications.png`).
- **Header (`Header.tsx`):** The 11-step bar clips behind the right action buttons at **every tested viewport** (`1440px`, `1280px`, `768px`, `390px`).
- **React Bug Risk (Critical Latent Crash):** Four modals (`PaperModal.tsx`, `EvidenceViewModal.tsx`, `HistoryModal.tsx`, `McpModal.tsx`) execute `if (!openOrData) return null;` *before* calling `useState`/`useEffect`. When a mounted modal transitions from closed (`null`/`false`) to open, React 19 hook counts change, risking a fatal Rules-of-Hooks crash depending on mount conditions.
- **Accessibility:** Zero ARIA modal roles (`role="dialog"`/`aria-modal`), no Escape-key closing, no `ErrorBoundary`, `<th ...>` missing `scope="col"`, 9 unlabeled form inputs on `/`, `h1` omitted or skipped in 8 views, and broken template literal `title` attributes (`")} view"`).
- **Academic & Domain Integrity:** Phase 9 Metric Explorer *is* genuinely implemented (33 backend metrics / 41 client catalog entries, clickable cards, typographic LaTeX formulas, Context Switchers, 6-class confusion matrices, 5-bin calibration diagrams, baseline/ablation charts, `0` fabricated values). However, upstream Phases 2–8 still expose raw snake_case enum tokens (`Partial_failure`, `GENERALISATION_GAP`, `'moderate_coverage'`, `['crossref']`) and dense unpaginated lists (`ScreeningView` caps `page_size: 100` silently without pagination UI).

### 1.5 Recommended Redesign Direction & Risks
A **Perplexity × Notion × Linear** workspace is **highly feasible**, with the vast majority (`~85%`) achievable via **frontend-only restructuring**:
- **Recommended Global Nav:** `Home / New Research` (Perplexity-style clean prompt box with expandable criteria/DBs), `My Research` (persistent workspace project hub), `Evaluation Lab` (`/evaluation` & `/evaluation/:id/metrics/:slug` preserved verbatim), `MCP Tools` & `Settings/Help`.
- **Recommended Project Workspace (`/projects/:requestId/...`):** Contextual sub-nav with `Overview`, `Literature` (Corpus + Screening + PDF/Evidence inspector), `Evidence Graph & Claims` (Phase 3 Graph + Phase 6 Claim Verification), `Research Gaps` (Phase 4 Candidates + Phase 5 Counterevidence + Phase 7 Coverage/Ranking), and `Report` (Phase 8 reader/editor/exporter).
- **Frontend vs. Backend Scope:** Removing the timeline, adding URL routes for projects (`/projects/:id/:tab`), building a client-side step-runner ("Run Next Stage" or chained sequential stage runner with clear stage stepper + collapsible technical logs), fixing contrast/ARIA/Rules-of-Hooks, splitting the `678 kB` bundle with `React.lazy`, and creating unified design tokens require **zero backend changes**. Only **true background autonomous orchestration**, **real-time % streaming**, **server-side pagination on Phase 2–7 tables**, **project duplication**, or **project search/filtering beyond `skip`/`limit`** require backend additions (plus wiring existing `PUT /api/research-requests/{id}` for rename).
- **Verification Baseline:** Backend pytest suite passes **`143 passed, 0 failed, 0 skipped`** (`191.73s`), frontend Vite+TS build passes cleanly (`0` errors), and live Chrome DevTools inspection confirms **`0` runtime JS errors** and **`0` failed HTTP (`>=400`) requests**.

---

## 2. Frontend Technology Stack Audit

Inspected from `frontend/package.json`, `frontend/package-lock.json`, `frontend/tsconfig.json`, `frontend/vite.config.ts`, `frontend/index.html`, and source imports across `frontend/src/`.

| Category | Technology / Package | Declared (`package.json`) | Resolved (`package-lock.json`) | Current Purpose & Usage | Retain? & Notes |
|---|---|---|---|---|---|
| UI Framework | `react`, `react-dom` | `^19.0.0` | `19.3.1` | Core rendering, hooks (`useState`, `useEffect`, `useMemo`, `useRef`) across all 20 components (`App.tsx`, `main.tsx`). | **Retain.** Modern React 19; fix Rules-of-Hooks early returns in 4 modals before adding strict ESLint `react-hooks`. |
| Language & Type Check | `typescript` (`@types/react`, `@types/react-dom`) | `^5.7.0` (`^19.0.0`) | `5.9.3` | Strict mode (`"strict": true`), though `"noUnusedLocals": false` and `"noUnusedParameters": false` in `tsconfig.json`. Several files use `any` in state/handlers (`api.ts`, `McpModal.tsx`, `EvaluationDashboardView.tsx`). | **Retain.** Enable `noUnusedLocals` incrementally to clean dead imports (`getGapCounterevidencePublications`, `startSingleGapAssessment`). |
| Build Tool & Dev Server | `vite`, `@vitejs/plugin-react`, `@rollup/wasm-node` | `^6.2.0`, `^4.3.4`, `^4.68.2` | `6.4.6`, —, `4.68.2` | Fast HMR dev server on `:5173` proxying `/api -> http://127.0.0.1:8000`; builds production `frontend/dist/`. | **Retain.** Works reliably on Windows (`@rollup/wasm-node` avoids native binary issues). Add code-splitting via `React.lazy`. |
| Icon Library | `lucide-react` | `^0.475.0` | `0.475.0` | Consistent vector UI icons used across all components (`Header`, `PhaseRoadmap`, Phases 1–9, modals). | **Retain.** Lightweight tree-shaken SVGs, matches Linear/Notion aesthetic cleanly. |
| Class Utility | `clsx` | `^2.1.1` | `2.1.1` | Conditional CSS class joining (imported minimally; most components use template literals or inline styles). | **Retain** (or expand usage when eliminating inline styles). |
| Routing Library | *None* (`window.history.pushState` + regex) | — | — | `App.tsx` manually parses `/evaluation*` paths; Phases 1–8 have **no routes** (`activeStep` state only). | **Recommend evaluating** lightweight routing (`react-router-dom`) *or* extending `App.tsx`'s router to handle `/projects/:id/:section` cleanly with browser history. |
| Global / Server State | *None* (React `useState` + `useEffect`) | — | — | `App.tsx` holds `currentRequest`, `currentStrategy`, active step; each phase fetches via `api.ts` `fetch()` on mount. | **Evaluate:** Keep simple context/hooks or adopt lightweight request caching (`@tanstack/react-query`) only if cross-tab navigation re-fetching becomes noisy. |
| API Communication | Native Fetch API (`frontend/src/services/api.ts`) | Built-in | Built-in | 106 exported `fetch()` wrappers & URL builders against `/api`. No retry/timeout/`AbortController`. | **Retain wrapper pattern**, add shared `apiFetch` helper with `AbortController` & unified error extraction during refactor. |
| CSS & Styling | Vanilla CSS (`frontend/src/index.css`) + inline `style={{}}` | Built-in | Built-in | Mix of `:root` CSS variables/classes (`.card`, `.btn`, `.badge`) and heavy per-component inline `style` objects. **No Tailwind/CSS Modules.** | **Standardize:** Either formalize semantic design tokens in CSS variables/CSS Modules or introduce Tailwind deliberately if approved. |
| Charts & Visualizations | Custom inline `<svg>` & HTML/CSS bars | Built-in | Built-in | `EvaluationDashboardView` (grouped bar SVG), `MetricDetailView` (horizontal bar SVG + 5-bin calibration scatter SVG), `LiteratureSynthesisView` (CSS progress/year bars). | **Retain for simple charts;** works cleanly with zero bloat. Consider lightweight helper abstractions if new multi-series charts are added. |
| Knowledge Graph Viz | Custom inline `<svg>` (`EvidenceGraphView`, `ClaimVerificationView`) | Built-in | Built-in | Hand-coded concentric circular layout (`viewBox="0 0 1400 1000"` in Phase 3; `720x380` in Phase 6). Overlaps severely at 89+ Paper nodes. | **High-value upgrade candidate:** Keep SVG for small subgraphs or adopt a lightweight force/DAG layout (`elkjs`, `d3-force`, or canvas/WebGL) to fix node overlapping. |
| Math Rendering | Custom JSX TeX Parser (`MathFormula.tsx`) | Custom | Custom | Renders stacked `\frac`, `\binom`, `\sum`, `\hat`, `\bar`, subscripts/superscripts with ARIA labels. | **Retain.** Zero-dependency, fast, offline-safe, verified working in Phase 9 audit. |
| Markdown / Report Preview | Custom line parser (`FormattedSectionMarkdown` in `ReportGenerationView.tsx`) | Custom | Custom | Parses `#–####`, pipe tables, `>` quotes, `-`/`*`/`1.` lists, `**bold**`, `` `code` ``, stripping HTML comments. | **Retain or upgrade cautiously:** Does not support links `[text](url)`, italic `*...*` (literal `*` leaked into Phase 8 Abstract in `18_phase8_report_preview.png`), or footnotes. |
| PDF / Document Preview | Native `<a>` download / backend PyMuPDF/DOCX generation | Backend | Backend | Frontend does not render PDFs in-browser (`ReportGenerationView` exports and links to `/api/report-exports/{id}/download`; `SearchDashboard` links externally to PDF URLs). | **Retain** download links; optionally embed native `<iframe>`/`<object>` preview if PDF inline viewing is desired. |
| Theme System | *None* (fixed light shell + ad-hoc dark feature panels) | — | — | Only Light shell (`#f0f2ff`) + dark gradient hero/cards exists. No theme provider or toggle. | **Implement** unified CSS custom-property theme tokens (Light default + optional Dark mode) during redesign. |
| Typography | Google Fonts (`index.html`) | External CDN | — | `Inter` (300–800), `Sora` (400–800), `JetBrains Mono` (400–500) loaded via `<link>` in `frontend/index.html`. | **Retain.** Matches modern academic/Linear aesthetic well; add local font fallback safety for offline environments. |
| Testing / Linting | *None* in `frontend/` | — | — | Zero unit/component tests, no ESLint, no Prettier. | **Gap:** Recommend adding `vitest` + `@testing-library/react` + ESLint alongside redesign. |

---

## 3. Complete Frontend Directory Structure & Core Controllers

```text
frontend/
├── index.html                          # Document entry point; loads Inter, Sora, JetBrains Mono Google Fonts
├── package.json                        # Minimal Vite + React 19 + TS 5.7 + lucide-react + clsx manifest
├── package-lock.json                   # Exact lockfile (React 19.3.1, Vite 6.4.6, TypeScript 5.9.3)
├── tsconfig.json                       # TS config (ES2020, strict: true, noUnusedLocals: false)
├── vite.config.ts                      # Dev server (:5173) with `/api -> http://127.0.0.1:8000` proxy
└── src/
    ├── main.tsx                        # React 19 StrictMode root mount (`#root`) + imports `index.css`
    ├── index.css                       # Global design tokens (`:root`), buttons, badges, `.two-col-layout`, `.work-main`, modal styles
    ├── App.tsx                         # Root shell, global state, phase router (`activeStep`), manual `/evaluation*` URL parser, modals, footer
    ├── components/
    │   ├── Header.tsx                  # Sticky top navbar: brand pill (`PHASE 9 COMPLETE`), 11-step bar, MCP Tools / History / New Review actions
    │   ├── PhaseRoadmap.tsx            # Left 280px sidebar timeline (P1–P9): static hardcoded `done`/`active` status + click navigation
    │   ├── ResearchForm.tsx            # Step 1 / Phase 1 intake form (core research details, RQs, search config, advanced options)
    │   ├── StrategyEditor.tsx          # Step 2 / Phase 1 search strategy viewer, concept/keyword badges, & per-DB query editor
    │   ├── SearchDashboard.tsx         # Step 3 / Phase 1 retrieved corpus dashboard, provider badges, search/filter/sort, paginated paper cards
    │   ├── ScreeningView.tsx           # Phase 2 automated screening, human overrides, PDF fetch/upload, & structured extraction triggers
    │   ├── EvidenceGraphView.tsx       # Phase 3 custom SVG knowledge graph canvas, concentric layout, node inspector, & provenance trace
    │   ├── LiteratureSynthesisView.tsx # Phase 4 synthesis overview, paper matrix, themes, trends, narrative, candidate gaps, & history
    │   ├── CounterevidenceView.tsx     # Phase 5 resilience profile, claims/queries, assessed publications, & ground-truth passage inspector
    │   ├── ClaimVerificationView.tsx   # Phase 6 atomic claim verification, evidence subgraph SVG, contradictions, & human audit review
    │   ├── GapAssessmentView.tsx       # Phase 7 7-dim scoring, 8-dim coverage, residual formulation, ranking, directions, & review
    │   ├── ReportGenerationView.tsx    # Phase 8 prerequisite readiness, outline editor, markdown section preview/edit, traceability, quality & export
    │   ├── EvaluationDashboardView.tsx # Phase 9 benchmark runner, Live LLM opt-in panel, metric cards, charts, stats, datasets, stress, human eval
    │   ├── MetricDetailView.tsx        # Dedicated Phase 9 reusable metric explorer page (sections A–S, confusion matrix, reliability plot)
    │   ├── MathFormula.tsx             # Custom zero-dependency TeX-to-JSX typographic renderer
    │   ├── PaperModal.tsx              # Paper metadata, source provenance, BibTeX/plain copy, & raw JSON inspection modal
    │   ├── EvidenceViewModal.tsx       # 6-tab extracted paper evidence & passage verification/flagging modal
    │   ├── GraphBuildModal.tsx         # Phase 3 graph integrity audit & build-batch history modal
    │   ├── HistoryModal.tsx            # Saved ResearchRequest list, reopen trigger, & cascade delete modal
    │   └── McpModal.tsx                # Read-only MCP tool directory inspector (`fetch('/api/mcp/tools')`)
    ├── services/
    │   └── api.ts                      # Centralized 106-function HTTP API client (`fetch` wrappers & export URL builders)
    ├── types/
    │   ├── index.ts                    # Phase 1 & 2 types (`ResearchRequest`, `SearchStrategy`, `Paper`, `Screening*`, `EvidenceRecord`)
    │   ├── graph.ts                    # Phase 3 types (`EvidenceGraphData`, `GraphNode`, `GraphEdge`, `ProvenanceChain`, `GraphValidationRecord`)
    │   ├── synthesis.ts                # Phase 4 types (`SynthesisRun`, `SynthesisOverview`, `CandidateResearchGap`, `ComparisonRow`)
    │   ├── counterevidence.ts          # Phase 5 types (`CounterevidenceClaim`, `CounterevidenceQuery`, `CounterevidenceAssessment`, `Profile`)
    │   ├── claimVerification.ts        # Phase 6 types (`AtomicClaim`, `ClaimEvidenceSubgraph`, `VerificationOutcome`, `ClaimVerificationReport`)
    │   ├── gapAssessment.ts            # Phase 7 types (`ResearchGapAssessment`, `LiteratureCoverageAssessment`, `ResidualGap`, `GapRanking`)
    │   ├── report.ts                   # Phase 8 types (`ReportPrerequisites`, `ResearchReportDetail`, `ReportSection`, `ReportClaim`, `ReportExport`)
    │   └── evaluation.ts               # Phase 9 types (`ExperimentDetail`, `BenchmarkDataset`, `MetricDefinition`, `MetricDetailResponse`, etc.)
    └── utils/
        ├── metricFormatters.ts         # Numeric, percentage, latency, p-value, CI, config display name & gap classification formatters
        └── metricRegistry.ts           # Static 41-metric catalog, alias/slug lookup (`resolveClientMetricMeta`), and deep-link URL builder
```

*Excluded directories:* `frontend/node_modules/` and `frontend/dist/`. There are no test, hooks, store, context, or local image asset directories.

### Primary Control Files Summary
* **Application Layout & Shell:** [`frontend/src/App.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/App.tsx) & [`frontend/src/index.css`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/index.css)
* **Sidebar & Timeline:** [`frontend/src/components/PhaseRoadmap.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/PhaseRoadmap.tsx)
* **Header:** [`frontend/src/components/Header.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/Header.tsx)
* **Navigation & Routing:** `navigateStep`, `navigateEvaluationUrl`, `parseEvaluationLocation` inside `App.tsx` (plus backend `spa_fallback` in [`backend/app/main.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/main.py))
* **Research Workflow & State:** `activeStep`, `currentRequest`, `currentStrategy`, `lastExecution` inside `App.tsx`
* **Report Rendering:** [`frontend/src/components/ReportGenerationView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/ReportGenerationView.tsx)
* **Evidence Graph Rendering:** [`frontend/src/components/EvidenceGraphView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/EvidenceGraphView.tsx) & [`ClaimVerificationView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/ClaimVerificationView.tsx)
* **Evaluation & Metric Detail:** [`EvaluationDashboardView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/EvaluationDashboardView.tsx), [`MetricDetailView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/MetricDetailView.tsx), [`metricRegistry.ts`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/utils/metricRegistry.ts)

---

## 4. Existing Application Layout Audit

### Shell Hierarchy (`App.tsx` lines 259–443)
```text
div.app-shell (flex column, min-height: 100vh)
├── <Header /> (sticky top: 0, z-index: 40, height/min-height: 64px, dark indigo gradient)
├── [Optional Error Banner] (`errorMsg` in #fef2f2 red strip, dismissible)
├── div.two-col-layout (CSS Grid: `280px 1fr`, min-height: calc(100vh - 64px))
│   ├── <PhaseRoadmap /> (`aside.sidebar-col`, 280px fixed track on desktop, `padding: 1.5rem 1rem`)
│   └── <main className="work-main"> (`flex: 1; min-width: 0; background: #f0f2ff; padding: 2rem 2.5rem` [0.85rem <=768px])
│       └── Conditionally mounted active phase view (`ResearchForm` .. `EvaluationDashboardView` / `MetricDetailView`)
├── <PaperModal /> | <EvidenceViewModal /> | <HistoryModal /> | <McpModal /> (z-index: 50 overlays)
└── <footer> (sticky bottom of flex shell, white `#fff`, border-top `#e2e8f0`, padding `0.85rem 1.5rem`)
```

### Key Layout Characteristics & Findings
* **Dimensions & Spacing:** Desktop container `.app-container` caps at `max-width: 1420px; padding: 0 1.5rem`. Work area `.work-main` uses `padding: 2rem 2.5rem` on `>768px` and `0.85rem` on `<=768px`, though most inner phase cards enforce their own `maxWidth` (`1180px` in `MetricDetailView`, none in `ReportGenerationView` or `EvaluationDashboardView`), creating slight visual width shifts between views.
* **Fixed vs. Scrollable Regions:** `<Header>` is `position: sticky; top: 0;`. Neither `<PhaseRoadmap>` nor `<main>` creates independent scrollable panes—the entire document body scrolls vertically together. (In `01_homepage_intake_and_sidebar.png` / `19_phase9_evaluation_dashboard.png`, when `<main>` grows very tall, the bottom of `PhaseRoadmap` stretches via `minHeight: '100%'` with empty dark-navy space between `P9` and the bottom note.)
* **Collapsible Sidebar:** **Not supported.** There is no collapse toggle state or rail mode on desktop (`280px` permanent column).
* **Mobile / Tablet Breakpoints (`index.css` lines 466–474):**
  * `@media (max-width: 1024px)` intends to collapse `.two-col-layout` to `1fr` and hide `.sidebar-col { display: none; }`. **BROKEN IN PRACTICE:** `PhaseRoadmap.tsx` sets `style={{ ..., display: 'flex' }}` inline, overriding the CSS rule so the sidebar remains visible as a full-width `757px`-tall stacked block above `<main>` on `768px` and `390px` viewports (`24_tablet_768x1024.png`, `25_mobile_390x844_homepage.png`).
  * Moreover, even if `.sidebar-col` hid properly, **there is no hamburger menu or drawer**, leaving users on `<=1024px` dependent entirely on the clipped horizontal step bar in `<Header>`.
* **Global Notifications, Loading & Error Boundaries:**
  * Only `App.tsx` steps 1–3 (`handleCreateRequest`, `handleExecuteSearch`, `handleSelectSavedRequest`) share the global top red error banner and full-button `.spinner`. Phases 2–9 each implement separate local `isLoading`, `errorMsg`, and alert boxes—meaning some views (`SearchDashboard`, `McpModal`, `GraphBuildModal`, `EvidenceViewModal`, `ScreeningView` `loadData`) fail silently to `console.error` or block the browser with `window.alert()`.
  * **No React `ErrorBoundary`** wraps `<App />` or `<main>`, so any render exception (such as the Rules-of-Hooks violation in modals or malformed backend data) crashes the entire React tree to a blank screen.
* **Breadcrumbs:** Only `MetricDetailView.tsx` has breadcrumbs (`Evaluation > Experiment > Metric Explorer > [Metric]`). No breadcrumb exists in Phases 1–8 to show which project (`topic`) or sub-section is active.

---

## 5. Detailed Sidebar & Nine-Phase Timeline Analysis (Critical Priority)

This section dissects `frontend/src/components/PhaseRoadmap.tsx` (lines 1–151), its interaction with `frontend/src/components/Header.tsx` (lines 12–118), and `frontend/src/App.tsx`.

### 5.1 How the Sidebar & Timeline Work Today
* **Location:** Implemented in `PhaseRoadmap.tsx`, rendered inside `App.tsx` line 291 inside `.two-col-layout`.
* **Phase Definitions (`PhaseRoadmap.tsx` lines 7–53):** Static module-level constant `PHASES` (9 entries `P1`–`P9`). Notice **Steps 1 (`Input`) and 2 (`Strategy`) have NO entries in `PhaseRoadmap.tsx`** — `P1 Literature Retrieval` maps directly to `stepId: 'dashboard'`.
* **Phase Completion & Active Selection:**
  * Every item in `PHASES` has **hardcoded booleans**: `P1`–`P8` have `active: false, done: true` (using `CheckCircle2` green icon + muted `#10b981` circle), while `P9 Benchmark Evaluation` has `active: true, done: false` (cyan `FlaskConical` icon + pulsing cyan dot).
  * `PhaseRoadmapProps` accepts `{ currentActiveStep, onSelectStep }`. When rendering, `isCurrentView = phase.stepId && currentActiveStep === phase.stepId` adds class `active` (slightly lighter purple highlight box), **yet `phase.active` (`true` only on `P9`) still controls the bright white text, bright cyan circle, and pulsing status dot**, so `P9 Benchmark Evaluation` looks "currently active/running" at all times, including on `/`!
* **Click Behavior & Prerequisites:**
  * Clicking any `P1–P9` row invokes `onSelectStep(phase.stepId)` -> `navigateStep(step)` in `App.tsx`, which unconditionally runs `setActiveStep(step)` (and `pushState('/evaluation...')` only if `step === 'evaluation'`).
  * **Does navigation check phase completion or prerequisites?** **NO.** Users can jump directly to `P8 Report Generation` or `P2 Screening` before creating or loading any research request—triggering the blank `<main>` screen (`27_unloaded_phase_empty_state.png`) because `App.tsx` guards `<ScreeningView />` through `<ReportGenerationView />` behind `&& currentRequest`.
* **Parallel Top Header Stepper (`Header.tsx` lines 12–118):**
  * `Header.tsx` renders a *second, conflicting* 11-step horizontal timeline (`1 Input` through `11 Benchmark`).
  * Unlike `PhaseRoadmap`, `Header.tsx` computes `isDone = i < activeIdx` where `activeIdx = STEPS.findIndex(s => s.id === activeStep)`. Consequently, clicking `6 Synthesis` turns Steps 1–5 green even if no search or graph build was ever executed!
  * As observed in screenshots `01`–`26`, the 11-step horizontal bar overflows and clips at `7 Coun` at `1440px` desktop behind the right-side action buttons (`MCP Tools`, `History`, `New Review`).

### 5.2 Classification of All Timeline Responsibilities

| Responsibility Area | Implemented in `PhaseRoadmap.tsx`? | Implemented in `Header.tsx` Stepper? | Actual Code Reference | Classification |
|---|---|---|---|---|
| **1. Purely visual presentation** | **Yes** (`PHASES` metadata, green checkmarks, `P9` pulse dot, `"Phases 2–9 unlock..."` footer) | **Yes** (11-step circles, connector lines, `activeIdx` visual checkmarks) | `PhaseRoadmap.tsx:7-53, 91-147`; `Header.tsx:78-118` | **Purely visual presentation** (misleadingly static) |
| **2. Navigation** | **Yes** (calls `onSelectStep(phase.stepId)` directly to change `activeStep`) | **Yes** (calls `onSelectStep(step.id)`) | `PhaseRoadmap.tsx:87`; `Header.tsx:85`; `App.tsx:137-147` | **Navigation** |
| **3. Workflow state management** | **No** (does not read `currentRequest` or store completion) | **No** (fakes `isDone` by array index) | `App.tsx:103-112` owns `currentRequest`/`currentStrategy` | *Not in timeline* |
| **4. Backend execution control** | **No** (triggers 0 API calls) | **No** (triggers 0 API calls) | `api.ts` calls happen in `App.tsx` & each Phase view | *Not in timeline* |
| **5. Progress reporting** | **No** (static `done: true` / `active: true` text) | **No** | No global progress store exists | *Not in timeline* |
| **6. Error reporting** | **No** | **No** | Local error banners inside `App.tsx` & Phase views | *Not in timeline* |
| **7. Other dependencies** | None; no other component imports or reads state from `PhaseRoadmap` | Only receives `activeStep` + click callbacks from `App.tsx` | Verified via project-wide structure | **Zero downstream coupling** |

### 5.3 Impact of Immediate Removal & Safe Decoupling Plan
* **What happens if `PhaseRoadmap.tsx` is removed right now?**
  1. Nothing breaks in `ResearchForm`, `StrategyEditor`, Phase 1–8 components, Phase 9 components, `api.ts`, or the backend.
  2. However, **because `Header.tsx`'s step strip clips Steps 8–11 (`Verify Claims`, `Gap Assessment`, `Report`, `Benchmark`) behind action buttons on `1440px` laptops/desktops, users would immediately lose visible mouse access to Phases 6–9** (unless stepping manually via per-view CTA buttons like `Explore Evidence Graph ->`, which currently stop after Phase 3!). Note that Phases 4 (`LiteratureSynthesisView`), 5 (`CounterevidenceView`), 6 (`ClaimVerificationView`), and 7 (`GapAssessmentView`) render **zero `"Proceed to next phase ->"` buttons** of their own—without the sidebar, a user in `Synthesis` cannot reach `Counterevidence`, `Verify Claims`, `Gap Assessment`, `Report`, or unclipped `Benchmark`!
* **Required Relocation Before Removing `PhaseRoadmap.tsx`:**
  1. Move `dashboard`, `screening`, `graph`, `synthesis`, `counterevidence`, `verification`, `assessment`, `report` navigation into a clear **project workspace sub-navigation** (e.g., `Overview | Literature | Evidence | Research Gaps | Report`, exposing nested views inside each domain tab).
  2. Move `evaluation` (`Benchmark Evaluation`) into **global top-level navigation** (`Evaluation Lab`) since it operates on frozen benchmark datasets and experiments rather than requiring a single active `ResearchRequest` (`currentRequest === null`).
  3. Add an explicit **Unloaded / Select Project empty state** inside project workspace views so direct navigation without `currentRequest` offers `"Create New Research"` or `"Open Saved Project"` rather than a blank screen.
  4. Remove the redundant 11-step bar from `Header.tsx` (or replace it with a compact breadcrumb + task status indicator inside the project workspace).

---

## 6. Complete Route Inventory & Navigation Diagram

The application uses **hybrid manual routing**: real URLs exist **only** for `/evaluation*`, while Phases 1–8 rely on React state (`activeStep` + `currentRequest`) at URL `/`.

| Route / View Key | Page Name | Component | Purpose | Parameters / State Dependencies | Navigation Entry Point | Direct URL & Refresh (`F5`) Work? | Incorporable into Project Workspace? |
|---|---|---|---|---|---|---|---|
| `/` (`activeStep: 'form'`) | Define Research / Homepage | `ResearchForm.tsx` | Initial intake form (`topic`, `objective`, RQs, DBs, criteria) | Optional `isLoading` | Initial `/` load, `"New Review"`, Header Step `1 Input` | **Yes** (loads fresh default form) | **Yes** (`/new` or `/` home composer) |
| `/` (`activeStep: 'strategy'`) | Search Strategy Editor | `StrategyEditor.tsx` | Review concepts, keywords, & edit per-DB queries | **Requires** `currentRequest` & `currentStrategy` in memory | After form submit (`handleCreateRequest`) or `"Modify Strategy"` | **No** (always boots to `'form'`; blanks if switched without state) | **Yes** (`/projects/:id/literature?view=strategy`) |
| `/` (`activeStep: 'dashboard'`) | Literature Corpus Dashboard | `SearchDashboard.tsx` | Browse, search, filter, sort, paginate & export corpus | **Requires** `currentRequest` in memory; optional `lastExecution` | After `"Start Literature Search"`, `HistoryModal` load, Sidebar `P1`, Header `3 Corpus` | **No** (requires History reopen after refresh) | **Yes** (`/projects/:id/literature`) |
| `/` (`activeStep: 'screening'`) | Screening & Evidence Extraction | `ScreeningView.tsx` | Automated screening, human overrides, PDF fetch/upload, extraction | **Requires** `currentRequest` in memory (blank screen if null!) | `"Screening & Evidence (Phase 2)"`, Sidebar `P2`, Header `4 Screening` | **No** (blanks/boots to `/` on refresh) | **Yes** (`/projects/:id/literature?view=screening`) |
| `/` (`activeStep: 'graph'`) | Evidence Knowledge Graph | `EvidenceGraphView.tsx` | Interactive concentric SVG graph, sync, node inspector, trace | **Requires** `currentRequest` in memory (blank if null!) | `"Explore Evidence Graph"`, Sidebar `P3`, Header `5 Graph` | **No** | **Yes** (`/projects/:id/evidence?view=graph`) |
| `/` (`activeStep: 'synthesis'`) | Literature Synthesis & Candidate Gaps | `LiteratureSynthesisView.tsx` | Matrix, themes, trends, narrative, candidate gaps, run history | **Requires** `currentRequest` in memory (blank if null!) | `"Synthesize Literature ->"`, Sidebar `P4`, Header `6 Synthesis` | **No** | **Yes** (`/projects/:id/gaps?view=synthesis`) |
| `/` (`activeStep: 'counterevidence'`) | Counterevidence Search & Profile | `CounterevidenceView.tsx` | Adversarial queries, assessed counter-publications, ground truth | **Requires** `currentRequest` in memory (blank if null!) | Sidebar `P5`, Header `7 Counterev.` | **No** | **Yes** (`/projects/:id/gaps?view=counterevidence`) |
| `/` (`activeStep: 'verification'`) | Claim Verification & Subgraph | `ClaimVerificationView.tsx` | Claim verdicts, subgraph SVG, contradictions, audit log | **Requires** `currentRequest` in memory (blank if null!) | Sidebar `P6`, Header `8 Verify Claims` | **No** | **Yes** (`/projects/:id/evidence?view=claims`) |
| `/` (`activeStep: 'assessment'`) | Coverage & Gap Classification | `GapAssessmentView.tsx` | 7-dim scores, 8-dim coverage, residual gaps, ranking, directions | **Requires** `currentRequest` in memory (blank if null!) | Sidebar `P7`, Header `9 Gap Assessment` | **No** | **Yes** (`/projects/:id/gaps?view=assessment`) |
| `/` (`activeStep: 'report'`) | Report Generator & Exporter | `ReportGenerationView.tsx` | Readiness check, outline, section editor, traceability, PDF/DOCX/MD/HTML | **Requires** `currentRequest` in memory (blank if null!) | Sidebar `P8`, Header `10 Report` | **No** | **Yes** (`/projects/:id/report`) |
| `/evaluation` (`activeStep: 'evaluation'`) | Evaluation Lab Dashboard | `EvaluationDashboardView.tsx` | Multi-domain benchmarks, Live LLM opt-in, metric explorer, stats | Optional `?tab=` query param; self-loads experiments via API | Sidebar `P9`, Header `11 Benchmark`, direct URL | **Yes** (SPA fallback in `main.py`) | **Yes** (standalone Global Lab, optional `currentRequest` snapshot button) |
| `/evaluation/:experimentId` | Evaluation Lab (Experiment Scoped) | `EvaluationDashboardView.tsx` | Same dashboard pre-scoped to `:experimentId` | `:experimentId`, optional `?tab=` (`overview`, `explorer`, `cases`, `stats`, `datasets`, `mcp_stress`, `human`) | Back from Metric Detail, Sidebar `P9` once `expId` cached | **Yes** (`main.py` SPA fallback verified) | **Yes** (Global Evaluation Lab) |
| `/evaluation/:experimentId/metrics/:metricSlug` | Metric Detail Page | `MetricDetailView.tsx` | Deep dive (A–S): formula, breakdown, baselines, ablations, stats | `:experimentId`, `:metricSlug`; optional `?config=&domain=&tab=` | Clicking Metric Cards, comparison table cells/headers, Explore links | **Yes** (`main.py` SPA fallback verified HTTP 200) | **Yes** (Evaluation Lab sub-route) |
| `/evaluation/:experimentId/runs/:runId/metrics/:metricSlug` | Run-Scoped Metric Detail Page | `MetricDetailView.tsx` | Single-run unaggregated view of a metric | `:experimentId`, `:runId`, `:metricSlug`, optional query params | Deep link (`run_id` passed in query or path) | **Yes** (`main.py` SPA fallback verified) | **Yes** (Evaluation Lab sub-route) |
| Dedicated Paper Detail Page (`/papers/:id`) | *Does not exist* | `PaperModal.tsx` (modal) | Inspect metadata, provenance & raw JSON | `selectedPaper` in `App.tsx` state | Clicking title / `Inspect Details` in `SearchDashboard` | **No** (modal only, no route) | Can become `/projects/:id/literature/:paperId` |
| Dedicated Gap Detail Page (`/gaps/:id`) | *Does not exist* | Modals/inline panes inside Phases 4 & 7 | Inspect candidate & assessed gap details | Local state inside Phase 4/7 | Clicking gap card | **No** | Can become `/projects/:id/gaps/:gapId` |
| Settings Page (`/settings`) | *Does not exist* | — (partial API config inside `EvaluationDashboardView` Live LLM panel) | — | — | None | **No** | New route if user preferences/theme/LLM defaults are centralized |
| 404 / Error Page | *Does not exist* | *None* (`parseEvaluationLocation` falls back to `'form'` at `/`) | Unrecognized paths like `/foo` silently render `ResearchForm` | None | Invalid browser URL | Silently serves `/` (`ResearchForm`) | Recommend explicit Not-Found view |

### Navigation Observations: Orphaned, Blank, or Inaccessible Routes
* **Inaccessible in Practice without Sidebar (`App.tsx`):** `counterevidence`, `verification`, `assessment`, and `report` have **no forward navigation buttons inside `LiteratureSynthesisView`, `CounterevidenceView`, `ClaimVerificationView`, or `GapAssessmentView`**. Plus `Header.tsx` clips Steps 8–11 at `1440px`, making `PhaseRoadmap.tsx` the *only* visible mouse path to Phases 5–8 on desktop.
* **Blank Screen Trap:** Accessing `strategy` through `report` directly via `PhaseRoadmap` or `Header` when `currentRequest === null` produces a blank page (`27_unloaded_phase_empty_state.png`).
* **Missing Reverse Path to Step 1 (`ResearchForm`):** Once on `Strategy` or later, clicking `"New Review"` wipes `currentRequest`; `Header` Step `1 Input` allows viewing `ResearchForm`, but it resets/is isolated from active request state.

```mermaid
flowchart LR
    Home["/ (Step 1: ResearchForm)"] -->|"Submit form"| Strategy["/ (Step 2: StrategyEditor)"]
    Strategy -->|"Execute search"| Corpus["/ (Step 3: SearchDashboard)"]
    Corpus -->|"Modify Strategy"| Strategy
    Corpus -->|"Proceed to Screening"| Screening["/ (Phase 2: ScreeningView)"]
    Screening -->|"Proceed to Graph"| Graph["/ (Phase 3: EvidenceGraphView)"]
    Graph -->|"Synthesize Literature"| Synth["/ (Phase 4: LiteratureSynthesisView)"]
    Synth -.->|"Sidebar / Header ONLY (no inline CTA)"| CE["/ (Phase 5: CounterevidenceView)"]
    CE -.->|"Sidebar / Header ONLY"| Verif["/ (Phase 6: ClaimVerificationView)"]
    Verif -.->|"Sidebar / Header ONLY"| Assess["/ (Phase 7: GapAssessmentView)"]
    Assess -.->|"Sidebar / Header ONLY"| Report["/ (Phase 8: ReportGenerationView)"]
    Home & Corpus & Synth -->|"HistoryModal -> Open Saved"| Corpus
    Home & Report -->|"Sidebar P9 / Step 11"| Eval["/evaluation or /evaluation/:id"]
    Eval -->|"Click card / table cell / link"| Metric["/evaluation/:id/metrics/:slug"]
```

---

## 7. Current End-to-End User Journey (Steps 1–16)

1. **Application Launch (`/`):** User sees the full `<Header>`, dark navy 9-phase `PhaseRoadmap` sidebar (with `P9` glowing active), footer, and `ResearchForm` pre-filled with `"Explainable AI for Fake News Detection"`. No project list or quick-launch summary appears unless the user opens `History` in the header.
2. **Research Intake (`ResearchForm.tsx`):** User edits or keeps prefilled Topic, Objective, 2 Research Questions, Domain, Year range (`2018–2026`), DB checkboxes (all 4 selected), Max Papers (`25`), Citation Style (`IEEE`), and optional `Advanced Options` (Inclusion/Exclusion Criteria, Specific DOIs). Clicking `"Generate Search Strategy"` triggers `POST /api/research-requests` followed sequentially by `POST /api/research-requests/{id}/strategy` (`App.tsx:handleCreateRequest`). Loading shows button spinner; errors appear in the top global red banner.
3. **Research Plan Display (`StrategyEditor.tsx`):** Displays Concept chips, first 10 Keywords, Review Parameters card, and editable per-DB query syntax table. User clicks `"Start Literature Search"` -> `App.tsx:handleExecuteSearch` optionally calls `PUT .../strategy`, then `POST .../search`, then `GET .../search-history`, then reloads `GET /api/research-requests/{id}`.
4. **Literature Discovery (`SearchDashboard.tsx`):** Displays 4 KPIs (`Raw Retrieved`, `Canonical Papers`, `Duplicates Merged`, `Corpus Status`), provider status pills, live filter/sort bar (search, database, year sort, abstract/PDF checkboxes), 15-per-page paginated cards, and CSV/JSON exports. Clicking any paper title opens `PaperModal.tsx`. Clicking `"Screening & Evidence (Phase 2) ->"` enters Phase 2.
5. **Screening & Extraction (`ScreeningView.tsx`):** User clicks `"Run Automated Screening"` (`POST .../screening-runs`), reviews/overrides individual decisions (`PUT /api/papers/{id}/screening-decision`), clicks `"Fetch PDF"` (`POST .../retrieve-full-text`) or `"Upload PDF"` (`POST .../upload-pdf`), and per-paper `"Extract Evidence"` (`POST .../extract-evidence`), opening `EvidenceViewModal.tsx` (`PUT /api/evidence/passages/{id}` to verify/flag). **Friction:** Extraction is triggered per-paper with `window.alert` error handling and no batch "Extract All Included" UI button. Clicking `"Explore Evidence Graph"` moves to Phase 3.
6. **Evidence Knowledge Graph (`EvidenceGraphView.tsx`):** Loads `GET .../evidence-graph`; user clicks `"Build Evidence Graph"` (`POST .../build`) or `"Sync Extractions"` (`POST .../synchronize`), searches/filters nodes on the SVG canvas, clicks nodes to inspect metadata, traces claim provenance (`GET /api/evidence-graph/claims/{claimId}/provenance`), or audits integrity (`GraphBuildModal`). Clicking `"Synthesize Literature ->"` enters Phase 4.
7. **Literature Synthesis (`LiteratureSynthesisView.tsx`):** User clicks `"Run Literature Synthesis"` (`POST .../synthesis/runs`), explores 7 tabs (Overview, Comparison Matrix with CSV/Markdown export, Themes, Trends, Narrative Synthesis, Candidate Gaps, History), and accepts/edits/rejects candidate gaps (`POST .../candidate-gaps/{gapId}/review`). *No CTA advances to Phase 5.*
8. **Counterevidence Retrieval (`CounterevidenceView.tsx`):** User must manually click `P5 Counterevidence Search` in the sidebar, then click `"Search Counterevidence for All Gaps"` (`POST /api/counterevidence/runs/batch`) or per-gap `"Run Search For This Gap"` (`POST .../search`), then inspect Claims/Queries, Assessed Publications (with Human Audit override modal), and Evidence Passages. *No CTA advances to Phase 6.*
9. **Claim Verification (`ClaimVerificationView.tsx`):** User clicks `P6` in sidebar, clicks `"Verify All Gaps"` (`POST .../claim-verification/start`), selects a gap & atomic claim, switches across Evidence/Subgraph/Contradictions/Human Review tabs, and saves overrides (`PUT /api/claim-verification/assessments/{id}/review`). *No CTA advances to Phase 7.*
10. **Gap Assessment & Prioritization (`GapAssessmentView.tsx`):** User clicks `P7` in sidebar, clicks `"Assess All Gaps & Coverage"` (`POST .../gap-assessment/start`), inspects 7-dim scores, 8-dim coverage, Original vs. Refined Residual Gap, ranked opportunities (`GET .../gap-ranking`), grounded directions, or logs manual classification overrides (`PUT /api/gap-assessments/{id}/review`). *No CTA advances to Phase 8.*
11. **Report Generation & Export (`ReportGenerationView.tsx`):** User clicks `P8` in sidebar. Readiness & prerequisite checks load (`GET .../report-prerequisites` + `GET .../reports`). User enters Title/Scope/Depth/Citation Style/Authors, clicks `"1. Draft Outline First"` or `"Generate Complete Report"`, inspects/edits/regenerates the 17 Markdown sections, reviews Claim Traceability & 12-dim Quality Audit, switches Citation Style, finalizes (`POST .../finalize`), and triggers/downloads exports (`pdf`, `docx`, `markdown`, `html`, `audit_pdf`, `audit_markdown`, `audit_json`).
12. **Phase 9 Evaluation (`EvaluationDashboardView.tsx`):** Accessible anytime via `P9 Benchmark Evaluation` or `/evaluation`. User picks Study Type/Dataset/Reps/Seed (and optional Live LLM panel with budget estimate), clicks `"Run Experiment"` (`POST /api/evaluation/experiments` + `POST .../run`), or loads saved runs. Also runs MCP & Stress benchmarks and blinded Human Evaluations.
13. **Metric Exploration (`MetricDetailView.tsx`):** User clicks any Final Evaluation Metric card, comparison table cell/header, statistical/calibration/MCP/robustness link, or `Metric Explorer (41)` card -> navigates via pushState to `/evaluation/:expId/metrics/:slug?config=...` and views sections A–S without re-running experiments.

### Workflow Execution Model Analysis
* **Autonomous End-to-End Execution:** **Not supported.** Every stage requires manual user button clicks (10+ manual execution triggers across Phases 1–8).
* **Supported Mode:** **Strict manual phase-by-phase execution** (hybrid only *within* individual batch triggers like "Verify All Gaps" or "Assess All Gaps").
* **Pause / Resume:** **Not supported in Phases 1–8** (only supported for Phase 9 Live LLM experiments via `paused_quota_limit` -> `"Resume Paused Run"`). Cancellation exists in backend for reports and Phase 9 experiments, only wired in UI for Phase 9 (`"Cancel"`).
* **Multiple Projects & Returning to Results:** **Partially supported via `HistoryModal`** (SQLite stores multiple requests, and reopening restores Steps 2–3, from which Phases 2–8 load from DB; however, switching projects loses all URL/phase context on browser refresh).
* **Major Usability Friction:** Too many sequential click-gates (`Generate Strategy` -> `Start Search` -> `Screening` -> `Run Screening` -> individual `Fetch PDF` -> individual `Extract Evidence` -> `Build Graph` -> `Run Synthesis` -> `Search Counterevidence` -> `Verify All` -> `Assess All` -> `Generate Report`), isolated error mechanisms (`window.alert` vs silent `console.error` vs top banner), and missing forward CTAs in Phases 4–7.

---

## 8. Individual Phase UI Audit (Phases 1–9)

| Phase / Component | Inputs & Actions | Outputs | Interaction / Errors / Loading | What Works Well vs. Problems & Progressive Disclosure |
|---|---|---|---|---|
| **P1 Intake** (`ResearchForm.tsx`, 370L) | 13 fields (Topic, Objective, dynamic RQs, Domain, Years, 4 DBs, Max Papers, Citation, collapsible Inclusion/Exclusion/DOIs); `Generate Search Strategy` CTA. | None (navigates to Strategy). | Parent `App.tsx` handles loading spinner & error banner; inline validation on 5 fields. | **Works:** DB summary tiles, collapsible Advanced section. **Problems:** Hardcoded fake-news defaults encourage accidental test runs; unlabeled inputs (no `htmlFor`/`id`); overly form-heavy first screen compared to Perplexity prompt UX. |
| **P1 Strategy** (`StrategyEditor.tsx`, 270L) | Per-query enable checkbox, inline query editor (`Enter` save), `Add Custom Query`, `Edit Scope`, `Start Literature Search`. | Concept chips, first 10 Keywords, Review Parameters card, Query syntax table. | Spinner inside button; **no local error handling**. | **Works:** Transparent query auditability & quick toggle. **Problems:** Missing CSS spacing `"DomainHealthcare &..."` (`06_phase1_strategy_editor.png`); technical Boolean query syntax dominates initial screen (can be condensed under an editable "Inspect Search Queries" drawer). |
| **P1 Corpus** (`SearchDashboard.tsx`, 599L) | Search box, DB filter, Year/Citations/Title sort + order, Abstract/PDF checkboxes, CSV/JSON links, `Modify Strategy`, `Screening & Evidence ->`. | 4 KPI cards, Provider status pills (`Partial_failure`), paginated paper cards (15/pg), `PaperModal`. | `spinner` while loading; **`console.error` only (no UI error/retry)**. | **Works:** Server pagination, clean DB border accents, provider failure visibility. **Problems:** Unbound `yearFrom`/`yearTo` dead state; raw `"Partial_failure"`; `Inspect Details` uses clickable `<h3>` (not keyboard accessible). |
| **P2 Screening** (`ScreeningView.tsx`, 862L) | Title/author filter, 6 filter tabs, `Run Automated Screening`, per-paper Override select + notes, `Fetch PDF`, hidden `Upload PDF`, `Extract Evidence` / `Inspect Evidence`. | 6 KPI cards, criteria chips (`✓`/`✗`), expandable rationale, Doc badge, `EvidenceViewModal`. | `Loader2` spinners; **`window.alert()` on errors**; `listPapers` silently capped at 100. | **Works:** Auditable criterion-level pass/fail & human overrides. **Problems:** No pagination (`>100` papers silently hidden, e.g., `100` shown vs `147` corpus papers in `08_phase2_screening_extraction.png`); no batch "Fetch All PDFs / Extract All"; trailing `"Years: 2020-2026 •"`. |
| **P3 Graph** (`EvidenceGraphView.tsx`, 922L) | Entity search, 8 node-type filter pills, zoom +/-/reset, drag-pan canvas, `Rebuild`, `Sync Extractions`, `Audit Report`, `Export`, `Trace Provenance`. | 8 KPIs, `<svg viewBox="0 0 1400 1000">` concentric graph, Node Inspector drawer, Provenance modal, `GraphBuildModal`. | `RefreshCw` spin; **`errorMsg` state never rendered in JSX** + `alert()`. | **Works:** Clear provenance chain (`Claim -> Verbatim Passage -> Paper`) & graph integrity modal. **Problems:** Concentric rings crush 89 papers into unreadable label soup (`10_phase3_evidence_graph.png`); legend overlaps bottom nodes; inspector prints raw `"null"` and snake_case (`DATASET_NAME`). |
| **P4 Synthesis** (`LiteratureSynthesisView.tsx`, 1171L) | Matrix filter + sort, Gap Category & Status selects, Run A/B diff selects, Gap Review form (`accept`/`request_evidence`/`edit`/`reject`), `Run Literature Synthesis`. | 4 KPIs, Active Run summary, Comparison Matrix + CSV/MD export, Themes, CSS Trends charts, Narrative, Candidate Gaps + modal, History. | Button text swap; `isLoading` state **never rendered in JSX**; inline red error box. | **Works:** Rich multi-angle synthesis (matrix, trends, narrative, gap review + audit history). **Problems:** **White `<h1>` on light `#f8fafc` is unreadable** (`12_phase4_synthesis_overview.png`); KPI `6` gaps (cumulative) vs tab badge `3` (active run) mismatch; no CTA to Phase 5. |
| **P5 Counterevidence** (`CounterevidenceView.tsx`, 1050L) | Gap switcher cards, `Search Counterevidence for All Gaps` / `For This Gap`, `Rebuild Profile`, 5 relevance filters, `Human Audit` modal. | Resilience banner, 4-metric breakdown, claims/queries cards, assessed publications + verbatim passage cards. | `Clock` spin on search buttons; success/error banners. | **Works:** Clear distinction between direct, partial, and related counterevidence with passage traceability. **Problems:** Very low contrast on inactive tabs (`15_phase5_assessed_publications.png`); raw `"GENERALISATION_GAP"`; irrelevant retrieval metadata renders `"Unknown Publication Title"`. |
| **P6 Claim Verif.** (`ClaimVerificationView.tsx`, 1105L) | Gap switcher, `Verify Selected` / `Verify All Gaps`, Claim switcher, 4 sub-tabs, `Reject Mismatch`/`Restore Evidence`, 8 subgraph edge filters, Human Review form. | Verification Report counts, Run history (`.slice(0,4)`), Claim verdict box, quotes, SVG subgraph, Contradictions split-view, Audit history. | `RefreshCw` spin + `"Refreshing..."`; error/status banners. | **Works:** Contradiction pairs side-by-side & non-destructive human override preserving automated original. **Problems:** Requires manual navigation to reach; raw backend field names visible; dense 2-sidebar selection inside an already small main frame. |
| **P7 Gap Assessment** (`GapAssessmentView.tsx`, 798L) | `Assess All Gaps & Coverage`, `Reassess Selected`, 6 sub-tabs, Sort Dimension select, Human Review form (7 actions + 6 classes + description). | 7 KPI cards, Phase 6 summary embed, 7-dim score bars, 8-dim coverage bars, Original vs. Residual Gap diff, Ranked list, Directions, Audit log. | `RefreshCw` spin + `"Loading..."`; staleness banner + `Reassess Now`. | **Works:** Clear 7-dim scoring, 8-dim coverage audit & residual refinement comparison. **Problems:** **Active tab white/lavender-on-pale-lavender unreadable** (`17_phase7_gap_assessment.png`); 7 KPI cards + 6 tabs leave single orphan items wrapping; raw prose tokens (`evidence_support=30.0/100`, `'moderate_coverage'`). |
| **P8 Report** (`ReportGenerationView.tsx`, 825L) | Title, Scope (7), Depth (4), Citation Style (4), Authors, `Draft Outline First`, `Generate Complete Report`, `Run Quality Audit`, `Finalize`, section editor, 7 export buttons. | Readiness/Adequacy pills, 7 prerequisite KPIs, Disclosures banner, Outline toggle list, 17-section TOC + Markdown reader, Claim Traceability, 12-dim Quality audit, Exports. | Disables controls + `statusNote` banner (no visual spinner). | **Works:** Immense academic rigor (readiness gates, immutable versioning, section diffs, traceability, 12-dim quality checks, 7 exports). **Problems:** Overwhelming cockpit above the fold; Scope dropdown truncates `"Complete Report (17"`; Disclosures render Python list syntax `['crossref']`; literal `*` italics leak in Abstract (`18_phase8_report_preview.png`). |
| **P9 Evaluation** (`EvaluationDashboardView.tsx` 1314L, `MetricDetailView.tsx` 802L) | Experiment Creator bar, Saved Runs pills, Live LLM collapsible opt-in + budget estimator, Configuration switcher, 7 tabs (`Charts`, `Explorer`, `Cases`, `Stats`, `Datasets`, `MCP/Stress`, `Human`), `JSON/CSV/MD/PDF` links. | Clickable KPI cards, dual-bar SVG chart, interactive comparison matrix, 41-metric searchable Explorer, Statistical tests, Calibration bins, MCP/Stress audit, Human rubric form + `MetricDetailView` (A–S). | Loading text banner / disabled buttons; explicit error/status strips; `latest` comparison report & `0` fabricated values. | **Works:** Best-architected section in app: genuine Metric Registry, clean formulas (`MathFormula.tsx`), full context-preserving drill-down routes, honest small-N disclosures. **Problems:** 9 metric cards & 7 tabs each wrap 1 orphan item; runner dropdown text truncates; dark slate blocks sit harshly inside light `#f0f2ff` shell; Phase 9 toolbar visually heavier than needed when inspecting an existing run. |

---

## 9. Research Input & Homepage Audit

Detailed field-by-field audit of [`frontend/src/components/ResearchForm.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/ResearchForm.tsx) mapped against backend `ResearchRequestCreate` (`backend/app/schemas/research.py`):

| Field | Identifier (`ResearchRequestCreate`) | Display Label | Data Type | Req / Opt | Default Value in UI | Frontend Validation Rules | Move to Expandable "Advanced" Panel? |
|---|---|---|---|---|---|---|---|
| **Research Topic** | `topic` | `Research Topic *` | `string` | **Required** | `'Explainable AI for Fake News Detection'` *(hardcoded)* | Non-empty trimmed (`!topic.trim()`) | **No** — Essential primary prompt |
| **Research Objective** | `objective` | `Research Objective & Scope *` | `string` | **Required** | `'Identify limitations and verification gaps...'` *(hardcoded)* | Required, `length >= 10` | **Hybrid** — Keep visible (or auto-derive / optional expandable prompt helper if backend accepts relaxed creation, *must remain non-empty >=10 chars unless backend schema changes*) |
| **Research Questions** | `research_questions` | `Research Questions` (`RQ1`, `RQ2`) | `string[]` | Optional | 2 hardcoded XAI strings | Filters blank trimmed strings | **Yes** — Collapsible or chip-adder ("Add specific research questions") |
| **Domain** | `domain` | `Scientific Domain` | `string` | Optional (`nullable`) | `'Artificial Intelligence'` | `domain === 'Other' ? customDomain.trim() : domain` | **Yes** (or compact inline pill selector) |
| **Start / End Year** | `start_year`, `end_year` | `Publication Timeframe` | `number`, `number` | Optional (defaults in UI) | `2018` to `2026` | `1990..2030`, `startYear <= endYear` | **Yes** (compact pill or advanced drawer) |
| **Academic Databases** | `preferred_databases` | `Target Academic Databases` | `string[]` | **Required in UI** (at least 1) | All 4 (`openalex`, `semantic_scholar`, `crossref`, `arxiv`) | `preferredDbs.length > 0` | **Yes** — Safe default all-4 selected; put DB toggles in expandable settings |
| **Max Papers** | `max_papers` | `Max Papers per Search` | `number` | Required/Bounded | `25` | Integer `5 <= n <= 100` | **Yes** — Safe default `25` in settings drawer |
| **Citation Style** | `citation_style` | `Citation Format` | `'IEEE' \| 'APA' \| 'Harvard' \| 'ACM'` | Optional | `'IEEE'` | Fixed select | **Yes** — Safe default, editable later in Report too |
| **Inclusion Criteria** | `inclusion_criteria` | `Inclusion Criteria (semicolon separated)` | `string[]` | Optional | Hardcoded fake-news string | Split `;`, trim, filter empty | **Already in `Advanced Options`** |
| **Exclusion Criteria** | `exclusion_criteria` | `Exclusion Criteria (semicolon separated)` | `string[]` | Optional | Hardcoded fake-news string | Split `;`, trim, filter empty | **Already in `Advanced Options`** |
| **Specific DOIs** | `specific_dois` | `Specific DOIs to Include` | `string[]` | Optional | `''` | Split newline/comma | **Already in `Advanced Options`** |
| **Publication Types** | `publication_types` | *Not exposed in UI* | `string[]` | Optional | `['journal', 'conference', 'preprint']` (sent in `payload`? No—omitted, uses backend default) | — | Keep in Advanced if exposed |

**Homepage Feasibility Conclusion:** Yes—a **Perplexity-style minimal homepage** (clean Topic input + concise Objective field, empty placeholders instead of prefilled fake-news defaults so users don't accidentally run sample queries, plus a crisp `"Search Settings / Advanced Criteria"` drawer preserving defaults for all 4 DBs, 2018–2026 timeframe, 25 papers, IEEE, RQs, criteria, and DOIs) is **100% feasible on the frontend without changing backend validation contracts**. Note also that 9 of 13 controls currently lack `<label htmlFor>` / `id` / `name` attributes, triggering Chromium DevTools accessibility issues.

---

## 10. Research Session & Project Management Audit

Verified against `backend/app/api/routes/research.py`, `backend/app/models/`, `backend/app/services/persistence/repositories.py`, `HistoryModal.tsx`, `App.tsx`, and `EvaluationDashboardView.tsx`.

| Capability | Classification | Evidence & Current Implementation Details | Required Work for Project-Based Workspace |
|---|---|---|---|
| **Create new research project** | **Fully implemented** | `POST /api/research-requests` + `createResearchRequest()` in `api.ts` | Visual restyling + empty placeholder defaults |
| **View / list previous projects** | **Fully implemented** | `GET /api/research-requests` returns `ResearchRequestSummary[]`; displayed in `HistoryModal.tsx` (`listResearchRequests`) | Surface prominently in `My Research` view instead of hidden behind a top-right modal |
| **Reopen completed / saved results** | **Fully implemented** (session-only state) | Clicking a card in `HistoryModal` fetches `getResearchRequest(id)` + `getSearchStrategy(id)` + `getSearchHistory(id)` and restores `dashboard` or `strategy` | Add deep-link route `/projects/:requestId` with hydration on page load so refresh preserves the project! |
| **Resume incomplete project** | **Partially implemented** | All persisted runs (`ScreeningRun`, `GraphBuildRun`, `SynthesisRun`, `CounterevidenceSearchRun`, `ClaimVerificationRun`, `ResearchReport`) remain in SQLite per `request_id`; however, the frontend has no checklist showing which phase ran last when reopening | Build a frontend "Project Overview" hydrator fetching strategy + search + screening + graph + synthesis + report statuses for a `requestId` |
| **Rename / edit project parameters** | **Backend-supported, NOT exposed in frontend** | `PUT /api/research-requests/{request_id}` (`update_research_request` in `research.py`) already exists in backend, **missing from `api.ts` and UI** | Add `updateResearchRequest()` to `api.ts` + inline rename/edit drawer in `My Research` / `Project Overview` |
| **Delete project** | **Fully implemented** | `DELETE /api/research-requests/{id}` (`cascade="all, delete-orphan"`) wired to `Trash2` icon in `HistoryModal.tsx` | Replace `window.confirm`/`alert` with proper accessible confirmation modal |
| **Duplicate / clone project** | **Not implemented** | No clone endpoint in backend or frontend | Requires new backend endpoint if desired |
| **Save research findings / reports** | **Fully implemented** | Every phase auto-persists to `literature_review.db`; Reports preserve immutable finalized versions (`v1`–`v5`) | Visual surfacing only |
| **Switch between projects** | **Partially implemented** | Possible via `HistoryModal`, **but wipes `selectedPaper`, `selectedEvidence`, and unsaved edits cleanly only through explicit `handleSelectSavedRequest`**, while non-Phase-9 browser tabs cannot hold separate project URLs | URL routing (`/projects/:requestId/...`) enables native browser tabs per project! |
| **Multi-user accounts / Auth / Ownership** | **Not implemented** | Single-user local workspace; zero auth/JWT/user models | Out of scope unless multi-user deployment requested |
| **Historical evaluation experiments** | **Fully implemented** | `Experiment`, `ExperimentRun`, `EvaluationResult` persisted in DB; `/evaluation/:experimentId` URL routing works | Ready to move directly into `Evaluation Lab` |

---

## 11. Frontend State Management & Coupling Analysis

### Global vs. Local State Map
* **Root State (`App.tsx`):**
  * `activeStep` (`'form' | 'strategy' | 'dashboard' | 'screening' | 'graph' | 'synthesis' | 'counterevidence' | 'verification' | 'assessment' | 'report' | 'evaluation'`)
  * `evalRoute` (`ParsedEvalRoute` synced with `window.location.pathname` & `popstate`)
  * `lastDashboardTab`, `lastDashboardExpId` (Phase 9 context retention)
  * `currentRequest` (`ResearchRequest | null` — **single source of truth for Phases 1–8**)
  * `currentStrategy` (`SearchStrategy | null`)
  * `lastExecution` (`SearchExecutionSummary | undefined`)
  * Overlay state: `selectedPaper`, `selectedEvidence`, `inspectPaperTitle`, `isHistoryOpen`, `isMcpOpen`
  * Global `isLoading` & `errorMsg` (used *only* for Intake, Strategy execute, and History open)
* **Local Component State:** Every view from Phase 1 Corpus through Phase 9 maintains its own independent React `useState` caches (`papersData`, `screeningRun`, `graphData`, `overview`, `runs`, `assessments`, `claims`, `summary`, `activeReport`, `selectedExp`), re-fetching on mount (`useEffect` on `[requestId]`) with **zero cross-component cache**, **zero `localStorage`/`sessionStorage` usage**, and **zero theme/preference persistence**.
* **Navigation vs. Execution Coupling:** Navigation inside Phases 1–8 is **NOT coupled to workflow execution mechanics**, *except* through `App.tsx`'s dependency on `currentRequest !== null` and URL-less `activeStep`. Moving from phase-based navigation to task-based tabs requires **zero changes to execution handlers** once `requestId` comes from the URL (`/projects/:requestId/...`).

```mermaid
flowchart TB
    BrowserURL["window.location (/ or /evaluation/:id/metrics/:slug)"] <-->|"popstate / pushState (Eval ONLY)"| AppState["App.tsx State (activeStep, currentRequest, currentStrategy)"]
    Sidebar["PhaseRoadmap (Click only)"] -->|"navigateStep()"| AppState
    Header["Header Stepper / HistoryModal / New Review"] -->|"navigateStep() / load Request"| AppState
    AppState -->|"currentRequest.id prop"| PhaseViews["Phases 1-8 Views (Local useState + useEffect refetch on mount)"]
    AppState -->|"evalRoute props"| EvalViews["Phase 9 Dashboard & MetricDetailView (URL-synced)"]
    PhaseViews <-->|"106 async fetch() calls"| FastAPI["FastAPI Backend + SQLite (literature_review.db)"]
    EvalViews <-->|"Phase 9 endpoints (no mutation on view)"| FastAPI
```

---

## 12. Frontend-to-Backend API Integration Audit (106 Client Functions / 147 Backend Endpoints)

* **Client Architecture (`frontend/src/services/api.ts`):** All **106** helpers except `McpModal.tsx` (`fetch('/api/mcp/tools')`), Phase 9 Export `<a>` tags, and Report artifact `download_url` `<a>` links live in `api.ts` under `const API_BASE = '/api'`.
* **HTTP Inventory by Phase (`api.ts` vs `backend/app/api/routes/`):**
  * **Phase 1 (`research.py`, `strategy.py`, `search.py`, `papers.py`, `exports.py`, `mcp_routes.py`):** `POST/GET/DELETE /api/research-requests*` (`PUT` unused in `api.ts`), `POST/GET/PUT .../strategy`, `POST .../search`, `GET .../search-history`, `GET .../papers`, `GET /api/papers/{id}`, `GET .../export`, `GET /api/mcp/tools`.
  * **Phase 2 (`screening_routes.py`, `document_routes.py`, `evidence_routes.py`):** `POST/GET .../screening-runs`, `GET .../screening-results`, `PUT /api/papers/{id}/screening-decision`, `POST .../retrieve-full-text`, `POST .../upload-pdf`, `GET .../document-status`, `POST/GET .../extract-evidence`, `.../evidence`, `.../evidence-passages`, `PUT /api/evidence/passages/{id}`.
  * **Phase 3 (`graph_routes.py`):** `build`, `synchronize`, `GET evidence-graph`, `statistics`, `validation`, `build-history`, `claims/{id}/provenance` (Backend `nodes/{id}`, `query`, `entity-resolution` unused).
  * **Phase 4 (`synthesis_routes.py`):** All 11 endpoints wired (`runs`, `overview`, `comparison` CSV/MD/JSON, `themes`, `patterns`, `candidate-gaps`, `review`, `history`).
  * **Phase 5 (`counterevidence_routes.py`):** 11 of 23 routes used (shorthand `/api/counterevidence/...` paths used; `404` on `/profile` gracefully returns `null`; redundant alias routes `/api/gaps/{id}/counterevidence/...` unused).
  * **Phase 6 (`claim_verification_routes.py`):** 13 of 16 endpoints wired (`claims/generate`, `start`, `runs`, `evidence-graph`, `contradictions`, `reassess`, `review`, `report`).
  * **Phase 7 (`gap_assessment_routes.py`):** 10 of 18 routes wired (`start`, `phase7-results`, `reassess`, `gap-ranking`, `residual-gap`, `research-direction/generate`, `review`).
  * **Phase 8 (`report_routes.py`):** 12 of 18 routes wired (`report-prerequisites`, `reports`, `outline`, `generate`, `sections/...`, `citation-style`, `validate`, `finalize`, `export` + direct `download_url`; `/report-snapshot` & `/cancel` unused in `api.ts`).
  * **Phase 9 (`evaluation_routes.py`):** 18 of 26 routes wired (`datasets`, `snapshot`, `experiments`, `run/resume/cancel`, `llm-status/test-connection/estimate`, `mcp-benchmark`, `robustness-stress`, `human-evaluations`, `metrics/definitions*`, `experiments/{id}/metrics/{id}`).
* **Resilience & Real-Time Capabilities (Audit Facts):**
  * **Retrying:** None.
  * **Timeouts / Cancellation (`AbortController`):** None in `api.ts`.
  * **Polling / SSE / WebSockets / Background Workers:** **None exist** in either frontend or backend. `BackgroundTasks` is imported once in `counterevidence_routes.py` but never called. Long-running requests block the HTTP call until completion.
  * **Response Validation:** TypeScript interfaces only (`as Type` casts); no runtime schema validation (no Zod/Valibot). Error parsing is inconsistent (18 functions parse `err.detail`, ~86 throw static strings).

---

## 13. Research Execution & Live Progress Tracking Audit

Because removing `PhaseRoadmap` raises the question of how users track multi-step execution:

* **Actual Source of Truth:** Individual SQLite run tables (`SearchExecution`, `ScreeningRun`, `GraphBuildRun`, `SynthesisRun`, `CounterevidenceSearchRun`, `ClaimVerificationRun`, `ResearchReport.generation_stage`, `Experiment.current_stage`) store discrete run statuses (`completed`, `failed`, `running`, `paused_quota_limit`, `partial_failure`) and timestamps/counts.
* **What Does NOT Exist:**
  1. **No percentage progress (`0–100%`)** exists on any Phases 1–8 table or response schema.
  2. **No agent-level streaming events or SSE/WebSocket push** exist for UI activity feeds.
  3. **No autonomous "single click run-all Phases 1–8" endpoint** exists in the backend.
* **Recommended Execution & Progress Design (Strict Adherence to Actual Telemetry):**
  * **Do NOT invent fake percentage bars** (e.g., mapping `P3 = 33%`).
  * Instead, implement a **Task Completion Counter / Stage Stepper** driven cleanly by a client-side orchestrator or discrete stage actions: **indeterminate pulse/spinner** during active HTTP execution + **discrete stage status badges** (`Pending` / `Running...` / `Done (31 papers)` / `Failed — Retry`) inside a **temporary dismissible Activity Panel** (Notion/Linear toast/drawer style) plus a **collapsible technical log** displaying persisted timestamps, provider status pills, and error `detail` strings!
  * Add `AbortController` support cleanly in `api.ts` for UI navigation safety (noting backend synchronous calls continue on server unless cancel endpoints like `/api/reports/{id}/cancel` or `/api/evaluation/experiments/{id}/cancel` are expanded).

---

## 14. Literature Library & Paper Interface Audit

* **Components:** [`SearchDashboard.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/SearchDashboard.tsx) (Step 3 corpus), [`ScreeningView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/ScreeningView.tsx) (Phase 2 screening & docs), and [`PaperModal.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/PaperModal.tsx).
* **Metadata Fields Available (`Paper` / `PaperResponse`):** Canonical `id`, `title`, `authors`, `year`, `venue`, `doi`, `abstract`, `citation_count`, `pdf_url`, `source_databases[]`, `publication_type`, `sources[]` (`PaperSource` provenance with raw URL/ID), plus screening fields (`decision`, `confidence_score`, `matched_inclusion_criteria`, `failed_exclusion_criteria`, `human_override`), document status (`pdf_retrieval_status`, `parse_status`), and structured extraction (`EvidenceRecord`: objective, problem, methodology, datasets, metrics, findings, limitations, future directions, verbatim passages).
* **Split Brains Between Step 3 and Phase 2:** Currently a researcher must inspect papers in **two separate places**: Step 3 (`SearchDashboard`, paginated 15/pg, card view, DOI/PDF/Abstract, `PaperModal`) and Phase 2 (`ScreeningView`, unpaginated max 100 papers, screening decisions, PDF upload/fetch, extraction, `EvidenceViewModal`).
* **Unified Literature Library Feasibility:** Existing backend endpoints (`GET .../papers`, `GET .../screening-results`, `GET /api/papers/{id}/document-status`, `GET /api/papers/{id}/evidence`) **fully support consolidating into one rich Literature Library** with Card/Table view toggle, Screening Status filter pills, search/sort/pagination, inline PDF upload/fetch, and a **dedicated Paper Detail page/drawer** combining `PaperModal` metadata/provenance + `EvidenceViewModal` extracted methods/findings/passages. **Backend addition needed only if** joint filtering across `papers` + `screening_decision` + `has_evidence` is desired server-side beyond `page_size: 100` (currently `ScreeningView` hard-caps `listPapers` at `100` without pagination).

---

## 15. Evidence Graph & Claim Verification Audit

* **Phase 3 Graph ([`EvidenceGraphView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/EvidenceGraphView.tsx)):**
  * **Implementation:** Custom `<svg viewBox="0 0 1400 1000">`, concentric layout across 4 radii (`0`, `260`, `450`, `660`), 14 `NODE_COLORS`, arrowheads on `SUPPORTS` (`#10b981`) vs other edges, button zoom (`0.4–2.5`) + drag-pan, 8 entity pills, substring search, Node Inspector panel, Claim Provenance trace modal, client JSON download, and `GraphBuildModal`.
  * **Visual Bottleneck Verified (`10_phase3_evidence_graph.png`):** With 137 nodes (89 `PAPER` nodes on radius `260px`), nodes overlap nearly 100%, turning labels into illegible noise. SVG legend covers bottom nodes.
* **Phase 6 Claim Verification ([`ClaimVerificationView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/ClaimVerificationView.tsx)):**
  * Renders decomposed atomic claims, verdict outcomes (6 classes), evidence strength/level, elliptical SVG subgraph (`720x380`), side-by-side Cross-Paper Contradictions cards, verbatim `<blockquote>` passages, `Reject Mismatch`/`Restore` controls, and non-destructive Human Audit review form.
* **Evidence Explorer Feasibility:** **Yes—frontend-only.** Merging Phase 3 Graph + Phase 6 Claim Verification into a unified **Evidence Explorer** with a cleaner Canvas + right-hand contextual Inspector Drawer works cleanly on existing endpoints (`/evidence-graph`, `/claims/{id}/provenance`, `/claims/{id}/evidence-graph`, `/claims/{id}/contradictions`), though replacing the concentric ring layout with a force-directed or Paper-hub clustered layout (or progressive neighborhood expansion) is strongly recommended so 80+ paper corpora remain legible.

---

## 16. Research-Gap Interface Audit

* **Fragmentation Across Phases 4, 5, and 7:** Currently a researcher has to click through **three separate screens** to understand one gap:
  1. [`LiteratureSynthesisView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/LiteratureSynthesisView.tsx) (`Candidate Gaps` tab): candidate title, category, description, supporting papers, review/edit/reject actions.
  2. [`CounterevidenceView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/CounterevidenceView.tsx): resilience profile, decomposed adversarial queries, direct/partial/related counterevidence assessments, verbatim contradictory passages.
  3. [`GapAssessmentView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/GapAssessmentView.tsx): 7-dimensional gap scores, 8-dimensional literature coverage audit, Original vs. Refined Residual Gap comparison, priority ranking, recommended future research direction, and human classification override.
* **Verified Six Canonical Phase 7 Classifications (`frontend/src/utils/metricFormatters.ts`, `GapAssessmentView.tsx`):**
  1. `strong_research_opportunity` — *Strong Research Opportunity*
  2. `promising_requires_further_investigation` — *Promising (Requires Further Investigation)*
  3. `partially_addressed_research_gap` — *Partially Addressed Research Gap*
  4. `already_addressed_or_substantially_resolved` — *Already Addressed / Substantially Resolved*
  5. `insufficiently_supported_research_gap` — *Insufficiently Supported Research Gap*
  6. `inconclusive_due_to_insufficient_coverage` — *Inconclusive (Insufficient Coverage)*
* **Terminology & Safety Issues Observed (`13`, `14`, `17`):**
  * **Raw enum leaks:** `GENERALISATION_GAP`, `'moderate_coverage'`, `evidence_support=30.0/100`.
  * **Cumulative vs Run Count Confusions:** In `12_phase4_synthesis_overview.png`, KPI reads `CANDIDATE RESEARCH GAPS: 6` (all runs) while the `Candidate Gaps` tab badge reads `3` (active run #2). Similarly in Phase 7 (`17_phase7_gap_assessment.png`), malformed historical candidate titles like `"Investigating The study concludes with future research directions aimed at improving"` show up cleanly gated as `Insufficiently Supported`, yet visually compete for space alongside canonical assessments.
* **Unified Research Gap Explorer Feasibility:** **100% feasible on frontend**—combining summary cards with strict **Classification Tier grouping/filtering** (separating Strong/Promising from Partially Addressed, Insufficiently Supported, and Already Addressed so conservative scientific caveats are never blurred!) plus a dedicated **Gap Detail Page/Drawer** merging synthesis provenance, counterevidence challenges, claim verification verdicts, and Phase 7 residual formulation/recommendations.

---

## 17. Report Generation & Export Interface Audit

* **Component:** [`frontend/src/components/ReportGenerationView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/ReportGenerationView.tsx) (825 lines).
* **Capabilities Audited:**
  * **Readiness & Adequacy Assessment:** Displays `Readiness`, `Evidence Adequacy`, Baseline Mode pill, 7 prerequisite metrics (`Initial Corpus`, `CE Audit Papers`, `Evidence Records`, `Graph Nodes`, `Canonical Gaps`, `Verified Claims`, `Phase 7 Assessments`), and an explicit `Upstream Disclosures` warning panel.
  * **Controls:** Custom Title, Scope (`complete_report` [17 sections] or 6 focused scopes), Depth (`concise`, `standard`, `detailed`, `comprehensive`), Citation Style (`APA`, `IEEE`, `Harvard`, `Vancouver`), Authors metadata; `"1. Draft Outline First"`, `"Generate Complete Report"`, `"Run Quality Audit"`, `"Finalize Report"`, plus version switcher (`v5 · finalized`, `v4 · validated`, etc.).
  * **Workspaces:** 5 tabs (`Outline Editor`, `Sections (17)`, `Evidence Traceability (87)`, `Quality & Citations`, `Exports (1)`).
  * **Export Formats Actually Implemented:** 4 Manuscript formats (`pdf`, `docx`, `markdown`, `html`) + 3 Supplementary Audit formats (`audit_pdf`, `audit_markdown`, `audit_json`), downloaded via `/api/report-exports/{export_id}/download`.
* **Observed Issues (`18_phase8_report_preview.png`):**
  * Form controls truncate (`Scope` shows `"Complete Report (17"`).
  * Disclosures leak raw Python list representation (`partial: ['crossref'], failed: ['semantic_scholar']`).
  * Custom `FormattedSectionMarkdown` lacks italic `*...*` and citation anchor link rendering, printing literal asterisks (`*"Investigate..."*`) in Abstract.
* **Integrated Document Reader Feasibility:** High—left TOC (`sections`), clean single-column academic Typography paper sheet, inline citation inspection drawer using `activeReport.citations` & `ReportClaim` evidence traceability, version history dropdown, and consolidated Export menu.

---

## 18. Phase 9 Evaluation Dashboard & Metric Explorer Audit

**Verification of Previously Requested Metric Explorer Enhancement:**  
Every item below was **verified directly in code (`metric_registry.py`, `metric_detail_service.py`, `EvaluationDashboardView.tsx`, `MetricDetailView.tsx`, `MathFormula.tsx`) AND live Chrome DevTools screenshots (`19`–`22`)**:

| Requested Metric Explorer Feature | Actual Verification Status | Exact Implementation Evidence |
|---|---|---|
| Every Final Evaluation Metric is clickable | **VERIFIED — Implemented** | 9 summary cards wrapped in `<a className="metric-card-link">`, plus comparison table headers, per-cell links, Stats/Calibration links, MCP/Stress links, and `Metric Explorer (41)` tab |
| Human-readable display names (no raw underscores in UI) | **VERIFIED — Implemented** | Centralized `METRIC_REGISTRY_MAP` (33 metrics) + `STATIC_METRIC_CATALOG` (41 entries) + `CONFIGURATION_METADATA` (`Baseline D — Summary-Only Approach`, etc.). Zero raw metric/config keys on primary headings/labels (`only expected_is_gap` inside card summary prose) |
| Dedicated URL routes with SPA reload support | **VERIFIED — Implemented** | `/evaluation`, `/evaluation/:id`, `/evaluation/:id/metrics/:slug`, `/evaluation/:id/runs/:runId/metrics/:slug` served HTTP 200 on hard reload via `main.py` |
| Metric pages show definitions, formulas & actual breakdowns | **VERIFIED — Implemented** | Sections A–S in `MetricDetailView.tsx`, rendered via `MathFormula.tsx` (stacked fractions/summations, zero raw `\frac` text, zero `≤ft(` artifacts), observed numerator/denominator, 6-class confusion matrix, 5-bin reliability SVG |
| Dynamic non-fabricated result interpretations | **VERIFIED — Implemented** | `_build_deterministic_interpretation()` in `metric_detail_service.py` outputs bounded "What Can Conclude" & "What Cannot Conclude"; pending human agreement and unverified hosted LLM cost remain unfabricated (`null` / `Unverified` / `N/A (Offline)`) |
| Baseline & Ablation comparisons | **VERIFIED — Implemented** | Dedicated SVG horizontal bar charts + delta tables separating Baselines (`Baseline B/C/D/E/F`) and Controlled Ablations (`Without Counterevidence Retrieval`, etc.), `None` when baseline is 0 |
| Context preservation during navigation | **VERIFIED — Implemented** | Query params `?config=&run_id=&domain=&tab=` preserved end-to-end (verified clicking Baseline D's `100%` FGR cell loads Baseline D context cleanly) |
| Independent Evaluation Lab separation | **FEASIBLE — Minor work** | Only link between Phase 9 and `currentRequest` is the optional `"Snapshot Active Project ... as Frozen Dataset"` button in the `Datasets` tab; everything else already operates independently! |

*Remaining Visual Rough Edges in Phase 9:* Dark slate blocks (`#0f172a`) contrast abruptly with outer light background (`#f0f2ff`); 9 summary cards leave 1 orphan card (`Execution Time`) in 4-col grid; 7 tabs wrap 1 orphan tab (`Human Evaluation`); runner inputs truncate slightly on narrow grids (`"All 4 Frozen Domains (I"`).

---

## 19. Existing Design System Audit

### 19.1 Color Palette, Typography & Visual Tokens (`frontend/src/index.css` & Inline Hardcodes)
* **Defined `:root` CSS Variables (`index.css` lines 11–56):**
  * Brand Indigo: `#eef2ff` (`--brand-50`) .. `#6366f1` (`--brand-500`) .. `#4f46e5` (`--brand-600`) .. `#312e81` (`--brand-900`)
  * Accents: Cyan `#06b6d4`, Emerald `#10b981`, Amber `#f59e0b`, Rose `#f43f5e`, Purple `#a855f7`, Sky `#0ea5e9`
  * Neutrals: `#f8fafc` (`--gray-50`) .. `#0f172a` (`--gray-900`), Page Background `#f0f2ff` (`--bg-page`), Card Surface `#ffffff` (`--surface`)
* **Typography (`index.html`, `index.css`):** `Sora` (headings `h1–h4`, line-height `1.25`), `Inter` (body, `line-height: 1.6`), `JetBrains Mono` (`code`, `pre`, `.metric-value`).
* **Styling Architecture Reality:** **Severely fragmented.** Only ~15% of UI uses centralized CSS classes in `index.css` (`.card`, `.btn-*`, `.badge-*`, `.input`). Over **85% of components (especially Phases 3–9) hardcode inline `style={{ ... }}` objects** with inconsistent dark-slate (`#090d16`, `#0f172a`, `#1e293b`), purple (`#7c3aed`, `#9333ea`), cyan (`#22d3ee`), and light-surface palettes, producing **broken white-on-light (`Phase 4`) and pale-lavender-on-pale-lavender (`Phase 7`) contrast failures**.
* **Ad-hoc Visual Inconsistencies:**
  * Spinner class mismatch (`Phase 1`: `.spinner`, `Phase 2–3`: `animate-spin`, `Phase 6–7`: `className="spin"` [no `@keyframes spin` selector matches `.spin` unless globally defined — in `index.css` line 360 it defines `.spinner`, NOT `.animate-spin` or `.spin`! Wait — check `index.css`: Tailwind isn't installed, so `animate-spin` and `.spin` icons in Phases 2, 3, 6, 7 do NOT even spin!]).
  * Radius inconsistency: `1.25rem` modals, `1rem` `.card`, `0.85rem` Phase 9 header, `0.6rem`–`0.8rem` inner cards, `0.35rem`–`0.45rem` inputs/buttons.
  * Tooltip smell: `[title] { cursor: help; }` in `index.css` line 409 makes every button/link with a `title` attribute show a `?` help cursor instead of a `pointer`!

---

## 20. Reusable Component Inventory & Code Health

*(Because `docs/ui-audit/FRONTEND_COMPONENT_INVENTORY.md` was requested consolidated into this single file, every component and key sub-widget is cataloged here.)*

| Component / Helper | File Path | Current Role | Reusability & Styling Approach | Code / Accessibility Concerns | Redesign Classification |
|---|---|---|---|---|---|
| `MathFormula` | `frontend/src/components/MathFormula.tsx` | Zero-dependency TeX math formula renderer | Pure, stateless; inline styles | Clean ARIA `role`/`aria-label`; well-tested visually | **Reuse without changes** |
| `MetricDetailView` | `frontend/src/components/MetricDetailView.tsx` | Reusable dedicated metric explorer (A–S) | Parameterized by `experimentId` + `slug`; inline dark styles | Needs heading audit & extraction to CSS theme tokens | **Reuse with visual restyling** |
| `EvaluationDashboardView` | `frontend/src/components/EvaluationDashboardView.tsx` | Complete Phase 9 Lab (7 tabs, runner, Live LLM) | Tightly bundled 1314L monolith; inline dark styles | Split into sub-tabs/components (`LiveLlmPanel`, `ComparisonTable`, `MetricExplorerGrid`); fix orphan grid items | **Refactor carefully** |
| `PaperModal` | `frontend/src/components/PaperModal.tsx` | Normalized paper metadata, provenance & JSON modal | Uses `.modal-overlay`, `.badge`, inline styles | **Rules-of-Hooks bug** (`useState` after `if (!paper) return null;`), missing `role="dialog"` / Escape key | **Refactor carefully** (convert to Drawer/Detail Page) |
| `EvidenceViewModal` | `frontend/src/components/EvidenceViewModal.tsx` | Extracted methods, findings & passage review modal | Uses `.modal-overlay`, `.btn`, inline styles | **Rules-of-Hooks bug** (`useState` after `if (!evidence) return null;`), missing `role="dialog"` / Escape | **Refactor carefully** (merge into Paper Inspector) |
| `GraphBuildModal` | `frontend/src/components/GraphBuildModal.tsx` | Phase 3 integrity report & build history | Pure inline styles (100%) | Backdrop doesn't close modal; typo `title="... ( ) view"`; missing Escape / ARIA | **Reuse with visual restyling** |
| `HistoryModal` | `frontend/src/components/HistoryModal.tsx` | Saved projects switcher + delete | Uses `.modal-overlay`, `.card`, `.btn` | **Rules-of-Hooks bug** (hooks after `if (!isOpen) return null;`), `window.confirm`/`alert`, clickable `<div>` | **Candidate for removal / promotion** into first-class `My Research` page |
| `McpModal` | `frontend/src/components/McpModal.tsx` | MCP tool directory viewer | Uses `.modal-overlay`, raw `fetch('/api/mcp/tools')` | **Rules-of-Hooks bug** (hooks after `if (!isOpen) return null;`), move `fetch` to `api.ts` | **Reuse with visual restyling** |
| `ResearchForm` | `frontend/src/components/ResearchForm.tsx` | Intake form for Phase 1 | CSS classes + inline styles | Hardcoded fake-news defaults; 9 unlabeled inputs | **Reuse with visual restyling** |
| `StrategyEditor` | `frontend/src/components/StrategyEditor.tsx` | Query & concept/keyword inspector | CSS classes + inline styles | Missing `scope="col"` on `<th>`; inline CSS gap typo | **Reuse with visual restyling** |
| `SearchDashboard` | `frontend/src/components/SearchDashboard.tsx` | Paginated paper list & KPIs | CSS classes + inline styles | Missing UI error banner; clickable `<h3>` lacks keyboard/button semantics; dead year-filter state | **Refactor carefully** (unify with `ScreeningView`) |
| `ScreeningView` | `frontend/src/components/ScreeningView.tsx` | Screening overrides, PDF upload, extraction triggers | CSS classes + inline styles | Silent `page_size: 100` cap (no pagination); `window.alert`; broken `title=")}";` | **Refactor carefully** |
| `EvidenceGraphView` | `frontend/src/components/EvidenceGraphView.tsx` | Concentric SVG graph & provenance | 100% inline styles + dark canvas | `errorMsg` never rendered; dense label overlap >20 papers; SVG nodes lack keyboard focus | **Refactor carefully** (layout + drawer) |
| `LiteratureSynthesisView` | `frontend/src/components/LiteratureSynthesisView.tsx` | 7-tab synthesis, matrix, trends, candidate gaps | 1171L monolith; inline styles | **Invisible white `<h1>`**, unrendered `isLoading`, modal lacks Escape, broken `title` | **Refactor carefully** |
| `CounterevidenceView` | `frontend/src/components/CounterevidenceView.tsx` | 4-tab counterevidence search & review | 1050L monolith; inline styles | Faint contrast on inactive tabs, raw enums, modal lacks Escape | **Refactor carefully** |
| `ClaimVerificationView` | `frontend/src/components/ClaimVerificationView.tsx` | Claims, subgraph SVG, contradictions, audit | 1105L monolith; inline styles | Merge subgraph/contradictions into Evidence Explorer; clickable `<div>` claims | **Refactor carefully** |
| `GapAssessmentView` | `frontend/src/components/GapAssessmentView.tsx` | 6-tab coverage, scoring, residual gap, ranking | 798L monolith; inline dark/purple styles | **Unreadable active tab contrast**, raw score prose strings | **Refactor carefully** |
| `ReportGenerationView` | `frontend/src/components/ReportGenerationView.tsx` | Report workspace, `FormattedSectionMarkdown` helper | 100% inline styles | Extract `FormattedSectionMarkdown` to shared component; fix `*italic*` & raw list disclosures | **Refactor carefully** |
| `Header` | `frontend/src/components/Header.tsx` | Brand + 11-step bar + utility buttons | Inline styles + `.btn` | Clipped 11-step bar at all widths; fake completion checkmarks | **Refactor carefully** (remove stepper, keep clean global header) |
| `PhaseRoadmap` | `frontend/src/components/PhaseRoadmap.tsx` | Permanent 9-phase vertical timeline | Inline `display: 'flex'` overrides responsive CSS | Static hardcoded `done`/`active`, wrong highlight, causes tablet/mobile overlap | **Candidate for removal after navigation relocation** |

*(Note: Notice zero shared reusable `<Modal>`, `<Tabs>`, `<Button>`, `<Card>`, `<Table>`, `<Select>`, `<Alert>`, `<Skeleton>`, `<EmptyState>`, `<Pagination>`, or `<Drawer>` primitives exist today—each component reimplements its own inline-styled boxes and tab bars!)*

---

## 21. Responsiveness & Accessibility Audit (4 Viewports)

Measured live via Chrome DevTools against `http://127.0.0.1:8000` (with zero console errors across navigations):

| Viewport | `innerWidth` × `innerHeight` | `scrollWidth` (Overflow?) | Sidebar Behavior | Observed Layout & Accessibility Findings |
|---|---|---|---|---|
| **Desktop** | `1442 × 732` (`1440×900`) | `1437` (**No overflow**) | `280px` permanent column | Sidebar wastes height when scrolling tall pages; **Header 11-step bar clips at Step 7 (`Coun`) behind `MCP Tools`** (`01`–`20`); Phase 4 `<h1>` invisible; Phase 7 active tab unreadable; Phase 9 metric grid & tabs leave single orphans. |
| **Laptop** | `1282 × 732` (`1280×800`) | `1277` (**No overflow**) | `280px` permanent column | Header clips earlier (after `6 Synthesis`); narrow `<main>` pushes tables into horizontal scroll containers. |
| **Tablet** | `770 × 732` (`768×1024`) | `765` (**No horizontal overflow**) | **BROKEN — DOES NOT COLLAPSE** | **`PhaseRoadmap` inline `display: 'flex'` overrides CSS `@media (max-width:1024px) { display: none }`.** Sidebar stretches to `764.8px` width × ~`757px` height *above* `<main>`, pushing the entire page below the fold (`24_tablet_768x1024.png`). |
| **Mobile** | `390 × 844` (emulated) | `390` (**No horizontal overflow**) | **BROKEN — DOES NOT COLLAPSE** | Same critical bug: `141.9px` header + `756.8px` stacked sidebar = `898px` before `<main>` even begins (`25`, `26`). On `/evaluation`, `"Inspect Configuration"` `<select>` clips near right edge; comparison table clips horizontally after `Macro-F1`. |

### Accessibility Deficits Verified Across Views
1. **Forms & Controls:** Chromium DevTools logged **`No label associated with a form field` (8)** and **`missing id/name` (9)** on `/`. Multiple checkbox/select inputs across Phases 2, 4, 5, 6, 7, 8, and 9 Human Eval lack `htmlFor`/`aria-label`.
2. **Heading Hierarchy:** `/` (`ResearchForm`), `StrategyEditor`, `SearchDashboard`, `ScreeningView`, `ClaimVerificationView`, `GapAssessmentView`, `ReportGenerationView`, and `EvaluationDashboardView` either have **no `<h1>`** or skip `<h2> -> <h4>`.
3. **Interactive Semantics:** Clickable `<div onClick>` (History cards, Counterevidence gap cards, Claim cards, Report claim cards, Header steps, PhaseRoadmap items), `<h3 onClick>` (Paper titles), and SVG `<g onClick>` nodes lack `<button>`/`<a>` semantics, `tabIndex={0}`, or `Enter`/`Space` handlers. Only `MetricDetailView` & `EvaluationDashboardView` metric cards implement accessible `<a href>` link semantics cleanly.
4. **Modals:** None set `role="dialog"`, `aria-modal="true"`, `aria-labelledby`, focus trap, or `Escape` key handler.
5. **Contrast Violations (Critical):** Phase 4 `<h1>` (`#fff` on `#f8fafc`), Phase 7 active tab (pale text on pale pill), Phase 5 inactive tabs (faint gray on light), and `PhaseRoadmap` P1–P8 (`rgba(255,255,255,0.4)` on `#1e1b4b`).
6. **Cursor Accessibility Bug:** Global `[title] { cursor: help; }` turns pointer cursors on normal action buttons into `?` help cursors.

---

## 22. Consolidated UI/UX Problem Register

| # | Severity | Issue Description | Affected Page / Code Reference | User Impact | Recommended Fix | Complexity |
|---|---|---|---|---|---|---|
| 1 | **Critical** | Clicking P2–P8 without active project shows completely empty blank `<main>` while marking steps 1–`N` green `✓` | `App.tsx:313-371`, `Header.tsx:80`, Screenshot `27` | Total dead-end confusion for first-time or returning users | Replace blank conditional guards with `"Open/Create Project"` empty state; move project phases under project routes | **Low** |
| 2 | **Critical** | Phase 4 Synthesis white `<h1>` (`#fff`) on light page (`#f8fafc`) is unreadable | `LiteratureSynthesisView.tsx`, Screenshots `12`, `13` | Main heading & subtitle nearly invisible | Apply consistent dark banner surface or dark heading color token | **Low** |
| 3 | **Critical** | Phase 7 active tab has pale text on pale lavender pill | `GapAssessmentView.tsx`, Screenshot `17` | Users cannot read which tab is currently open | Apply high-contrast active tab token (`>= 4.5:1`) | **Low** |
| 4 | **Critical** | Inline `style={{ display: 'flex' }}` overrides tablet/mobile `.sidebar-col { display: none }` | `PhaseRoadmap.tsx:63`, `index.css:468`, Screenshots `24`, `25`, `26` | 100% of main workspace pushed off-screen on <=1024px | Remove `PhaseRoadmap` or fix CSS class specificity + mobile drawer | **Low** |
| 5 | **Critical** | Header 11-step bar clips Phases 6–9 behind action buttons at `1440px` and `1280px` | `Header.tsx:78-118`, Screenshots `01`–`26` | Phases 6–9 hidden from top nav; conflicts with sidebar | Remove global 11-step bar from top header; use project tabs | **Low** |
| 6 | **High** | React Rules-of-Hooks violations (`useState`/`useEffect` called after `if (!open) return null`) | `PaperModal:18`, `EvidenceViewModal:22`, `HistoryModal:17`, `McpModal:10` | Risk of fatal React 19 runtime crash when opening modals | Move early `return null` *below* all hooks | **Low** |
| 7 | **High** | Top-level exposure of 9 internal software phases (`P1–P9`) & permanent glowing `P9` highlight | `PhaseRoadmap.tsx:7-53`, Screenshot `01` | Overwhelms academic researchers with implementation scaffolding; `"unlock as developed"` footer is stale | Replace with clean research navigation (`Home`, `My Research`, `Paper Library`, `Evidence`, `Gaps`, `Reports`, `Evaluation Lab`) | **Medium** |
| 8 | **High** | Harsh visual schizophrenia: light cards, bright lavender page, dark slate cards, purple panels, unstyled white headings mixed on same screen | `index.css` vs inline styles in Phases 3–9 | Unpolished prototype feel; severe cognitive load | Adopt unified Light/Dark design tokens (Notion/Linear styling) | **Medium** |
| 9 | **High** | Phase 3 concentric graph overlaps 89 paper nodes into unreadable text blob; legend covers nodes | `EvidenceGraphView.tsx`, Screenshots `10`, `11` | Knowledge graph unusable at realistic >=25 paper corpora | Upgrade layout algorithm (clustered/force/DAG) + dock legend outside canvas | **High** |
| 10 | **High** | Phase 2 silently caps at 100 papers (`page_size: 100`) without pagination & requires manual per-paper extraction + uses `window.alert` | `ScreeningView.tsx`, Screenshot `08` | Users with 147 papers never see 47 papers in Screening | Add server pagination + unified Literature table + non-blocking toasts | **Medium** |
| 11 | **Medium** | Browser refresh loses active Phase 1–8 project (`currentRequest` is memory-only) | `App.tsx:110` | Accidentally hitting F5 discards work state | Add URL routing `/projects/:requestId/:tab` | **Medium** |
| 12 | **Medium** | Phase 5 low-contrast inactive tabs & Phase 1 `"DomainHealthcare..."` / `"Partial_failure"` / Phase 8 `['crossref']` / `*italic*` leaks | `CounterevidenceView`, `StrategyEditor`, `SearchDashboard`, `ReportGenerationView` | Raw code tokens erode academic trust | Centralize formatters + fix markdown italic & disclosure formatting | **Low** |
| 13 | **Medium** | Broken `title` tooltips (`")}"`, `"Switch to the )} view"`) & `[title] { cursor: help; }` | `ScreeningView:294,427`, `SynthesisView:286`, `CounterevidenceView:318,531`, `GraphBuildModal:164`, `index.css:409` | Unprofessional tooltips & confusing `?` cursor on buttons | Fix JSX strings & restrict `cursor: help` to info badges | **Low** |
| 14 | **Medium** | Unlabeled inputs (9 on `/`), missing `<ErrorBoundary>`, missing ARIA modal dialogs & keyboard support | `ResearchForm`, Modals, SVG/card lists | Poor screen-reader & keyboard usability | Add `htmlFor`/ARIA attributes, `ErrorBoundary`, Escape handling | **Low–Med** |
| 15 | **Low** | Hardcoded XAI fake-news sample data prefilled in `ResearchForm` + Phases 4–7 missing `"Next Stage"` CTAs | `ResearchForm.tsx:18-41`, Phases 4–7 | Accidental dummy submissions; confusing navigation flow | Use clean placeholders (+ optional "Try Sample" chip) & clear next steps | **Low** |

---

## 23. Frontend Performance & Bundle Audit

### Measured Build & Runtime Telemetry (`npm.cmd run build` & Chrome DevTools)
* **Production JS Bundle (`dist/assets/index-vMpm4rC7.js`):** **`678.66 kB`** raw / `161.49 kB` gzipped (1 single synchronous bundle; Vite emits chunk-size warning `> 500 kB` because **zero lazy loading (`React.lazy` / `Suspense`)** is used—all 9 phases, 41 metric definitions, and PDF export helpers load immediately at `/`!).
* **Production CSS (`dist/assets/index-BMMYR035.css`):** `9.98 kB` (`2.97 kB` gzip).
* **Build Time & Modules:** `1613 modules transformed` in `4.81s`, **0 TypeScript errors**.
* **Browser Console / Network Failures:** **`0` JS runtime errors**, **`0` HTTP `>=400` failures** across all 27 captures.

### Static Code Performance Bottlenecks Identified
1. **Unpaginated Large Tables & Lists:** `LiteratureSynthesisView`, `CounterevidenceView`, `ClaimVerificationView`, `GapAssessmentView`, `EvaluationDashboardView` (`case_comparisons`), and `ScreeningView` (`100` cards each with hidden file inputs & criteria arrays) render all rows simultaneously in the DOM.
2. **Repeated Redundant Refetches on Tab/Phase Switch:** Because phase state lives locally inside components that unmount when `activeStep` changes, switching `Screening -> Graph -> Screening` re-fetches `listPapers`, `getScreeningResults`, `getDocumentStatus` (N individual per-paper calls in a loop!! Wait—look closely: `ScreeningView.tsx` calls `getDocumentStatus(paper.id)` & `getPaperEvidence(paper.id)` for up to 100 papers concurrently cleanly via `Promise.all`!). **On a 100-paper corpus, mounting `ScreeningView` fires ~202 HTTP requests in one burst (`listPapers` + `getScreeningResults` + 100 `document-status` + 100 `evidence`)!**
3. **Eager Inline SVG Rendering:** Rendering 137 nodes + 537 SVG `<line>` edges (`EvidenceGraphView`) synchronously in DOM works at ~150 nodes but will degrade smoothly scrolling if graphs scale toward 1,000+ nodes.
4. **Spinner Class Mismatch:** Note `Phase 2, 3, 6, 7` icons use `animate-spin` / `.spin` CSS classes that don't exist in `index.css` (only `.spinner` exists), so loaders appear frozen rather than animating.

---

## 24. Proposed Redesign Feasibility Matrix

Evaluating every requested feature strictly against verified codebase support:

| Proposed Redesign Feature | Classification | Existing Support | Reusable Code | Frontend Changes Needed | Backend Changes Needed | Complexity | Risk |
|---|---|---|---|---|---|---|---|
| **Remove 9-phase sidebar timeline + collapsible sidebar** | **Frontend-only restructuring** | 100% safe; `PhaseRoadmap` has 0 execution coupling | `App.tsx`, `Header.tsx` | Replace `PhaseRoadmap` with collapsible global/project sidebar drawer | **None** | Low–Med | **Low** (if all Phase 1–8 links move cleanly!) |
| **Global Navigation (`Home`, `New Research`, `My Research`, `Paper Library`, `Evidence Explorer`, `Research Gaps`, `Reports`, `Evaluation Lab`, `Settings`)** | **Frontend restructuring (+ minor backend for cross-project library if global)** | **Project-scoped:** 100% ready for `/projects/:id/...`. **Cross-project global** (`Paper Library`, `Evidence Explorer` across *all* projects): **Needs global API endpoints** | `EvaluationDashboardView`, `SearchDashboard`, etc. | Global nav + `/projects/:id/...` router; keep `Paper Library`/`Evidence`/`Gaps`/`Reports` project-scoped OR add backend multi-project queries | **None** if project-scoped; **Backend required** for cross-project Paper/Gap search | Medium | Medium (scope clarity: project vs global!) |
| **Project-Specific Workspace (`Overview`, `Literature`, `Evidence`, `Research Gaps`, `Report`)** | **Frontend-only restructuring** | All phase data keyed cleanly by `request_id` in SQLite | All Phase 1–8 views | URL route `/projects/:requestId/:tab` + Overview status hydrator; nested sub-views inside tabs | **None** (optional: `PUT` rename already in `research.py`!) | Medium | Low–Med |
| **Simplified 5-Stage Journey (`Define -> Discover -> Analyze -> Explore Gaps -> Review/Export`)** | **Frontend-only restructuring** | All underlying endpoints support sequential stage chaining | `api.ts`, Phase 1–8 handlers | Group Strategy+Search (`Discover`), Screen+Extract+Graph+Claims (`Analyze`), Synthesis+CE+Assessment (`Explore Gaps`) | **None** (true 1-click *autonomous* background run would require new backend orchestrator) | Medium | Medium (preserve human gates!) |
| **Minimal Homepage + Expandable Advanced Settings** | **Frontend-only restructuring** | Backend defaults cover optional params (`domain`, `years`, `questions`, criteria) | `ResearchForm.tsx` | Clean Perplexity prompt box, empty placeholders + sample chip, collapsible advanced drawer | **None** | Low | Low |
| **Temporary Live Activity Panel (progress + logs)** | **Frontend restructuring** | Discrete run statuses & timestamps exist; **% progress & SSE do NOT exist** | Top-level task context in `App.tsx` | Global non-blocking activity drawer showing discrete stage checklist (`Done`/`Running`/`Failed`) + retry | **None** for discrete status; **Backend required** for background queue or true `%` telemetry | Medium | Low (never fake percentages!) |
| **Dedicated Paper Detail Page & Contextual Evidence Drawer** | **Frontend-only restructuring** | `GET /api/papers/{id}`, `/document-status`, `/evidence`, `/evidence-passages` exist | `PaperModal`, `EvidenceViewModal` | Combine into `/projects/:id/literature/:paperId` + slide-over Evidence Drawer in Graph/Claims | **None** | Medium | Low |
| **Dedicated Research-Gap Detail Page** | **Frontend-only restructuring** | `/candidate-gaps/{gapId}`, `/counterevidence/gaps/{id}/*`, `/gaps/{id}/claims`, `/phase7-results` exist | Phases 4, 5, 6, 7 gap cards | Route `/projects/:id/gaps/:gapId` aggregating synthesis, counterevidence, claims, coverage & direction | **None** | Medium | Low |
| **Integrated Report Reader + TOC + Inline Citations** | **Frontend-only restructuring (enhanced markdown)** | `activeReport.sections`, `citations[]`, `ReportClaim[]`, 7 exports exist | `ReportGenerationView.tsx`, `FormattedSectionMarkdown` | Document canvas layout, clickable citation pills opening right drawer, fix italics/links | **None** | Low–Med | Low |
| **Independent Evaluation Lab & Clickable Metric Pages** | **Existing functionality (visual restyling)** | Already built & verified (`/evaluation/:id/metrics/:slug`) | `EvaluationDashboardView`, `MetricDetailView`, `MathFormula`, `metricRegistry` | Apply unified theme tokens & declutter runner form into modal/collapsible header | **None** | Low | Very Low |
| **Light & Dark Themes + Unified Design Tokens** | **Frontend-only restructuring** | Only ad-hoc dark/light colors today; 0 theme switching | `index.css` `:root` | Define semantic CSS variables (`--bg-app`, `--surface`, `--text-primary`, `--accent`) + `[data-theme="dark"]` & convert inline styles | **None** | Medium | Low (eliminates contrast bugs!) |

### Ideas Unlikely to Be Worth Extra Complexity Initially
* **Cross-project global `Paper Library` / `Evidence Explorer` / `Research Gaps` across multiple unrelated topics:** Mixing papers from Medicine and Fake News into one un-scoped table blurs domain scope and requires several new backend search endpoints. **Keeping `Overview | Literature | Evidence | Research Gaps | Report` scoped to a selected project inside `My Research`, alongside standalone global `Evaluation Lab`, matches the backend data model cleanly.**
* **Fake progress % bar or full Celery migration right now:** Building a distributed job queue before UI restyling delays delivery and risks breaking synchronous SQLite transactions; a clean client-side stage orchestrator with real discrete stage indicators gives 90% of the UX benefit safely.

---

## 25. Recommended Information Architecture & Page Mapping

### Proposed Minimal Global Sidebar (Collapsible: `240px` expanded / `64px` icon rail / Drawer on `<1024px`)
* **Primary Nav:**
  1. `New Research` (`/`) — Perplexity-style minimal intake + expandable settings
  2. `My Research` (`/projects`) — Saved projects hub (`HistoryModal` promoted; rename via `PUT`, delete, open workspace)
  3. *(When project active)* **Project Workspace (`/projects/:requestId/...`):**
     * `Overview` — Request summary, 5-stage discrete status tracker, quick actions
     * `Literature` — Search Strategy, Corpus, Screening & PDF/Evidence Extraction (+ `/literature/:paperId`)
     * `Evidence Explorer` — Interactive Knowledge Graph & Atomic Claim Verification (+ Contextual Evidence Drawer)
     * `Research Gaps` — Candidate Gaps, Counterevidence Challenges & Coverage-Gated Classifications (+ `/gaps/:gapId`)
     * `Report` — Integrated Academic Reader, Traceability Inspector, Quality Audit & 7 Exports
  4. `Evaluation Lab` (`/evaluation`) — Benchmark datasets, experiments, Live LLM comparison, clickable Metric Explorer (`/evaluation/:id/metrics/:slug`)
* **Secondary Footer Rail:** `MCP Tools` (inspector modal), `Settings` (Theme Light/Dark toggle, default Live LLM status).

### Complete Existing Page -> Proposed Destination Mapping

| Existing Page / Phase | Proposed Destination | Existing Functionality Preserved | Dependencies | Required Changes |
|---|---|---|---|---|
| `ResearchForm` (`Step 1 / P1`) | `New Research` (`/`) | All 13 fields, DB selectors, validation, strategy creation | `POST /research-requests`, `POST /strategy` | Clean prompt card + expandable Advanced settings; fix `<label htmlFor>` |
| `StrategyEditor` (`Step 2 / P1`) | `Literature -> Search Strategy` tab/drawer | Concepts, keywords, query toggle/edit/add, search trigger | `currentRequest`, `PUT /strategy`, `POST /search` | Move query editor into collapsible drawer/sub-tab inside `Literature` |
| `SearchDashboard` + `ScreeningView` (`Step 3 / P1 & P2`) + `PaperModal` + `EvidenceViewModal` | `Literature` workspace tab + Paper Detail page (`/projects/:id/literature/:paperId`) | Server search/filter/sort/pagination, provider status, CSV/JSON, screening run, overrides, PDF fetch/upload, extraction & passage verify/flag | `/papers`, `/screening-*`, `/retrieve-full-text`, `/extract-evidence` | Consolidate Paper + Screening status into unified Library cards/table; fix silent 100-paper limit; fix Rules-of-Hooks |
| `EvidenceGraphView` (`P3`) + `ClaimVerificationView` (`P6`) + `GraphBuildModal` | `Evidence Explorer` workspace tab (`/projects/:id/evidence`) + Contextual Drawer | Rebuild/Sync graph, node filters, provenance chain, integrity audit, claim generation, verification run, contradictions, human overrides | `/evidence-graph/*`, `/claim-verification/*`, `/claims/*` | Sub-tabs (`Graph Canvas \| Claim Verification \| Contradictions`) + improved graph layout + right slide-over Evidence Drawer |
| `LiteratureSynthesisView` (`P4`) + `CounterevidenceView` (`P5`) + `GapAssessmentView` (`P7`) | `Research Gaps` workspace tab (`/projects/:id/gaps`) + `/gaps/:gapId` | Matrix + CSV/MD export, themes, trends, narrative, gap review, counterevidence queries/assessments, 7-dim scores, 8-dim coverage, residual gaps, 6-class ranking, directions | `/synthesis/*`, `/counterevidence/*`, `/phase7-results`, `/gap-ranking` | Default summary shows **Canonical Ranked/Classified Gaps** cleanly grouped by 6 classes; deep synthesis matrix/themes/queries as clean sub-views |
| `ReportGenerationView` (`P8`) | `Report` workspace tab (`/projects/:id/report`) | Readiness & adequacy gates, outline editor, 17-section generation, live section editing/regeneration, citation style switch, claim traceability, 12-dim quality, 7 exports | `/report-prerequisites`, `/reports*` | Document-first reader canvas; collapse generation cockpit once generated; fix `*italic*` & raw disclosure lists |
| `EvaluationDashboardView` + `MetricDetailView` (`P9`) | Global `Evaluation Lab` (`/evaluation` & `/evaluation/:id/metrics/:slug`) | Benchmark datasets, snapshots, saved runs, Live LLM opt-in + budget, Metric Explorer (41), Stats, Calibration, MCP/Stress, Human eval, A–S metric pages | `/api/evaluation/*` | Align visual tokens (`--surface` / dark mode); tuck Experiment Creator into expandable bar/modal when inspecting saved results |
| `PhaseRoadmap.tsx` + `Header` 11-step bar | **Removed** (replaced by Collapsible App Sidebar + Project Tabs + Temporary Activity Banner) | Quick switching between workspace stages | Project route hydration | Fix mobile drawer & route hydration before removal |

---

## 26. Redesign Risk Assessment & Incremental Migration Order

| Risk | Affected Functionality | Likelihood | Impact | Mitigation Strategy | Verification Guardrails |
|---|---|---|---|---|---|
| **Breaking modal rendering (`PaperModal`, etc.)** | Paper, Evidence, History, MCP modals | **High** (bug already exists!) | **High** | Fix Rules-of-Hooks early returns first; test opening/closing all modals cleanly | Manual + automated browser test toggling modals from closed -> open |
| **Loss of phase access if `PhaseRoadmap` deleted early** | Phases 4–8 navigation | **High** | **Critical** | Implement unified `ProjectWorkspace` tabs + routes *before* removing `PhaseRoadmap` | Browser check navigating across all 5 project tabs & sub-views |
| **Orphaned empty states or broken F5 refresh** | Phases 1–8 (`currentRequest` null) | **High** | **High** | Add `/projects/:requestId/:tab` route hydration from `GET /api/research-requests/{id}` + friendly Empty State fallback | Reload (`F5`) on every workspace tab |
| **Breaking Phase 9 Metric Explorer deep links** | `/evaluation/:id/metrics/:slug?config=...` | Medium | **High** | Preserve `parseEvaluationLocation` / URL structure verbatim; move `EvaluationLab` cleanly | Re-run `test_phase9_metric_explorer.py` + browser context check |
| **Screening `>100` paper silent truncation & `getDocumentStatus` N+1 burst** | Literature Library / Phase 2 | Medium | Medium | Preserve backend contracts; paginate or load document/evidence status lazily or per visible page (15–25 rows) | Verify network request count drops cleanly on `Literature` load |
| **Misleading scientific labels in simplified UI** | Research Gaps / Report Readiness | Medium | **High** (scientific validity!) | Keep all 6 Phase 7 classifications distinct; never promote `insufficiently_supported` or `already_addressed` gaps as opportunities; keep single-study & preliminary badges prominent | Regression review against Section 27 checklist |
| **Breaking PDF/DOCX/CSV/JSON downloads** | Exports in Step 3, Phase 4, Phase 8, Phase 9 | Low | High | Preserve exact backend download URLs (`getExportUrl`, `/api/report-exports/{id}/download`, `/api/evaluation/.../export`) | Download verification across exports |

### Safest Incremental Implementation Order
1. **Stage 0 (Foundation Fixes):** Fix Rules-of-Hooks in the 4 modals, add `ErrorBoundary`, fix `.sidebar-col` inline `display` override, and define semantic Light/Dark CSS tokens in `index.css`.
2. **Stage 1 (Routing & Project Persistence):** Wire `PUT /api/research-requests/{id}` into `api.ts`, add URL routing for `/` (`New Research`), `/projects` (`My Research`), `/projects/:requestId/:tab`, and `/evaluation*`, with automatic hydration on refresh.
3. **Stage 2 (New Shell & Safe Removal of `PhaseRoadmap`):** Introduce collapsible Linear-style sidebar + Project Workspace tab shell + temporary discrete Activity Log panel; remove `PhaseRoadmap.tsx` and Header's clipped 11-step bar cleanly.
4. **Stage 3 (Domain Consolidations):** Restyle `New Research`, build unified `Literature` tab (Corpus + Screening + Paper Detail), build `Evidence Explorer` + improved graph layout, build `Research Gaps` + Gap Detail drawer, and upgrade `Report` reader canvas + `Evaluation Lab` theming.
5. **Stage 4 (Performance & QA):** Apply `React.lazy` code splitting across Phases/Evaluation tabs to shrink initial JS chunk below `500 kB`, fix `ScreeningView` burst loading, add ARIA/keyboard tests, and run full backend + multi-viewport browser QA.

---

## 27. Scientific & Functional Preservation Checklist

Verified against actual backend/frontend capabilities to ensure zero loss during redesign:

- [x] Research planning (`POST /strategy`, editable queries, concepts, keywords) — *Assign to Literature -> Search Strategy drawer*
- [x] Literature discovery & 4 academic database integrations (OpenAlex, Semantic Scholar, Crossref, arXiv) — *Assign to New Research + Literature -> Provider Status*
- [x] Literature screening & human override audit trail — *Assign to unified Literature workspace*
- [x] Full-text PDF fetch/upload & structured evidence extraction + passage verification — *Assign to Paper Detail / Evidence Drawer*
- [x] Evidence knowledge graph construction, sync, provenance trace & integrity validation — *Assign to Evidence Explorer -> Graph Canvas*
- [x] Literature synthesis (matrix, themes, trends, narrative, candidate gap generation & review) — *Assign to Research Gaps -> Synthesis sub-views*
- [x] Explicit counterevidence retrieval & human auditor override — *Assign to Research Gaps -> Counterevidence / Gap Detail*
- [x] Evidence-graph-based atomic claim verification & contradiction inspection — *Assign to Evidence Explorer -> Claims & Contradictions*
- [x] Coverage-aware 8-dim audit & 7-dim research-gap classification (all 6 canonical classes intact) — *Assign to Research Gaps -> Classified Assessment*
- [x] Report generation, readiness gates, citation style switching (`APA/IEEE/Harvard/Vancouver`), traceability, finalization, 7 export formats — *Assign to Report Reader*
- [x] Phase 9 evaluation (comparative benchmarks, Live LLM opt-in + budget guard, ablations, statistics, calibration, MCP/stress, human evaluation, dedicated metric detail pages) — *Assign to Evaluation Lab*
- [x] Historical research projects (`GET /research-requests`, `DELETE`), historical reports (`v1..vN`), and project parameter updates (`PUT`) — *Assign to My Research + Report Versions*
- [x] MCP tools inspector (`/api/mcp/tools`) — *Assign to Global Utility / Settings*

---

## 28. Existing Automated Test & Build Baseline

Executed safely with **no file modifications, no paid LLM calls, and no mutation of persistent DB records**:

* **Backend Full Suite (`backend\env\Scripts\pytest.exe backend/tests/ -q --tb=line`):**
  * **Result:** **`143 passed, 0 failed, 0 skipped`** in **`191.73s` (`0:03:11`)**.
  * **Warnings:** `612` deprecation warnings (primarily Pydantic V2 class `config` & `from_orm` in `backend/app/schemas/counterevidence.py` / `counterevidence_routes.py`, plus `datetime.utcnow()` in `backend/app/services/reporting/snapshot_and_readiness_service.py`).
* **Frontend Production Build (`cd frontend; npm.cmd run build`):**
  * **Result:** **`tsc && vite build` exited `0`** (`1613 modules transformed` in `4.81s`).
  * **Output Artifacts:** `dist/index.html` (`0.98 kB` / `0.56 kB` gzip), `dist/assets/index-BMMYR035.css` (`9.98 kB` / `2.97 kB` gzip), `dist/assets/index-vMpm4rC7.js` (`678.66 kB` / `161.49 kB` gzip).
  * **Build Warning:** Vite `> 500 kB` single chunk warning (`ManualChunks` / dynamic `import()` suggested).
* **Frontend Unit / Lint Checks:** **None configured** in `frontend/package.json`.

---

## 29. Complete Screenshot Index (27 Captured States)

**Storage & Path Restriction Note:** The audit directory `d:\projects\An-MCP-based-Research-Literature-Review-System\docs\ui-audit\screenshots\` was created cleanly. During browser automation, Chrome DevTools MCP `take_screenshot` denied direct writes to workspace paths outside the MCP agent sandbox root and offloaded all 27 verified lossless PNGs under the browser audit session artifact tree (`C:\Users\bhavy\.gemini\antigravity\brain\7601456f-6768-4929-9261-df4f40debb58\.system_generated\steps\<step>\media_0.png`). Representatives (`01`, `10`, `12`, `17`, `18`, `19`, `24`, `27`) were directly visually inspected via `read_file`. **Loading progress overlay** and **Dark mode toggle** were not captured because no background progress screen can be observed safely without mutating execution state and no global dark-mode toggle exists.

| # | Logical Filename | Exact Captured File (`steps/<N>/media_0.png`) | Route & Project State | Viewport | Brief Description & Key Observed Issues |
|---|---|---|---|---|---|
| 1 | `01_homepage_intake_and_sidebar.png` | `...\steps\27\media_0.png` | `/` (fresh load) | `1440×900` | Homepage + `PhaseRoadmap` + `ResearchForm`. Shows clipped header (`7 Coun`), `P9` glowing active, muted P1–P8 contrast, stale footer copy, hardcoded fake-news inputs. |
| 2 | `02_research_input_advanced.png` | `...\steps\317\media_0.png` | `/` (`Advanced Options` open) | `1440×900` | Shows semicolon-separated Inclusion/Exclusion criteria & DOI box. 9 unlabeled form controls flagged by DevTools. |
| 3 | `03_mcp_tools_modal.png` | `...\steps\47\media_0.png` | `/` (`McpModal` open) | `1440×900` | Lists 96 MCP tools from `/api/mcp/tools`. Missing `role="dialog"` / Escape key; hooks-after-return risk. |
| 4 | `04_history_modal.png` | `...\steps\56\media_0.png` | `/` (`HistoryModal` open) | `1440×900` | Lists persisted research requests + trash icons. Only entry point to saved projects; lacks search/filter/rename UI. |
| 5 | `05_phase1_literature_corpus.png` | `...\steps\68\media_0.png` | `/` Step 3 (`Federated Learning...` loaded) | `1440×900` | Corpus KPIs (25 / 31), provider badges, paper cards. Shows raw `"Partial_failure"` status. |
| 6 | `06_phase1_strategy_editor.png` | `...\steps\78\media_0.png` | `/` Step 2 Strategy | `1440×900` | Concept/keyword pills + DB queries. Shows `"DomainHealthcare & Biomedical Informatics"` missing space typo. |
| 7 | `07_paper_detail_modal.png` | `...\steps\92\media_0.png` | `/` Step 3 (`PaperModal` open) | `1440×900` | 3-tab paper inspector + citation copy. Clean modal styling; needs Escape key & hook-order fix. |
| 8 | `08_phase2_screening_extraction.png` | `...\steps\103\media_0.png` | `/` Step 4 / P2 Screening | `1440×900` | Screening KPIs & paper decisions. Shows silent 100-paper cap vs 147 corpus, trailing bullet, broken tooltip text. |
| 9 | `09_phase2_evidence_modal.png` | `...\steps\116\media_0.png` | `/` Step 4 (`EvidenceViewModal` open) | `1440×900` | 6-tab structured evidence inspector + verbatim passage verification. Clean domain density; hooks-after-return risk. |
| 10 | `10_phase3_evidence_graph.png` | `...\steps\127\media_0.png` | `/` Step 5 / P3 Graph (137 nodes, 537 edges) | `1440×900` | Concentric SVG graph on dark canvas. **89 Paper nodes severely overlap**; legend covers bottom labels; `VERIFIED EVIDENCE` wraps orphan line. |
| 11 | `11_phase3_graph_inspector.png` | `...\steps\140\media_0.png` | `/` Step 5 (`MIMIC-III` node selected) | `1440×900` | Right Node Inspector open. Shows raw keys (`DATASET_NAME`, `RESOLUTION_METHOD: exact_rule`) & literal `"null"`. |
| 12 | `12_phase4_synthesis_overview.png` | `...\steps\149\media_0.png` | `/` Step 6 / P4 Synthesis | `1440×900` | **Critical:** White `<h1>` invisible on light `#f8fafc`; KPI `6` gaps mismatches active run badge `3`. |
| 13 | `13_phase4_candidate_gaps.png` | `...\steps\156\media_0.png` | `/` P4 `Candidate Gaps` tab | `1440×900` | Candidate gap cards + category/status filters. Same invisible `<h1>` header issue. |
| 14 | `14_phase5_counterevidence.png` | `...\steps\166\media_0.png` | `/` Step 7 / P5 Counterevidence | `1440×900` | Gap selector + resilience breakdown. Raw `"GENERALISATION_GAP"` identifier exposed. |
| 15 | `15_phase5_assessed_publications.png` | `...\steps\173\media_0.png` | `/` P5 `Assessed Publications` tab | `1440×900` | Publication cards + audit button. **Very low contrast on inactive tabs**; many `"Unknown Publication Title"` cards. |
| 16 | `16_phase6_claim_verification.png` | `...\steps\183\media_0.png` | `/` Step 8 / P6 Claim Verification | `1440×900` | Gap/claim lists + verdicts + evidence tabs. Dual sidebar nesting inside `<main>` is visually dense. |
| 17 | `17_phase7_gap_assessment.png` | `...\steps\192\media_0.png` | `/` Step 9 / P7 Coverage & Assessment | `1440×900` | **Critical:** Active tab white/lavender-on-lavender unreadable; orphan KPI card & orphan tab; raw `evidence_support=30.0/100`. |
| 18 | `18_phase8_report_preview.png` | `...\steps\201\media_0.png` | `/` Step 10 / P8 Report (`v5 finalized`) | `1440×900` | Readiness pills, Upstream Disclosures (`['crossref']`), Scope truncation (`"Complete Report (17"`), literal `*italic*` in Abstract. |
| 19 | `19_phase9_evaluation_dashboard.png` | `...\steps\215\media_0.png` | `/evaluation` (`Charts & Ablations`) | `1440×900` | Clean metric cards, grouped bar SVG, interactive matrix. Minor orphan 9th card & 7th tab; dropdown text clipped slightly. |
| 20 | `20_phase9_statistical_calibration.png` | `...\steps\228\media_0.png` | `/evaluation` (`Statistical & Calibration`) | `1440×900` | Paired McNemar/permutation/`Cohen's d` + ECE bins with clickable metric links. |
| 21 | `21_phase9_metric_detail_fgr.png` | `...\steps\247\media_0.png` | `/evaluation/.../metrics/false-research-gap-rate` | `1440×900` | Clean top KPI, configuration switcher, `MathFormula` fraction, breakdown & bounded interpretation. |
| 22 | `22_phase9_metric_detail_comparisons.png` | `...\steps\258\media_0.png` | `/evaluation/.../metrics/false-research-gap-rate` (scrolled) | `1440×900` | Baseline & Controlled Ablation horizontal bar charts and delta comparison tables. |
| 23 | `23_laptop_1280x800.png` | `...\steps\267\media_0.png` | `/` (`1280×800`) | `1280×800` | `scrollWidth: 1277`. Header clips earlier at Step 6 (`Synthesis`). |
| 24 | `24_tablet_768x1024.png` | `...\steps\273\media_0.png` | `/` (`768×1024`) | `770×732` | **Critical:** Sidebar fails to collapse (stacks `764.8×757px` above `<main>`), hiding homepage completely. |
| 25 | `25_mobile_390x844_homepage.png` | `...\steps\281\media_0.png` | `/` (`390×844` mobile) | `390×844` | **Critical:** Stacked `756.8px` sidebar pushes form below fold; header wraps to `141.9px` height. |
| 26 | `26_mobile_390x844_evaluation.png` | `...\steps\290\media_0.png` | `/evaluation` (`390×844` mobile) | `390×844` | Same stacked sidebar issue; `"Inspect Configuration"` `<select>` touches right card edge. |
| 27 | `27_unloaded_phase_empty_state.png` | `...\steps\306\media_0.png` | `/` (fresh reload -> clicked P2) | `1440×900` | **Critical:** Clicking P2 marks Steps 1–3 green `✓` and renders a **100% blank page** when `currentRequest` is `null`. |

---

## 30. Unresolved Questions & Final Recommendations

### Open Architecture Decisions Needed Before Implementation
1. **Should Phases 1–8 execution stay manual step-by-step or offer a chained "Run Automated Pipeline" button?** Backend does not have a single autonomous end-to-end endpoint (`Section 10`). Frontend-only sequential chaining *is* possible, or keep manual step triggers with a prominent `"Continue to Next Step ->"` wizard?
2. **Global vs. Project-Scoped Library:** Should `Paper Library`, `Evidence Explorer`, and `Research Gaps` operate strictly inside the currently selected project (`/projects/:requestId/...`, 100% ready in backend), or also aggregate across *all* saved projects (requires new backend cross-project query endpoints)?
3. **Should `react-router-dom` be added or continue extending the zero-dependency router in `App.tsx`?** Adding `react-router-dom` (~`20 kB` gzipped) cleans up `/projects/:id/...` and `/evaluation/...` route matching, though `parseEvaluationLocation` already proves native `History` API works cleanly without adding dependencies.
4. **Target Aesthetic & Color System:** Should the Perplexity × Notion × Linear makeover default to a crisp **Light academic surface** (with unified Dark Slate mode toggle persisted in `localStorage`) so Phases 1–9 share one cohesive palette instead of dark-cards-on-lavender?

### Final Actionable Summary
Do **not** touch backend algorithms, Phase 7 classification gates, Phase 8 report snapshots/exports, or Phase 9 `metric_registry.py` / `MetricDetailView.tsx` logic. Focus Stage 0 on fixing the 4 modal Rules-of-Hooks bugs, responsive `.sidebar-col` stacking bug, and contrast failures; Stage 1 on project URL routing (`/projects/:id/:tab`) + `PUT` rename; Stage 2 on retiring `PhaseRoadmap.tsx` + clipped Header stepper cleanly into the Linear-style collapsible shell; and Stage 3–4 on consolidating Phases 1–8 into `New Research`, `My Research`, `Literature`, `Evidence Explorer`, `Research Gaps`, `Report`, and `Evaluation Lab` with lazy-loaded bundles.
