# Scientific Workspaces: Literature, Evidence, Gaps & Reporting

## 1. Literature & Paper Detail ([LiteratureWorkspacePage.tsx](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/pages/LiteratureWorkspacePage.tsx), [PaperDetailPage.tsx](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/pages/PaperDetailPage.tsx))
- Uses single-request bulk `getRequestEvidenceLibrary(projectId)` alongside paginated `listPapers` instead of per-paper polling loops.
- Displays corpus provenance honestly: `Core Retrieval` (`initial_search`), `Counterevidence` (`counterevidence`), and `User Added` (`manual`), plus `Out of Timeframe` scope badges (`in_timeframe === false`).
- Screening overrides and query edits check `isWorkflowLockActive(workflow)` (`queued | running | cancelling | paused | paused_budget_limit | waiting_for_approval | waiting_for_human_input | interrupted_by_restart`) and route through `HumanInterventionModal` when owned.

## 2. Evidence Library, Knowledge Graph & Claims ([EvidenceWorkspacePage.tsx](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/pages/EvidenceWorkspacePage.tsx))
- `EvidenceLevelBadge` distinguishes all backend evidence hierarchy levels (`Full-text verified`, `Full-text (unverified)`, `Abstract-level`, `Model inference`, `Metadata-only`).
- `ExecutionSourceBadge` separates `AI assisted (live)`, `AI assisted (live · normalized)`, `AI assisted (cached)`, `Deterministic fallback`, and `Deterministic rules`.
- Graph viewer renders layered non-overlapping SVG coordinates (`ZoomIn`, `ZoomOut`, fit-to-view), node-type filtering, provenance drawer on click, and an accessible `Table` toggle.

## 3. Research Gaps & Counterevidence ([ResearchGapsWorkspacePage.tsx](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/pages/ResearchGapsWorkspacePage.tsx), [GapDetailPage.tsx](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/pages/GapDetailPage.tsx))
- Preserves all 6 Phase 7 classifications and displays non-compensatory `decision_rule_trace` gates.
- Renders 8-dimension literature coverage audits honestly: dimensions with `dimension_score === null` or `not_assessable` render `N/A` rather than `0%`.
- `GapDetailPage` surfaces triggered gate trace, weighted dimension percentages, counterevidence queries (`query_type`, `results_count`, `execution_status`), and human override triggers.

## 4. Academic Manuscript & Exports ([ReportWorkspacePage.tsx](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/pages/ReportWorkspacePage.tsx))
- Safe inline Markdown renderer (`**bold**`, `*italic*`, `` `code` ``) without raw HTML injection or exposed asterisks.
- Explicit draft vs finalized status locks: finalized versions lock section edits/citation mutations while preserving all 7 export formats (`pdf`, `docx`, `markdown`, `html`, `audit_pdf`, `audit_markdown`, `audit_json`).
- Workflow-aware finalization calls `finalizeWorkflowReport(workflow.id, report.id)` when owned by a workflow run, and `finalizeResearchReport(report.id)` on manual projects.
