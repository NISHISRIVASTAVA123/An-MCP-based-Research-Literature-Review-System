"""Agent 5: Claim Verification Synthesis Engine & Pipeline Orchestrator (Phase 6).

Aggregates classified graph evidence and contradiction analyses into transparent,
auditable claim-level verification outcomes across 6 outcome categories without
silently overwriting conflicting or insufficient evidence, and produces strictly
pre-Phase-7 ClaimVerificationReports.
"""

from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.models.synthesis import CandidateResearchGap
from backend.app.models.claim_verification import (
    ClaimVerificationRun,
    ResearchClaim,
    ClaimEvidenceRelationship,
    ClaimVerificationAssessment,
    EvidenceContradiction,
    ClaimVerificationReport,
)
from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository
from backend.app.services.verification.claim_decomposer import ClaimDecompositionAgent
from backend.app.services.verification.graph_traversal_service import EvidenceGraphTraversalService
from backend.app.services.verification.evidence_classifier import EvidenceClassificationAgent
from backend.app.services.verification.contradiction_analyzer import ContradictionAnalysisAgent
from backend.app.core.logging import logger


EVIDENCE_LEVEL_RANK = {
    "level_1_fulltext_verified": 1,
    "level_2_fulltext_unverified": 2,
    "level_3_abstract_supported": 3,
    "level_4_metadata_only": 4,
    "level_5_model_inference": 5,
}

STRENGTH_RANK = {
    "strong": 1,
    "moderate": 2,
    "weak": 3,
    "insufficient": 4,
}


