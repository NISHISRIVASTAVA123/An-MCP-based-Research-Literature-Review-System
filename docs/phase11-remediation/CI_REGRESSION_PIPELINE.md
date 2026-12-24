# ResearchMind offline regression CI

`.github/workflows/researchmind-regression.yml` runs on Windows for pull requests, pushes to `main` and manual dispatch. It uses read-only repository permissions, cancels superseded runs, and does not deploy.

- **Backend:** Python 3.14, declared `backend/requirements.txt`, `python backend/tests/run_offline.py`; isolated SQLite, PDF, staging, export, quota, and historical smoke-test output paths. Hosted LLM is disabled; unmocked HTTP through environment-aware clients is sent to a loopback sink. The JUnit summary is retained for seven days.
- **Frontend and Chromium:** Node 22 and `npm ci` from the committed lockfile; Vitest, TypeScript + Vite production build, Chromium install, and `npm run test:e2e` against the isolated FastAPI instance serving `dist/`. Academic providers are deterministic. CI uploads only synthetic browser failure screenshots and traces for seven days.
- **Windows local support:** the npm command invokes the Python runner, which prefers `backend/env/Scripts/python.exe` for the backend when available; CI uses the setup-python interpreter. No project-specific absolute paths are required.

Local validation included parsing the YAML and checking its trigger/job structure, installing 179 locked npm packages in a temporary directory with exit 0, and executing the regression commands with the Windows toolchain. A second clean checkout into that fresh `npm ci` install ran the full frontend suite (31 passed, 10.04 s), the TypeScript/Vite production build (Vite 4.21 s) and the Chromium browser install — each with exit 0 — reproducing the CI job sequence locally. npm reported a transitive `whatwg-encoding` deprecation and an esbuild install-script policy notice during the clean install. See the [backend](BACKEND_REGRESSION_REPORT.md), [frontend](FRONTEND_REGRESSION_REPORT.md) and [browser](BROWSER_END_TO_END_REPORT.md) reports for execution results.

**Remote status:** prepared locally; no GitHub Actions run has been triggered. Push remains subject to explicit approval.
