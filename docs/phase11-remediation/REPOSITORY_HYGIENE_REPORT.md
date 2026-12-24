# Phase 11R — Repository Hygiene Report (`DEF-11-25`)

## Phase 11R-A–F historical objective and evidence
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

## Final closure update (R-07)

- `205a28b` added 16 generated report files, but the full baseline index contained **179** runtime exports under `data/report_exports/` (34 DOCX, 33 HTML, 49 Markdown, 63 PDF; 82 generated report IDs). Inspection found generated manuscript/audit artifacts and test exports. No test imports them as fixtures. Publicly tracked benchmark inputs and designated verification history live outside this output directory.
- The directory is ignored and the 179 files were removed **from the Git index only**. All 179 local files were present after untracking. This change does not erase historical copies in Git.
- Current tracked-file inventory found no SQLite databases/sidecars, tracked `.env` credentials, logs, or vendored environments. Only `.env.example` and `backend/.env.example` matched the environment-file check. A targeted token-prefix scan matched two identical Markdown heading anchors; neither was a credential. This is a targeted scan, not a historical repository-wide secret certification.
- A read-only SQLite query of a temporary filesystem snapshot of `literature_review.db` **including its WAL** found **0** browser-seeded projects, **0** seeded browser papers and **0** seeded browser experiments for the known fixture IDs/prefixes. Source file size/mtime was stable during the copy. No application ran against the production database.
- The current browser harness allocates a unique temporary database, PDF directory, staging directory and export directory. `test-artifacts/phase11r/` contains only runner logs and browser evidence.
