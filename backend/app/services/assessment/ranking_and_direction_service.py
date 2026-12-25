"""Research Opportunity Ranking, Actionable Recommendations, Staleness & Orchestration (Phase 7).

Coordinates Phases 1–6 evidence aggregation, coverage audits, residual identification,
7-dimension scoring, prioritized rankings, grounded research directions, and automatic
upstream staleness detection. Stops strictly before Phase 8 report manuscript synthesis.
"""

import os
import json
import uuid
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.models.research_request import ResearchRequest
from backend.app.models.paper import Paper
from backend.app.models.document import FulltextDocument
from backend.app.models.graph import GraphNode
from backend.app.models.synthesis import CandidateResearchGap
from backend.app.models.counterevidence import CounterevidenceAssessment
from backend.app.models.claim_verification import ClaimVerificationAssessment
from backend.app.models.gap_assessment import (
    ResearchGapAssessment,
    ResearchOpportunityRanking,
    ResearchDirectionRecommendation,
)
from backend.app.services.persistence.gap_assessment_repository import GapAssessmentRepository
from backend.app.services.assessment.coverage_service import LiteratureCoverageService
from backend.app.services.assessment.gap_assessment_engine import GapAssessmentEngine
from backend.app.core.logging import logger


CLASSIFICATION_BONUS = {
    "strong_research_opportunity": 15.0,
    "promising_requires_further_investigation": 8.0,
    "partially_addressed_research_gap": 4.0,
    "insufficiently_supported_research_gap": -15.0,
    "inconclusive_due_to_insufficient_coverage": -10.0,
    "already_addressed_or_substantially_resolved": -25.0,
}


