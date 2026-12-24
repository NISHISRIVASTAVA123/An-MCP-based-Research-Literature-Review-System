# Report Finalization & Feature Restoration Verification

**Final closure update:** dedicated final approval now requires both the read report version and the exact `reviewed_snapshot_hash`, exact generation-stage artifact identity, current scientific data, validation, warning acknowledgments and an unleased waiting boundary. Checkpoint, report and workflow completion are committed together. Generic approve/resume cannot finalize the workflow. Next-release report rejection supersedes the rejected gate and invalidates the manuscript before regeneration; historical manuscripts remain immutable. The final Chromium suite passed both workflow-owned and standalone report flows.

**Status:** FIXED AND VERIFIED (`DEF-11-10` + Report Workspace Parity)

## Summary of Restored Capabilities (`ReportWorkspacePage.tsx`)

1. **Configurable Draft Creation:** Restored `ReportScope` (7 scopes) and `ReportDepth` (concise, standard, detailed, comprehensive) selectors prior to draft generation.
2. **Outline Review & Approval Tab:** Added interactive `Outline` tab displaying per-section evidence availability (`complete`, `partial`, `missing_upstream_data`), mandatory locks, optional section inclusion toggles, outline regeneration (`generateReportOutline`), and explicit approval (`updateReportOutline`).
3. **GFM Table Rendering:** Upgraded `SafeMarkdownBlock` to parse GitHub-Flavored Markdown tables cleanly into accessible HTML tables (`<table>`, `<thead>`, `<tbody>`) alongside bold, italic, and inline code without `dangerouslySetInnerHTML`.
4. **Claim-Level Provenance Drawer/Expander:** Added per-section `"Claim Provenance (N)"` expansion displaying `ReportClaim` support/verification status, confidence score (`formatUnitRatioAsPercent`), and verbatim `source_locations` (paper title, year, page number, and quoted passage).
5. **Single-Section Regeneration & Revision History:** Restored `regenerateReportSection(report.id, section_key)` and per-section `versions` revision history log in the Edit tab.
6. **Authoritative Finalization & Warning Acknowledgment:** Passed `expected_report_version` and `acknowledged_warnings` to `POST /api/workflows/{run_id}/reports/{report_id}/finalize` (and `POST /api/reports/{report_id}/finalize`), ensuring `final_approval_gate` cannot bypass validation or immutability rules.
