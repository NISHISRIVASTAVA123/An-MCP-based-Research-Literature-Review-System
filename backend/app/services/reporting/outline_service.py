"""Academic Report Outline Agent (Phase 8).

Generates structured, customizable section hierarchies mapped to actual
Phases 1–7 evidence availability and enforces mandatory academic disclosures.
"""

from typing import Dict, Any, List, Optional


DEFAULT_SECTION_CATALOG: List[Dict[str, Any]] = [
    {"section_key": "title_page", "title": "Title Page", "order_index": 1, "mandatory": True, "phase_deps": [1], "description": "Research project title, scope, corpus snapshot, generation metadata, and user-provided author info."},
    {"section_key": "abstract", "title": "Abstract", "order_index": 2, "mandatory": True, "phase_deps": [1, 4, 7], "description": "Concise synthesis of research context, methodology, key gaps, opportunities, and limitations."},
    {"section_key": "keywords", "title": "Keywords", "order_index": 3, "mandatory": True, "phase_deps": [1, 4], "description": "Indexed domain, methodology, and gap keywords derived from retrieved evidence."},
    {"section_key": "introduction", "title": "1. Introduction", "order_index": 4, "mandatory": True, "phase_deps": [1, 2], "description": "Research background, objectives, research questions, problem statement, and corpus scope."},
    {"section_key": "methodology", "title": "2. Research Methodology", "order_index": 5, "mandatory": True, "phase_deps": [1, 2, 3, 5, 6, 7], "description": "Executed vs configured literature search, screening rules, full-text extraction, graph, counterevidence, verification, and coverage protocol."},
    {"section_key": "literature_review", "title": "3. Thematic Literature Review", "order_index": 6, "mandatory": False, "phase_deps": [2, 3, 4], "description": "Thematic synthesis organizing included studies, methodologies, findings, agreements, disagreements, and limitations."},
    {"section_key": "comparative_analysis", "title": "4. Comparative Analysis of Existing Research", "order_index": 7, "mandatory": False, "phase_deps": [2, 3, 4], "description": "Multi-dimensional comparison matrix across included papers explicitly flagging unreported fields."},
    {"section_key": "thematic_synthesis_trends", "title": "5. Thematic Synthesis & Research Trends", "order_index": 8, "mandatory": False, "phase_deps": [4], "description": "Observed frequency distributions, emerging directions, and repeated limitations bounded by corpus size."},
    {"section_key": "evidence_based_discussion", "title": "6. Evidence-Based Discussion & Claim Verification", "order_index": 9, "mandatory": False, "phase_deps": [6], "description": "Atomic research claim verification outcomes separating supported, qualified, conflicting, and inconclusive findings."},
    {"section_key": "counterevidence_analysis", "title": "7. Counterevidence & Contradictory Findings", "order_index": 10, "mandatory": False, "phase_deps": [5], "description": "Examination of challenging literature distinguishing genuine direct refutation from topically adjacent publications."},
    {"section_key": "literature_coverage", "title": "8. Literature Coverage Assessment", "order_index": 11, "mandatory": True, "phase_deps": [7], "description": "Eight-dimension Phase 7 coverage audit decoupling completeness scores from confidence and retrieval failures."},
    {"section_key": "identified_research_gaps", "title": "9. Identified & Classified Research Gaps", "order_index": 12, "mandatory": False, "phase_deps": [4, 7], "description": "Residual gaps, Phase 7 6-way classifications, supporting vs contradicting evidence, and unresolved uncertainties."},
    {"section_key": "opportunity_prioritization", "title": "10. Research Opportunity Prioritization", "order_index": 13, "mandatory": False, "phase_deps": [7], "description": "Phase 7 multi-dimension rankings respecting human review overrides and decision-gate constraints."},
    {"section_key": "future_research_directions", "title": "11. Recommended Future Research Directions", "order_index": 14, "mandatory": False, "phase_deps": [7], "description": "Actionable methodology/dataset proposals explicitly separating evidence-grounded points from model suggestions."},
    {"section_key": "limitations", "title": "12. Limitations of the Review", "order_index": 15, "mandatory": True, "phase_deps": [1, 2, 5, 6, 7], "description": "Explicit disclosure of provider, temporal, full-text access, extraction, contradiction, and coverage limits."},
    {"section_key": "conclusion", "title": "13. Conclusion", "order_index": 16, "mandatory": True, "phase_deps": [4, 7], "description": "Integrated synthesis consistent with verified evidence and Phase 7 classifications."},
    {"section_key": "references", "title": "14. References", "order_index": 17, "mandatory": True, "phase_deps": [1], "description": "Verified bibliography dynamically formatted from corpus metadata in the selected citation style."},
]

