# ResearchMind final engineering acceptance

**Project:** An MCP-Based Multi-Agent Framework for Autonomous Scientific Literature Review and Research Gap Assessment.  
**Original audit:** `4a6151d989879bfeafdce1cadd0569c20d754b6d`.  
**Starting revision:** `205a28b741e5a50ba3625356f8497ce8c0a7e7c1`, `main`; `prompts/` was already untracked.  
**Working tree:** Reviewed changes remain uncommitted. Generated exports are removed from the Git index only; all local copies remain.  
**Verdict:** PASS — OFFLINE ENGINEERING ACCEPTANCE; LIVE SMOKE DEFERRED. Every offline suite passes against the final working tree with no unresolved P0 or mandatory P1 findings. A new hosted live smoke run and remote CI execution remain deferred pending explicit approval.

## Regression evidence

The [initial baseline](FINAL_CLOSURE_BASELINE.md) recorded **189 backend**, **31 frontend**, **3 Chromium**, and a successful production build. The old frontend run had one `act(...)` warning and one bundle-size warning.

| Suite | Passed | Failed | Skipped | Warnings | Tool-reported duration |
|---|---:|---:|---:|---:|---:|
| Backend, isolated full replay (`c2ea797` / unchanged `backend/`) | 211 | 0 | 0 | 0 | 268.66 s |
| Frontend Vitest (post-CI-fix, incl. `reportFinalApproval.test.tsx`) | 41 | 0 | 0 | 0 | 19.67 s (`tests: 11.46 s`) |
| Production build (`tsc && vite build`, post-CI-fix) | TypeScript and Vite | 0 | — | 0 | Vite 4.17 s |
| Playwright Chromium full suite (post-CI-fix) | 5 | 0 | 0 | 0 unexpected | 48.1 s |
| Playwright Chromium targeted repeat ×3 (`--grep Autonomous run syncs`) | 3 / 3 runs | 0 | 0 | 0 unexpected | 31.5 s, 31.9 s, 32.8 s |

*(Distinction between local and remote CI verification: All post-fix suites above — 41 Vitest tests, TypeScript/Vite build, 3 consecutive targeted Chromium runs on independent temp databases, and all 5 Playwright E2E tests — passed locally against the final working tree. Remote GitHub Actions re-execution has not yet run because commit/push await explicit user approval.)*

The backend replay ran twice through intermediate states (206 passed/1 failed; 208 passed/1 failed) — each failure was diagnosed, corrected and verified before the final 211-test pass. A second, fully clean checkout of the frontend (fresh `npm ci`) reproduced **31/31 Vitest passes** and the production build (Vite **4.21 s**), all with exit 0, validating the committed lockfile-based CI path. The Chromium suite passed twice consecutively after the last source change.

## Closure status

The [original 25-defect register](INDEPENDENT_DEFECT_REGISTER.md) maps the original findings, scopes, severities, fixes and evidence. New findings and root causes are documented separately in the [safety report](FINAL_SAFETY_AND_INTEGRITY_REPORT.md).

| Item | Outcome |
|---|---|
| R-01 | File-backed concurrent confirmations, resume and ownership-transfer guards verified. |
| R-02 | Exact reviewed report binding, atomic final approval, legacy recovery and real workflow browser sign-off verified. |
| R-03 | Genuine staged PDF parsing, page-1 full-text provenance, historical abstract scope and failure cleanup safeguards verified. |
| R-04 | Intervention rollback and retry, audit/lineage/checkpoint consistency, and post-persistence resume recovery verified. |
| R-05 | Original definitions and priorities restored for DEF-11-01 through DEF-11-25. |
| R-06 | All four suites passed on the final working tree (211 backend, 31 frontend, production build, 5 Chromium). |
| R-07 | 179 generated runtime exports untracked without local deletion; read-only production snapshot included WAL and returned zero fixture markers. |
| R-08 | Browser updated four scientific workspaces with the drawer closed, confirmed Guided and Collaborative checkpoints, real PDF and report workflow, project isolation, network recovery, review editing and accessibility. |
| R-09 | Fixed hidden modal update outside `act`; warning no longer reproduced. |
| R-10 | Main bundle **524.69 → 483.86 kB** (**146.81 → 137.42 kB gzip**); Vite chunk warning resolved. |
| R-11 | All 19 required closure reports present with final evidence; `git diff --check` and `git diff --cached --check` clean. |
| Worker domain fencing | Delayed real strategy persistence was rejected after lease transfer; current worker persisted the artifact. |
| CI | Windows Actions workflow prepared, YAML parsed, and every stage executed locally — including a clean `npm ci` checkout that ran Vitest (31 passed), the production build and the Chromium install, each with exit 0. Remote execution pending an approved push. |

