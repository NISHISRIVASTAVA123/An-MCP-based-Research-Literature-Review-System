# Workflow Synchronization & State Integrity Report - Milestone 11R-B

**Final closure update:** the browser ran each of the Literature, Evidence, Research Gaps and Report pages before the corresponding gated MCP output and observed the results without reload or activity drawer. A separate scenario verified an intentional refresh failure preserves verified rows and that a delayed old-project request cannot populate the next project's workspace.

**Status:** FIXED AND VERIFIED (`DEF-11-01`, `DEF-11-02`, `DEF-11-14`, `DEF-11-15`, `DEF-11-16`)
**Verification:** `npm.cmd run test` (`21 passed` across 5 suites, including `src/tests/milestone11r_b_sync.test.tsx`) + `tsc && vite build` (`0` errors).

---

## 1. DEF-11-01 — Continuous Project-Scoped Workflow Synchronization

- Moved active workflow polling out of `WorkflowActivityDrawer` into `ProjectWorkspaceLayout` (`frontend/src/components/workspace/ProjectWorkspaceLayout.tsx`), so polling runs continuously across all `/projects/:projectId/*` routes whenever `workflow.status` is in `['queued', 'running', 'pausing', 'cancelling']`, even when the activity drawer is closed.
- Added single-flight locking (`pollInFlightRef`), exponential backoff (`2500ms` -> `15000ms`), and `AbortController` cleanup on route change or unmount.
- Refactored `WorkflowActivityDrawer` (`frontend/src/components/workspace/WorkflowActivityDrawer.tsx`) to consume externally synced `events`, `budget`, `traces`, `interventions`, and `pollError` when hosted inside `ProjectWorkspaceLayout`, eliminating duplicate polling loops while retaining standalone test compatibility.

## 2. DEF-11-02 — Automatic Event-Driven Intermediate Workspace Refresh

- Implemented canonical stage-to-domain artifact mapping (`STAGE_TO_DOMAINS`, `domainsForStageKey`, `extractImpactedArtifactDomains` in `frontend/src/utils/workflowLocks.ts`) and exported `artifactVersions` (`global`, `strategy`, `literature`, `screening`, `documents`, `evidence`, `graph`, `synthesis`, `counterevidence`, `claims`, `gaps`, `report`) through `ProjectOutletContext`.
- Wired `ProjectOverviewPage`, `LiteratureWorkspacePage`, `PaperDetailPage`, `EvidenceWorkspacePage`, `ResearchGapsWorkspacePage`, `GapDetailPage`, and `ReportWorkspacePage` to subscribe to their relevant domain counters and re-fetch automatically upon stage completions, interventions, checkpoint approvals, and report finalization.

## 3. DEF-11-14 — Honest Loading, Empty, Not-Generated, Stale, and Error States

- Created `frontend/src/types/state.ts` (`DataLoadStatus`, `isNotFoundError`, `isAbortError`, `toErrorMessage`) and upgraded core GET helpers in `frontend/src/services/api.ts` to use `apiFetch` (preserving HTTP status codes and `AbortSignal` support).
- Eliminated blanket `.catch(() => null)` / `.catch(() => [])` swallowing across workspace pages: `404` maps strictly to empty/`not_generated`, whereas network/5xx errors retain the last verified snapshot (`stale`) and display an explicit warning Alert with a working Retry button.

## 4. DEF-11-15 — Cross-Project Race Isolation & Fail-Closed Lock Semantics

- Added `generationRef` + `activeProjectIdRef` + immediate state reset on `projectId` transitions inside `ProjectWorkspaceLayout` so delayed HTTP responses from a previously viewed project can never overwrite the newly opened project.
- Added `'unknown'` ownership state (`getWorkflowOwnershipState`, `isWorkflowMutationBlocked` in `frontend/src/utils/workflowLocks.ts`): if `listRequestWorkflows` fails, mutations and quick-start workflow triggers are blocked cleanly until ownership verification succeeds.

## 5. DEF-11-16 — Project-Scoped Detail Route Validation

- `PaperDetailPage` verifies `paper.request_id === project.id`, `GapDetailPage` verifies `gap.research_request_id === project.id`, and `ReportWorkspacePage` verifies `report.research_request_id === project.id`, rejecting foreign resource IDs with an explicit project-mismatch error state before rendering or mutating.
