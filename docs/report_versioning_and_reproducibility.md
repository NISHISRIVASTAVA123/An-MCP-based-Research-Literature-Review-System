# Report Versioning & Reproducibility Specification (Phase 8)

Implemented across [`report.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/models/report.py), [`report_repository.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/persistence/report_repository.py), and [`report_orchestrator.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/reporting/report_orchestrator.py).

## 1. Report-Level Version History (`research_reports`)
- Every new report created for a `ResearchRequest` receives monotonically increasing `report_version` (`1, 2, ...`).
- Earlier reports retain `report_version`, `configuration_snapshot`, `source_snapshot` (corpus count, gap counts, latest upstream timestamp, missing-phase warnings), `status`, `ReportSection` snapshots, `ReportCitation` entries, and `ReportValidationResult` rows while `is_current` shifts cleanly to the newest version.

## 2. Section-Level Revisions (`report_section_versions`)
Every generation, manual edit, or targeted section regeneration appends an immutable `ReportSectionVersion` distinguishing `origin`:
- `system_generated`: Initial AST synthesis.
- `user_edited`: Researcher-submitted prose revision (`edited_by`, `edit_reason`).
- `regenerated`: Single-section regeneration (`POST /api/reports/{id}/sections/{section_key}/regenerate`) preserving prior system and user-edited versions cleanly and re-running citation/grounding validation without touching other sections.

## 3. Upstream Staleness Detection (`check_and_mark_staleness`)
Whenever reports are listed or inspected, `ReportOrchestrator.check_and_mark_staleness()` compares `report.created_at` against the newest timestamp across Phases 1–7 (`Paper.created_at`, `FulltextDocument.retrieved_at`, `CounterevidenceAssessment.updated_at`, `ClaimVerificationAssessment.updated_at`, `ResearchGapAssessment.updated_at`).
- If newer upstream data arrived, the existing report is **never silently overwritten**—instead `is_stale = True`, `stale_reason` is populated, and `finalize_report()` rejects finalization until a new report version or validated refresh is created.
