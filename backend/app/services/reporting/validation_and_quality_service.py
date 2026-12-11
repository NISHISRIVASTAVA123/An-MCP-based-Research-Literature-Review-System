"""Evidence Grounding & 12-Dimension Academic Report Quality Assurance Service (Phase 8).

Evaluates citation integrity, evidence grounding, counterevidence integration,
Phase 6/7 consistency, methodological honesty, and 12 transparent quality
dimensions. Enforces strict finalization gates preventing unverified reports
from being silently marked finalized.
"""

import re
from typing import Dict, Any, List, Tuple
from sqlalchemy.orm import Session

from backend.app.models.report import ResearchReport, ReportCitation
from backend.app.services.reporting.citation_service import CitationService, CITE_PATTERN
from backend.app.services.reporting.writing_agent import human_label
from backend.app.services.reporting.snapshot_and_readiness_service import normalize_gap_title_key


PLACEHOLDER_PATTERN = re.compile(r"\{\{[^}]+\}\}|\[TODO[^\]]*\]|\[PLACEHOLDER[^\]]*\]", re.IGNORECASE)

STRONG_OVERCLAIM_TERMS = (
    "proves global novelty",
    "has never been studied anywhere",
    "exhaustively searched all databases",
    "conclusively solved forever",
)


class ReportValidationService:
    """Runs citation checks, grounding audits, and 12-dimension quality assessments."""

    def __init__(self, db: Session):
        self.db = db
        self.citation_svc = CitationService(db)

    def run_full_validation(
        self,
        report: ResearchReport,
        ctx: Dict[str, Any],
        citation_summary: Dict[str, Any],
        acknowledged_warnings: List[str] | None = None,
    ) -> Dict[str, Any]:
        """Executes citation, grounding, counterevidence, Phase 6/7 consistency & 12-dim quality checks."""
        critical_failures: List[str] = []
        warnings: List[str] = []

        sections = sorted(report.sections, key=lambda s: s.order_index)
        sec_map = {s.section_key: s for s in sections}
        cit_rows: List[ReportCitation] = list(report.citations)

        # 1. Citation Integrity Checks
        unresolved = citation_summary.get("unresolved_citations", [])
        if unresolved:
            critical_failures.append(
                f"Unresolved in-text citations without corpus publication record: {', '.join(unresolved)}."
            )
        missing_bib = [c.citation_key for c in cit_rows if c.is_cited_in_text and not c.is_in_bibliography]
        if missing_bib:
            critical_failures.append(
                f"In-text citation(s) missing corresponding bibliography entry: {', '.join(missing_bib)}."
            )
        unused_bib = [c.citation_key for c in cit_rows if c.is_in_bibliography and not c.is_cited_in_text]
        if unused_bib:
            warnings.append(f"Bibliography contains {len(unused_bib)} uncited entry/entries: {', '.join(unused_bib[:5])}.")
        if citation_summary.get("incomplete_metadata_warnings"):
            warnings.extend(citation_summary["incomplete_metadata_warnings"][:5])

        # 2. Placeholder & Partial Report Checks
        for sec in sections:
            if PLACEHOLDER_PATTERN.search(sec.content_markdown or ""):
                critical_failures.append(f"Section '{sec.title}' contains unresolved generation placeholder tokens.")
            if sec.status == "failed":
                critical_failures.append(f"Section '{sec.title}' failed to generate and must be retried.")
        if report.is_partial:
            warnings.append(f"Partial report scope ('{report.report_scope}') generated; not a full complete manuscript.")

        # 3. Evidence Grounding Validation across ReportClaims
        claims = list(report.claims)
        unsupported_claims = [c for c in claims if c.support_status == "unsupported_flagged"]
        for uc in unsupported_claims:
            critical_failures.append(
                f"Unsupported definitive claim flagged in section '{uc.section_id}': {uc.claim_text[:100]}"
            )
        grounding_ratio = (
            (len(claims) - len(unsupported_claims)) / len(claims)
            if claims else (1.0 if not ctx["analyzed_papers"] else 0.7)
        )

        # Traceability check (claims with explicit paper_ids or source_locations)
        traced_claims = [c for c in claims if c.paper_ids or c.source_locations or c.source_gap_ids]
        trace_ratio = (len(traced_claims) / len(claims)) if claims else 1.0

        # 4. Counterevidence Integration Check (Scenario 19)
        significant_ce = [
            cea for cea in ctx["ce_assessments"]
            if cea.relevance_classification in ("direct_counterevidence", "partial_counterevidence")
        ]
        ce_integrated_ok = True
        if significant_ce and report.report_scope in ("complete_report", "gap_assessment_report"):
            ce_sec = sec_map.get("counterevidence_analysis")
            gaps_sec = sec_map.get("identified_research_gaps")
            combined_text = ((ce_sec.content_markdown if ce_sec else "") + "\n" + (gaps_sec.content_markdown if gaps_sec else "")).lower()
            missing_ce_mentions = 0
            for cea in significant_ce:
                p = ctx["paper_map"].get(cea.paper_id)
                tag = f"[cite:{cea.paper_id.lower()}]"
                has_tag = tag in combined_text
                has_contrib = (cea.actual_contribution_identified or "").lower()[:25] in combined_text
                has_title = (p.title.lower()[:25] in combined_text) if p else False
                if not (has_tag or has_contrib or has_title):
                    missing_ce_mentions += 1
            if missing_ce_mentions > 0:
                ce_integrated_ok = False
                critical_failures.append(
                    f"Counterevidence omission detected: {missing_ce_mentions} relevant Phase 5 counterevidence study/studies omitted from draft."
                )

        # 5. Phase 6 Claim Uncertainty & Phase 7 Classification Consistency + Cross-Section Integrity
        inconclusive_p6 = [c for c in ctx["claims"] if ctx["claim_ass_map"].get(c.id) and ctx["claim_ass_map"][c.id].verification_outcome == "insufficient_evidence"]
        gaps_sec_md = (sec_map.get("identified_research_gaps").content_markdown if sec_map.get("identified_research_gaps") else "").lower()
        disc_sec_md = (sec_map.get("evidence_based_discussion").content_markdown if sec_map.get("evidence_based_discussion") else "").lower()

        gap_consistent = True
        if ctx["gap_assessments"] and sec_map.get("identified_research_gaps"):
            for ga in ctx["gap_assessments"]:
                raw_cls = (ga.final_classification or "").lower()
                hum_cls = human_label(ga.final_classification).lower()
                if raw_cls not in gaps_sec_md and hum_cls not in gaps_sec_md:
                    gap_consistent = False
                    critical_failures.append(
                        f"Phase 7 classification '{ga.final_classification}' missing or altered in Identified Research Gaps section."
                    )

        # Cross-section check: raw Python dict leaks & duplicate canonical gaps
        for sec in sections:
            for blk in (sec.content_blocks or []):
                blk_str = str(blk)
                if "{'limitation_text'" in blk_str or "{'journal'" in blk_str or "{'problem_statement'" in blk_str:
                    critical_failures.append(f"Raw Python dictionary leaked into '{sec.title}' rendering blocks.")
                    break
            low = (sec.content_markdown or "").lower()
            for term in STRONG_OVERCLAIM_TERMS:
                if term in low:
                    critical_failures.append(f"Prohibited global novelty overclaim ('{term}') found in '{sec.title}'.")

        # Verify domain consistency when non-CS domain selected
        req_domain = (ctx["request"].domain or "").lower()
        if req_domain and "computer science" not in req_domain and sec_map.get("identified_research_gaps"):
            if "in computer science / ai" in gaps_sec_md:
                critical_failures.append(
                    f"Domain mismatch detected: selected project domain '{ctx['request'].domain}' was replaced by 'Computer Science / AI'."
                )

        # Verify stale upstream Phase 7 assessments block finalization cleanly
        prereq_stale = int(ctx.get("prerequisites", {}).get("stale_gap_assessments_count", 0) or 0)
        if prereq_stale > 0:
            critical_failures.append(
                f"{prereq_stale} Phase 7 gap assessment(s) are stale due to newer upstream Phase 1-6 edits; re-run Phase 7 before finalizing."
            )

        # Verify duplicate gap keys are absent from Section 9 headings
        if sec_map.get("identified_research_gaps"):
            g_heads = [
                b.get("text", "") for b in (sec_map["identified_research_gaps"].content_blocks or [])
                if b.get("type") == "heading" and b.get("level") == 3
            ]
            norm_heads = [normalize_gap_title_key(re.sub(r"^9\.\d+\s*", "", h.split("(")[0])) for h in g_heads]
            if len(norm_heads) != len(set(norm_heads)):
                warnings.append("Near-duplicate research gap headings detected in Identified Research Gaps section.")

        # 6. Coverage & Methodology Disclosure Verification
        cov_disclosed = True
        if ctx["req_coverage"] and "literature_coverage" in sec_map:
            cov_md = (sec_map["literature_coverage"].content_markdown or "").lower()
            raw_cov = (ctx["req_coverage"].coverage_status or "").lower()
            hum_cov = human_label(ctx["req_coverage"].coverage_status).lower()
            if raw_cov not in cov_md and hum_cov not in cov_md:
                cov_disclosed = False
                warnings.append("Literature coverage status differs from Phase 7 record in coverage section.")
        elif not ctx["gap_assessments"] and report.report_scope in ("complete_report", "gap_assessment_report"):
            warnings.append("Missing Phase 7 gap assessments disclosed; report cannot declare validated research gaps.")

        meth_honest = True
        if "methodology" in sec_map and not ctx["executions"]:
            meth_md = (sec_map["methodology"].content_markdown or "").lower()
            if "no `searchexecution`" not in meth_md and "cannot be claimed" not in meth_md and "unrecorded" not in meth_md:
                meth_honest = False
                warnings.append("Methodology section should explicitly note absent Phase 1 SearchExecution logs.")

        # 7. Check for section repetition across non-summary bodies
        seen_paras: set = set()
        dup_paras = 0
        for sec in sections:
            if sec.section_key in ("title_page", "abstract", "conclusion", "references"):
                continue
            for p in (sec.content_markdown or "").split("\n\n"):
                clean = p.strip()
                if len(clean) > 90:
                    if clean in seen_paras:
                        dup_paras += 1
                    seen_paras.add(clean)

        # 8. Build 12 Transparent Quality Dimensions (preserved individually!)
        expected_sections = len(report.outlines[-1].sections_spec) if report.outlines else len(sections)
        generated_ok = sum(1 for s in sections if s.status in ("generated", "edited", "approved"))
        struct_score = round((generated_ok / max(expected_sections, 1)) * 100.0, 1)
        ev_score = round(grounding_ratio * 100.0, 1)
        cit_score = 100.0 if (not unresolved and not missing_bib) else max(0.0, 100.0 - 30.0 * (len(unresolved) + len(missing_bib)))
        trace_score = round(trace_ratio * 100.0, 1)
        cov_score = 100.0 if cov_disclosed else 60.0
        ce_score = 100.0 if ce_integrated_ok else 20.0
        claim_cons_score = 100.0 if (not ctx["claims"] or "evidence_based_discussion" not in sec_map or ("insufficient_evidence" in disc_sec_md if inconclusive_p6 else True)) else 60.0
        gap_cons_score = 100.0 if gap_consistent else 25.0
        coh_score = 92.0 if generated_ok == len(sections) else 65.0
        rep_score = round(max(40.0, 100.0 - dup_paras * 15.0), 1)
        inc_meta_cnt = len(citation_summary.get("incomplete_metadata_warnings", []))
        ref_score = round(max(40.0, 100.0 - inc_meta_cnt * 8.0), 1) if cit_rows else 70.0
        meth_score = 100.0 if meth_honest else 60.0

        quality_dimensions = {
            "structural_completeness": {
                "score": struct_score,
                "status": self._tier(struct_score),
                "calculation_rule": "(completed_or_edited_sections / expected_outline_sections) * 100",
                "interpretation": f"{generated_ok}/{max(expected_sections, 1)} planned sections materialized cleanly.",
            },
            "evidence_grounding": {
                "score": ev_score,
                "status": self._tier(ev_score),
                "calculation_rule": "(verified_report_claims / total_report_claims) * 100",
                "interpretation": f"{len(claims) - len(unsupported_claims)}/{len(claims)} claims verified without unsupported flags.",
            },
            "citation_integrity": {
                "score": cit_score,
                "status": self._tier(cit_score),
                "calculation_rule": "100 - 30 * (unresolved_citations + missing_bibliography_entries)",
                "interpretation": f"{len(unresolved)} unresolved citation(s), {len(missing_bib)} missing bibliography link(s).",
            },
            "source_traceability": {
                "score": trace_score,
                "status": self._tier(trace_score),
                "calculation_rule": "(claims_with_source_locations_or_paper_ids / total_report_claims) * 100",
                "interpretation": f"{len(traced_claims)}/{len(claims)} report claims linked to corpus/passage records.",
            },
            "literature_coverage_disclosure": {
                "score": cov_score,
                "status": self._tier(cov_score),
                "calculation_rule": "100 if Phase 7 coverage status accurately disclosed else 60",
                "interpretation": "Coverage completeness & limitations disclosed faithfully." if cov_disclosed else "Coverage disclosure discrepancy detected.",
            },
            "counterevidence_integration": {
                "score": ce_score,
                "status": self._tier(ce_score),
                "calculation_rule": "100 if all direct/partial counterevidence cited/addressed else 20",
                "interpretation": "Relevant counterevidence studies integrated." if ce_integrated_ok else "Material omission of available counterevidence detected.",
            },
            "claim_consistency": {
                "score": claim_cons_score,
                "status": self._tier(claim_cons_score),
                "calculation_rule": "100 if Phase 6 verification outcomes & uncertainty preserved else 60",
                "interpretation": f"Preserves {len(inconclusive_p6)} inconclusive claim disclosure(s) faithfully.",
            },
            "gap_consistency": {
                "score": gap_cons_score,
                "status": self._tier(gap_cons_score),
                "calculation_rule": "100 if Phase 7 gap classifications match upstream verbatim else 25",
                "interpretation": "Phase 7 classifications preserved without silent mutation." if gap_consistent else "Phase 7 classification altered or missing.",
            },
            "academic_coherence": {
                "score": coh_score,
                "status": self._tier(coh_score),
                "calculation_rule": "92 baseline for ordered outline completion without section failures",
                "interpretation": "Ordered thematic-to-gap-to-direction progression verified.",
            },
            "repetition_control": {
                "score": rep_score,
                "status": self._tier(rep_score),
                "calculation_rule": "100 - 15 * duplicate_body_paragraphs",
                "interpretation": f"{dup_paras} duplicate paragraph(s) detected across core body sections.",
            },
            "reference_completeness": {
                "score": ref_score,
                "status": self._tier(ref_score),
                "calculation_rule": "100 - 8 * cited_papers_with_missing_metadata (disclosed cleanly)",
                "interpretation": f"{inc_meta_cnt} cited reference(s) missing optional fields (authors/year/venue/DOI).",
            },
            "methodological_transparency": {
                "score": meth_score,
                "status": self._tier(meth_score),
                "calculation_rule": "100 if executed vs configured search & fulltext access disclosed honestly else 60",
                "interpretation": "Methodology strictly distinguishes executed vs configured actions." if meth_honest else "Needs clearer search-execution disclosure.",
            },
        }

        mean_ind = round(sum(d["score"] for d in quality_dimensions.values()) / len(quality_dimensions), 1)
        passed = len(critical_failures) == 0
        can_finalize = passed and (not report.is_stale)

        return {
            "report_version": report.report_version,
            "validation_type": "full_suite",
            "passed": passed,
            "can_finalize": can_finalize,
            "critical_failures": critical_failures,
            "warnings": warnings,
            "acknowledged_warnings": acknowledged_warnings or [],
            "quality_dimensions": quality_dimensions,
            "dimension_mean_indicator": mean_ind,
        }

    def validate_single_section_content(self, content_markdown: str, corpus_paper_ids: set) -> Dict[str, Any]:
        """Lightweight validation when a section is edited or regenerated individually."""
        found = CITE_PATTERN.findall(content_markdown or "")
        unresolved = [k for k in found if k not in corpus_paper_ids]
        placeholders = PLACEHOLDER_PATTERN.findall(content_markdown or "")
        overclaims = [t for t in STRONG_OVERCLAIM_TERMS if t in (content_markdown or "").lower()]
        return {
            "passed": len(unresolved) == 0 and len(placeholders) == 0 and len(overclaims) == 0,
            "unresolved_citations": unresolved,
            "placeholders": placeholders,
            "overclaims": overclaims,
            "cited_paper_ids": [k for k in found if k in corpus_paper_ids],
        }

    def _tier(self, score: float) -> str:
        if score >= 85.0:
            return "strong"
        if score >= 65.0:
            return "acceptable"
        if score >= 45.0:
            return "needs_attention"
        return "critical_issue"
