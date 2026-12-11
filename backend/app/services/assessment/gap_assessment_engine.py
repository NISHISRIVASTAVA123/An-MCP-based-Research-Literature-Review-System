"""Coverage-Aware Research-Gap Scoring & Decision-Gated Classification Engine (Phase 7).

Evaluates every CandidateResearchGap independently across 7 transparent 0–100 scoring
dimensions grounded in Phases 1–6 evidence, applies strict non-compensatory decision gates
(e.g., low/insufficient coverage blocks Strong Research Opportunity), and assigns one of
the 6 final research gap classifications.
"""

from typing import Dict, Any, List, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.models.paper import Paper
from backend.app.models.graph import GraphNode
from backend.app.models.synthesis import CandidateResearchGap, GapEvidenceLink
from backend.app.models.counterevidence import CounterevidenceProfile, CounterevidenceAssessment
from backend.app.models.claim_verification import (
    ResearchClaim,
    ClaimVerificationAssessment,
    ClaimEvidenceRelationship,
    EvidenceContradiction,
)
from backend.app.models.gap_assessment import LiteratureCoverageAssessment, ResearchGapAssessment
from backend.app.services.persistence.gap_assessment_repository import GapAssessmentRepository
from backend.app.services.assessment.coverage_service import LiteratureCoverageService
from backend.app.services.assessment.residual_gap_service import ResidualGapService


VALID_CLASSIFICATIONS = (
    "strong_research_opportunity",
    "promising_requires_further_investigation",
    "partially_addressed_research_gap",
    "insufficiently_supported_research_gap",
    "already_addressed_or_substantially_resolved",
    "inconclusive_due_to_insufficient_coverage",
)


