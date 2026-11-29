"""Database Repository for Claim Verification & Contradiction Analysis (Phase 6)."""

from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.models.base import utc_now
from backend.app.models.claim_verification import (
    ClaimVerificationRun,
    ResearchClaim,
    ClaimEvidenceRelationship,
    ClaimVerificationAssessment,
    EvidenceContradiction,
    ClaimVerificationReview,
    ClaimVerificationReport,
)


class ClaimVerificationRepository:
    """Manages transactional persistence for Phase 6 claim verification entities."""

    def __init__(self, db: Session):
        self.db = db

    # ==========================================
    # 1. Verification Run Operations
    # ==========================================

    def create_run(
        self,
        research_request_id: str,
        candidate_gap_id: Optional[str] = None,
        initiated_by: str = "researcher",
        configuration_snapshot: Optional[Dict[str, Any]] = None,
    ) -> ClaimVerificationRun:
        stmt = (
            select(ClaimVerificationRun.run_number)
            .where(ClaimVerificationRun.research_request_id == research_request_id)
            .order_by(desc(ClaimVerificationRun.run_number))
            .limit(1)
        )
        last_num = self.db.execute(stmt).scalar_one_or_none() or 0
        run = ClaimVerificationRun(
            research_request_id=research_request_id,
            candidate_gap_id=candidate_gap_id,
            run_number=last_num + 1,
            status="pending",
            initiated_by=initiated_by,
            configuration_snapshot=configuration_snapshot or {},
            started_at=utc_now(),
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return run

    def update_run_status(
        self,
        run_id: str,
        status: str,
        total_gaps: Optional[int] = None,
        total_claims: Optional[int] = None,
        contradictions: Optional[int] = None,
        error_message: Optional[str] = None,
    ) -> Optional[ClaimVerificationRun]:
        run = self.db.get(ClaimVerificationRun, run_id)
        if not run:
            return None
        run.status = status
        if total_gaps is not None:
            run.total_gaps_processed = total_gaps
        if total_claims is not None:
            run.total_claims_verified = total_claims
        if contradictions is not None:
            run.contradictions_detected = contradictions
        if error_message is not None:
            run.error_message = error_message
        if status in ("completed", "failed"):
            run.completed_at = utc_now()
        self.db.commit()
        self.db.refresh(run)
        return run

    def get_run(self, run_id: str) -> Optional[ClaimVerificationRun]:
        return self.db.get(ClaimVerificationRun, run_id)

    def get_runs_by_request(self, request_id: str) -> List[ClaimVerificationRun]:
        stmt = (
            select(ClaimVerificationRun)
            .where(ClaimVerificationRun.research_request_id == request_id)
            .order_by(desc(ClaimVerificationRun.created_at))
        )
        return list(self.db.scalars(stmt).all())

    # ==========================================
    # 2. Atomic Research Claim Operations
    # ==========================================

    def upsert_claim(self, claim_data: Dict[str, Any]) -> ResearchClaim:
        """Creates or updates an atomic claim by gap + normalized_claim key without losing history."""
        gap_id = claim_data["candidate_gap_id"]
        norm = claim_data["normalized_claim"]
        stmt = (
            select(ResearchClaim)
            .where(
                ResearchClaim.candidate_gap_id == gap_id,
                ResearchClaim.normalized_claim == norm,
            )
            .limit(1)
        )
        existing = self.db.scalars(stmt).first()
        if existing:
            existing.claim_text = claim_data.get("claim_text", existing.claim_text)
            existing.atomic_claim_description = claim_data.get(
                "atomic_claim_description", existing.atomic_claim_description
            )
            existing.claim_type = claim_data.get("claim_type", existing.claim_type)
            existing.related_methodologies = claim_data.get(
                "related_methodologies", existing.related_methodologies
            )
            existing.related_techniques = claim_data.get(
                "related_techniques", existing.related_techniques
            )
            existing.supporting_paper_ids = list(
                set((existing.supporting_paper_ids or []) + claim_data.get("supporting_paper_ids", []))
            )
            existing.supporting_evidence_ids = list(
                set((existing.supporting_evidence_ids or []) + claim_data.get("supporting_evidence_ids", []))
            )
            existing.counterevidence_ids = list(
                set((existing.counterevidence_ids or []) + claim_data.get("counterevidence_ids", []))
            )
            if claim_data.get("graph_node_id"):
                existing.graph_node_id = claim_data["graph_node_id"]
            self.db.commit()
            self.db.refresh(existing)
            return existing

        claim = ResearchClaim(**claim_data)
        self.db.add(claim)
        self.db.commit()
        self.db.refresh(claim)
        return claim

    def get_claim(self, claim_id: str) -> Optional[ResearchClaim]:
        return self.db.get(ResearchClaim, claim_id)

    def get_claims_by_gap(self, gap_id: str) -> List[ResearchClaim]:
        stmt = (
            select(ResearchClaim)
            .where(ResearchClaim.candidate_gap_id == gap_id)
            .order_by(ResearchClaim.order_index.asc(), ResearchClaim.created_at.asc())
        )
        return list(self.db.scalars(stmt).all())

    def get_claims_by_request(self, request_id: str) -> List[ResearchClaim]:
        stmt = (
            select(ResearchClaim)
            .where(ResearchClaim.research_request_id == request_id)
            .order_by(ResearchClaim.created_at.asc())
        )
        return list(self.db.scalars(stmt).all())

    # ==========================================
    # 3. Evidence Relationships Operations
    # ==========================================

    def upsert_evidence_relationship(self, rel_data: Dict[str, Any]) -> ClaimEvidenceRelationship:
        """Deduplicates evidence relationships per (claim_id, paper_id, passage_id, ce_id)."""
        claim_id = rel_data["claim_id"]
        paper_id = rel_data["paper_id"]
        ev_pass_id = rel_data.get("evidence_passage_id")
        ce_ev_id = rel_data.get("counterevidence_evidence_id")

        stmt = select(ClaimEvidenceRelationship).where(
            ClaimEvidenceRelationship.claim_id == claim_id,
            ClaimEvidenceRelationship.paper_id == paper_id,
        )
        if ev_pass_id:
            stmt = stmt.where(ClaimEvidenceRelationship.evidence_passage_id == ev_pass_id)
        elif ce_ev_id:
            stmt = stmt.where(ClaimEvidenceRelationship.counterevidence_evidence_id == ce_ev_id)
        else:
            stmt = stmt.where(
                ClaimEvidenceRelationship.evidence_passage_id.is_(None),
                ClaimEvidenceRelationship.counterevidence_evidence_id.is_(None),
            )

        existing = self.db.scalars(stmt.limit(1)).first()
        if existing:
            # Preserve human rejection status if already rejected
            if not existing.is_rejected_by_reviewer:
                for key, val in rel_data.items():
                    if hasattr(existing, key) and key not in ("id", "is_rejected_by_reviewer", "reviewer_notes"):
                        setattr(existing, key, val)
            self.db.commit()
            self.db.refresh(existing)
            return existing

        rel = ClaimEvidenceRelationship(**rel_data)
        self.db.add(rel)
        self.db.commit()
        self.db.refresh(rel)
        return rel

    def get_relationships_by_claim(
        self, claim_id: str, include_rejected: bool = True
    ) -> List[ClaimEvidenceRelationship]:
        stmt = select(ClaimEvidenceRelationship).where(ClaimEvidenceRelationship.claim_id == claim_id)
        if not include_rejected:
            stmt = stmt.where(ClaimEvidenceRelationship.is_rejected_by_reviewer == False)
        stmt = stmt.order_by(ClaimEvidenceRelationship.traversal_hop.asc(), ClaimEvidenceRelationship.created_at.asc())
        return list(self.db.scalars(stmt).all())

    def get_relationship(self, rel_id: str) -> Optional[ClaimEvidenceRelationship]:
        return self.db.get(ClaimEvidenceRelationship, rel_id)

    def update_relationship_rejection(
        self, rel_id: str, reject: bool, reviewer_notes: str = ""
    ) -> Optional[ClaimEvidenceRelationship]:
        rel = self.db.get(ClaimEvidenceRelationship, rel_id)
        if not rel:
            return None
        rel.is_rejected_by_reviewer = reject
        rel.verification_status = "rejected_by_reviewer" if reject else "human_confirmed"
        rel.reviewer_notes = reviewer_notes
        self.db.commit()
        self.db.refresh(rel)
        return rel

    # ==========================================
    # 4. Contradiction Operations
    # ==========================================

    def save_contradiction(self, data: Dict[str, Any]) -> EvidenceContradiction:
        claim_id = data["claim_id"]
        pub_a = data["publication_a_id"]
        pub_b = data["publication_b_id"]
        stmt = (
            select(EvidenceContradiction)
            .where(
                EvidenceContradiction.claim_id == claim_id,
                EvidenceContradiction.publication_a_id == pub_a,
                EvidenceContradiction.publication_b_id == pub_b,
            )
            .limit(1)
        )
        existing = self.db.scalars(stmt).first()
        if existing:
            for k, v in data.items():
                if hasattr(existing, k) and k != "id":
                    setattr(existing, k, v)
            self.db.commit()
            self.db.refresh(existing)
            return existing

        item = EvidenceContradiction(**data)
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        return item

    def get_contradictions_by_claim(self, claim_id: str) -> List[EvidenceContradiction]:
        stmt = (
            select(EvidenceContradiction)
            .where(EvidenceContradiction.claim_id == claim_id)
            .order_by(EvidenceContradiction.created_at.desc())
        )
        return list(self.db.scalars(stmt).all())

    # ==========================================
    # 5. Claim Verification Assessment Operations
    # ==========================================

    def save_assessment(self, data: Dict[str, Any]) -> ClaimVerificationAssessment:
        """Persists a new verification assessment while marking older ones historical (is_current=False)."""
        claim_id = data["claim_id"]
        prior_stmt = select(ClaimVerificationAssessment).where(
            ClaimVerificationAssessment.claim_id == claim_id,
            ClaimVerificationAssessment.is_current == True,
        )
        for prior in self.db.scalars(prior_stmt).all():
            prior.is_current = False

        assessment = ClaimVerificationAssessment(**data)
        self.db.add(assessment)
        self.db.commit()
        self.db.refresh(assessment)
        return assessment

    def get_current_assessment(self, claim_id: str) -> Optional[ClaimVerificationAssessment]:
        stmt = (
            select(ClaimVerificationAssessment)
            .where(
                ClaimVerificationAssessment.claim_id == claim_id,
                ClaimVerificationAssessment.is_current == True,
            )
            .order_by(desc(ClaimVerificationAssessment.created_at))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def get_assessment_history(self, claim_id: str) -> List[ClaimVerificationAssessment]:
        stmt = (
            select(ClaimVerificationAssessment)
            .where(ClaimVerificationAssessment.claim_id == claim_id)
            .order_by(desc(ClaimVerificationAssessment.created_at))
        )
        return list(self.db.scalars(stmt).all())

    def get_assessment(self, assessment_id: str) -> Optional[ClaimVerificationAssessment]:
        return self.db.get(ClaimVerificationAssessment, assessment_id)

    def record_human_review(
        self,
        assessment_id: str,
        reviewer_id: str,
        action: str,
        revised_outcome: Optional[str],
        reviewer_comment: str,
    ) -> ClaimVerificationAssessment:
        """Records human review in immutable history while preserving original_automated_outcome."""
        assessment = self.db.get(ClaimVerificationAssessment, assessment_id)
        if not assessment:
            raise ValueError(f"Assessment '{assessment_id}' not found.")

        original_outcome = assessment.original_automated_outcome or assessment.verification_outcome
        review_status_map = {
            "confirm": "confirmed",
            "override_outcome": "overridden",
            "reject_evidence": "needs_reassessment",
            "flag_for_investigation": "flagged",
            "edit_claim": "needs_reassessment",
        }
        new_review_status = review_status_map.get(action, "confirmed")

        review = ClaimVerificationReview(
            assessment_id=assessment.id,
            claim_id=assessment.claim_id,
            reviewer_id=reviewer_id,
            original_outcome=original_outcome,
            revised_outcome=revised_outcome or assessment.verification_outcome,
            action=action,
            reviewer_comment=reviewer_comment,
            review_status=new_review_status,
        )
        self.db.add(review)

        assessment.human_review_status = new_review_status
        if revised_outcome and action == "override_outcome":
            assessment.verification_outcome = revised_outcome
            # Explicitly keep original_automated_outcome intact!
            if not assessment.original_automated_outcome:
                assessment.original_automated_outcome = original_outcome

        self.db.commit()
        self.db.refresh(assessment)
        return assessment

    # ==========================================
    # 6. Verification Report Operations
    # ==========================================

    def save_report(self, data: Dict[str, Any]) -> ClaimVerificationReport:
        report = ClaimVerificationReport(**data)
        self.db.add(report)
        self.db.commit()
        self.db.refresh(report)
        return report

    def get_latest_report_by_gap(self, gap_id: str) -> Optional[ClaimVerificationReport]:
        stmt = (
            select(ClaimVerificationReport)
            .where(ClaimVerificationReport.candidate_gap_id == gap_id)
            .order_by(desc(ClaimVerificationReport.generated_at))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def get_latest_reports_by_request(self, request_id: str) -> List[ClaimVerificationReport]:
        stmt = (
            select(ClaimVerificationReport)
            .where(ClaimVerificationReport.research_request_id == request_id)
            .order_by(desc(ClaimVerificationReport.generated_at))
        )
        all_reps = list(self.db.scalars(stmt).all())
        seen_gaps = set()
        latest = []
        for r in all_reps:
            if r.candidate_gap_id not in seen_gaps:
                seen_gaps.add(r.candidate_gap_id)
                latest.append(r)
        return latest
