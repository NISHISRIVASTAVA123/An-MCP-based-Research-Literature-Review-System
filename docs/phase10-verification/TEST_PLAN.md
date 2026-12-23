# Phase 10 Test Plan & Execution Tracks

**Project:** ResearchMind — *An MCP-Based Multi-Agent Framework for Autonomous Scientific Literature Review and Research Gap Assessment*  
**Scope:** Independent execution-based verification of Phase 10 (Persistent Autonomous MCP Workflow Orchestration, HITL Controls, Recovery, Budget Governance, Scientific Integrity, Phase 9 Isolation & Frontend Acceptance).

---

## 1. Execution Tracks

| Track | Scope | Isolation | External LLM Calls | Status |
|---|---|---|---|---|
| **Track A** | Offline deterministic unit & integration regression (`backend/tests/`) | Temp file-backed & isolated test DBs | Mocked (`0` live calls) | Completed |
| **Track B** | Real FastAPI app, `WorkflowWorker`, file-backed SQLite (`WAL`), genuine `stdio` & `memory` MCP ClientSession | Isolated temp SQLite DBs in `TemporaryDirectory` | Mocked (`0` live calls) | Completed |
| **Track C** | Live academic retrieval across Scenario L1 (`2020–2026`) + bounded cross-domain smoke tests (`L2`, `L3`, `L4`) using OpenAlex, Semantic Scholar, Crossref, arXiv + OA PDF download | Isolated temp SQLite DB (`run_live_tracks_cd.py`, `run_remaining_live_checks.py`) | `0` live LLM calls | Completed |
| **Track D** | Bounded live LLM verification (`groq / openai/gpt-oss-120b`, `$0` free-tier) across `LLM-01`..`LLM-06`, `LLM-14`, `EVAL-02` + isolated mocked failure-injection `LLM-08`..`LLM-13` | Temp SQLite DB & temp `RequestQuotaManager` JSON | `9` gateway/smoke calls + `4` Phase 9 multi-gap calls (capped) | Completed |
| **Track E** | Live browser acceptance (`http://localhost:5173` -> FastAPI `:8000`) covering `UI-01`..`UI-03` & Phase 9 Dashboard / Metric Explorer | Dedicated temp SQLite DB `test-artifacts/phase10/ui_verify.db` | Disabled (`0` calls) | Completed |

---

## 2. Primary Verification Scenarios

1. **Deterministic Controlled Synthetic Corpus (`test_phase10_comprehensive_verification.py`):** Relevant full-text PDF, exact duplicate DOI/title, abstract-only, metadata-only (`abstract=""`), out-of-timeframe (`2012`), off-topic (`Drone Swarm`), contradictory clinical trial, corrupt PDF bytes, raster scanned PDF, and prompt-injected abstract.
2. **Scenario L1 (Primary Live E2E):** *Explainable Artificial Intelligence in Clinical Decision Support Systems* (`2020–2026`).
3. **Scenarios L2–L4 (Cross-Domain Bounded Retrieval Smoke):**
   - `L2`: *Federated Learning for Privacy-Preserving Intrusion Detection Systems*
   - `L3`: *Deep Learning for Satellite-Based Flood Detection and Mapping*
   - `L4`: *Large Language Models for Automated Educational Feedback*
4. **Phase 9 Comparative & Ablation Benchmarks:**
   - Full 4-domain deterministic comparative benchmark & 4 ablations (`8` frozen gaps across CS/AI, Healthcare, Climate, SE).
   - Multi-gap live LLM comparison (`full_framework` vs `live_llm_single_pass` vs `live_llm_structured` vs `baseline_d_summary` vs `ablation_no_counterevidence` on 2-gap Healthcare dataset).