SCOPE_SECTION_MAP: Dict[str, List[str]] = {
    "complete_report": [s["section_key"] for s in DEFAULT_SECTION_CATALOG],
    "literature_review_only": [
        "title_page", "abstract", "keywords", "introduction", "methodology",
        "literature_review", "comparative_analysis", "thematic_synthesis_trends",
        "limitations", "conclusion", "references",
    ],
    "methodology_only": [
        "title_page", "introduction", "methodology", "literature_coverage", "limitations", "references",
    ],
    "comparative_analysis_only": [
        "title_page", "abstract", "methodology", "comparative_analysis", "thematic_synthesis_trends", "limitations", "references",
    ],
    "gap_assessment_report": [
        "title_page", "abstract", "keywords", "methodology",
        "evidence_based_discussion", "counterevidence_analysis", "literature_coverage",
        "identified_research_gaps", "opportunity_prioritization", "limitations", "conclusion", "references",
    ],
    "future_directions_only": [
        "title_page", "abstract", "identified_research_gaps", "opportunity_prioritization",
        "future_research_directions", "limitations", "references",
    ],
    "executive_summary": [
        "title_page", "abstract", "keywords", "identified_research_gaps",
        "opportunity_prioritization", "future_research_directions", "limitations", "conclusion", "references",
    ],
}


class ReportOutlineService:
    """Produces verifiable, scope-bounded report outlines inspected before writing."""

    def build_outline(
        self,
        ctx: Dict[str, Any],
        report_scope: str = "complete_report",
        optional_sections: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        target_keys = set(SCOPE_SECTION_MAP.get(report_scope, SCOPE_SECTION_MAP["complete_report"]))
        if optional_sections:
            allowed_opt = set(optional_sections)
            # Keep mandatory sections even if user tried to strip disclosures
            for item in DEFAULT_SECTION_CATALOG:
                if item["mandatory"] and item["section_key"] in target_keys:
                    allowed_opt.add(item["section_key"])
            target_keys = target_keys & allowed_opt

        prereq = ctx["prerequisites"]
        phase_status = {
            1: prereq["papers_count"] > 0,
            2: prereq["included_papers_count"] > 0 or prereq["evidence_records_count"] > 0,
            3: prereq["graph_nodes_count"] > 0,
            4: prereq["synthesis_runs_count"] > 0 or prereq["candidate_gaps_count"] > 0,
            5: prereq["counterevidence_profiles_count"] > 0 or len(ctx["ce_assessments"]) > 0,
            6: prereq["claims_count"] > 0,
            7: prereq["gap_assessments_count"] > 0 or prereq["coverage_assessments_count"] > 0,
        }

        sections_spec: List[Dict[str, Any]] = []
        warnings: List[str] = list(prereq.get("warnings", []))

        idx = 1
        for item in DEFAULT_SECTION_CATALOG:
            key = item["section_key"]
            if key not in target_keys:
                continue

            missing_deps = [f"Phase {p}" for p in item["phase_deps"] if not phase_status.get(p, False)]
            if not missing_deps:
                avail = "complete"
            elif len(missing_deps) < len(item["phase_deps"]):
                avail = "partial"
            else:
                avail = "missing_upstream_data"

            sections_spec.append({
                "section_key": key,
                "title": item["title"],
                "order_index": idx,
                "description": item["description"],
                "is_mandatory": item["mandatory"],
                "included": True,
                "evidence_availability": avail,
                "missing_dependencies": missing_deps,
            })
            if avail == "missing_upstream_data":
                warnings.append(
                    f"Section '{item['title']}' lacks upstream records ({', '.join(missing_deps)}); will explicitly report unavailable data without fabrication."
                )
            idx += 1

        return {
            "report_scope": report_scope,
            "is_partial_scope": report_scope != "complete_report",
            "sections_spec": sections_spec,
            "missing_data_warnings": list(dict.fromkeys(warnings)),
        }
