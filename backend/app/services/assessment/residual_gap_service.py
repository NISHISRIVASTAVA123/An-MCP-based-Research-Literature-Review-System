"""Residual Research-Gap Identification & Refinement Engine (Phase 7).

Inspects Phase 4 CandidateResearchGap, Phase 5 Counterevidence assessments,
and Phase 6 ClaimVerificationAssessment outcomes to isolate what existing
literature has already solved vs what meaningful research gap genuinely remains.
Preserves original descriptions intact alongside versioned refinements.
"""

from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.models.paper import Paper
from backend.app.models.synthesis import CandidateResearchGap, GapEvidenceLink
from backend.app.models.counterevidence import (
    CounterevidenceAssessment,
    CounterevidenceProfile,
)
from backend.app.models.claim_verification import (
    ResearchClaim,
    ClaimVerificationAssessment,
    ClaimEvidenceRelationship,
)


class ResidualGapService:
    """Computes residual gap boundaries and non-destructive refinements per candidate gap."""

    def __init__(self, db: Session):
        self.db = db

    def analyze_residual_gap(
        self,
        gap: CandidateResearchGap,
        coverage_limitations: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Distills addressed vs unexplored components from actual Phases 4–6 evidence."""
        claims = list(
            self.db.scalars(
                select(ResearchClaim)
                .where(ResearchClaim.candidate_gap_id == gap.id)
                .order_by(ResearchClaim.order_index.asc())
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
        gap_links = list(
            self.db.scalars(
                select(GapEvidenceLink).where(GapEvidenceLink.candidate_gap_id == gap.id)
            ).all()
        )

        orig_supporting_claims: List[str] = [c.claim_text for c in claims] if claims else [gap.title]
        contradicted_claims: List[str] = []
        qualified_claims: List[str] = []
        remaining_supported_claims: List[str] = []
        unresolved_claims: List[str] = []

        addressed_components: List[str] = []
        remaining_unexplored: List[str] = []
        relevant_counterevidence: List[str] = []
        supporting_refs: List[str] = []

        for gl in gap_links:
            paper = self.db.get(Paper, gl.paper_id)
            title = paper.title if paper else gl.paper_id
            supporting_refs.append(f"{title} ({gl.relationship_type})")

        for c in claims:
            cur = self.db.scalars(
                select(ClaimVerificationAssessment)
                .where(
                    ClaimVerificationAssessment.claim_id == c.id,
                    ClaimVerificationAssessment.is_current == True,
                )
                .limit(1)
            ).first()
            outcome = cur.verification_outcome if cur else "unassessed"

            if outcome == "contradicted":
                contradicted_claims.append(c.claim_text)
                addressed_components.append(f"Contradicted assertion: {c.atomic_claim_description}")
            elif outcome == "qualified":
                qualified_claims.append(c.claim_text)
                remaining_unexplored.append(f"Scope-qualified component requiring narrower targeting: {c.atomic_claim_description}")
            elif outcome == "supported":
                remaining_supported_claims.append(c.claim_text)
                remaining_unexplored.append(f"Supported open assertion: {c.atomic_claim_description}")
            elif outcome == "partially_supported":
                remaining_supported_claims.append(c.claim_text)
                remaining_unexplored.append(
                    f"Partially supported assertion (requires further verification): {c.atomic_claim_description}"
                )
            else:
                unresolved_claims.append(c.claim_text)
                remaining_unexplored.append(f"Unresolved/conflicting component: {c.atomic_claim_description}")

            # Collect verified citations
            rels = list(
                self.db.scalars(
                    select(ClaimEvidenceRelationship).where(
                        ClaimEvidenceRelationship.claim_id == c.id,
                        ClaimEvidenceRelationship.is_rejected_by_reviewer == False,
                    )
                ).all()
            )
            for r in rels:
                p = self.db.get(Paper, r.paper_id)
                lbl = f"{p.title if p else r.paper_id} [{r.evidence_classification}, {r.evidence_level}]"
                if r.evidence_classification in ("supporting", "partially_supporting", "qualifying"):
                    supporting_refs.append(lbl)
                elif r.evidence_classification in ("contradicting", "partially_contradicting"):
                    relevant_counterevidence.append(lbl)

        for ce_a in ce_assessments:
            if ce_a.relevance_classification in ("direct_counterevidence", "partial_counterevidence"):
                p = self.db.get(Paper, ce_a.paper_id)
                p_title = p.title if p else ce_a.paper_id
                relevant_counterevidence.append(
                    f"{p_title} ({ce_a.relevance_classification}): {ce_a.actual_contribution_identified}"
                )
                addressed_components.append(
                    f"{p_title} addresses: {ce_a.actual_contribution_identified}"
                )

        if not remaining_unexplored and not addressed_components:
            # If Phase 6 claims haven't been run, derive residual focus from unresolved questions / limitations
            if gap.unresolved_questions:
                remaining_unexplored.extend(str(q) for q in gap.unresolved_questions[:3])
            else:
                remaining_unexplored.append(f"Original candidate problem not yet decomposed into Phase 6 claims: {gap.title}")

        addressed_components = list(dict.fromkeys(addressed_components))
        remaining_unexplored = list(dict.fromkeys(remaining_unexplored))
        relevant_counterevidence = list(dict.fromkeys(relevant_counterevidence))
        supporting_refs = list(dict.fromkeys(supporting_refs))

        # Build refined description that explicitly accounts for existing accomplishments vs remaining need
        refined_desc, residual_opp, justification = self._synthesize_refinement_narrative(
            gap=gap,
            ce_profile=ce_profile,
            addressed=addressed_components,
            remaining=remaining_unexplored,
            contradicted=contradicted_claims,
            qualified=qualified_claims,
            supported=remaining_supported_claims,
            unresolved=unresolved_claims,
        )

        return {
            "research_request_id": gap.research_request_id,
            "candidate_gap_id": gap.id,
            "original_gap_title": gap.title,
            "original_gap_description": gap.description,
            "refined_gap_description": refined_desc,
            "refinement_justification": justification,
            "original_supporting_claims": orig_supporting_claims,
            "contradicted_claims": contradicted_claims,
            "qualified_claims": qualified_claims,
            "remaining_supported_claims": remaining_supported_claims,
            "unresolved_claims": unresolved_claims,
            "addressed_components": addressed_components,
            "remaining_unexplored_components": remaining_unexplored,
            "relevant_counterevidence": relevant_counterevidence,
            "coverage_limitations": list(dict.fromkeys(coverage_limitations or [])),
            "residual_opportunity": residual_opp,
            "supporting_evidence_references": supporting_refs[:15],
        }

    def _synthesize_refinement_narrative(
        self,
        gap: CandidateResearchGap,
        ce_profile: Optional[CounterevidenceProfile],
        addressed: List[str],
        remaining: List[str],
        contradicted: List[str],
        qualified: List[str],
        supported: List[str],
        unresolved: List[str],
    ) -> tuple[str, str, str]:
        from backend.app.models.research_request import ResearchRequest
        req = self.db.get(ResearchRequest, gap.research_request_id)
        domain = (
            req.domain
            if (req and req.domain and (not gap.research_domain or gap.research_domain == "Computer Science / AI"))
            else (gap.research_domain or (req.domain if req else None) or "the target domain")
        )

        if contradicted and not supported and not qualified and not unresolved:
            refined = (
                f"Narrowed review of '{gap.title}': Retrieved counterevidence directly contradicts core assumptions "
                f"({len(contradicted)} refuted claim(s)); no substantial unresolved opportunity remains inside '{gap.scope}'."
            )
            residual_opp = "No distinct unresolved research opportunity confirmed beyond already published solutions."
            justification = "Phase 5 counterevidence and Phase 6 claim verification contradicted all tested assertions."
            return refined, residual_opp, justification

        if addressed or contradicted or qualified:
            accomplished_clause = addressed[0] if addressed else "prior studies address core architectural sub-components"
            rem_clause = "; ".join(remaining[:2]) if remaining else "rigorous cross-benchmark validation and passage-level verification"
            refined = (
                f"Refined from '{gap.title}': Although {accomplished_clause}, "
                f"specific unresolved challenges persist in {domain} regarding: {rem_clause}."
            )
            residual_opp = (
                f"Focused opportunity targeting verified residual challenges ({len(supported)} supported, "
                f"{len(qualified)} scope-qualified, {len(unresolved)} unresolved claims) while explicitly "
                f"accounting for {len(contradicted)} refuted/addressed claim(s)."
            )
            justification = (
                f"Refined original Phase 4 scope after integrating {len(addressed)} addressed component(s) and "
                f"Phase 6 verification outcomes ({len(qualified)} qualified, {len(contradicted)} contradicted)."
            )
            return refined, residual_opp, justification

        if supported:
            refined = (
                f"Verified residual formulation of '{gap.title}' in {domain}: {len(supported)} atomic claim(s) remain supported "
                f"without direct refutation ({'; '.join(remaining[:2])})."
            )
            residual_opp = (
                f"Well-grounded opportunity in {domain} supported by {len(supported)} verified claim(s) "
                + (f"plus {len(unresolved)} open claim(s) needing resolution." if unresolved else ".")
            )
            justification = "Confirmed via Phase 6 claim support with zero direct counterevidence refutations."
            return refined, residual_opp, justification

        refined = (
            f"Provisional scope refinement for '{gap.title}' in {domain}: available evidence has not yet resolved "
            f"the central atomic assertions ({len(unresolved)} insufficient/unverified claim(s))."
        )
        residual_opp = (
            "Requires expanded literature search coverage and additional verifiable full-text evidence before asserting novelty."
        )
        justification = (
            f"Insufficient decisive evidence ({len(unresolved)} unresolved claims; "
            f"Phase 5 impact={ce_profile.impact_assessment if ce_profile else 'not_run'})."
        )
        return refined, residual_opp, justification
