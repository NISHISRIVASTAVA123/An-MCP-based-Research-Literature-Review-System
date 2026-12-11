"""Database Repository for Coverage-Aware Research-Gap Assessment (Phase 7)."""

from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import select, desc, update

from backend.app.models.base import utc_now
from backend.app.models.gap_assessment import (
    LiteratureCoverageAssessment,
    CoverageDimension,
    ResearchGapAssessment,
    GapAssessmentDimension,
    ResidualResearchGap,
    ResearchOpportunityRanking,
    ResearchDirectionRecommendation,
    GapAssessmentReview,
)


class GapAssessmentRepository:
    """Manages transactional persistence & versioned history for Phase 7 entities."""

    def __init__(self, db: Session):
        self.db = db

    # ==========================================
    # 1. Coverage Assessments
    # ==========================================

    def save_coverage_assessment(
        self,
        assessment_data: Dict[str, Any],
        dimensions_data: List[Dict[str, Any]],
    ) -> LiteratureCoverageAssessment:
        req_id = assessment_data["research_request_id"]
        gap_id = assessment_data.get("candidate_gap_id")

        stmt = select(LiteratureCoverageAssessment).where(
            LiteratureCoverageAssessment.research_request_id == req_id,
            LiteratureCoverageAssessment.is_current == True,
        )
        if gap_id:
            stmt = stmt.where(LiteratureCoverageAssessment.candidate_gap_id == gap_id)
        else:
            stmt = stmt.where(LiteratureCoverageAssessment.candidate_gap_id.is_(None))

        for prior in self.db.scalars(stmt).all():
            prior.is_current = False

        cov = LiteratureCoverageAssessment(**assessment_data)
        self.db.add(cov)
        self.db.flush()

        for dim in dimensions_data:
            dim_row = CoverageDimension(coverage_assessment_id=cov.id, **dim)
            self.db.add(dim_row)

        self.db.commit()
        self.db.refresh(cov)
        return cov

    def get_coverage_assessment(self, assessment_id: str) -> Optional[LiteratureCoverageAssessment]:
        return self.db.get(LiteratureCoverageAssessment, assessment_id)

    def get_current_coverage_for_gap(self, gap_id: str) -> Optional[LiteratureCoverageAssessment]:
        stmt = (
            select(LiteratureCoverageAssessment)
            .where(
                LiteratureCoverageAssessment.candidate_gap_id == gap_id,
                LiteratureCoverageAssessment.is_current == True,
            )
            .order_by(desc(LiteratureCoverageAssessment.generated_at))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def get_current_coverage_for_request(self, request_id: str) -> Optional[LiteratureCoverageAssessment]:
        stmt = (
            select(LiteratureCoverageAssessment)
            .where(
                LiteratureCoverageAssessment.research_request_id == request_id,
                LiteratureCoverageAssessment.candidate_gap_id.is_(None),
                LiteratureCoverageAssessment.is_current == True,
            )
            .order_by(desc(LiteratureCoverageAssessment.generated_at))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def list_coverage_assessments_by_request(self, request_id: str) -> List[LiteratureCoverageAssessment]:
        stmt = (
            select(LiteratureCoverageAssessment)
            .where(LiteratureCoverageAssessment.research_request_id == request_id)
            .order_by(desc(LiteratureCoverageAssessment.generated_at))
        )
        return list(self.db.scalars(stmt).all())

    # ==========================================
    # 2. Gap Assessments & Dimensions & Residual
    # ==========================================

    def save_gap_assessment(
        self,
        assessment_data: Dict[str, Any],
        dimensions_data: List[Dict[str, Any]],
        residual_data: Dict[str, Any],
    ) -> ResearchGapAssessment:
        gap_id = assessment_data["candidate_gap_id"]

        prior_stmt = select(ResearchGapAssessment).where(
            ResearchGapAssessment.candidate_gap_id == gap_id,
            ResearchGapAssessment.is_current == True,
        )
        max_res_ver = 0
        for prior in self.db.scalars(prior_stmt).all():
            prior.is_current = False
            for r in prior.residual_gaps:
                max_res_ver = max(max_res_ver, r.version)

        if max_res_ver == 0:
            existing_res = list(
                self.db.scalars(
                    select(ResidualResearchGap).where(ResidualResearchGap.candidate_gap_id == gap_id)
                ).all()
            )
            for er in existing_res:
                max_res_ver = max(max_res_ver, er.version)

        assess = ResearchGapAssessment(**assessment_data)
        self.db.add(assess)
        self.db.flush()

        for dim in dimensions_data:
            self.db.add(GapAssessmentDimension(gap_assessment_id=assess.id, **dim))

        residual_data = dict(residual_data)
        residual_data["assessment_id"] = assess.id
        residual_data["version"] = max_res_ver + 1
        self.db.add(ResidualResearchGap(**residual_data))

        self.db.commit()
        self.db.refresh(assess)
        return assess

    def get_gap_assessment(self, assessment_id: str) -> Optional[ResearchGapAssessment]:
        return self.db.get(ResearchGapAssessment, assessment_id)

    def get_current_gap_assessment(self, gap_id: str) -> Optional[ResearchGapAssessment]:
        stmt = (
            select(ResearchGapAssessment)
            .where(
                ResearchGapAssessment.candidate_gap_id == gap_id,
                ResearchGapAssessment.is_current == True,
            )
            .order_by(desc(ResearchGapAssessment.generated_at))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def get_gap_assessment_history(self, gap_id: str) -> List[ResearchGapAssessment]:
        stmt = (
            select(ResearchGapAssessment)
            .where(ResearchGapAssessment.candidate_gap_id == gap_id)
            .order_by(desc(ResearchGapAssessment.generated_at))
        )
        return list(self.db.scalars(stmt).all())

    def get_current_assessments_by_request(self, request_id: str) -> List[ResearchGapAssessment]:
        stmt = (
            select(ResearchGapAssessment)
            .where(
                ResearchGapAssessment.research_request_id == request_id,
                ResearchGapAssessment.is_current == True,
            )
            .order_by(desc(ResearchGapAssessment.generated_at))
        )
        return list(self.db.scalars(stmt).all())

    def list_all_assessments_by_request(self, request_id: str) -> List[ResearchGapAssessment]:
        stmt = (
            select(ResearchGapAssessment)
            .where(ResearchGapAssessment.research_request_id == request_id)
            .order_by(desc(ResearchGapAssessment.generated_at))
        )
        return list(self.db.scalars(stmt).all())

    def get_latest_residual_gap(self, gap_id: str) -> Optional[ResidualResearchGap]:
        stmt = (
            select(ResidualResearchGap)
            .where(ResidualResearchGap.candidate_gap_id == gap_id)
            .order_by(desc(ResidualResearchGap.version), desc(ResidualResearchGap.created_at))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def get_current_residual_gaps_by_request(self, request_id: str) -> List[ResidualResearchGap]:
        current_assessments = self.get_current_assessments_by_request(request_id)
        results: List[ResidualResearchGap] = []
        for a in current_assessments:
            if a.residual_gaps:
                results.append(a.residual_gaps[-1])
        return results

    # ==========================================
    # 3. Rankings & Directions
    # ==========================================

    def save_rankings(
        self,
        request_id: str,
        rankings_data: List[Dict[str, Any]],
    ) -> List[ResearchOpportunityRanking]:
        prior_stmt = select(ResearchOpportunityRanking).where(
            ResearchOpportunityRanking.research_request_id == request_id,
            ResearchOpportunityRanking.is_current == True,
        )
        for prior in self.db.scalars(prior_stmt).all():
            prior.is_current = False

        saved: List[ResearchOpportunityRanking] = []
        for row in rankings_data:
            obj = ResearchOpportunityRanking(**row)
            self.db.add(obj)
            saved.append(obj)

        self.db.commit()
        for obj in saved:
            self.db.refresh(obj)
        return saved

    def get_current_rankings(self, request_id: str) -> List[ResearchOpportunityRanking]:
        stmt = (
            select(ResearchOpportunityRanking)
            .where(
                ResearchOpportunityRanking.research_request_id == request_id,
                ResearchOpportunityRanking.is_current == True,
            )
            .order_by(ResearchOpportunityRanking.ranking_position.asc())
        )
        return list(self.db.scalars(stmt).all())

    def save_recommendation(self, rec_data: Dict[str, Any]) -> ResearchDirectionRecommendation:
        gap_id = rec_data.get("candidate_gap_id")
        if gap_id:
            self.db.execute(
                update(ResearchDirectionRecommendation)
                .where(
                    ResearchDirectionRecommendation.candidate_gap_id == gap_id,
                    ResearchDirectionRecommendation.is_current == True,
                )
                .values(is_current=False)
            )
        rec_data.setdefault("is_current", True)
        rec = ResearchDirectionRecommendation(**rec_data)
        self.db.add(rec)
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def get_latest_recommendation(self, gap_id: str) -> Optional[ResearchDirectionRecommendation]:
        stmt = (
            select(ResearchDirectionRecommendation)
            .where(ResearchDirectionRecommendation.candidate_gap_id == gap_id)
            .order_by(desc(ResearchDirectionRecommendation.generated_at))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    # ==========================================
    # 4. Human Review Audit
    # ==========================================

    def record_human_review(
        self,
        assessment_id: str,
        reviewer_id: str,
        action: str,
        revised_classification: Optional[str] = None,
        revised_description: Optional[str] = None,
        reviewer_comment: str = "",
    ) -> ResearchGapAssessment:
        assessment = self.db.get(ResearchGapAssessment, assessment_id)
        if not assessment:
            raise ValueError(f"ResearchGapAssessment '{assessment_id}' not found.")

        orig_class = assessment.original_automated_classification or assessment.final_classification
        status_map = {
            "confirm": "confirmed",
            "reclassify": "reclassified",
            "edit_description": "confirmed",
            "flag_for_investigation": "flagged",
            "approve_refined_gap": "approved_refined_gap",
            "reject_unsupported": "rejected_unsupported",
            "request_reassessment": "reassessment_requested",
        }
        new_review_status = status_map.get(action, "confirmed")

        review = GapAssessmentReview(
            assessment_id=assessment.id,
            candidate_gap_id=assessment.candidate_gap_id,
            reviewer_id=reviewer_id,
            original_classification=orig_class,
            revised_classification=revised_classification or assessment.final_classification,
            action=action,
            revised_description=revised_description,
            reviewer_comment=reviewer_comment,
            review_status=new_review_status,
        )
        self.db.add(review)

        assessment.human_review_status = new_review_status
        if revised_classification and action in ("reclassify", "reject_unsupported"):
            assessment.final_classification = revised_classification
            if not assessment.original_automated_classification:
                assessment.original_automated_classification = orig_class

        if revised_description and revised_description.strip():
            assessment.residual_gap_description = revised_description.strip()
            latest_res = self.get_latest_residual_gap(assessment.candidate_gap_id)
            if latest_res:
                latest_res.refined_gap_description = revised_description.strip()

        if action == "request_reassessment":
            assessment.assessment_status = "outdated_reassessment_recommended"
            assessment.is_stale = True
            assessment.stale_reason = reviewer_comment or "Reassessment requested by human reviewer."

        self.db.commit()
        self.db.refresh(assessment)
        return assessment
