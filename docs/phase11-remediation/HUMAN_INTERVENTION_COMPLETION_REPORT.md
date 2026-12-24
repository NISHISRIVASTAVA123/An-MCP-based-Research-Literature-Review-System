# Human Intervention Completion Report - Milestone 11R-C

## Phase 11R-H contract verification

The frontend regression renders all 13 typed forms. The backend contract matrix confirms edits through previews, checks checkpoint invalidation and applied audit rows, and reads back live domain rows. It complements the separate PDF and control-boundary tests.

| Intervention | Persisted assertion |
|---|---|
| `edit_strategy_queries` | New query text appears in the strategy query table. |
| `screening_override` | New verdict and original verdict both persisted; fixed a call to a nonexistent repository method. |
| `add_user_paper` | User-supplied title and `manual` corpus origin. |
| `upload_paper_pdf` | Parsed document and `full_text` evidence generation; rollback/retry and duplicate consumption verified separately. |
| `edit_extracted_evidence` | Exact existing passage marked `flagged_incorrect`. |
| `edit_candidate_gap` | Title and description both saved; file-backed duplicate confirmation and browser readback independently verified. |
| `override_counterevidence` | Exact assessment relevance saved as `not_relevant`. |
| `override_claim_verification` | Canonical revised outcome and original automated value; historical review row. |
| `reject_claim_relationship` | Rejection and restoration verified separately on the exact relationship. |
| `reclassify_gap_assessment` | Revised classification and preserved original classification in history. |
| `edit_report_section` | Precise section ID, edited markdown and section version. |
| `adjust_scope_or_criteria` | Inclusion criteria persisted. |
| `natural_language_instruction` | Deterministic year-range parse persisted both values. |

The common ownership, stale-token, resume and cross-project controls are exercised as integration tests. Browser tests cover chosen representative actions, rather than every payload permutation.

**Status:** FIXED AND VERIFIED (`DEF-11-03`, `DEF-11-04`, `DEF-11-05`, `DEF-11-11`)
**Verification:** `npm.cmd run test` (`24 passed` across 6 test files including `src/tests/milestone11r_c_hitl_forms.test.tsx`) + `tsc && vite build` (`0` errors).

---

## 1. DEF-11-03 — Typed Researcher-Friendly HITL Forms for All 13 Interventions

- Created `frontend/src/components/workflow/forms/InterventionForms.tsx` providing dedicated, schema-aligned, accessible typed form controls for all 13 `SUPPORTED_INTERVENTIONS`:
  - `edit_strategy_queries`, `screening_override`, `add_user_paper`, `upload_paper_pdf`, `edit_extracted_evidence`, `edit_candidate_gap`, `override_counterevidence`, `override_claim_verification`, `reject_claim_relationship`, `reclassify_gap_assessment`, `edit_report_section`, `adjust_scope_or_criteria`, and `natural_language_instruction`.
- Added client-side pre-validation (`validateTypedInterventionForm`) and retained an optional collapsed JSON inspector `<details>` for advanced inspection synchronized with the typed inputs.
- Refactored `frontend/src/components/workflow/HumanInterventionModal.tsx` around a formal interaction state machine (`editing`, `requesting_pause`, `waiting_for_safe_boundary`, `previewing`, `preview_ready`, `applying`, `applied`, `conflict`, `failed`), cooperative safe-pause polling, explicit preview invalidation on edit, and separate `Discard Draft` (`auto_resume=false`) vs `Discard & Resume` (`auto_resume=true`) controls.

## 2. DEF-11-04 — Active-Workflow PDF Upload & Staging

- Added `stageWorkflowPdfUpload(runId, paperId, file)` in `frontend/src/services/api.ts` targeting `POST /api/workflows/{run_id}/interventions/stage-pdf`.
- Updated both `LiteratureWorkspacePage.tsx` (Documents tab) and `PaperDetailPage.tsx` so uploading a PDF during an active workflow opens `HumanInterventionModal` (`upload_paper_pdf`), stages the real selected `File` (`initialFileToStage`), verifies its SHA-256 checksum preview, and applies safely on confirmation.

## 3. DEF-11-05 & DEF-11-11 — Full Backend-Frontend Payload Alignment

- Fixed payload key mismatches across UI triggers (`GapDetailPage.tsx` `relevance_classification` for counterevidence overrides and canonical `title`/`description` for candidate gap edits) and normalized legacy aliases inside `defaultPayloadForType`.
- Added bidirectional `reject` / `restore` controls in the `reject_claim_relationship` form and exact `report_id` + `section_id` binding for `edit_report_section`.
