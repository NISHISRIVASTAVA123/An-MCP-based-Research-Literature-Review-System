# Report Structure, Scopes & Section Catalog (Phase 8)

Implemented in [`outline_service.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/reporting/outline_service.py) and [`writing_agent.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/reporting/writing_agent.py).

## 1. Default Complete Report Structure (17 Sections)
| Order | Section Key | Title | Mandatory | Primary Upstream Inputs |
|---|---|---|---|---|
| 1 | `title_page` | Title Page | Yes | Request metadata, corpus snapshot, user-supplied authors (`Not provided` if empty) |
| 2 | `abstract` | Abstract | Yes | Project summary, coverage summary, Phase 7 classification breakdown |
| 3 | `keywords` | Keywords | Yes | Domain, `SearchStrategy.keywords`, top `GraphNode[METHOD/MODEL]` entities |
| 4 | `introduction` | 1. Introduction | Yes | Objectives, `ResearchQuestion` list, scope boundaries |
| 5 | `methodology` | 2. Research Methodology | Yes | Actual `SearchExecution` logs vs configured strategy, screening/full-text counts |
| 6 | `literature_review` | 3. Thematic Literature Review | No | `LiteratureTheme` clusters, full-text vs abstract evidence, comparison table |
| 7 | `comparative_analysis` | 4. Comparative Analysis | No | `EvidenceRecord` methodologies, datasets, metrics, findings & limitations |
| 8 | `thematic_synthesis_trends` | 5. Thematic Synthesis & Research Trends | No | `LiteraturePattern` distributions with explicit small-corpus warnings |
| 9 | `evidence_based_discussion` | 6. Evidence-Based Discussion & Claim Verification | No | `ResearchClaim` outcomes, supporting/contradicting/qualifying counts, contradictions |
| 10 | `counterevidence_analysis` | 7. Counterevidence & Contradictory Findings | No | `CounterevidenceProfile`, `CounterevidenceAssessment` contributions & impacts |
| 11 | `literature_coverage` | 8. Literature Coverage Assessment | Yes | `LiteratureCoverageAssessment` & 8 `CoverageDimension` scores/confidence |
| 12 | `identified_research_gaps` | 9. Identified & Classified Research Gaps | No | Original vs `ResidualResearchGap` text, immutable Phase 7 classifications |
| 13 | `opportunity_prioritization` | 10. Research Opportunity Prioritization | No | `ResearchOpportunityRanking` positions, scores & decision gates |
| 14 | `future_research_directions` | 11. Recommended Future Research Directions | No | `ResearchDirectionRecommendation` separating evidence vs suggestions |
| 15 | `limitations` | 12. Limitations of the Review | Yes | Retrieval failures, missing full texts, unresolved contradictions, coverage limits |
| 16 | `conclusion` | 13. Conclusion | Yes | Synthesis aligned strictly with earlier sections & Phase 7 verdicts |
| 17 | `references` | 14. References | Yes | Verified `ReportCitation` bibliography in active style |

---

## 2. Report Customization Options
- **Scopes (`report_scope`)**: `complete_report`, `literature_review_only`, `methodology_only`, `comparative_analysis_only`, `gap_assessment_report`, `future_directions_only`, `executive_summary`. Non-complete scopes mark `is_partial = True` and insert an explicit Partial Scope Notice on the Title Page.
- **Depths (`report_depth`)**: `concise`, `standard`, `detailed`, `comprehensive` (controls methodological & narrative detail while keeping factual metrics & classifications identical).
- **Citation Styles (`citation_style`)**: `APA` (7th), `IEEE`, `Harvard`, `Vancouver`.
- **Mandatory Disclosures**: Even when optional sections are unchecked in `ReportOutline`, mandatory methodological disclosures, `limitations`, `literature_coverage`, `conclusion`, and `references` remain protected within applicable scopes.
