# API Contract Corrections — Milestones 11R-A through 11R-D

This document summarizes the backend and frontend API contract alignment corrections implemented during remediation.

| Area | Endpoint / Helper | Prior Defect | Corrected Contract |
|---|---|---|---|
| PDF Staging (`DEF-11-04`, `DEF-11-09`) | `POST /api/workflows/{run_id}/interventions/stage-pdf` | No workflow-scoped upload staging existed | Multipart PDF staging returning `staged_upload_id`, `sha256`, `file_size_bytes`, `expires_at` validated against cross-project & `%PDF-` rules |
| Intervention Apply (`DEF-11-07`, `DEF-11-08`) | `POST /api/workflows/{run_id}/interventions` | Omitted tokens allowed; running state not fenced from in-flight stages | Requires non-empty `expected_version_token`; enforces `409 Conflict` on active/pausing boundaries and `403 Forbidden` on cross-project refs |
| Final Report Approval (`DEF-11-10`) | `POST /api/workflows/{run_id}/reports/{report_id}/finalize` | `approve_checkpoint` could bypass report finalization on `final_approval_gate` | Single authoritative finalization endpoint supporting `expected_report_version`, `expected_snapshot_hash`, and `acknowledged_warnings`; generic checkpoint bypass blocked |
| Corpus Summary (`DEF-11-12`) | `GET /api/research-requests/{request_id}/summary-metrics` | Overview fetched capped `listPapers(page_size=100)` | Authoritative SQL aggregate endpoint returning unfiltered corpus/screening/document/evidence/graph/gap/claim counts |
| Corpus Filters (`DEF-11-13`) | `GET /api/research-requests/{request_id}/papers` | Post-pagination UI filtering missed items beyond page 1 | Pre-pagination SQL filters (`paper_origin`, `screening_decision`, `extraction_status`, `publication_year`) with distinct ID counting |
| Counterevidence & Gap Edits (`DEF-11-05`) | `InterventionManager` + `GapDetailPage` | Sent `override_relevance` / `revised_title` keys inconsistent with typed forms | Canonical `relevance_classification` and `title`/`description` payloads with defensive backend alias normalization |
| Outline Generation (`ReportWorkspacePage`) | `POST /api/reports/{report_id}/outline/generate` & `PUT /api/reports/{report_id}/outline` | Exposed in backend, omitted in frontend | Exposed `generateReportOutline` & `updateReportOutline` in `frontend/src/services/api.ts` |
