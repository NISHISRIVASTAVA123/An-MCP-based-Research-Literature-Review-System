# Phase 12 — Artifact Retention & Repository Hygiene Report (`REV-L06`)

**Review Finding:** `REV-L06` (P2)  
**Scope:** [`test-artifacts/live-validation/`](../../test-artifacts/live-validation/) & working-tree artifacts

## 1. Inventory & Disk Footprint (Verified Offline)
An automated inventory of `test-artifacts/live-validation/` established:
- **On-disk files:** `64` files totaling `31,453,635` bytes (`30.00` MB).
- **Tracked in Git (`HEAD = 9c56905`):** `52` files (`50+` evidence/log/report/screenshot/script files).
- **Ignored runtime/cache binaries (`gitignored` on disk, NOT tracked in Git):**
  - `live_validation.db` (`9,764,864` bytes), `-shm` (`32,768` bytes), `-wal` (`0` bytes)
  - `pdfs/` open-access downloaded PDFs (`7` files, ~`9.00` MB)
  - `__pycache__/*.pyc` bytecode files (`2` files, `47,376` bytes)
- **Largest Tracked Files (`> 100 KB`):**
  1. `report-exports/45fc2a50-1586-4bdd-ba6f-b63ac8999e99/Autonomous_Literature_Review_Research_v1_APA.pdf` — `9,051,137` bytes (preserved as pre-fix `LIVE-DEF-03` regression artifact)
  2. `report-exports/45fc2a50-1586-4bdd-ba6f-b63ac8999e99/Autonomous_Literature_Review_Research_v1_APA.html` — `279,120` bytes
  3. `report-exports/45fc2a50-1586-4bdd-ba6f-b63ac8999e99/Autonomous_Literature_Review_Research_v1_APA.audit.pdf` — `276,201` bytes
  4. `report-exports/dbccd129-5cbd-42f2-a958-edf7ecd95a31/Autonomous_Literature_Review_Research_v2_APA.pdf` — `270,716` bytes
  5. Six UI verification screenshots (`screenshots/*.png`), `119,078`–`141,821` bytes each

## 2. Offline Secret, PII, Key & Paywall Scan
Scanned all text, JSON, JSONL, Markdown, HTML, Python, JavaScript, and log files under `test-artifacts/live-validation/`:
- **Groq API keys (`gsk_...`):** `0` files
- **OpenAI keys (`sk-...`):** `0` files
- **Bearer tokens:** `0` files
- **Email addresses:** `0` files
- **Local OS user paths (`C:\Users\...`):** `0` files
- **Generic `api_key`/`token`/`secret` assignment patterns:** `1` file (`run_stage_d.py`, `3` matches: `"stale_token_..."` HTTP `409` test fields and `"max_llm_tokens": 0` budget cap configuration; zero actual secrets or credentials).
- **Paywalled publisher full-text dumps:** `0` files (`HTTP 403` paywall boundary was respected in Stage D; downloaded PDFs in `pdfs/` are gitignored and from open-access repositories).

## 3. Formal Artifact Retention & Git Hygiene Policy
| Artifact Category | Policy | Rationale |
|---|---|---|
| Harness scripts, sanitized HTTP JSONLs, hosted usage ledgers, MCP traces, regression logs, UI PNGs, compact `v1.audit`/`v2` reports | **Retain in Git** | Compact, secret-free audit proof of controlled live validation (`live-val-20261225-ea0a7b0`). |
| Historical bloated `v1_APA.pdf` (`9.05 MB`) | **Retain on main during freeze; archive candidate post-freeze** | Demonstrates original `LIVE-DEF-03` defect (`9.05 MB -> 270.7 KB`). Note: Adding `.gitignore` rules does **not** untrack already-committed files or shrink Git pack history without an explicit `git rm --cached` + optional history filter. |
| SQLite `.db*`, downloaded `pdfs/`, `__pycache__/*.pyc` | **Never commit (`gitignored`)** | Local runtime databases and copyrighted/large downloaded PDFs remain excluded via `.gitignore`. |
| Phase 10 historical JSONs (`closure_bench_and_mcp_overhead.json`, `track_ab_comprehensive_summary.json`) | **Inspect after pytest** | Offline pytest runs should use temp directories; preserve/restore cleanly if touched. |
