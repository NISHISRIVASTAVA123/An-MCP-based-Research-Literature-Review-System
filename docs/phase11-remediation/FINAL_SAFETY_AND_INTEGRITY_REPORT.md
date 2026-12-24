# Phase 11R-G safety and scientific integrity

Reference source: `205a28b741e5a50ba3625356f8497ce8c0a7e7c1` with the uncommitted closure patch. See [initial baseline](FINAL_CLOSURE_BASELINE.md) and [backend regression](BACKEND_REGRESSION_REPORT.md) for command-level evidence.

## Intervention serialization and recovery (R-01, R-04)

On the baseline, independent SQLite sessions both returned `applied` with a shared preview and with different previews of the same version. Failures after the domain write, after invalidation and after checkpoint updates left the new gap text persisted without a complete audit. The reproduction run was **5 failed, 1 passed** (4 deselected), in **4.64 s**.

`backend/app/services/persistence/project_mutation.py` locks the persisted project before reading mutable state. Reused repositories flush through one joined transaction without committing it early. The edit, lineage invalidation, dependent staleness, checkpoint supersession and audit commit together. The preview includes the latest applied intervention revision, so even an edit whose resulting values are unchanged consumes the old confirmation context. Resume and ownership transfer use the same control boundary. Rejected preview conflicts retain their audit without changing scientific state.

The file-backed regression tests cover simultaneous confirmations, simultaneous resume/transfer, failure at four persistence boundaries, and retry. The HTTP failure test shows a successfully committed intervention remains visible when auto-resume fails before dispatch; a subsequent resume reads the durable state. The scoped first verification after the concurrency/atomicity correction passed **10 tests in 10.56 s**.

## Worker fencing

Phase 10 stage status checks did not fence commits from the independent MCP session. `stage_fence.py` now checks the persisted unexpired owner and exact stage attempt in the SQL transaction making a scientific commit. Both the in-process worker path and real MCP transport pass the attempt. A delayed real strategy-generation stage cannot save a strategy after its worker lease is transferred; the replacement worker can persist it. Cooperative pause remains checked separately. Real stdio discovery and tool invocation remain in the backend suite.

## Exact report approval (R-02)

Final approval requires the current report ID from the completed generation stage, the current scientific source snapshot, an explicit version and reviewed-manuscript hash from the report read API, an unleased waiting boundary, and successful validation with acknowledged warnings. The former upstream snapshot digest was based on scientific IDs/counts and did not identify edits to manuscript text. The new approval digest includes the source snapshot, manuscript metadata, section versions, and rendered text. The UI uses this server-supplied digest and invalidates stale confirmation on refresh.

Tests cover generic-gate bypass, missing and mismatched confirmation, content edits after review, foreign and superseded reports, missing generation identity, stale upstream state, live lease, critical validation, cancelled workflow, a simulated failure after report persistence, an older partially completed finalization, simultaneous requests, repeat approval and immutable final content. The final checkpoint records the exact report/version and reviewed/source hashes. Browser E2E passed the real workflow-specific finalization request and verified the digest and report version sent over HTTP.

## PDF integrity and provenance (R-03)

The original browser fixture was header-valid but structurally incomplete. The new synthetic PyMuPDF fixture contains `Methods` and `Results` with a unique Juniper cohort passage. The backend checks structure, ownership, expiry, size and byte hash. Permanent PDF paths include the content digest, so newer uploads cannot overwrite a historical document. A retained staged copy permits retry after rollback; the applied intervention audit prevents duplicate consumption. Bounded staging cleanup removes expired entries only when they are not referenced by document storage.

The tests verify successful parsing, persisted ID/hash, creation of a new `full_text` extraction, exact page-1 passage, and preserved `abstract_only` historic records with no page attribution. Negative cases cover invalid, empty, oversized, structurally unreadable, foreign, wrong-paper, expired, modified and duplicate uploads. A storage/database failure rolls back without consuming the staged copy. The scoped PDF/worker/REST rerun passed **12 tests in 16.93 s**. Browser E2E verified the real staged checksum, document status and new current page-level evidence.

## Additional defects found during validation

- **HITL-01:** the screening override called a nonexistent repository method; it now uses the existing human override path and retains the original decision. Legacy `refuted` and `contested` inputs are normalized to the established scientific verdicts `contradicted` and `conflicting_evidence`.
- **REPORT-01:** a superseded historical gap could enter a current report's canonical scientific set and raise a stale-assessment blocker after valid Stage 7 recomputation. The snapshot now keeps historical duplicates as aliases without treating unmatched superseded candidates as current science. This does not relax the stale-assessment gate.
- **UI-01:** report quality scores were treated as unit ratios, displaying `100` as `10000%`. The UI now formats the existing zero-to-hundred scale; backend formulas are unchanged.

## Limits

Lease fencing prevents stale commits, not work already done under a valid lease before it expires. PDF files are written under immutable content-addressed names before database publication; an interruption can leave an unreferenced file, but it cannot publish a duplicate document or overwrite prior evidence. SQLite was verified locally; no separate production database engine was tested. Offline engineering verification does not test the research hypothesis or replace a newly authorized live smoke run.
