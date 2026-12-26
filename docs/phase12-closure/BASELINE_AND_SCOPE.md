# Phase 12 Closure — Baseline and Scope

## 1. Verified Repository State
- **Branch:** `main`
- **HEAD Commit:** `9c5690549c32abbe408f114ce1c49328b8ff3aa6` (`fix: close controlled live integration validation findings`)
- **Recent History:**
  - `9c56905` — `fix: close controlled live integration validation findings`
  - `ea0a7b0` — `docs(phase11r): reconcile final acceptance and CI reports with run 51808465187`
  - `20d3973` — `fix(e2e,ci): harden workflow report approval synchronization and CI browser diagnostics`
  - `c2ea797` — `fix: enforce intervention concurrency safety, exact report approval, and PDF provenance (Phase 11R-G/H/I)`
  - `205a28b` — `test: add Phase 11R remediation test suites, documentation, and baseline exports`
- **Working Tree Before Phase 12 Edits:**
  - `M test-artifacts/phase10/test-results/closure_bench_and_mcp_overhead.json`
  - `M test-artifacts/phase10/test-results/track_ab_comprehensive_summary.json`
  - Staged diff: clean (`0` files).
- **Runtimes:**
  - Python: `3.14.5` (`backend\env\Scripts\python.exe`)
  - Node.js: `v22.12.0`
- **Offline Runner Verification (`backend/tests/run_offline.py`):**
  - Uses isolated `tempfile.TemporaryDirectory(prefix="researchmind-pytest-")` for `DATABASE_URL`, `RESEARCHMIND_PDF_DIR`, `RESEARCHMIND_STAGING_DIR`, `RESEARCHMIND_EXPORT_DIR`, and `LLM_QUOTA_STATE_PATH`.
  - Sets `LLM_ENABLED=false`, `LLM_ALLOW_PAID_USAGE=false`, empty API keys, and proxy blackhole (`127.0.0.1:9`) so unmocked outbound HTTP/LLM calls fail deterministically offline.

## 2. Phase 12 Closure Scope & Constraints
- **Feature Freeze:** No new research agents, academic providers, LLM providers, UI redesigns, or gap classification categories.
- **No External Network Activity:** Zero requests to Groq, other LLMs, OpenAlex, Semantic Scholar, Crossref, arXiv, or PDF publishers; do not consume the unused 5th historical Groq request or re-run the live validation campaign.
- **Scientific & Data Integrity:** Preserve production `literature_review.db`, frozen Phase 9 benchmarks, finalized reports, non-compensatory scientific gates, and historical Phase 10 files (unless intentionally verified).
- **Review Closure Items Covered:**
  - `REV-L01 (P1)`: Cumulative active-runtime budget integrity across retries, failed attempts, crashes, and selective recomputations.
  - `REV-L02 (P1)`: Coverage methodology versioning, documentation distinction (heuristic vs literature standard), and sensitivity protocol without weakening rules.
  - `REV-L03 (P2)` / `LIVE-DEF-07`: Clear separation and wire-level enforcement of outbound provider HTTP attempts vs logical workflow query batches (including across MCP `stdio`).
  - `REV-L04 (P2)`: Canonical initial corpus size semantics and global budget/max_papers control without breaking counterevidence or existing projects.
  - `REV-L05`: Extended deterministic screening terminology stress suite + full-text vs abstract-only hosted extraction quote/page provenance verification (`LIVE-DEF-09`).
  - `REV-L06 (P2)`: Tracked artifact hygiene, secret/PII/paywall inspection, and explicit retention policy for `test-artifacts/live-validation/`.
  - `REV-L07 (P3)` + Phase 9 Experimental Reproducibility Controls (`12H`): Reconcile historical live-validation docs with `9c56905` / CI run `51837401113` and audit/harden Phase 9 experimental config & seed reproducibility.
