# Phase 11R — Repository Hygiene Report (`DEF-11-25`)

## Objective
Ensure SQLite write-ahead log / shared-memory sidecars (`-wal`, `-shm`, `-journal`) and E2E test outputs cannot clutter version control or contaminate the production `literature_review.db` file.

## Actions Applied
1. **Updated `.gitignore`:**
   - Added `*.db-shm`, `*.db-wal`, `*.db-journal`, `frontend/playwright-report/`, `frontend/test-results/`, and `test-artifacts/phase11r/`.
2. **Removed Previously Tracked SQLite Sidecars From Git Index (`git rm --cached`):**
   - `literature_review.db-shm` (`D`)
   - `literature_review.db-wal` (`D`)
   - `test-artifacts/phase10/ui_verify.db-shm` (`D`)
   - `test-artifacts/phase10/ui_verify.db-wal` (`D`)
   - `test-artifacts/phase11/ui_verify.db-shm` (`D`)
   - `test-artifacts/phase11/ui_verify.db-wal` (`D`)
3. **Isolated E2E Execution Harness:**
   - `frontend/e2e/run_e2e.py` sets `DATABASE_URL=sqlite:///.../test-artifacts/phase11r/e2e.db`, `LLM_ENABLED=false`, and `RESEARCHMIND_E2E_STUB=1` in child process environment **prior** to Python startup so `backend/app/core/config.py` binds exclusively to `test-artifacts/phase11r/e2e.db`.
   - `frontend/vitest.config.ts` excludes `e2e/**`, `dist/**`, and `node_modules/**` so Vitest runs only unit/component suites.

## Verification
- `git ls-files "*.db*" "test-artifacts/*"`: zero `.db*` files remain tracked in the index (only existing `test-artifacts/phase10/` JSON/MD artifacts remain tracked).
- Production database check (`literature_review.db`): `23` `research_requests` rows preserved, `0` E2E/Playwright leakage rows.