## Scientific and release boundaries

Review bindings distinguish reviewed manuscript content from its upstream scientific source. Report outputs do not treat archived stale gaps as current evidence. An uploaded PDF contributes new `full_text` evidence only after successful extraction; historical abstract records keep their original source scope. Scientific gates, classification formulas and Phase 9 historical results are preserved. The browser exercised four Evaluation Lab routes without launching an experiment and retrieved persisted MCP records. Phase 10 hosted evidence is historical; no new hosted integration or scientific hypothesis validation was performed. Accessibility verification is representative, not a conformance certification.

## Remaining limitations

- **Live integration:** no new hosted LLM or live academic-provider requests were executed. Phase 10 live evidence remains historical; a fresh live smoke requires explicit authorization.
- **Remote CI:** the GitHub Actions workflow has been updated with sanitized E2E diagnostics (`test-artifacts/phase11r/server.log`, `test-artifacts/phase11r/e2e-summary.txt`, `frontend/test-results/**/*.md`) and locally validated, but remote re-execution on GitHub Actions Run triggers only after an approved commit/push. The reviewed CI Run `51647753357` ZIP artifacts required authentication and could not be downloaded unauthenticated from this environment.
- **Database engine:** verification used SQLite (WAL) exclusively. The PostgreSQL path was not exercised.
- **Lease semantics:** fencing prevents stale commits but does not undo work completed under a valid lease before expiry; recovery reconciles persisted artifacts instead.
- **Staged uploads:** a rollback leaves the staged copy available for retry until expiry; an interrupted upload can leave an unreferenced permanent file that never overwrites or duplicates persisted documents.
- **Accessibility:** representative keyboard, focus-trap, label and five-viewport overflow checks passed; no WCAG conformance audit or screen-reader run was performed.
- **Browser providers:** deterministic academic stubs were used, consistent with the existing harness; real-provider behavior is covered by preserved Phase 10 artifacts.
- **Scientific scope:** engineering acceptance does not validate the research hypothesis; historical Phase 9 results were preserved unchanged and no new benchmark experiments were launched.

## Modified-file inventory

- **CI and hygiene:** `.github/workflows/researchmind-regression.yml`, `.gitignore`; 179 index-only removals in `data/report_exports/` (full list from `git diff --cached --name-only -- data/report_exports`).
- **Backend API and contracts:** `backend/app/api/routes/{document_routes,report_routes,workflow_routes}.py`, `backend/app/schemas/{report,workflow}.py`.
- **Backend services:** `backend/app/services/document/{downloader,pdf_processor}.py`, `mcp/{execution_adapter,server,tools}.py`, `persistence/project_mutation.py`, `reporting/{export_service,report_orchestrator,snapshot_and_readiness_service}.py`, `workflow/{approval_manager,artifact_lineage,checkpoint_manager,intervention_manager,pdf_staging,stage_fence,workflow_orchestrator,workflow_worker}.py`.
- **Backend regression:** `backend/tests/{run_offline,workflow_support,test_phase8_enhancement,test_phase10_comprehensive_verification,test_phase10_e2e_workflow,test_phase10b_workflow_engine,test_phase10c_e2e_pipeline,test_phase10d_recovery_lineage,test_phase10e_mcp_protocol,test_phase10f_interventions_budget,test_phase10g_api_control_plane,test_phase11r_a_backend_safety}.py`.
- **Frontend entry and routes:** `frontend/package.json`, `frontend/src/App.tsx`, `frontend/src/pages/{LiteratureWorkspacePage,ReportWorkspacePage}.tsx`, `frontend/src/services/api.ts`, `frontend/src/types/report.ts`.
- **Frontend controls and unit tests:** `frontend/src/components/ui/Modal.tsx`, `frontend/src/components/workflow/HumanInterventionModal.tsx`, `frontend/src/components/workflow/forms/InterventionForms.tsx`, `frontend/src/tests/{milestone11j_hitl,milestone11m_workflows,milestone11r_d_workspace}.test.tsx`.
- **Browser harness:** `frontend/e2e/researchmind.spec.ts`, `frontend/e2e/{run_e2e,start_isolated_backend,synthetic_pdf}.py`.
- **Closure documentation:** all files in `docs/phase11-remediation/` except the unchanged historical `BASELINE_AND_REPRODUCTION.md`.

Commit and push are pending explicit approval.