class ClaimVerificationOrchestrator:
    """Coordinates Agents 1–5 to verify research claims against the evidence graph."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = ClaimVerificationRepository(db)
        self.decomposer = ClaimDecompositionAgent(db)
        self.traversal = EvidenceGraphTraversalService(db)
        self.classifier = EvidenceClassificationAgent(db)
        self.contradiction_analyzer = ContradictionAnalysisAgent(db)

    def verify_request(
        self,
        request_id: str,
        initiated_by: str = "researcher",
        max_traversal_depth: int = 2,
        use_llm: bool = False,
        model_version: str = "deterministic-verifier-v1.0",
        prompt_version: str = "v1.0-claim-verify",
    ) -> ClaimVerificationRun:
        """Runs evidence-graph-based claim verification across all candidate gaps in a request."""
        gaps = list(
            self.db.scalars(
                select(CandidateResearchGap)
                .where(CandidateResearchGap.research_request_id == request_id)
                .order_by(CandidateResearchGap.created_at.asc())
            ).all()
        )
        if not gaps:
            raise ValueError(f"No CandidateResearchGap records found for request '{request_id}'.")

        run = self.repo.create_run(
            research_request_id=request_id,
            candidate_gap_id=None,
            initiated_by=initiated_by,
            configuration_snapshot={
                "max_traversal_depth": max_traversal_depth,
                "use_llm": use_llm,
                "model_version": model_version,
                "prompt_version": prompt_version,
                "gap_count": len(gaps),
            },
        )
        return self._execute_for_gaps(
            run=run,
            gaps=gaps,
            max_traversal_depth=max_traversal_depth,
            use_llm=use_llm,
            model_version=model_version,
            prompt_version=prompt_version,
        )

    def verify_gap(
        self,
        gap_id: str,
        initiated_by: str = "researcher",
        max_traversal_depth: int = 2,
        use_llm: bool = False,
        model_version: str = "deterministic-verifier-v1.0",
        prompt_version: str = "v1.0-claim-verify",
    ) -> ClaimVerificationRun:
        """Runs evidence-graph-based claim verification for a single CandidateResearchGap."""
        gap = self.db.get(CandidateResearchGap, gap_id)
        if not gap:
            raise ValueError(f"CandidateResearchGap '{gap_id}' not found.")

        run = self.repo.create_run(
            research_request_id=gap.research_request_id,
            candidate_gap_id=gap.id,
            initiated_by=initiated_by,
            configuration_snapshot={
                "max_traversal_depth": max_traversal_depth,
                "use_llm": use_llm,
                "model_version": model_version,
                "prompt_version": prompt_version,
            },
        )
        return self._execute_for_gaps(
            run=run,
            gaps=[gap],
            max_traversal_depth=max_traversal_depth,
            use_llm=use_llm,
            model_version=model_version,
            prompt_version=prompt_version,
        )

    def verify_single_claim(
        self,
        claim_id: str,
        verification_run_id: Optional[str] = None,
        initiated_by: str = "researcher",
        max_traversal_depth: int = 2,
        use_llm: bool = False,
        model_version: str = "deterministic-verifier-v1.0",
        prompt_version: str = "v1.0-claim-verify",
        preserve_human_override: bool = True,
    ) -> ClaimVerificationAssessment:
        """Executes graph retrieval, classification, contradiction analysis, and synthesis for 1 claim."""
        claim = self.db.get(ResearchClaim, claim_id)
        if not claim:
            raise ValueError(f"ResearchClaim '{claim_id}' not found.")

        owns_run = verification_run_id is None
        run = None
        if owns_run:
            run = self.repo.create_run(
                research_request_id=claim.research_request_id,
                candidate_gap_id=claim.candidate_gap_id,
                initiated_by=initiated_by,
                configuration_snapshot={"single_claim_id": claim.id, "max_traversal_depth": max_traversal_depth},
            )
            verification_run_id = run.id

        try:
            # 1. Traverse graph
            trav_res = self.traversal.retrieve_evidence_for_claim(
                claim, max_depth=max_traversal_depth
            )
            # 2. Classify evidence items
            rels = self.classifier.classify_and_persist_candidates(
                claim, trav_res["candidates"], use_llm=use_llm
            )
            # Fetch all current relationships for claim (respecting prior reviewer rejections)
            all_rels = self.repo.get_relationships_by_claim(claim.id, include_rejected=False)
            # 3. Contradiction analysis
            contradictions = self.contradiction_analyzer.analyze_claim_contradictions(
                claim, all_rels, verification_run_id=verification_run_id
            )
            # 4. Synthesize claim verdict
            assessment = self._synthesize_claim_assessment(
                claim=claim,
                relationships=all_rels,
                contradictions=contradictions,
                verification_run_id=verification_run_id,
                traversal_strategy=trav_res["traversal_strategy"],
                traversal_summary=trav_res["traversal_summary"],
                model_version=model_version,
                prompt_version=prompt_version,
                preserve_human_override=preserve_human_override,
            )
            if owns_run and run:
                self._generate_gap_report(
                    gap=self.db.get(CandidateResearchGap, claim.candidate_gap_id),
                    verification_run_id=verification_run_id,
                )
                self.repo.update_run_status(
                    run.id, "completed", total_gaps=1, total_claims=1, contradictions=len(contradictions)
                )
            return assessment
        except Exception as e:
            if owns_run and run:
                self.repo.update_run_status(run.id, "failed", error_message=str(e))
            raise

    def reassess_claim(
        self,
        claim_id: str,
        initiated_by: str = "researcher",
        revised_claim_text: Optional[str] = None,
        revised_claim_type: Optional[str] = None,
        max_traversal_depth: int = 2,
    ) -> ClaimVerificationAssessment:
        """Re-verifies a claim (optionally after claim wording revision) preserving historical runs."""
        claim = self.repo.get_claim(claim_id)
        if not claim:
            raise ValueError(f"ResearchClaim '{claim_id}' not found.")
        if revised_claim_text and revised_claim_text.strip():
            claim.claim_text = revised_claim_text.strip()
            claim.normalized_claim = self.decomposer.normalize_claim_text(revised_claim_text)
            claim.atomic_claim_description = revised_claim_text.strip()
            claim.version += 1
        if revised_claim_type and revised_claim_type.strip():
            claim.claim_type = revised_claim_type.strip()
        self.db.commit()
        return self.verify_single_claim(
            claim_id=claim.id,
            initiated_by=initiated_by,
            max_traversal_depth=max_traversal_depth,
            preserve_human_override=False,
        )

    def _execute_for_gaps(
        self,
        run: ClaimVerificationRun,
        gaps: List[CandidateResearchGap],
        max_traversal_depth: int,
        use_llm: bool,
        model_version: str,
        prompt_version: str,
    ) -> ClaimVerificationRun:
        total_claims = 0
        total_contradictions = 0

        try:
            self.repo.update_run_status(run.id, "decomposing_claims")
            for gap in gaps:
                claims = self.decomposer.decompose_gap(gap.id)

                for claim in claims:
                    self.repo.update_run_status(run.id, "traversing_graph")
                    trav_res = self.traversal.retrieve_evidence_for_claim(
                        claim, max_depth=max_traversal_depth
                    )

                    self.repo.update_run_status(run.id, "classifying_evidence")
                    self.classifier.classify_and_persist_candidates(
                        claim, trav_res["candidates"], use_llm=use_llm
                    )

                    active_rels = self.repo.get_relationships_by_claim(claim.id, include_rejected=False)

                    self.repo.update_run_status(run.id, "analyzing_contradictions")
                    contradictions = self.contradiction_analyzer.analyze_claim_contradictions(
                        claim, active_rels, verification_run_id=run.id
                    )
                    total_contradictions += len(contradictions)

                    self.repo.update_run_status(run.id, "verifying_claims")
                    self._synthesize_claim_assessment(
                        claim=claim,
                        relationships=active_rels,
                        contradictions=contradictions,
                        verification_run_id=run.id,
                        traversal_strategy=trav_res["traversal_strategy"],
                        traversal_summary=trav_res["traversal_summary"],
                        model_version=model_version,
                        prompt_version=prompt_version,
                    )
                    total_claims += 1

                self.repo.update_run_status(run.id, "generating_report")
                self._generate_gap_report(gap=gap, verification_run_id=run.id)

            self.repo.update_run_status(
                run.id,
                "completed",
                total_gaps=len(gaps),
                total_claims=total_claims,
                contradictions=total_contradictions,
            )
            return self.repo.get_run(run.id)
        except Exception as e:
            logger.error(f"Claim verification run {run.id} failed: {e}", exc_info=True)
            self.repo.update_run_status(run.id, "failed", error_message=str(e))
            raise

    def _synthesize_claim_assessment(
        self,
        claim: ResearchClaim,
        relationships: List[ClaimEvidenceRelationship],
        contradictions: List[EvidenceContradiction],
        verification_run_id: str,
        traversal_strategy: str,
        traversal_summary: Dict[str, Any],
        model_version: str,
        prompt_version: str,
        preserve_human_override: bool = True,
    ) -> ClaimVerificationAssessment:
        """Applies explicit verification rules to produce an explainable, traceable verdict."""
        # Preserve human-reviewed verdicts if a previous assessment was confirmed/overridden/flagged
        existing_current = self.repo.get_current_assessment(claim.id)
        if (
            preserve_human_override
            and existing_current
            and existing_current.human_review_status in ("confirmed", "overridden", "flagged")
        ):
            logger.info(
                f"Preserving human-reviewed claim assessment {existing_current.id} "
                f"(status={existing_current.human_review_status}) for claim {claim.id}."
            )
            return existing_current

        supporting = [r for r in relationships if r.evidence_classification == "supporting"]
        partial_sup = [r for r in relationships if r.evidence_classification == "partially_supporting"]
        contradicting = [r for r in relationships if r.evidence_classification == "contradicting"]
        partial_con = [r for r in relationships if r.evidence_classification == "partially_contradicting"]
        qualifying = [r for r in relationships if r.evidence_classification == "qualifying"]
        neutral_or_insuff = [
            r for r in relationships
            if r.evidence_classification in ("neutral_or_related", "insufficient")
        ]

        # Credible evidence requires at least weak/moderate/strong classification & Level 1-3 text
        credible_sup = [
            r for r in supporting
            if r.evidence_strength in ("strong", "moderate")
            and r.evidence_level in ("level_1_fulltext_verified", "level_2_fulltext_unverified", "level_3_abstract_supported")
        ]
        credible_con = [
            r for r in contradicting
            if r.evidence_strength in ("strong", "moderate")
            and r.evidence_level in ("level_1_fulltext_verified", "level_2_fulltext_unverified", "level_3_abstract_supported")
        ]
        credible_qual = [
            r for r in qualifying
            if r.evidence_level in ("level_1_fulltext_verified", "level_2_fulltext_unverified", "level_3_abstract_supported")
        ]
        direct_contradictions = [
            c for c in contradictions
            if c.contradiction_type in ("direct_methodological_contradiction", "contradictory_empirical_findings")
        ]
        scope_or_context_diffs = [
            c for c in contradictions
            if c.contradiction_type in ("different_research_scopes", "context_dependent_disagreement")
        ]

        unresolved_questions: List[str] = []
        known_limitations: List[str] = []

        # Verdict State Machine (Strictly Non-Fabricating & Transparent)
        if (credible_sup or partial_sup) and (credible_con or direct_contradictions):
            outcome = "conflicting_evidence"
            explanation = (
                f"Conflicting evidence detected: {len(supporting) + len(partial_sup)} supporting item(s) coexist with "
                f"{len(contradicting) + len(partial_con)} contradicting item(s) across {len(contradictions)} cross-paper pair(s). "
                "The conflict cannot be automatically resolved without deeper experimental inspection."
            )
            unresolved_questions.append("Inspect opposing publications side-by-side to determine whether assumptions or protocols differ.")
        elif credible_con and not credible_sup and not partial_sup:
            outcome = "contradicted"
            explanation = (
                f"Direct credible evidence ({len(credible_con)} publication(s), highest level "
                f"{self._highest_level(credible_con)}) challenges the claim assertion without credible counter-support. "
                "Note: this refutes the specific atomic assertion in reviewed literature, not necessarily the entire broader topic."
            )
        elif (credible_qual or ((supporting or partial_sup) and (qualifying or scope_or_context_diffs))) and not credible_con:
            outcome = "qualified"
            explanation = (
                f"Claim requires narrower scope or domain qualification: {len(supporting) + len(partial_sup)} supporting item(s) "
                f"and {len(qualifying)} qualifying evidence item(s) across {len(scope_or_context_diffs)} scope/context difference(s)."
            )
            unresolved_questions.append("Refine claim domain, timeframe, or dataset conditions to match qualifying boundaries.")
        elif (partial_sup or (supporting and partial_con)) and not credible_con:
            outcome = "partially_supported"
            explanation = (
                f"Claim is only partially supported ({len(supporting)} full support, {len(partial_sup)} partial support, "
                f"{len(partial_con)} partial contradiction); remaining claim assertions lack full-text verification."
            )
            unresolved_questions.append("Verify unaddressed sub-components or retrieve full text for abstract-only items.")
        elif supporting and not contradicting and not partial_con:
            # Verify at least one item is Level 1-3 (metadata-only cannot produce 'supported')
            non_meta = [
                r for r in supporting
                if r.evidence_level in ("level_1_fulltext_verified", "level_2_fulltext_unverified", "level_3_abstract_supported")
            ]
            if non_meta:
                outcome = "supported"
                explanation = (
                    f"Available verified literature consistently supports this claim ({len(non_meta)} supporting evidence item(s), "
                    "zero contradictions detected within examined corpus). Support reflects examined evidence rather than universal proof."
                )
                if all(r.evidence_level == "level_3_abstract_supported" for r in non_meta):
                    known_limitations.append("Support relies strictly on abstract-level passages; full-text verification unavailable.")
            else:
                outcome = "insufficient_evidence"
                explanation = "Candidate support rests solely on metadata or unverified inferences, which is insufficient to verify the claim."
        else:
            outcome = "insufficient_evidence"
            explanation = (
                f"Insufficient verifiable evidence ({len(relationships)} examined relationship(s); "
                f"{len(neutral_or_insuff)} neutral/insufficient). Lack of evidence does not prove the research gap invalid."
            )
            unresolved_questions.append("Retrieve full-text manuscripts or broaden evidence graph coverage.")

        # Aggregate counts & metadata
        highest_level = self._highest_level(relationships)
        overall_strength = self._overall_strength(relationships, outcome)
        source_status = (
            "fulltext_verified"
            if highest_level == "level_1_fulltext_verified"
            else "abstract_supported"
            if highest_level == "level_3_abstract_supported"
            else "partial_or_unverified"
        )
        related_pubs = list(dict.fromkeys([r.paper_id for r in relationships]))

        if any(r.evidence_level == "level_3_abstract_supported" for r in relationships):
            known_limitations.append("Contains abstract-only (Level 3) evidence items.")
        if any(r.evidence_level == "level_4_metadata_only" for r in relationships):
            known_limitations.append("Contains metadata-only (Level 4) records excluded from authoritative verdict.")

        uncertainty_notes = (
            f"Evaluated {len(relationships)} graph/corpus evidence items across {len(related_pubs)} distinct papers "
            f"using {traversal_strategy}."
        )

        assessment_payload = {
            "claim_id": claim.id,
            "candidate_gap_id": claim.candidate_gap_id,
            "verification_run_id": verification_run_id,
            "verification_outcome": outcome,
            "original_automated_outcome": outcome,
            "explanation": explanation,
            "supporting_evidence_count": len(supporting) + len(partial_sup),
            "contradicting_evidence_count": len(contradicting) + len(partial_con),
            "qualifying_evidence_count": len(qualifying),
            "neutral_evidence_count": len(neutral_or_insuff),
            "supporting_evidence_ids": [r.id for r in supporting + partial_sup],
            "contradicting_evidence_ids": [r.id for r in contradicting + partial_con],
            "qualifying_evidence_ids": [r.id for r in qualifying],
            "neutral_evidence_ids": [r.id for r in neutral_or_insuff],
            "evidence_strength": overall_strength,
            "highest_evidence_level": highest_level,
            "source_verification_status": source_status,
            "traversal_strategy": traversal_strategy,
            "traversal_summary": traversal_summary,
            "related_publication_ids": related_pubs,
            "unresolved_questions": unresolved_questions,
            "known_limitations": list(dict.fromkeys(known_limitations)),
            "uncertainty_notes": uncertainty_notes,
            "model_version": model_version,
            "prompt_version": prompt_version,
            "human_review_status": "pending_review",
            "is_current": True,
        }
        return self.repo.save_assessment(assessment_payload)

    def _generate_gap_report(
        self,
        gap: Optional[CandidateResearchGap],
        verification_run_id: str,
    ) -> Optional[ClaimVerificationReport]:
        """Aggregates atomic claim verdicts into a factual Phase 6 ClaimVerificationReport (NO Phase 7 scoring)."""
        if not gap:
            return None

        claims = self.repo.get_claims_by_gap(gap.id)
        counts = {
            "supported": 0,
            "contradicted": 0,
            "partially_supported": 0,
            "qualified": 0,
            "insufficient_evidence": 0,
            "conflicting_evidence": 0,
        }
        contradictions_total = 0
        limitations_agg: List[str] = []

        for c in claims:
            ass = self.repo.get_current_assessment(c.id)
            if ass:
                out = ass.verification_outcome
                if out in counts:
                    counts[out] += 1
                limitations_agg.extend(ass.known_limitations or [])
            contradictions_total += len(self.repo.get_contradictions_by_claim(c.id))

        summary = (
            f"Evaluated {len(claims)} atomic claims decomposed from candidate gap '{gap.title}': "
            f"{counts['supported']} supported, {counts['contradicted']} contradicted, "
            f"{counts['partially_supported']} partially supported, {counts['qualified']} qualified, "
            f"{counts['conflicting_evidence']} conflicting evidence, "
            f"{counts['insufficient_evidence']} insufficient evidence. "
            f"Detected {contradictions_total} cross-paper contradiction/divergence pair(s). "
            "Requires Phase 7 coverage-aware assessment before final research-gap classification."
        )

        return self.repo.save_report(
            {
                "research_request_id": gap.research_request_id,
                "candidate_gap_id": gap.id,
                "verification_run_id": verification_run_id,
                "total_claims": len(claims),
                "supported_claims": counts["supported"],
                "contradicted_claims": counts["contradicted"],
                "partially_supported_claims": counts["partially_supported"],
                "qualified_claims": counts["qualified"],
                "insufficient_evidence_claims": counts["insufficient_evidence"],
                "conflicting_evidence_claims": counts["conflicting_evidence"],
                "contradictions_count": contradictions_total,
                "summary": summary,
                "limitations": list(dict.fromkeys(limitations_agg)),
            }
        )

    def _highest_level(self, rels: List[ClaimEvidenceRelationship]) -> str:
        if not rels:
            return "level_4_metadata_only"
        return min(rels, key=lambda r: EVIDENCE_LEVEL_RANK.get(r.evidence_level, 9)).evidence_level

    def _overall_strength(self, rels: List[ClaimEvidenceRelationship], outcome: str) -> str:
        if outcome == "insufficient_evidence" or not rels:
            return "insufficient"
        relevant = [
            r for r in rels
            if r.evidence_classification not in ("neutral_or_related", "insufficient")
        ]
        if not relevant:
            return "insufficient"
        return min(relevant, key=lambda r: STRENGTH_RANK.get(r.evidence_strength, 9)).evidence_strength
