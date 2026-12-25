# ResearchMind final engineering acceptance

**Project:** An MCP-Based Multi-Agent Framework for Autonomous Scientific Literature Review and Research Gap Assessment.  
**Original audit:** `4a6151d989879bfeafdce1cadd0569c20d754b6d`.  
**Starting revision:** `205a28b741e5a50ba3625356f8497ce8c0a7e7c1`, `main`.  
**Verified source revision:** `20d3973eec3805172c118f06a98e218d6a7008bd` (`main`), passed [GitHub Actions run 51808465187](https://github.com/NISHISRIVASTAVA123/An-MCP-based-Research-Literature-Review-System/actions/runs/51808465187). Generated exports remain removed from the Git index only; all local copies remain intact.  
**Verdict:** PASS — OFFLINE ENGINEERING ACCEPTANCE; LIVE SMOKE DEFERRED. Every offline suite passes both locally and in remote GitHub Actions CI against `20d3973eec3805172c118f06a98e218d6a7008bd` with no unresolved P0 or mandatory P1 findings. Fresh hosted LLM and live academic-provider smoke testing remains deferred pending explicit authorization.

## Regression evidence

### Latest verified remote CI & local results (`20d3973eec3805172c118f06a98e218d6a7008bd`)

| Suite | Environment | Passed | Failed | Skipped | Warnings | Reported duration |
|---|---|---:|---:|---:|---:|---|
| Backend offline suite | GitHub Actions (`51808465187`) | 211 | 0 | 0 | Non-blocking CI deprecation notices | 216.11 s |
| Frontend Vitest (9 files, incl. `reportFinalApproval.test.tsx`) | GitHub Actions (`51808465187`) | 41 | 0 | 0 | Non-blocking CI deprecation notices | — |
| TypeScript & Vite production build | GitHub Actions (`51808465187`) | TypeScript and Vite | 0 | — | 0 | Vite 2.24 s (`485.33 kB`, gzip `137.89 kB`) |
| Playwright Chromium E2E | GitHub Actions (`51808465187`) | 5 | 0 | 0 | 0 unexpected | 46.0 s (autonomous scenario: `29.7 s`) |
| Frontend Vitest (9 files) | Local Windows (`20d3973`) | 41 | 0 | 0 | 0 | 19.67 s (`tests: 11.46 s`) |
| Production build (`tsc && vite build`) | Local Windows (`20d3973`) | TypeScript and Vite | 0 | — | 0 | Vite 4.17 s (`485.33 kB`, gzip `137.89 kB`) |
| Playwright Chromium E2E (full + ×3 targeted repeats) | Local Windows (`20d3973`) | 5 (+ 3/3 repeats) | 0 | 0 | 0 unexpected | 48.1 s (repeats: `31.5 s`, `31.9 s`, `32.8 s`) |

### Historical baseline & earlier closure runs (preserved)

- **Initial Phase 11R baseline:** **189 backend**, **31 frontend**, **3 Chromium**, and a passing production build (with 1 pre-fix `act(...)` warning and 1 Vite chunk-size warning).
- **Pre-`20d3973` closure replay (`205a28b` working tree):** Backend isolated replay passed **211 tests** in `268.66 s` after resolving two intermediate failures (206/1 and 208/1); initial clean-checkout `npm ci` reproduced **31/31 Vitest** (`9.81 s` / `10.04 s`), Vite `4.21 s` (`483.86 kB`, gzip `137.42 kB`), and **5/5 Chromium** (`46.9 s`).
- **Pre-fix CI run `51647753357` (`c2ea797`):** Passed 211 backend and 31 frontend tests, passed 4/5 browser tests, and timed out on the autonomous workflow approval scenario before the `20d3973` synchronization and Playwright diagnostic fix.

## Closure status

The [original 25-defect register](INDEPENDENT_DEFECT_REGISTER.md) maps the original findings, scopes, severities, fixes and evidence. New findings and root causes are documented separately in the [safety report](FINAL_SAFETY_AND_INTEGRITY_REPORT.md).

| Item | Outcome |
|---|---|
| R-01 | File-backed concurrent confirmations, resume and ownership-transfer guards verified. |
| R-02 | Exact reviewed report binding, atomic final approval, legacy recovery and real workflow browser sign-off verified. |
| R-03 | Genuine staged PDF parsing, page-1 full-text provenance, historical abstract scope and failure cleanup safeguards verified. |
| R-04 | Intervention rollback and retry, audit/lineage/checkpoint consistency, and post-persistence resume recovery verified. |
| R-05 | Original definitions and priorities restored for DEF-11-01 through DEF-11-25. |
| R-06 | Final offline suites passed both locally and remotely on `20d3973` (211 backend, 41 frontend across 9 files, production build `485.33 kB` / `137.89 kB` gzip, 5 Chromium). |
| R-07 | 179 generated runtime exports untracked without local deletion; read-only production snapshot included WAL and returned zero fixture markers. |
| R-08 | Browser updated four scientific workspaces with the drawer closed, confirmed Guided and Collaborative checkpoints, real PDF and report workflow, project isolation, network recovery, review editing and accessibility. |
| R-09 | Fixed hidden modal update outside `act`; warning no longer reproduced across all 41 frontend tests. |
| R-10 | Main bundle reduced from `524.69 kB` / `146.81 kB` gzip to `483.86 kB` (`485.33 kB` / `137.89 kB` gzip after CI hardening); Vite chunk warning resolved. |
| R-11 | All closure reports reconciled against GitHub Actions run `51808465187`; `git diff --check` clean. |
| Worker domain fencing | Delayed real strategy persistence was rejected after lease transfer; current worker persisted the artifact. |
| CI | Windows Actions workflow verified remotely in [run 51808465187](https://github.com/NISHISRIVASTAVA123/An-MCP-based-Research-Literature-Review-System/actions/runs/51808465187) on `20d3973`: 211 backend (`216.11 s`), 41 frontend (9 files), Vite build (`2.24 s`), and 5 Playwright (`46.0 s`, autonomous scenario `29.7 s`). |

## Scientific and release boundaries

Review bindings distinguish reviewed manuscript content from its upstream scientific source. Report outputs do not treat archived stale gaps as current evidence. An uploaded PDF contributes new `full_text` evidence only after successful extraction; historical abstract records keep their original source scope. Scientific gates, classification formulas and Phase 9 historical results are preserved. The browser exercised four Evaluation Lab routes without launching an experiment and retrieved persisted MCP records. Phase 10 hosted evidence is historical; no new hosted integration or scientific hypothesis validation was performed. Accessibility verification is representative, not a conformance certification.

## Remaining limitations

- **Live integration:** fresh hosted LLM and live academic-provider smoke testing remain deferred pending explicit authorization. Phase 10 live evidence remains historical.
- **CI infrastructure deprecation notices:** remaining GitHub Actions runner/npm deprecation warnings (e.g., transitive `whatwg-encoding`, esbuild install-script notice, runner/action notices) are non-blocking maintenance items unrelated to application correctness.
- **Historical unauthenticated run:** earlier reviewed CI Run `51647753357` ZIP artifacts required authentication and remain superseded by passing Run `51808465187` on `20d3973eec3805172c118f06a98e218d6a7008bd`.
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
- **Frontend entry, routes, and synchronization:** `frontend/package.json`, `frontend/src/App.tsx`, `frontend/src/components/workspace/ProjectWorkspaceLayout.tsx`, `frontend/src/pages/{LiteratureWorkspacePage,ReportWorkspacePage}.tsx`, `frontend/src/services/api.ts`, `frontend/src/types/report.ts`, `frontend/src/utils/workflowCapabilities.ts`.
- **Frontend controls and unit tests:** `frontend/src/components/ui/Modal.tsx`, `frontend/src/components/workflow/HumanInterventionModal.tsx`, `frontend/src/components/workflow/forms/InterventionForms.tsx`, `frontend/src/tests/{milestone11j_hitl,milestone11m_workflows,milestone11r_d_workspace,reportFinalApproval}.test.tsx`.
- **Browser harness:** `frontend/e2e/researchmind.spec.ts`, `frontend/e2e/{run_e2e,start_isolated_backend,synthetic_pdf}.py`.
- **Closure documentation:** all files in `docs/phase11-remediation/` except the unchanged historical `BASELINE_AND_REPRODUCTION.md`.

Source revision `20d3973eec3805172c118f06a98e218d6a7008bd` is pushed and verified on `main`; this documentation reconciliation awaits approval before committing/pushing.
