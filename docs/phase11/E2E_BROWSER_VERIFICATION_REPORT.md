# End-to-End Browser Verification Report

## Test Environment
- **Isolation:** Isolated SQLite DB at `test-artifacts/phase11/ui_verify.db` seeded via temporary scratch script (production `literature_review.db` untouched; zero paid/live LLM requests sent).
- **Servers:** FastAPI (`uvicorn` port `8000`) + Vite dev server (port `5173`), both stopped cleanly after verification.
- **Verifying Agent:** Chrome DevTools MCP (`browser` subagent `686c7ebb-db6b-4100-a653-0b37fc4962fc`).

## Bugs Caught & Fixed During Browser E2E
1. **Uncontrolled Polling Loop in `WorkflowActivityDrawer` (Fixed + Regression-Tested):**
   - *Initial observation:* Inline `onWorkflowUpdated` callback + `loadWorkspace()` call recreated `syncAll` on every parent render, firing rapid requests (`net::ERR_ADDRESS_IN_USE`).
   - *Fix:* Stored `onWorkflowUpdated` in `useRef` inside `WorkflowActivityDrawer.tsx` and stabilized `handleWorkflowSynced` in `ProjectWorkspaceLayout.tsx`.
   - *Re-verification:* Hard reload + drawer open + `3.2s` wait recorded exactly **5** sync requests on open (`status=waiting_for_approval`) and **0** repeat poll timers (`0` `ERR_ADDRESS_IN_USE`, `0` `"Project unavailable"` errors). Also verified by Vitest test in `milestone11j_hitl.test.tsx`.
2. **`GapDetailPage` Crash on Backend Field Mapping (Fixed + Re-Verified):**
   - *Initial observation:* `ca.relevance.replace(...)` threw `TypeError` caught by `<ErrorBoundary>` because backend `CounterevidenceAssessmentResponse` exposes `relevance_classification` and `explanation`, and `GapAssessmentDimension` uses `0-100` scale.
   - *Fix:* Mapped `relevance_classification || relevance`, `paper_title || paper_id`, `explanation || assessment_notes`, `total_retrieved ?? total_publications_found`, and normalized `0-100` vs `0-1` dimension scores safely.
   - *Re-verification:* Hard reload on `/gaps/:gapId` rendered with **0 console errors**, showing `Counterevidence Resistance: 85%`, triggered non-compensatory gates, counterevidence query counts, and partial counterevidence cards.
3. **Minor A11y / React Dev Warning Cleanups:**
   - Bound/fixed dynamic Research Question inputs in `NewResearchPage.tsx` (`0` Chrome DevTools DOM issues on `/research/new` after fix).
   - Moved `refreshProjects()` outside `setWorkflow(...)` functional updater in `ProjectWorkspaceLayout.tsx` and added explicit `id`/`name`/`aria-label` to checkpoint notes input in `WorkflowActivityDrawer.tsx`.

## Verified Routes Summary
All routes passed with zero HTTP 500s and zero horizontal overflow on desktop (`1440x900`) and mobile (`390x844`):
`/research/new`, `/projects`, `/projects/:id` + Live Drawer + HITL Preview Modal, `/projects/:id/literature`, `/projects/:id/literature/:paperId`, `/projects/:id/evidence` (Library + SVG Graph + Table), `/projects/:id/gaps`, `/projects/:id/gaps/:gapId`, `/projects/:id/report` (Manuscript + 7 exports), `/evaluation/:expId`, `/evaluation/:expId/metrics/:slug` (including browser reload), `/mcp` (115 tools), `/settings`, `/help`.
