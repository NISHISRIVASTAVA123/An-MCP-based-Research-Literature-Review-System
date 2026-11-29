# Report Quality Assessment Framework (Phase 8)

Implemented in [`validation_and_quality_service.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/reporting/validation_and_quality_service.py).

## 1. The 12 Quality Dimensions (Preserved Individually)
Every dimension returns `{score, status, calculation_rule, interpretation}` (`strong` >= 85, `acceptable` >= 65, `needs_attention` >= 45, `critical_issue` < 45). Individual dimensions are never collapsed into an opaque composite grade to finalize a flawed draft.

| # | Dimension | What It Evaluates | Rule Summary |
|---|---|---|---|
| 1 | `structural_completeness` | Planned outline sections materialized without errors | `(completed_or_edited / expected_sections) * 100` |
| 2 | `evidence_grounding` | Claims verified without `unsupported_flagged` markers | `(verified_claims / total_claims) * 100` |
| 3 | `citation_integrity` | Zero unresolved `[CITE:...]` or missing bibliography entries | `100 - 30 * (unresolved + missing_bib)` |
| 4 | `source_traceability` | Proportion of claims linked to `source_locations` or `paper_ids` | `(traced_claims / total_claims) * 100` |
| 5 | `literature_coverage_disclosure` | Exact Phase 7 `coverage_status` preserved in coverage section | `100` if matched else `60` |
| 6 | `counterevidence_integration` | All direct/partial Phase 5 CE studies cited/discussed | `100` if integrated else `20` |
| 7 | `claim_consistency` | Phase 6 `insufficient_evidence` uncertainties preserved | `100` if preserved else `60` |
| 8 | `gap_consistency` | Phase 7 `final_classification` strings preserved verbatim | `100` if exact else `25` |
| 9 | `academic_coherence` | Ordered section progression completed cleanly | `92` when complete else `65` |
| 10 | `repetition_control` | Duplicate body paragraphs >90 chars across body sections | `100 - 15 * duplicate_body_paragraphs` |
| 11 | `reference_completeness` | Disclosed optional bibliographic metadata coverage | `100 - 8 * incomplete_references` |
| 12 | `methodological_transparency` | SearchExecution absence and full-text limits disclosed | `100` if disclosed else `60` |

---

## 2. Mandatory Finalization Gates (`can_finalize`)
`finalize_report()` rejects finalization (`HTTP 422`) whenever `can_finalize == False`, including:
- Any unresolved citation or missing bibliography link.
- Unresolved `{{placeholder}}` / `[TODO]` tokens or any `failed` section.
- Any `unsupported_flagged` claim or prohibited global overclaim phrase (`"proves global novelty"`, etc.).
- Omission of available direct/partial Phase 5 counterevidence from Counterevidence/Gaps sections.
- Missing or modified Phase 7 `final_classification` labels.
- Active `is_stale == True` status caused by newer upstream Phases 1–7 records.
