# Scientific Provenance Recheck, Raw Artifact Audit & Phase 9 Version Preservation

## 1. Passage-Level Evidence Provenance Recheck (`DEF-10-06` & `DEF-10-13`)

**Vulnerability Identified During Recheck:**  
In `backend/app/services/verification/graph_traversal_service.py`, `HOP 1A` (`GapEvidenceLink`), `HOP 1B` (`CounterevidenceEvidence`), and `HOP 2` (Phase 3 graph traversal) resolved full-text status via paper-level `_get_fulltext_doc(paper.id)` instead of each `EvidencePassage`'s own `ExtractionRun`. In addition, `HOP 1A`/`HOP 2` did not filter out `verification_status == "flagged_incorrect"` or superseded `EvidenceRecord.is_current == False` records. As a result, a historical `abstract_only` (`user_verified`) passage could inherit a later uploaded `FulltextDocument` and become `level_1_fulltext_verified`.

**Fix Applied & Verified (`test_passage_level_provenance_isolation_after_later_fulltext_upload`):**
1. Added `_resolve_passage_provenance` returning `(ev_record, ev_run, passage_ft_doc, is_active_valid)`, strictly requiring `ev_run.source_scope == "full_text"` and non-null valid `ev_run.document_id` (`extraction_status in ("success", "partial")`).
2. Applied defense-in-depth inside `_determine_evidence_level` so even direct callers passing a paper's later `ft_doc` cannot promote an `abstract_only` or `metadata_only` passage run.
3. Filtered out `flagged_incorrect` passages and superseded `EvidenceRecord.is_current == False` records across `HOP 1A`, `HOP 1B`, and `HOP 2`.
4. Regression check proved:
   - Historical `abstract_only` + `user_verified` passage remained `level_3_abstract_supported` (`source_document_id=None`, `has_fulltext_doc=False`) after a PDF was later uploaded.
   - `flagged_incorrect` and `is_current=False` superseded passages were excluded from candidates.
   - Valid `full_text` passage resolved `level_1_fulltext_verified` anchored to the new `ExtractionRun` and exact `FulltextDocument.id`.

---

## 2. Raw Scientific Output & Artifact Inspection (Closure Section 8)

Inspected actual outputs persisted under `test-artifacts/phase10/`:
- **Workflow & MCP Traces (`sample_run_events.json`, `sample_mcp_traces.json`):** `11/11` L1 scientific stages executed over real `mcp_stdio` (`workflow_plan_strategy` `4,483.35 ms` .. `workflow_generate_report` `4,883.8 ms`; `workflow_retrieve_counterevidence` `78,487.81 ms`), matching chronological event sequences cleanly.
- **Lineage & Budget (`sample_lineage.json`, `sample_budget_ledger.json`):** Track C (`ef9e4cd9...`) recorded `used_llm_calls=0`, `used_provider_queries=2`, `active_reservations_count=0`; Track D bounded (`68dd0cb9...`) recorded `used_llm_calls=2/2`, `used_llm_tokens=2,475/9,000`, `active_reservations_count=0`.
- **Report Claims, Gates & Provenance (`Autonomous_Literature_Review_Research_v1_APA.audit.json` & `.md`):**
  - Canonical counts trace accurately from Phase 1 (`15` unique corpus papers, `10` included, `5` needs review, `9/15` PDFs parsed, `107` passages) through Phase 5 (`55` isolated counterevidence papers, `10/27` CE queries) -> Phase 6 (`12/12` claims: `11` partially supported, `1` qualified, `0` ungrounded supported claims) -> Phase 7 (`High Coverage 81.0/100`, `confidence=0.64 Moderate`, `3/3` gaps: `1` Promising + `2` Partially Addressed, non-compensatory gates preserved).
  - Observed non-critical synthesis/rendering limitations recorded honestly: in that L1 run, `Section 4.1` Research Question answers (RQ1–RQ3) repeated identical top retrieved abstract snippets across the three RQs, and canonical gap #3 carried an uppercase prefix from source text (`"Future Research Gap: FUTURE RESEARCH OPPORTUNITIES Though lots of studies are done and new"`). Citation keys, reference DOIs/URLs (`[Incomplete metadata: doi]` explicitly flagged on Chung et al., 2024), and denominator boundaries (`10/10 included`, `N=15 initial`, `55 CE`) were consistently maintained.

---

## 3. Phase 9 Preservation, Reproducibility & MCP Overhead Separation (Sections 9–10)

### Phase 9 Historical Preservation & Post-Fix Reproducibility
- Historical Phase 9 benchmark outputs (`phase9_and_crossdomain_live_results.json`: `4` domains / `8` gaps x `8` configs -> `full_framework` Gap Acc `0.7917`, FGR `0.0` vs baselines FGR `1.0`) and frozen datasets remain completely untouched.
- Post-closure isolated deterministic benchmark (`closure_bench_and_mcp_overhead.json`, `ds-cs-ai-graphs`):
  - `full_framework`: Gap Acc `0.6667`, FGR `0.0`, Claim Verif Acc `1.0`, Evidence Grounding `1.0`, Duration `518.46 ms`
  - `ablation_no_counterevidence`: Gap Acc `0.3333`, FGR `1.0`, Duration `482.65 ms`
  - `baseline_d_summary`: Gap Acc `0.3333`, FGR `1.0`, Evidence Grounding `0.25`, Duration `238.85 ms`
- **Explicit Preliminary Scope Label:** The live Healthcare comparison (`phase9_multigap_live_comparison`, `N=2` gaps, `full_framework` FGR `0.0` vs `live_llm_single_pass` / `live_llm_structured` FGR `1.0`) is strictly labeled **preliminary (`N=2` benchmark instances)** and no broad statistical superiority claim is made from this bounded pilot.

### MCP Cold vs. Warm vs. Direct Latency Measurements (`0` LLM Calls)
Measured deterministically in `test_phase10_closure_verification.py` against real SQLite (`get_graph_statistics`, recorded in `closure_bench_and_mcp_overhead.json`):

| Measurement Mode | Sample Size | Mean (ms) | Median (ms) | Observed Role in Timing |
|---|---|---|---|---|
| **Cold OS `stdio` Subprocess + Init + Call** | `n=3` | **3,036.95** | **3,040.32** | Process spawn + Python import (`~2.5s` cold startup overhead) |
| **Warm `stdio` Session Establish Only** | `n=1` | **2,526.06** | `2,526.06` | One-time `stdio_client` + `session.initialize()` |
| **Warm `stdio` Per-Call (Session Reused)** | `n=5` | **30.91** | **2.26** | Sub-`3ms` steady-state JSON-RPC round-trip (`[144.82, 3.16, 2.26, 2.04, 2.25]`) |
| **Warm `memory` JSON-RPC Per-Call** | `n=5` | **9.23** | **3.19** | In-process AnyIO stream MCP framing |
| **Direct Python Service Call (`tool_get_graph_statistics`)** | `n=5` | **1.49** | **0.79** | Baseline SQLAlchemy query without MCP transport framing |