class GapAssessmentOrchestrator:
    """High-level coordinator for Phase 7 Coverage-Aware Assessment, Ranking & Directions."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = GapAssessmentRepository(db)
        self.cov_service = LiteratureCoverageService(db)
        self.engine = GapAssessmentEngine(db)

    def assess_request(
        self,
        request_id: str,
        use_llm: bool = False,
        generate_directions: bool = True,
        reassess_coverage: bool = True,
    ) -> List[ResearchGapAssessment]:
        """Evaluates all candidate research gaps in a ResearchRequest and updates request coverage."""
        req = self.db.get(ResearchRequest, request_id)
        if not req:
            raise ValueError(f"ResearchRequest '{request_id}' not found.")

        # Filter to current canonical gaps cleanly so superseded synthesis runs don't duplicate assessments
        gaps_all = list(
            self.db.scalars(
                select(CandidateResearchGap)
                .where(CandidateResearchGap.research_request_id == request_id)
                .order_by(CandidateResearchGap.created_at.asc())
            ).all()
        )
        current_gaps = [g for g in gaps_all if getattr(g, "is_current", True)]
        gaps = current_gaps if current_gaps else gaps_all
        if not gaps:
            raise ValueError(f"No CandidateResearchGap records found for request '{request_id}'.")

        # Update request-level coverage snapshot
        self.cov_service.assess_coverage(request_id=request_id, candidate_gap_id=None, persist=True)

        results: List[ResearchGapAssessment] = []
        for gap in gaps:
            ass = self.assess_single_gap(
                gap_id=gap.id,
                use_llm=use_llm,
                generate_directions=generate_directions,
                reassess_coverage=reassess_coverage,
            )
            results.append(ass)

        # Auto-refresh rankings cleanly after request-wide run
        self.generate_rankings(request_id=request_id)
        return results

    def assess_single_gap(
        self,
        gap_id: str,
        use_llm: bool = False,
        generate_directions: bool = True,
        reassess_coverage: bool = True,
    ) -> ResearchGapAssessment:
        """Runs coverage + gap assessment + residual analysis + grounded direction for one gap."""
        gap = self.db.get(CandidateResearchGap, gap_id)
        if not gap:
            raise ValueError(f"CandidateResearchGap '{gap_id}' not found.")

        assessment = self.engine.assess_gap(gap=gap, reassess_coverage=reassess_coverage)

        if generate_directions:
            self.generate_research_direction(gap.id, assessment=assessment, use_llm=use_llm)

        return self.repo.get_gap_assessment(assessment.id)

    def generate_rankings(
        self,
        request_id: str,
        sort_by: Optional[str] = None,
        ranking_methodology_version: str = "rank-v1.0",
    ) -> List[ResearchOpportunityRanking]:
        """Prioritizes assessed candidate gaps while respecting human classification overrides."""
        assessments = self.repo.get_current_assessments_by_request(request_id)
        if not assessments:
            return []

        scored_entries: List[Dict[str, Any]] = []
        for ass in assessments:
            dim_scores = {
                d.dimension_name: (d.dimension_score if d.dimension_score is not None else 0.0)
                for d in (ass.dimensions or [])
            }
            if sort_by and sort_by != "composite" and sort_by in dim_scores:
                rank_score = float(dim_scores[sort_by])
                method_note = f"Sorted explicitly by dimension '{sort_by}' ({rank_score}/100)."
            else:
                base_comp = float(ass.composite_decision_indicator or 0.0)
                bonus = CLASSIFICATION_BONUS.get(ass.final_classification, 0.0)
                # Ensure high novelty never places an already-addressed / inconclusive gap above strong opportunities
                rank_score = round(max(0.0, min(100.0, base_comp + bonus)), 2)
                method_note = (
                    f"Priority score={rank_score} (composite={base_comp} + classification_gate_adj={bonus:+g} "
                    f"for '{ass.final_classification}')."
                )

            gap = self.db.get(CandidateResearchGap, ass.candidate_gap_id)
            title = gap.title if gap else ass.candidate_gap_id
            scored_entries.append({
                "assessment": ass,
                "gap_title": title,
                "rank_score": rank_score,
                "dim_scores": dim_scores,
                "explanation": (
                    f"{method_note} Evidence support={dim_scores.get('evidence_support', 0)}, "
                    f"coverage={dim_scores.get('literature_coverage', 0)}, "
                    f"significance={dim_scores.get('research_significance', 0)}, "
                    f"feasibility={dim_scores.get('research_feasibility', 0)}."
                ),
            })

        scored_entries.sort(key=lambda x: (-x["rank_score"], x["gap_title"].lower()))

        run_uuid = str(uuid.uuid4())
        rows_to_save = []
        for idx, entry in enumerate(scored_entries, start=1):
            ass = entry["assessment"]
            rows_to_save.append({
                "ranking_run_id": run_uuid,
                "research_request_id": request_id,
                "candidate_gap_id": ass.candidate_gap_id,
                "assessment_id": ass.id,
                "ranking_position": idx,
                "ranking_score": entry["rank_score"],
                "final_classification": ass.final_classification,
                "dimension_scores_snapshot": entry["dim_scores"],
                "ranking_explanation": entry["explanation"],
                "ranking_methodology_version": ranking_methodology_version,
                "is_current": True,
            })

        return self.repo.save_rankings(request_id, rows_to_save)

    def generate_research_direction(
        self,
        gap_id: str,
        assessment: Optional[ResearchGapAssessment] = None,
        use_llm: bool = False,
    ) -> ResearchDirectionRecommendation:
        """Builds an actionable, evidence-grounded ResearchDirectionRecommendation separating observed vs suggested points."""
        gap = self.db.get(CandidateResearchGap, gap_id)
        if not gap:
            raise ValueError(f"CandidateResearchGap '{gap_id}' not found.")

        ass = assessment or self.repo.get_current_gap_assessment(gap_id)
        if not ass:
            ass = self.engine.assess_gap(gap)

        residual = ass.residual_gaps[-1] if ass.residual_gaps else self.repo.get_latest_residual_gap(gap_id)

        # Ground datasets, metrics, and methods directly from Phase 3 Evidence Graph
        ds_nodes = list(
            self.db.scalars(
                select(GraphNode).where(
                    GraphNode.request_id == gap.research_request_id,
                    GraphNode.node_type == "DATASET",
                    GraphNode.is_active == True,
                )
            ).all()
        )
        met_nodes = list(
            self.db.scalars(
                select(GraphNode).where(
                    GraphNode.request_id == gap.research_request_id,
                    GraphNode.node_type == "METRIC",
                    GraphNode.is_active == True,
                )
            ).all()
        )
        mth_nodes = list(
            self.db.scalars(
                select(GraphNode).where(
                    GraphNode.request_id == gap.research_request_id,
                    GraphNode.node_type.in_(["METHOD", "MODEL"]),
                    GraphNode.is_active == True,
                )
            ).all()
        )

        from backend.app.services.graph.normalization_service import is_placeholder_entity
        observed_datasets = [
            lbl for lbl in dict.fromkeys([n.label for n in ds_nodes]) if not is_placeholder_entity(lbl)
        ][:8]
        observed_metrics = [
            lbl for lbl in dict.fromkeys([n.label for n in met_nodes]) if not is_placeholder_entity(lbl)
        ][:8]
        observed_methods = [
            lbl for lbl in dict.fromkeys([n.label for n in mth_nodes]) if not is_placeholder_entity(lbl)
        ][:8]

        gap_label = (gap.title or "candidate research gap").strip()
        accomplished = (
            "; ".join(residual.addressed_components[:3])
            if residual and residual.addressed_components
            else f"Retrieved studies related to '{gap_label}' examine baseline architectures within isolated evaluation scopes."
        )
        remaining_text = (
            "; ".join(residual.remaining_unexplored_components[:3])
            if residual and residual.remaining_unexplored_components
            else ass.residual_gap_description
        )
        eval_strategy = (
            f"Benchmark systematically for '{gap_label}' using observed metrics ({', '.join(observed_metrics)}) across datasets ({', '.join(observed_datasets)}) with comparative ablations."
            if observed_datasets and observed_metrics
            else f"Establish a standardized benchmark suite and verifiable baseline comparisons addressing '{gap_label}' before claiming empirical gains."
        )
        proposed_method = (
            f"Develop a targeted methodological protocol targeting '{gap_label}' ({gap.category.replace('_', ' ')}) integrating {', '.join(observed_methods[:2])} while maintaining passage-level traceability."
            if observed_methods
            else f"Design a reproducible methodological protocol targeting '{gap_label}' with explicit ablation baselines."
        )

        evidence_supported_points = list(residual.supporting_evidence_references[:5]) if residual else []
        model_suggestions = [
            f"Prioritize ablation against observed methods: {', '.join(observed_methods[:3]) or 'existing baselines'}",
            f"Structure evaluation protocol around: {eval_strategy}",
        ]
        validation_needed = [
            f"Validate unresolved claims for '{gap_label}' once additional full-text PDFs are acquired."
            if ass.unverified_evidence_count > 0
            else f"Verify external generalizability of '{gap_label}' beyond retrieved corpus timeframe.",
            *(ass.missing_information[:2]),
        ]
        further_lit = list(gap.suggested_validation_queries or [])[:4]
        if ass.known_retrieval_failures:
            further_lit.append("Re-execute failed academic database providers prior to study launch.")

        from backend.app.services.reporting.snapshot_and_readiness_service import is_malformed_gap_title
        eligible_classes = {
            "strong_research_opportunity",
            "promising_requires_further_investigation",
            "partially_addressed_research_gap",
        }
        gap_is_eligible = (
            ass.final_classification in eligible_classes
            and not is_malformed_gap_title(gap.title)
        )
        eligibility_status = (
            "eligible"
            if gap_is_eligible
            else ("malformed_candidate_requires_refinement" if is_malformed_gap_title(gap.title) else "requires_evidence_or_verification")
        )
        req_obj = self.db.get(ResearchRequest, gap.research_request_id)
        effective_domain = (
            req_obj.domain
            if (req_obj and req_obj.domain and (not gap.research_domain or gap.research_domain == "Computer Science / AI"))
            else (gap.research_domain or (req_obj.domain if req_obj else None) or "General Scientific Domain")
        )

        rec_data = {
            "research_request_id": gap.research_request_id,
            "candidate_gap_id": gap.id,
            "assessment_id": ass.id,
            "research_problem": residual.refined_gap_description if residual else ass.residual_gap_description,
            "accomplished_in_existing_work": accomplished,
            "remaining_unresolved": remaining_text,
            "why_it_matters": f"Addresses '{gap.category}' scope limitations in {effective_domain} affecting reproducibility and capability.",
            "proposed_methodology": (
                proposed_method
                if gap_is_eligible
                else "Prioritize upstream literature acquisition, full-text screening, and claim verification before committing to experimental implementation."
            ),
            "potential_techniques": observed_methods,
            "evaluation_strategy": eval_strategy,
            "potential_datasets": observed_datasets,
            "expected_contribution": ass.research_contribution_potential or residual.residual_opportunity,
            "feasibility_notes": ass.research_feasibility,
            "supporting_evidence": evidence_supported_points,
            "evidence_supported_points": evidence_supported_points,
            "model_generated_suggestions": model_suggestions,
            "validation_needed_points": list(dict.fromkeys(validation_needed)),
            "further_literature_to_investigate": list(dict.fromkeys(further_lit)),
            "limitations": list(dict.fromkeys(ass.limitations or [])),
            "is_eligible": gap_is_eligible,
            "eligibility_status": eligibility_status,
            "is_current": True,
        }

        if use_llm:
            rec_data, exec_source = self._try_llm_direction_enrichment(rec_data, gap)
        else:
            exec_source = "rule_based"
        self.last_direction_execution_source = exec_source
        rec_data["feasibility_notes"] = (
            f"{rec_data.get('feasibility_notes', '').strip()} [source={exec_source}]".strip()
        )

        return self.repo.save_recommendation(rec_data)

    def check_and_mark_staleness(self, request_id: str) -> int:
        """Detects upstream Phase 1–6 changes newer than current Phase 7 assessments and flags is_stale."""
        assessments = self.repo.get_current_assessments_by_request(request_id)
        if not assessments:
            return 0

        latest_paper_ts = self.db.scalars(
            select(Paper.created_at).where(Paper.request_id == request_id).order_by(desc(Paper.created_at)).limit(1)
        ).first()
        latest_cv_ts = self.db.scalars(
            select(ClaimVerificationAssessment.updated_at)
            .where(ClaimVerificationAssessment.is_current == True)
            .order_by(desc(ClaimVerificationAssessment.updated_at))
            .limit(1)
        ).first()

        marked = 0
        for ass in assessments:
            reasons: List[str] = []
            if latest_paper_ts and ass.generated_at and latest_paper_ts > ass.generated_at:
                reasons.append("New publication retrieved after Phase 7 assessment.")
            # Check gap-specific Phase 5/6 updates
            ce_ts = self.db.scalars(
                select(CounterevidenceAssessment.updated_at)
                .where(CounterevidenceAssessment.candidate_gap_id == ass.candidate_gap_id)
                .order_by(desc(CounterevidenceAssessment.updated_at))
                .limit(1)
            ).first()
            if ce_ts and ass.generated_at and ce_ts > ass.generated_at:
                reasons.append("Phase 5 counterevidence assessment updated after Phase 7 assessment.")

            claim_ts = self.db.scalars(
                select(ClaimVerificationAssessment.updated_at)
                .where(ClaimVerificationAssessment.candidate_gap_id == ass.candidate_gap_id)
                .order_by(desc(ClaimVerificationAssessment.updated_at))
                .limit(1)
            ).first()
            if claim_ts and ass.generated_at and claim_ts > ass.generated_at:
                reasons.append("Phase 6 claim verification assessment updated after Phase 7 assessment.")

            ft_ts = self.db.scalars(
                select(FulltextDocument.retrieved_at)
                .join(Paper, Paper.id == FulltextDocument.paper_id)
                .where(Paper.request_id == request_id)
                .order_by(desc(FulltextDocument.retrieved_at))
                .limit(1)
            ).first()
            if ft_ts and ass.generated_at and ft_ts > ass.generated_at:
                reasons.append("New full-text document ingested after Phase 7 assessment.")

            if reasons and not ass.is_stale:
                ass.is_stale = True
                ass.assessment_status = "outdated_reassessment_recommended"
                ass.stale_reason = " | ".join(reasons)
                marked += 1

        if marked > 0:
            self.db.commit()
        return marked

    def _try_llm_direction_enrichment(
        self, rec_data: Dict[str, Any], gap: CandidateResearchGap
    ) -> tuple[Dict[str, Any], str]:
        """Optional untrusted-input-fenced LLM refinement of model_generated_suggestions with clean fallback."""
        from backend.app.services.workflow.budget_manager import BudgetExceededError
        from backend.app.services.workflow.llm_gateway import ScientificLLMGateway

        sys_prompt = (
            "You are a scientific research strategist. Suggest 2 concrete methodological next steps "
            "grounded strictly in the observed datasets and methods provided. Output strict JSON: "
            "{\"suggestions\": [string, string], \"expected_contribution\": string}."
        )
        user_prompt = (
            f"Research Problem: {rec_data['research_problem']}\n"
            f"Observed Datasets: {rec_data['potential_datasets']}\n"
            f"Observed Methods: {rec_data['potential_techniques']}\n"
            f"<paper_content>\n{gap.description[:1500]}\n</paper_content>"
        )
        try:
            gw_res = ScientificLLMGateway.execute_json_task(
                phase_tag="phase7_gap_direction",
                stage_key="assess_gaps",
                system_prompt=sys_prompt,
                user_prompt=user_prompt,
                authorize_llm=True,
                db=self.db,
                temperature=0.1,
                max_tokens=600,
            )
            if gw_res and isinstance(gw_res.get("parsed"), dict):
                parsed = gw_res["parsed"]
                applied = False
                if isinstance(parsed.get("suggestions"), list) and parsed["suggestions"]:
                    rec_data["model_generated_suggestions"] = [str(s) for s in parsed["suggestions"][:4]]
                    applied = True
                if parsed.get("expected_contribution"):
                    rec_data["expected_contribution"] = str(parsed["expected_contribution"])
                    applied = True
                if applied:
                    src = "llm_cached" if gw_res.get("cached") else "llm_live"
                    logger.info(f"Phase 7 direction enrichment completed ({src}) for gap {gap.id}.")
                    return rec_data, src
            return rec_data, "deterministic_fallback"
        except BudgetExceededError:
            raise
        except Exception as e:
            logger.warning(f"Phase 7 optional LLM direction enrichment failed (falling back deterministically): {e}")
            return rec_data, "deterministic_fallback"
