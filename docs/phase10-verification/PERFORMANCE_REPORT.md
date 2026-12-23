# Performance & Resource Verification Report

**Test Cases Covered:** `PERF-01`, `PERF-02`, `PERF-03`, `EVAL-04`  
**Environment:** Windows local runtime, Python `3.14.5`, file-backed SQLite (`WAL`, `busy_timeout=5000`), offline mocked provider batches ([track_ab_comprehensive_summary.json](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/test-artifacts/phase10/test-results/track_ab_comprehensive_summary.json)).

---

## 1. Bounded Corpus Scaling (`PERF-01`)

End-to-end Phases 1–8 autonomous workflow execution across deterministic corpus sizes (`test_performance_scaling_polling_and_recomputation_savings`):

| Corpus Size | Full Phases 1–8 Execution Time (ms) | Growth vs 5-Paper Baseline | Status |
|---|---|---|---|
| **5 papers** | `4,417.71 ms` | `1.00x` | `waiting_for_approval` (all 11 stages + checkpoint) |
| **10 papers** | `5,683.37 ms` | `1.29x` | `waiting_for_approval` |
| **25 papers** | `7,211.90 ms` | `1.63x` | `waiting_for_approval` |
| **50 papers** | `9,772.79 ms` | `2.21x` | `waiting_for_approval` (sub-linear scaling for `10x` corpus increase) |

---

## 2. Status Endpoint Responsiveness (`PERF-02`)

Repeated polling against `GET /api/workflows/{run_id}` via `TestClient(app)` on a 10-paper run:
- **Average polling latency (5 requests):** **`12.77 ms`** (`< 250 ms` acceptance threshold; `0` side-effect mutations).
- Live UI polling interval in `WorkflowControlModal.tsx` (`2000 ms`) creates negligible SQLite load under `WAL` mode.

---

## 3. Selective Recomputation Efficiency (`PERF-03`)

Comparing full Phases 1–8 execution (`10` papers) vs post-Phase-7 `reclassify_gap_assessment` intervention + selective resume:

| Configuration | Active Duration (ms) | Stages Re-executed | Observed Savings |
|---|---|---|---|
| **Config A — Full End-to-End Run** | `5,683.37 ms` | All `11` scientific stages | Baseline |
| **Config B — Dependency-Aware Selective Recomputation** | `1,075.95 ms` | Only `assess_gaps -> generate_report` | **`4,607.42 ms` (`81.1%` faster)** while preserving upstream corpus, graph, counterevidence & claims |
