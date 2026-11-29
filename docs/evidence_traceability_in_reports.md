# Evidence Traceability in Reports (Phase 8)

Traceability is anchored through the `report_claims` table ([`ReportClaim`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/models/report.py#L186)) so every substantive report assertion can be inspected from UI prose down to verbatim passages and page coordinates.

## 1. End-to-End Provenance Chain
```text
ResearchReport
  └─▶ ReportSection
        └─▶ ReportClaim (text, category, verification_status, support_status, confidence)
              ├─▶ source_research_claim_ids  (Phase 6 ResearchClaim IDs)
              ├─▶ source_gap_ids             (Phase 4 CandidateResearchGap IDs)
              ├─▶ evidence_record_ids        (Phase 2 EvidenceRecord IDs)
              ├─▶ graph_node_ids             (Phase 3 GraphNode IDs)
              └─▶ source_locations[]         (Per-paper provenance cards):
                    { paper_id, paper_title, authors, year, doi,
                      passage (verbatim excerpt), page_number, section_heading }
```

## 2. Explicit Source-Level Disclosures
- **Full-Text Verified Papers**: `source_locations` attaches exact extracted `verbatim_passage`, `page_number`, and `section_heading` values from Phase 2 `EvidencePassage`.
- **Abstract / Metadata-Only Papers**: When full text was unavailable, `source_locations` explicitly displays `"Abstract / metadata level only (no full-text passage extracted)"` with `page_number: null`—never inventing page numbers or quotes.
- **Exported Traceability**: HTML exports render clickable `#ref-<paper_id>` links mapping every in-text citation directly to its bibliography entry, while internal `ReportClaim` records remain queryable via `GET /api/reports/{report_id}/claims` and the **Evidence Traceability** tab in [`ReportGenerationView.tsx`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/components/ReportGenerationView.tsx).
