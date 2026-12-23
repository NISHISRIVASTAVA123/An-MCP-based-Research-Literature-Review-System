# Regression & Baseline Comparison Report

---

## 1. Baseline vs Current Measured Repository Counts

| Metric | Historical Pre-Phase 10 Audit | Final Post-Phase 10 Measured | Delta |
|---|---|---|---|
| **Total Automated Backend Tests** | `143` | **`176`** | `+33` new tests (`0` removed) |
| **Failures / Skipped / xfail** | `0 / 0 / 0` | **`0 / 0 / 0`** | Zero regressions |
| **Deprecation Warnings** | `612` | **`0`** | `-612` warnings eliminated |
| **Test Suite Runtime** | `183.10s` | **`274.67s`** (`0:04:34`) | `+91.57s` (real subprocess MCP + 50-paper scaling tests) |
| **Relational Tables** | `~65` | **`74`** | `+9` additive tables |
| **MCP Tools** | `103` | **`115`** (`stdio` & REST parity) | `+12` workflow stage/control tools |
| **OpenAPI API Paths / Operations** | `137` / `148` | **`153`** / **`166`** | `+16` / `+18` Phase 10 workflow & report endpoints |

---

## 2. Test Module Breakdown (`176 passed, 0 failed, 0 skipped`)

- **Command Executed After Final Code Edits:** `backend\env\Scripts\pytest.exe backend/tests/ -q --tb=line`
- **Phase 1–9 Preserved Suites (`143+` tests):** Strategy, Search & Providers, Normalization, Screening, PDF Processing, Extraction, Graph Construction & Queries, Synthesis, Counterevidence, Claim Verification, Gap Assessment, Phase 8 Enhancement & Report Generation, Phase 9 Evaluation, Metric Explorer, Live LLM Fairness/Providers/Quota/Cache — **100% passing**.
- **Phase 10 Suites (`33` tests across 9 modules):**
  - `test_phase10a_hardening.py` (`7` tests): WAL/FK, retries, idempotency, SSRF/PDF traversal, graph deactivation, Phase 5/6 human override preservation, Phase 8/9 cross-session cancel/resume.
  - `test_phase10b_workflow_engine.py` (`3` tests): Single-active lock & approval, collaborative/guided parity, startup restart recovery.
  - `test_phase10c_e2e_pipeline.py` (`3` tests): Offline Phase 1–8 E2E, 0-paper insufficiency, dependency manager plan.
  - `test_phase10d_recovery_lineage.py` (`3` tests): Transient retry vs permanent fail, lineage versioning & invalidation, crash reconciliation.
  - `test_phase10e_mcp_protocol.py` (`3` tests): Live MCP tool catalog/redaction, real OS `stdio` subprocess execution, lost-response reconciliation.
  - `test_phase10f_interventions_budget.py` (`2` tests): HITL selective recomputation & final approval, atomic budget reservations & pause limit.
  - `test_phase10g_api_control_plane.py` (`1` test): Full workflow REST control-plane lifecycle.
  - `test_phase10_e2e_workflow.py` (`2` tests): Concurrent execution lock, guided mode & report staleness gate.
  - `test_phase10_comprehensive_verification.py` (`9` tests): Controlled corpus edge cases (`SCI-01..08`), 3-mode parity + reject/regenerate (`E2E-02/03`), lease expiration & HTTP 409 manual lock (`CON-04`, `REC-03`), stale preview `409` / discard / relationship rejection (`HITL-05/07/08`), `stdio` overhead/redaction, LLM gateway fallback/injection/cache/budget (`LLM-08..13`), SQLite PRAGMAs & pre-Phase 10 migration (`INF-01..03`), 5–50 paper scaling & selective recompute savings (`PERF-01..03`), post-finalization v1 immutability + benchmark isolation + MCP server crash recovery & 115-tool parity + 8-hop provenance (`HITL-09`, `EVAL-03`, `MCP-05/06`, `SCI-02`).
