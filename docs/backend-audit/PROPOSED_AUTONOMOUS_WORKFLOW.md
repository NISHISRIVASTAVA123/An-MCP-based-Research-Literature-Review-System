# Proposed Target Autonomous Workflow, Architecture Changes & Operational Safety *(PLANNING ONLY)*

**All components described in Sections 1–4 below are `[PROPOSED / NOT IMPLEMENTED]` planning blueprints.** Zero code or migrations were modified.

## 1. Proposed Target Workflow Diagram (`[PROPOSED]`)

```mermaid
flowchart TD
    U["User Submits Scope (`POST /research-requests/{id}/workflows`)"] --> S0["[PROPOSED] Persist WorkflowRun (`running`) + Budget Ledger"]
    S0 --> P1S["Stage 1: Strategy Generation (`DeterministicStrategyPlanner`)"]
    P1S --> G1{"Policy: Review Strategy?"}
    G1 -->|"Yes"| W1["Pause: `awaiting_human_review` -> `/approve-checkpoint`"]
    G1 -->|"No (Auto-Draft)"| P1R["Stage 2: Multi-Provider Search (w/ Bounded Retries)"]
    W1 -->|"Approved"| P1R
    P1R --> CHK0{"Papers Retrieved > 0?"}
    CHK0 -->|"0 Papers (Insufficiency)"| P8D["Skip Synthesis -> Generate Preliminary Adequacy Report Draft"]
    CHK0 -->|">=1 Papers"| P2S["Stage 3: Automated Screening"]
    P2S --> P2E["Stage 4: Bounded Per-Paper PDF Fetch & Evidence Extraction (Checkpoint per paper)"]
    P2E --> P3["Stage 5: Evidence Graph Build & Validation"]
    P3 --> P4["Stage 6: Literature Synthesis & Candidate Gaps"]
    P4 --> P5["Stage 7: Per-Gap Counterevidence Search (Idempotent + Retry)"]
    P5 --> P6["Stage 8: Atomic Claim Verification"]
    P6 --> P7["Stage 9: 8-Dim Coverage & 7-Dim Gap Classification"]
    P7 --> P8G["Stage 10: Snapshot + Complete Draft Report + Quality Validation"]
    P8G --> FIN["Pause: `awaiting_final_approval` (User explicitly invokes existing `POST /reports/{id}/finalize`)"]
```

*(Phase 9 Evaluation stays **strictly isolated** in `Evaluation Lab` so production research workflows never contaminate comparative benchmarks.)*

## 2. Autonomous Mode vs. Guided Mode
* Both modes **MUST share the exact same underlying Phase 1–8 Python services (`SynthesisOrchestrator`, `CounterevidenceOrchestrator`, `ClaimVerificationOrchestrator`, `GapAssessmentOrchestrator`, `ReportOrchestrator`)**—zero duplicated scientific code.
* **Single Engine with Approval Policy:** Rather than maintaining two diverging engines, represent Guided Mode (`manual checkpoints after every stage or manual phase endpoints`) and Autonomous Draft Mode (`auto_draft`, pausing only on user-chosen Strategy review, unrecoverable budget exhaustion, or final `POST /reports/{id}/finalize`) cleanly through `approval_policy` on `WorkflowRun`. Prevent concurrent mutation conflicts via a per-`research_request_id` active workflow lock/guard (`HTTP 409` if a run is already `running`).

## 3. Proposed Database, Backend & API Additions *(Minimum Viable Option C)*

### A. Essential Prerequisite Bug Fixes (Before Automation)
1. Enable `PRAGMA journal_mode=WAL` + `PRAGMA foreign_keys=ON` on SQLAlchemy engine connect (`backend/app/services/persistence/database.py`).
2. Fix `EvidenceRepository.get_passages_by_paper` to scope by latest `ExtractionRun`/`EvidenceRecord` (prevent duplicate passages on retry).
3. Fix `CounterevidenceRepository` claim/query/evidence inserts to upsert/deduplicate cleanly by `(search_run_id, ...)` or natural keys.
4. Persist `RequestQuotaManager` RPM sliding window & per-experiment/per-workflow counters in SQLite rather than per-request RAM (`quota_manager.py`).
5. Add `db.refresh(...)` inside cancellation polling checks (`ReportOrchestrator.generate_complete_report`, `ExperimentRunner.run_experiment`, and new `WorkflowExecutor`).
6. Harden `document_routes.upload_paper_pdf` + `downloader.save_pdf`: stream-check 35 MB size & verify `b"%PDF-"` magic header **before** writing to disk, and enforce `os.path.commonpath` on `paper_id`.

### B. Proposed Additive Database Models (`[NOT IMPLEMENTED]` — `models/workflow.py`)
* **`workflow_runs`:** `id` (UUID PK), `research_request_id` (FK CASCADE), `mode` (`autonomous`|`guided`), `approval_policy`, `status` (`created`, `running`, `awaiting_human_review`, `paused_budget`, `paused_user`, `cancelling`, `cancelled`, `completed`, `failed`, `interrupted`), `current_stage`, `use_llm` (bool, default `False`), `budget_limits_json`, `budget_usage_json`, `error_summary`, `worker_lease_id`, `started_at`, `completed_at`, `created_at`, `updated_at`.
* **`workflow_steps`:** `id`, `workflow_run_id` (FK CASCADE), `stage_name`, `target_entity_type`, `target_entity_id`, `status`, `attempt_count`, `idempotency_key` (`UniqueConstraint`), `input_artifact_hash`, `output_artifact_ids_json`, `error_detail`, `started_at`, `completed_at`.
* **`workflow_events`:** `id`, `workflow_run_id`, `step_id`, `event_type`, `message`, `metadata_json`, `created_at` (append-only feed for live Activity Panel).

### C. Proposed REST Endpoints (`[NOT IMPLEMENTED]` — `routes/workflow_routes.py`)
* `POST /api/research-requests/{request_id}/workflows` (start run with `mode`, `approval_policy`, `use_llm`, budget caps; enforces single active run per request -> `409` on conflict)
* `GET /api/research-requests/{request_id}/workflows` & `GET /api/workflows/{run_id}` (status, discrete step counts, recent events — zero fabricated percentages!)
* `POST /api/workflows/{run_id}/pause` | `resume` | `cancel` | `retry-step` | `approve-checkpoint`

## 4. UI Modernization & Scientific Research Implications
* **UI Coordination:** Visual shell cleanups (`Rules-of-Hooks` modal fixes, contrast fixes, unified tokens, `My Research` routes) can start **immediately**, whereas adding the homepage *"Autonomous vs Guided"* toggle, live `Activity Panel`, Strategy approval pause card, and Pause/Cancel workflow controls should coordinate directly with `POST/GET /workflows`.
* **Hypothesis Integrity Preserved:** Existing Phase 7 non-compensatory gates, Phase 8 snapshot/validation rules, and Phase 9 benchmarks remain untouched—orchestration improves **operational efficiency metrics** (fewer mandatory clicks, completion/recovery rate, cost control) without altering classification accuracy or False Research-Gap Rate logic.
