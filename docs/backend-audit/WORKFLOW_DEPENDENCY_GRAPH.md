# Workflow Dependency Graph (Scientific Operations & Gates)

## Hard vs. Soft Dependencies Across Phases 1–9 (`VERIFIED IN SOURCE`)

| Operation | Hard Required Upstream Artifacts (Backend Enforced) | Soft / Conditional Dependencies | Output Artifacts |
|---|---|---|---|
| **1. Strategy** | `ResearchRequest` (`404` if missing) | None | `SearchStrategy`, `StrategyQuery[]` |
| **2. Search** | Enabled `StrategyQuery` rows (`400` if no strategy) | Polite email / S2 API key optional | `SearchExecution`, canonical `Paper`, `PaperSource` |
| **3. Screening** | `ResearchRequest` + `Paper` rows | Strategy keywords optional | `ScreeningRun`, `ScreeningDecision[]` |
| **4. PDF Fetch / Upload** | `Paper` row (`404` if missing); optional Screening `"included"` *(UI convention, backend allows any `Paper.id`)* | Open-access URL / arXiv ID | `FulltextDocument`, `.pdf` on disk |
| **5. Evidence Extract** | `Paper` row; `FulltextDocument` (**optional** — degrades to `abstract_only` mode at `extraction_service.py:45`) | Groq/OpenAI key optional (`LLMEvidenceExtractor` falls back to rules) | `ExtractionRun`, `EvidenceRecord`, `EvidencePassage[]` |
| **6. Evidence Graph** | **HARD:** Prior `ScreeningRun` (`graph_builder.py:60-64` raises `400` if none) | Excludes `counterevidence` & `excluded` papers; consumes all `EvidenceRecord`s | `GraphNode`, `GraphEdge`, `EntityAlias`, `GraphBuildRun`, `GraphValidationRecord` |
| **7. Synthesis** | **HARD:** `eligible_papers` (`>=1` non-excluded paper, `synthesis_orchestrator.py:49-50`); **Requires Graph nodes/evidence practically** for meaningful claims/limitations | Runs on 1 paper (`Single-study observation` disclosure) | `SynthesisRun`, `LiteratureTheme`, `LiteraturePattern`, `CandidateResearchGap` |
| **8. Counterevidence** | **HARD:** Target `CandidateResearchGap` exists (`counterevidence_orchestrator.py:51`) | Queries 4 external APIs (`15s` timeout); tolerates provider failures cleanly | `CounterevidenceSearchRun`, claims, queries, publications, assessments, profile |
| **9. Claim Verif.** | **HARD:** `>=1` `CandidateResearchGap` (`claim_verifier.py:74-75`) | Reads Phase 5 `CounterevidenceClaim`s if present, else Phase 4 gaps; optional `use_llm` | `ClaimVerificationRun`, `ResearchClaim`, relationships, contradictions, assessments, report |
| **10. Coverage & Gap Assessment** | **HARD:** `ResearchRequest` + `>=1` `CandidateResearchGap` (`ranking_and_direction_service.py:60-75`) | Missing Phase 2/5/6 outputs -> Coverage marks `not_assessable` & Gates **cap/block** `strong_research_opportunity`! | `LiteratureCoverageAssessment`, `ResearchGapAssessment`, `ResidualResearchGap`, `ResearchOpportunityRanking`, `ResearchDirectionRecommendation` |
| **11. Report Draft & Finalize** | Draft accepts any `ResearchRequest` (disclosing gaps cleanly via Readiness engine). **Finalization HARD Gate:** zero `critical_failures` & `not is_stale` | Uses Snapshot across Phases 1–7; optional outline approval; optional `use_llm` polish | `ReportDataSnapshot`, `ResearchReport`, `ReportSection[]`, `ReportExport[]` |

## Concurrency & Parallelizability Structure
* **Safe to Parallelize (with thread-safe DB sessions / WAL mode):**
  * **Academic DB Queries** (already `asyncio.gather` in Phase 1; Phase 5 `CounterevidenceOrchestrator` is currently sequential `sleep(0.15)` and can be bounded-parallelized carefully).
  * **Per-Paper Operations (Phase 2):** Full-text PDF downloads & PDF parsing & rule-based/rate-limited evidence extraction across different `paper_id`s are naturally data-parallel (must avoid concurrent writes to SQLite without a writer lock/queue!).
  * **Per-Gap Operations (Phases 5, 6, 7):** Processing independent `candidate_gap_id`s (keeping rate-limit / quota semaphores for external DBs and LLMs).
  * **Report Section AST Building (Phase 8):** Independent per section *after* immutable snapshot creation, though deterministic generation already takes ~`0.1–2s` sequentially.
* **Strictly Sequential:** Request -> Strategy -> Search -> Screening (gate) -> Graph Build -> Synthesis -> Gap Assessment -> Report Snapshot -> Report Finalize.

```mermaid
flowchart LR
    R["ResearchRequest"] --> S["SearchStrategy"]
    S --> SRCH["Search (Parallel 4 Providers)"]
    SRCH --> SCR["ScreeningRun (Filter Gate)"]
    SCR -->|"Per-Paper Parallelizable"| PDF["PDF Fetch & Parse"]
    PDF -->|"Per-Paper Parallelizable"| EXT["Evidence Extraction"]
    SCR -->|"HARD GATE"| GRB["Graph Build + Validation"]
    EXT -->|"Upserts Nodes/Edges"| GRB
    GRB --> SYN["Synthesis -> Candidate Gaps"]
    SYN -->|"Per-Gap Parallelizable"| CE["Counterevidence Search"]
    GRB & SYN -->|"Per-Gap Claims"| VER["Claim Verification"]
    CE -.->|"Optional Contradictions & CE Evidence"| VER
    SRCH & SCR & GRB & SYN & CE & VER --> COV["Coverage (8-dim) & Gap Assessment (7-dim Gates)"]
    COV --> SNAP["Canonical Snapshot + Report Draft"]
    SNAP --> VAL{"Validation Gate: 0 Criticals & Not Stale?"}
    VAL -->|"Yes + User/Policy Approval"| FIN["Finalized Report -> PDF/DOCX/MD/HTML"]
    VAL -->|"No"| FIX["Preliminary / Needs Review Disclosures"]
```
