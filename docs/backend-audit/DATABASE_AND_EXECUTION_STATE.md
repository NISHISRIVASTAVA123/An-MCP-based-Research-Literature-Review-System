# Database, Execution State & Lineage Architecture (`65` Verified Tables)

Inspected from `backend/app/models/*.py`, `backend/app/services/persistence/database.py`, and direct read-only inspection of `literature_review.db` (`VERIFIED IN SOURCE & DATABASE`).

## 1. Engine & PRAGMA Reality (`database.py:11-62` & `literature_review.db`)
* **SQLite Version:** `3.50.4` (`SQLALCHEMY 2.1.8`).
* **Engine Args:** `connect_args={"check_same_thread": False}` only.
* **Observed Runtime PRAGMAs:**
  * `PRAGMA journal_mode = 'delete'` (**NOT `WAL`!** Concurrent readers + background writers risk `database is locked` contention).
  * `PRAGMA foreign_keys = 0` (**OFF!** SQLite does not enforce `ON DELETE CASCADE` on raw SQL deletes; cascades depend exclusively on SQLAlchemy ORM session deletes).
  * `PRAGMA busy_timeout = 5000` (5 seconds).
* **Schema & Migrations:** **65 ORM tables** (`Base.metadata.tables`) match **65 physical SQLite tables** 1-to-1. Zero Alembic config exists; `init_db()` runs `Base.metadata.create_all(engine)` + `_apply_additive_migrations()` (`14` hardcoded `ALTER TABLE ADD COLUMN` entries).
* **Unique Constraints:** **ONLY 3** `UniqueConstraint`s (`uq_graph_nodes_request_entity_key`, `uq_graph_edges_request_edge_key`, `uq_entity_alias_raw_type` in `graph.py`), plus single `unique=True` FK `search_strategies.request_id`. **Zero unique constraints exist on `ExperimentRun`, `LiveLLMPrediction`, `ScreeningDecision`, `Paper`, or run numbers!**
* **Missing Execution Tables:** **ZERO** `workflow_runs`, `workflow_steps`, `jobs`, `tasks`, `checkpoints`, `events`, `retry_logs`, or `worker_leases` tables exist for Phases 1–8.

## 2. Complete 65-Table Inventory by Phase

