# Research Report Generation Architecture (Phase 8)

## 1. End-to-End Execution Pipeline
```text
ResearchRequest (Phases 1–7 Stored Outputs)
   │
   ▼
[1] ResearchContextService.prepare_context()        ──> Audits prerequisites, separates included vs excluded papers
   │
   ▼
[2] ReportOutlineService.build_outline()            ──> Maps 7 scopes & 17 sections to upstream data availability
   │
   ▼
[3] AcademicWritingAgent.generate_section()         ──> Emits AST content_blocks + [CITE:<paper_id>] + ReportClaim provenance
   │
   ▼
[4] CitationService.scan_and_build_citations()      ──> Resolves corpus references + renders APA/IEEE/Harvard/Vancouver maps
   │
   ▼
[5] ReportValidationService.run_full_validation()   ──> 12 quality dimensions + citation/counterevidence/classification gates
   │
   ▼
[6] ReportOrchestrator.finalize_report()            ──> Blocked unless passed=True & is_stale=False
   │
   ▼
[7] ReportExportService.export_report()             ──> Renders canonical AST -> PDF / DOCX / Markdown / HTML
```

---

## 2. Key Architectural Safeguards
1. **Unified AST `content_blocks` Intermediary**: Sections persist structured blocks (`heading`, `paragraph`, `table`, `list`, `callout`) alongside Markdown. All four export formats consume the exact same styled AST rather than running diverging templates.
2. **Style-Independent Citation Markers (`[CITE:<paper_id>]`)**: Stored section prose never hardcodes `(Smith, 2023)` or `[1]`; `CitationService` translates placeholders cleanly at render/export time so citation styles can switch instantly without risking broken references or re-running analysis.
3. **Deterministic Primary Writer**: Full report generation runs deterministically from verified SQLite records without requiring paid external LLM APIs, eliminating fabrication risks while allowing optional grammar polishing wrapped in `<paper_content>` prompt-isolation tags.
4. **Read-Only Upstream Guarantee**: Phase 8 strictly queries Phases 1–7 repositories/models without mutating `CandidateResearchGap`, `CounterevidenceProfile`, `ClaimVerificationAssessment`, or `ResearchGapAssessment`.