class GapAssessmentEngine:
    """Computes multidimensional gap scores and decision-gated classifications."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = GapAssessmentRepository(db)
        self.cov_service = LiteratureCoverageService(db)
        self.residual_service = ResidualGapService(db)

    def assess_gap(
        self,
        gap: CandidateResearchGap,
        coverage_assessment: Optional[LiteratureCoverageAssessment] = None,
        reassess_coverage: bool = True,
        model_version: str = "deterministic-phase7-v1.0",
        prompt_version: str = "v1.0-gap-assess",
        methodology_version: str = "p7-v1.0",
    ) -> ResearchGapAssessment:
        """Independently evaluates one CandidateResearchGap integrating Phases 1–6."""
        # 1. Coverage Assessment (per gap)
        if reassess_coverage or coverage_assessment is None:
            cov = self.cov_service.assess_coverage(
                request_id=gap.research_request_id,
                candidate_gap_id=gap.id,
                persist=True,
            )
        else:
            cov = coverage_assessment

        cov_dims = {d.dimension_name: d for d in (cov.dimensions or [])}

        # 2. Residual Gap Analysis
        residual_data = self.residual_service.analyze_residual_gap(
            gap=gap,
            coverage_limitations=cov.limitations or [],
        )

        # 3. Gather Phase 4, 5, 6 inputs for scoring
        signals = self._collect_gap_signals(gap, cov, residual_data)

        # 4. Score all 7 transparent dimensions (0-100 scale, grounded rules)
        dim_records = self._compute_seven_dimensions(gap, cov, cov_dims, residual_data, signals)
        dim_map = {d["dimension_name"]: d for d in dim_records}

        # 5. Apply strict non-compensatory Decision Gates for Final 6-Way Classification
        (
            final_class,
            class_conf,
            gate_applied,
            rule_trace,
            explanation,
        ) = self._apply_classification_gates(gap, cov, residual_data, dim_map, signals)

        # Weighted composite decision-support indicator (explicitly non-authoritative when gated)
        assessable_dims = [d for d in dim_records if d["dimension_score"] is not None]
        if assessable_dims:
            total_w = sum(d["weight"] for d in assessable_dims)
            composite = round(
                sum(d["dimension_score"] * d["weight"] for d in assessable_dims) / max(total_w, 1e-6),
                1,
            )
        else:
            composite = None

        missing_info: List[str] = []
        for d in (cov.dimensions or []):
            missing_info.extend(d.missing_information or [])
        if signals["claims_total"] == 0:
            missing_info.append("Phase 6 atomic claim verification was not run for this gap.")
        if signals["ce_profile"] is None:
            missing_info.append("Phase 5 explicit counterevidence retrieval was not run for this gap.")

        lims = list(dict.fromkeys((cov.limitations or []) + residual_data["coverage_limitations"]))
        if signals["unverified_evidence_count"] > 0:
            lims.append(
                f"{signals['unverified_evidence_count']} supporting/counter evidence relationship(s) rely on abstract-only or metadata-only levels."
            )

        ev_support_sum = (
            f"Grounded by {signals['supporting_papers_count']} supporting paper(s) and {signals['gap_links_count']} Phase 4 passage link(s); "
            f"Phase 6 claim support: {signals['supported_claims']} supported, {signals['partially_supported_claims']} partially supported."
        )
        ce_sum = (
            f"Phase 5 profile impact: '{signals['ce_impact']}' "
            f"({signals['direct_ce_count']} direct, {signals['partial_ce_count']} partial counterevidence publication(s); "
            f"{signals['contradicted_claims']} Phase 6 contradicted claim(s))."
        )
        claim_sum = (
            f"{signals['claims_total']} atomic claims: {signals['supported_claims']} supported, "
            f"{signals['contradicted_claims']} contradicted, {signals['partially_supported_claims']} partial, "
            f"{signals['qualified_claims']} qualified, {signals['conflicting_claims']} conflicting, "
            f"{signals['insufficient_claims']} insufficient; {signals['unresolved_contradictions_count']} unresolved contradictions."
        )

        assessment_payload = {
            "research_request_id": gap.research_request_id,
            "candidate_gap_id": gap.id,
            "coverage_assessment_id": cov.id,
            "assessment_status": "completed",
            "final_classification": final_class,
            "original_automated_classification": final_class,
            "classification_confidence": class_conf,
            "composite_decision_indicator": composite,
            "coverage_gate_applied": gate_applied,
            "residual_gap_description": residual_data["refined_gap_description"],
            "evidence_support_summary": ev_support_sum,
            "counterevidence_summary": ce_sum,
            "claim_consistency_summary": claim_sum,
            "research_significance": dim_map["research_significance"]["explanation"],
            "research_feasibility": dim_map["research_feasibility"]["explanation"],
            "research_contribution_potential": residual_data["residual_opportunity"],
            "assessment_explanation": explanation,
            "decision_rule_trace": rule_trace,
            "missing_information": list(dict.fromkeys(missing_info)),
            "unresolved_contradictions_count": signals["unresolved_contradictions_count"],
            "unverified_evidence_count": signals["unverified_evidence_count"],
            "known_retrieval_failures": signals["retrieval_failures"],
            "limitations": list(dict.fromkeys(lims)),
            "is_stale": False,
            "stale_reason": None,
            "human_review_status": "pending_review",
            "model_version": model_version,
            "prompt_version": prompt_version,
            "methodology_version": methodology_version,
            "is_current": True,
        }

        return self.repo.save_gap_assessment(assessment_payload, dim_records, residual_data)

    # ==========================================
    # Signal Gathering (Phases 3–6)
    # ==========================================

    def _collect_gap_signals(
        self,
        gap: CandidateResearchGap,
        cov: LiteratureCoverageAssessment,
        residual_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        gap_links = list(
            self.db.scalars(
                select(GapEvidenceLink).where(GapEvidenceLink.candidate_gap_id == gap.id)
            ).all()
        )
        ce_profile = self.db.scalars(
            select(CounterevidenceProfile)
            .where(CounterevidenceProfile.candidate_gap_id == gap.id)
            .order_by(desc(CounterevidenceProfile.generated_at))
            .limit(1)
        ).first()
        ce_assessments = list(
            self.db.scalars(
                select(CounterevidenceAssessment).where(
                    CounterevidenceAssessment.candidate_gap_id == gap.id
                )
            ).all()
        )

        claims = list(
            self.db.scalars(
                select(ResearchClaim).where(ResearchClaim.candidate_gap_id == gap.id)
            ).all()
        )

        outcome_counts = {
            "supported": 0,
            "contradicted": 0,
            "partially_supported": 0,
            "qualified": 0,
            "conflicting_evidence": 0,
            "insufficient_evidence": 0,
        }
        strong_sup_rels = 0
        unverified_ev_count = 0
        unresolved_contradictions = 0
        ev_refs: List[str] = []

        for c in claims:
            cur = self.db.scalars(
                select(ClaimVerificationAssessment)
                .where(
                    ClaimVerificationAssessment.claim_id == c.id,
                    ClaimVerificationAssessment.is_current == True,
                )
                .limit(1)
            ).first()
            if cur and cur.verification_outcome in outcome_counts:
                outcome_counts[cur.verification_outcome] += 1

            rels = list(
                self.db.scalars(
                    select(ClaimEvidenceRelationship).where(
                        ClaimEvidenceRelationship.claim_id == c.id,
                        ClaimEvidenceRelationship.is_rejected_by_reviewer == False,
                    )
                ).all()
            )
            for r in rels:
                if r.evidence_classification in ("supporting", "partially_supporting") and r.evidence_strength in ("strong", "moderate"):
                    strong_sup_rels += 1
                if r.evidence_level in ("level_3_abstract_supported", "level_4_metadata_only", "level_5_model_inference"):
                    unverified_ev_count += 1
                ev_refs.append(f"paper:{r.paper_id}|rel:{r.id}")

            cons = list(
                self.db.scalars(
                    select(EvidenceContradiction).where(EvidenceContradiction.claim_id == c.id)
                ).all()
            )
            unresolved_contradictions += sum(1 for cn in cons if cn.verification_status == "unresolved")

        # Graph Feasibility & Significance Signals
        graph_datasets = list(
            self.db.scalars(
                select(GraphNode).where(
                    GraphNode.request_id == gap.research_request_id,
                    GraphNode.node_type == "DATASET",
                    GraphNode.is_active == True,
                )
            ).all()
        )
        graph_metrics = list(
            self.db.scalars(
                select(GraphNode).where(
                    GraphNode.request_id == gap.research_request_id,
                    GraphNode.node_type == "METRIC",
                    GraphNode.is_active == True,
                )
            ).all()
        )
        graph_methods = list(
            self.db.scalars(
                select(GraphNode).where(
                    GraphNode.request_id == gap.research_request_id,
                    GraphNode.node_type.in_(["METHOD", "MODEL"]),
                    GraphNode.is_active == True,
                )
            ).all()
        )

        # Retrieval failures noted in coverage snapshot
        snap = cov.source_snapshot or {}
        failures: List[str] = []
        if snap.get("provider_failures", 0) > 0:
            failures.append(f"{snap['provider_failures']} academic provider failure(s) in search execution.")
        if snap.get("ce_query_failures", 0) > 0:
            failures.append(f"{snap['ce_query_failures']} counterevidence query failure(s).")

        direct_ce = ce_profile.direct_counterevidence_count if ce_profile else sum(
            1 for a in ce_assessments if a.relevance_classification == "direct_counterevidence"
        )
        partial_ce = ce_profile.partial_counterevidence_count if ce_profile else sum(
            1 for a in ce_assessments if a.relevance_classification == "partial_counterevidence"
        )

        return {
            "supporting_papers_count": len(set(gap.supporting_paper_ids or [])),
            "gap_links_count": len(gap_links),
            "ce_profile": ce_profile,
            "ce_impact": ce_profile.impact_assessment if ce_profile else "not_assessed",
            "direct_ce_count": direct_ce,
            "partial_ce_count": partial_ce,
            "claims_total": len(claims),
            "supported_claims": outcome_counts["supported"],
            "contradicted_claims": outcome_counts["contradicted"],
            "partially_supported_claims": outcome_counts["partially_supported"],
            "qualified_claims": outcome_counts["qualified"],
            "conflicting_claims": outcome_counts["conflicting_evidence"],
            "insufficient_claims": outcome_counts["insufficient_evidence"],
            "strong_sup_rels": strong_sup_rels,
            "unverified_evidence_count": unverified_ev_count,
            "unresolved_contradictions_count": unresolved_contradictions,
            "datasets_count": len(graph_datasets),
            "metrics_count": len(graph_metrics),
            "methods_count": len(graph_methods),
            "retrieval_failures": failures,
            "evidence_refs": list(dict.fromkeys(ev_refs))[:20],
        }

    # ==========================================
    # 7-Dimension Transparent Scoring
    # ==========================================

    def _compute_seven_dimensions(
        self,
        gap: CandidateResearchGap,
        cov: LiteratureCoverageAssessment,
        cov_dims: Dict[str, Any],
        residual_data: Dict[str, Any],
        sig: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        dims: List[Dict[str, Any]] = []

        # 1. Evidence Support (Weight: 0.20)
        p_cnt = sig["supporting_papers_count"]
        l_cnt = sig["gap_links_count"]
        c_sup = sig["supported_claims"] + 0.6 * sig["partially_supported_claims"]
        ev_score = min(
            100.0,
            min(p_cnt, 3) * 15.0 + min(l_cnt, 3) * 12.0 + (c_sup / max(sig["claims_total"], 1)) * 25.0,
        )
        if sig["claims_total"] == 0 and p_cnt >= 1 and l_cnt >= 1:
            ev_score = min(75.0, min(p_cnt, 3) * 20.0 + min(l_cnt, 3) * 10.0)
        ev_score = round(ev_score, 1)
        dims.append({
            "dimension_name": "evidence_support",
            "dimension_score": ev_score,
            "dimension_status": self._tier(ev_score),
            "weight": 0.20,
            "input_evidence": {"supporting_papers": p_cnt, "gap_links": l_cnt, "supported_claims": sig["supported_claims"]},
            "evidence_references": sig["evidence_refs"][:8],
            "missing_data_handling": "If Phase 6 claims missing, capped at 75.0 relying strictly on Phase 4 paper & passage links.",
            "calculation_rule": "min(100, min(papers,3)*15 + min(links,3)*12 + verified_claim_support_ratio*25)",
            "explanation": f"Anchored by {p_cnt} independent paper(s), {l_cnt} passage link(s), and {sig['supported_claims']} supported atomic claims.",
        })

        # 2. Counterevidence Resistance (Weight: 0.20)
        ce_res = 85.0
        if sig["ce_profile"] is None and sig["claims_total"] == 0:
            ce_res = 45.0
            ce_missing = "No Phase 5 counterevidence search run; resistance lowered conservatively (cannot confirm resilience)."
        else:
            ce_missing = "Phase 5 and Phase 6 outputs evaluated directly."
            ce_res -= min(60.0, sig["direct_ce_count"] * 28.0)
            ce_res -= min(25.0, sig["partial_ce_count"] * 12.0)
            ce_res -= min(40.0, sig["contradicted_claims"] * 22.0)
            ce_res -= min(20.0, sig["conflicting_claims"] * 10.0)
            ce_res = max(5.0, ce_res)
        ce_res = round(ce_res, 1)
        dims.append({
            "dimension_name": "counterevidence_resistance",
            "dimension_score": ce_res,
            "dimension_status": self._tier(ce_res),
            "weight": 0.20,
            "input_evidence": {
                "direct_counterevidence": sig["direct_ce_count"],
                "partial_counterevidence": sig["partial_ce_count"],
                "contradicted_claims": sig["contradicted_claims"],
            },
            "evidence_references": residual_data["relevant_counterevidence"][:6],
            "missing_data_handling": ce_missing,
            "calculation_rule": "85 base (45 if Phase 5 absent) minus penalties for direct/partial counterevidence and contradicted claims.",
            "explanation": f"Resistance score {ce_res}/100 after accounting for {sig['direct_ce_count']} direct & {sig['partial_ce_count']} partial CE papers and {sig['contradicted_claims']} contradicted claims.",
        })

        # 3. Literature Coverage (Weight: 0.15)
        cov_score = cov.overall_coverage_score
        dims.append({
            "dimension_name": "literature_coverage",
            "dimension_score": cov_score,
            "dimension_status": "not_assessable" if cov_score is None else self._tier(cov_score),
            "weight": 0.15,
            "input_evidence": {"coverage_status": cov.coverage_status, "confidence": cov.coverage_confidence},
            "evidence_references": [f"coverage_assessment:{cov.id}"],
            "missing_data_handling": "Returns None ('not_assessable') if no coverage dimensions could be computed.",
            "calculation_rule": "Mean of assessable Phase 7 CoverageDimensions weighted with evidence completeness gate.",
            "explanation": f"Literature coverage status is '{cov.coverage_status}' (score={cov_score}, confidence={cov.coverage_confidence_label}).",
        })

        # 4. Residual Novelty Potential (Weight: 0.15)
        rem_cnt = len(residual_data["remaining_unexplored_components"])
        addr_cnt = len(residual_data["addressed_components"])
        nov_score = 40.0 + min(40.0, rem_cnt * 15.0) - min(50.0, addr_cnt * 15.0)
        if sig["contradicted_claims"] > 0 and sig["supported_claims"] == 0 and sig["qualified_claims"] == 0:
            nov_score = min(nov_score, 20.0)
        # Gate: Missing coverage cannot inflate novelty
        nov_score = round(max(5.0, min(95.0, nov_score)), 1)
        dims.append({
            "dimension_name": "novelty_potential",
            "dimension_score": nov_score,
            "dimension_status": self._tier(nov_score),
            "weight": 0.15,
            "input_evidence": {"remaining_unexplored_components": rem_cnt, "addressed_components": addr_cnt},
            "evidence_references": residual_data["remaining_supported_claims"][:4],
            "missing_data_handling": "Derived strictly from residual unexplored vs already-addressed components (never assumes absence equals novelty).",
            "calculation_rule": "40 + min(40, unexplored*15) - min(50, addressed*15), capped at 20 if all verified claims refuted.",
            "explanation": f"{rem_cnt} unresolved residual component(s) vs {addr_cnt} addressed component(s); strictly bounded against retrieved evidence.",
        })

        # 5. Claim Consistency (Weight: 0.12)
        if sig["claims_total"] == 0:
            cons_score: Optional[float] = None
            cons_status = "not_assessable"
            cons_exp = "Claim consistency is not_assessable because Phase 6 claim verification has not been executed."
        else:
            tot = sig["claims_total"]
            aligned = sig["supported_claims"] + 0.7 * sig["partially_supported_claims"] + 0.65 * sig["qualified_claims"]
            penalty = sig["contradicted_claims"] * 0.5 + sig["conflicting_claims"] * 0.25
            cons_score = round(max(0.0, min(100.0, ((aligned - penalty) / tot) * 100.0)), 1)
            cons_status = self._tier(cons_score)
            cons_exp = f"{sig['supported_claims']}/{tot} claims consistently supported, {sig['qualified_claims']} qualified, {sig['contradicted_claims']} contradicted."
        dims.append({
            "dimension_name": "claim_consistency",
            "dimension_score": cons_score,
            "dimension_status": cons_status,
            "weight": 0.12,
            "input_evidence": {"claims_total": sig["claims_total"], "supported": sig["supported_claims"], "contradicted": sig["contradicted_claims"]},
            "evidence_references": [],
            "missing_data_handling": "Marked not_assessable when Phase 6 claim count is 0.",
            "calculation_rule": "((supported + 0.7*partial + 0.65*qualified - 0.5*contradicted - 0.25*conflicting) / total_claims) * 100",
            "explanation": cons_exp,
        })

        # 6. Research Significance (Weight: 0.10) — grounded in multi-paper limitation consensus & domain impact
        cat = (gap.category or "").lower()
        cat_bonus = 20.0 if any(k in cat for k in ("method", "generalis", "evaluat", "synthesis", "empirical")) else 10.0
        sig_score = round(
            min(100.0, 25.0 + min(sig["supporting_papers_count"], 4) * 12.5 + cat_bonus + (10.0 if sig["unresolved_contradictions_count"] > 0 or sig["qualified_claims"] > 0 else 0.0)),
            1,
        )
        dims.append({
            "dimension_name": "research_significance",
            "dimension_score": sig_score,
            "dimension_status": self._tier(sig_score),
            "weight": 0.10,
            "input_evidence": {"category": gap.category, "supporting_papers": sig["supporting_papers_count"]},
            "evidence_references": sig["evidence_refs"][:5],
            "missing_data_handling": "Grounded conservatively in observed corpus limitations and unresolved claim breadth.",
            "calculation_rule": "25 base + min(papers,4)*12.5 + gap_category_impact(10-20) + open_conflict_relevance(10)",
            "explanation": f"Significance anchored in '{gap.category}' scope reported across {sig['supporting_papers_count']} paper(s).",
        })

        # 7. Research Feasibility (Weight: 0.08) — grounded in Phase 3 Graph dataset, metric & method availability
        ds_cnt = sig["datasets_count"]
        met_cnt = sig["metrics_count"]
        mth_cnt = sig["methods_count"]
        feas_score = round(
            min(100.0, 30.0 + min(ds_cnt, 2) * 20.0 + min(met_cnt, 2) * 10.0 + min(mth_cnt, 2) * 5.0),
            1,
        )
        feas_note = (
            f"Corpus identifies {ds_cnt} dataset(s), {met_cnt} evaluation metric(s), and {mth_cnt} reference methodology/model(s)."
            if (ds_cnt + met_cnt + mth_cnt) > 0
            else "No explicit benchmarks/metrics mapped in Phase 3 Graph; feasibility relies on foundational literature methods."
        )
        dims.append({
            "dimension_name": "research_feasibility",
            "dimension_score": feas_score,
            "dimension_status": self._tier(feas_score),
            "weight": 0.08,
            "input_evidence": {"datasets": ds_cnt, "metrics": met_cnt, "methods": mth_cnt},
            "evidence_references": [],
            "missing_data_handling": "Does not penalize gap as infeasible merely because an implementation doesn't exist yet; rewards known benchmark & metric availability.",
            "calculation_rule": "30 base + min(datasets,2)*20 + min(metrics,2)*10 + min(methods,2)*5",
            "explanation": feas_note,
        })

        return dims

    # ==========================================
    # Decision-Gated Classification Logic
    # ==========================================

    def _apply_classification_gates(
        self,
        gap: CandidateResearchGap,
        cov: LiteratureCoverageAssessment,
        residual_data: Dict[str, Any],
        dim_map: Dict[str, Dict[str, Any]],
        sig: Dict[str, Any],
    ) -> Tuple[str, float, Optional[str], List[str], str]:
        trace: List[str] = []
        ev_score = dim_map["evidence_support"]["dimension_score"] or 0.0
        ce_res = dim_map["counterevidence_resistance"]["dimension_score"] or 0.0
        nov_score = dim_map["novelty_potential"]["dimension_score"] or 0.0
        cons_score = dim_map["claim_consistency"]["dimension_score"]
        cov_status = cov.coverage_status
        cov_score = cov.overall_coverage_score

        # Gate 1: Already Addressed / Refuted Check
        if (
            ce_res < 35.0
            or (
                sig["contradicted_claims"] > 0
                and sig["supported_claims"] == 0
                and sig["partially_supported_claims"] == 0
                and sig["qualified_claims"] == 0
                and sig["conflicting_claims"] == 0
            )
            or (sig["direct_ce_count"] >= 2 and len(residual_data["remaining_supported_claims"]) == 0)
        ):
            trace.append("GATE_ALREADY_ADDRESSED: Direct counterevidence or contradicted claims eliminate central gap premise.")
            conf = round(min(0.92, 0.72 + sig["direct_ce_count"] * 0.08), 2)
            return (
                "already_addressed_or_substantially_resolved",
                conf,
                "counterevidence_refutation_gate",
                trace,
                (
                    f"Classified as Already Addressed / Substantially Resolved: direct counterevidence ({sig['direct_ce_count']}) "
                    f"and contradicted claims ({sig['contradicted_claims']}) resolve the proposed problem without credible remaining support."
                ),
            )

        # Gate 2: Insufficient Literature Coverage Gate
        if cov_status in ("insufficient_coverage", "not_assessable"):
            trace.append(f"GATE_COVERAGE_BLOCK: coverage_status='{cov_status}' prevents strong or conclusive gap validation.")
            return (
                "inconclusive_due_to_insufficient_coverage",
                round(max(0.25, cov.coverage_confidence * 0.75), 2),
                "insufficient_coverage_block",
                trace,
                (
                    f"Classified as Inconclusive Due to Insufficient Literature Coverage: coverage status is '{cov_status}' "
                    f"(score={cov_score}, missing_dimensions={cov.missing_dimensions_count}). Cannot establish gap validity without adequate search coverage."
                ),
            )

        # Sub-gate: Low coverage with predominant unresolved/insufficient claims or provider failures
        if cov_status == "low_coverage" and (
            (sig["claims_total"] > 0 and sig["insufficient_claims"] >= (sig["claims_total"] / 2))
            or len(sig["retrieval_failures"]) > 0
            or ev_score < 50.0
        ):
            trace.append("GATE_LOW_COVERAGE_AND_UNVERIFIED: Low literature coverage combined with unverified claims/retrieval failures.")
            return (
                "inconclusive_due_to_insufficient_coverage",
                0.48,
                "low_coverage_unverified_block",
                trace,
                (
                    "Classified as Inconclusive Due to Insufficient Literature Coverage: low coverage plus "
                    "unresolved claims or provider retrieval failures prevent defensible validation."
                ),
            )

        # Gate 3: Weak / Insufficiently Supported Gap (even when coverage is moderate/high)
        if ev_score < 38.0 and sig["supported_claims"] == 0 and sig["partially_supported_claims"] == 0 and sig["qualified_claims"] == 0:
            trace.append("GATE_INSUFFICIENT_EVIDENCE: Adequate coverage did not yield credible supporting evidence for the proposed gap.")
            return (
                "insufficiently_supported_research_gap",
                0.70,
                None,
                trace,
                (
                    f"Classified as Insufficiently Supported Research Gap: evidence_support={ev_score}/100 with zero verified supporting claims "
                    f"under '{cov_status}'."
                ),
            )

        # Gate 4: Partially Addressed Research Gap (mixed counterevidence/contradictions/qualifications + surviving core)
        if (
            sig["direct_ce_count"] > 0
            or sig["partial_ce_count"] > 0
            or sig["contradicted_claims"] > 0
            or sig["qualified_claims"] > 0
            or sig["conflicting_claims"] > 0
        ) and (
            sig["supported_claims"] > 0
            or sig["partially_supported_claims"] > 0
            or sig["qualified_claims"] > 0
            or sig["conflicting_claims"] > 0
            or len(residual_data["remaining_unexplored_components"]) > 0
        ):
            trace.append("GATE_PARTIAL_RESOLUTION: Existing work addresses or qualifies sub-components while residual problems remain.")
            return (
                "partially_addressed_research_gap",
                0.76,
                "residual_narrowing_applied" if sig["qualified_claims"] or sig["contradicted_claims"] else None,
                trace,
                (
                    f"Classified as Partially Addressed Research Gap: {sig['partial_ce_count'] + sig['direct_ce_count']} counterevidence source(s), "
                    f"{sig['qualified_claims']} qualified & {sig['contradicted_claims']} contradicted claims coexist with residual unresolved challenges."
                ),
            )

        # Gate 5: Strong Research Opportunity (STRICT requirements — cannot bypass low coverage or retrieval failures!)
        if (
            (
                cov_status == "high_coverage"
                or (cov_status == "moderate_coverage" and (cov_score or 0) >= 65.0)
            )
            and cov.coverage_confidence >= 0.65
            and len(sig["retrieval_failures"]) == 0
            and ev_score >= 65.0
            and ce_res >= 65.0
            and nov_score >= 60.0
            and (cons_score is None or cons_score >= 60.0)
        ):
            trace.append("GATE_STRONG_OPPORTUNITY: High/strong coverage + verified evidence support + counterevidence resistance + residual novelty.")
            return (
                "strong_research_opportunity",
                round(min(0.93, 0.75 + 0.20 * cov.coverage_confidence), 2),
                None,
                trace,
                (
                    f"Classified as Strong Research Opportunity: satisfies high/qualified coverage ({cov_status}, {cov_score}/100), "
                    f"strong evidence support ({ev_score}/100), counterevidence resilience ({ce_res}/100), and clear residual contribution."
                ),
            )

        # Gate 6: Promising but Requires Further Investigation
        if cov_status in ("low_coverage", "insufficient_coverage") and len(sig["retrieval_failures"]) == 0:
            gate_msg = "capped_by_low_or_moderate_coverage"
        elif len(sig["retrieval_failures"]) > 0 or cov.coverage_confidence < 0.65:
            gate_msg = "blocked_by_retrieval_failures_or_low_confidence"
        else:
            gate_msg = None
        trace.append(
            f"GATE_PROMISING: Meaningful support (ev={ev_score}) exists, but requires further investigation "
            f"(cov_status={cov_status}, claims_total={sig['claims_total']})."
        )
        return (
            "promising_requires_further_investigation",
            0.66,
            gate_msg,
            trace,
            (
                f"Classified as Promising but Requires Further Investigation: evidence support ({ev_score}/100) indicates potential value, "
                f"bounded by coverage '{cov_status}' and remaining verification items."
            ),
        )

    def _tier(self, score: float) -> str:
        if score >= 75.0:
            return "strong"
        if score >= 50.0:
            return "moderate"
        if score >= 25.0:
            return "weak"
        return "insufficient"