| Phase | Domain File | Tables (`65` Total) | Key Status / Version / Timestamp Fields & Cascade Behavior |
|---|---|---|---|
| **P1** | `research_request.py`, `search_strategy.py`, `search_execution.py`, `paper.py` | `research_requests`, `research_questions`, `search_strategies` (`unique(request_id)`), `strategy_queries`, `search_executions`, `papers`, `paper_sources` **(7)** | `SearchExecution.status` (`completed`/`partial_failure`/`failed`, `executed_at`). Cascade delete from `research_requests`. |
| **P2** | `screening.py`, `document.py`, `evidence.py` | `screening_runs`, `screening_decisions`, `fulltext_documents`, `extraction_runs`, `evidence_records`, `evidence_passages` **(6)** | `ScreeningDecision.stage`; `FulltextDocument.extraction_status`; `ExtractionRun.status`; `EvidencePassage.verification_status`. |
| **P3** | `graph.py` | `graph_nodes` (`UQ`), `graph_edges` (`UQ`), `entity_aliases` (`UQ`), `graph_build_runs`, `graph_validation_records` **(5)** | `GraphBuildRun.status`; `GraphValidationRecord.integrity_status`. Idempotent upserts on entity/edge keys. |
| **P4** | `synthesis.py` | `synthesis_runs`, `literature_themes`, `literature_patterns`, `candidate_research_gaps`, `gap_evidence_links`, `human_review_records` **(6)** | `SynthesisRun.status`, `is_current`; `CandidateResearchGap.generation_status`, `human_review_status`, `is_current`. |
| **P5** | `counterevidence.py` | `counterevidence_search_runs`, `counterevidence_claims`, `counterevidence_search_queries`, `counterevidence_publications`, `counterevidence_assessments`, `counterevidence_evidence_items`, `counterevidence_profiles` **(7)** | `CounterevidenceSearchRun.status`; `CounterevidenceSearchQuery.execution_status`; `verification_status` / `human_review_status`. **No unique constraints on claims/queries/evidence.** |
| **P6** | `claim_verification.py` | `claim_verification_runs`, `research_claims`, `claim_evidence_relationships`, `claim_verification_assessments`, `evidence_contradictions`, `claim_verification_reviews`, `claim_verification_reports` **(7)** | `ClaimVerificationRun.status`; `ClaimVerificationAssessment.is_current`; `ClaimEvidenceRelationship.is_rejected_by_reviewer`. |
| **P7** | `gap_assessment.py` | `literature_coverage_assessments`, `coverage_dimensions`, `research_gap_assessments`, `gap_assessment_dimensions`, `residual_research_gaps`, `research_opportunity_rankings`, `research_direction_recommendations`, `gap_assessment_reviews` **(8)** | `is_current`, `is_stale`, `stale_reason`, `assessment_status` (`completed`/`outdated_reassessment_recommended`/`under_review`), `eligibility_status`, `coverage_status`. |
| **P8** | `report.py` | `research_reports`, `report_outlines`, `report_sections`, `report_section_versions`, `report_claims`, `report_citations`, `report_validation_results`, `report_reviews`, `report_exports`, `report_data_snapshots` **(10)** | `ResearchReport.status` (`draft`, `outline_*`, `generating_sections`, `partially_generated`, `validating`, `validated`, `needs_review`, `finalized`, `failed`, `cancelled`), `generation_stage`, `is_stale`, `is_current`, `report_version`, `snapshot_id`. |
| **P9** | `evaluation.py` | `benchmark_datasets`, `benchmark_annotations`, `experiments`, `experiment_runs`, `evaluation_results`, `human_evaluation_records`, `phase9_comparison_reports`, `live_llm_predictions`, `llm_response_cache` **(9)** | `Experiment.status` (`created`, `running`, `completed`, `failed`, `cancelled`, `paused_quota_limit`), `LiveLLMPrediction.status`, `LLMResponseCache.cache_key` PK. |

## 3. State Machine & Lineage Assessment
* **No centralized state machine:** Status columns are unvalidated `String(...)` columns using divergent vocabularies (`partial_failure` vs `partially_completed` vs `partially_generated`).
* **Pull-based Lineage Only:** Only Phases 7 and 8 implement lazy `check_and_mark_staleness()` on `GET` / `finalize` calls. Phases 3–6 do **not** detect upstream mutations in Phases 1–2 (e.g., overriding a screened paper to `excluded` does not invalidate an existing `GraphBuildRun` or deactivate `GraphNode`s).
* **Existing records ARE sufficient** to reconstruct which phase artifacts exist for a `ResearchRequest` via run tables, **but NOT** sufficient for resumable step execution across transient errors (missing `workflow_runs`, `workflow_steps`, retry counts, worker leases, and active cancellation signals).

```mermaid
erDiagram
    research_requests ||--o| search_strategies : has
    research_requests ||--o{ search_executions : runs
    research_requests ||--o{ papers : contains
    research_requests ||--o{ screening_runs : screens
    papers ||--o{ fulltext_documents : fetches
    papers ||--o{ extraction_runs : extracts
    research_requests ||--o{ graph_nodes : builds
    research_requests ||--o{ synthesis_runs : synthesizes
    synthesis_runs ||--o{ candidate_research_gaps : proposes
    candidate_research_gaps ||--o{ counterevidence_search_runs : challenges
    candidate_research_gaps ||--o{ research_claims : decomposes
    research_claims ||--o{ claim_verification_assessments : verifies
    candidate_research_gaps ||--o{ research_gap_assessments : classifies
    research_requests ||--o{ research_reports : compiles
    research_reports ||--o| report_data_snapshots : freezes
```
