"""Persistence Repository for Phase 8 Research Reports, Outlines, Sections, Citations & Exports."""

from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.models.report import (
    ResearchReport,
    ReportOutline,
    ReportSection,
    ReportSectionVersion,
    ReportClaim,
    ReportCitation,
    ReportValidationResult,
    ReportReview,
    ReportExport,
)


class ReportRepository:
    """Data-access layer preserving historical report versions, section revisions & validations."""

    def __init__(self, db: Session):
        self.db = db

    def create_report(self, data: Dict[str, Any]) -> ResearchReport:
        req_id = data["research_request_id"]
        # Determine next version number non-destructively
        prior = list(
            self.db.scalars(
                select(ResearchReport)
                .where(ResearchReport.research_request_id == req_id)
                .order_by(desc(ResearchReport.report_version))
            ).all()
        )
        max_ver = prior[0].report_version if prior else 0
        for p in prior:
            if p.is_current:
                p.is_current = False

        payload = dict(data)
        payload["report_version"] = max_ver + 1
        payload.setdefault("is_current", True)
        rep = ResearchReport(**payload)
        self.db.add(rep)
        self.db.commit()
        self.db.refresh(rep)
        return rep

    def get_report(self, report_id: str) -> Optional[ResearchReport]:
        return self.db.get(ResearchReport, report_id)

    def list_reports(
        self,
        request_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[ResearchReport]:
        stmt = (
            select(ResearchReport)
            .where(ResearchReport.research_request_id == request_id)
            .order_by(desc(ResearchReport.report_version), desc(ResearchReport.created_at))
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    def get_current_report(self, request_id: str) -> Optional[ResearchReport]:
        stmt = (
            select(ResearchReport)
            .where(
                ResearchReport.research_request_id == request_id,
                ResearchReport.is_current == True,
            )
            .order_by(desc(ResearchReport.report_version))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def save_outline(
        self,
        report_id: str,
        sections_spec: List[Dict[str, Any]],
        missing_warnings: List[str],
        approve: bool = False,
        approved_by: Optional[str] = None,
    ) -> ReportOutline:
        existing = list(
            self.db.scalars(
                select(ReportOutline)
                .where(ReportOutline.report_id == report_id)
                .order_by(desc(ReportOutline.version))
            ).all()
        )
        next_ver = (existing[0].version + 1) if existing else 1
        outline = ReportOutline(
            report_id=report_id,
            version=next_ver,
            sections_spec=sections_spec,
            missing_data_warnings=missing_warnings,
            is_approved=approve,
            approved_by=approved_by if approve else None,
            approved_at=datetime.now(timezone.utc) if approve else None,
        )
        self.db.add(outline)
        rep = self.get_report(report_id)
        if rep:
            rep.status = "outline_approved" if approve else "outline_generated"
            rep.generation_stage = "outline_approved" if approve else "outline_generated"
        self.db.commit()
        self.db.refresh(outline)
        return outline

    def get_latest_outline(self, report_id: str) -> Optional[ReportOutline]:
        stmt = (
            select(ReportOutline)
            .where(ReportOutline.report_id == report_id)
            .order_by(desc(ReportOutline.version))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def upsert_section(
        self,
        report_id: str,
        section_key: str,
        title: str,
        order_index: int,
        is_mandatory: bool,
        content_markdown: str,
        content_blocks: List[Dict[str, Any]],
        evidence_summary: Dict[str, Any],
        limitations_disclosed: List[str],
        origin: str = "system_generated",
        edited_by: Optional[str] = None,
        edit_reason: Optional[str] = None,
        claims_payload: Optional[List[Dict[str, Any]]] = None,
        status: str = "generated",
        error_message: Optional[str] = None,
    ) -> ReportSection:
        existing = self.db.scalars(
            select(ReportSection).where(
                ReportSection.report_id == report_id,
                ReportSection.section_key == section_key,
            )
        ).first()

        if existing:
            next_ver = existing.current_version_number + 1
            existing.title = title
            existing.order_index = order_index
            existing.is_mandatory = is_mandatory
            existing.current_version_number = next_ver
            existing.last_origin = origin
            existing.content_markdown = content_markdown
            existing.content_blocks = content_blocks
            existing.evidence_summary = evidence_summary
            existing.limitations_disclosed = limitations_disclosed
            existing.status = status
            existing.error_message = error_message
            section = existing
            self.db.flush()
        else:
            next_ver = 1
            section = ReportSection(
                report_id=report_id,
                section_key=section_key,
                title=title,
                order_index=order_index,
                is_mandatory=is_mandatory,
                current_version_number=1,
                last_origin=origin,
                content_markdown=content_markdown,
                content_blocks=content_blocks,
                evidence_summary=evidence_summary,
                limitations_disclosed=limitations_disclosed,
                status=status,
                error_message=error_message,
            )
            self.db.add(section)
            self.db.flush()

        # Preserve immutable revision snapshot
        ver_row = ReportSectionVersion(
            section_id=section.id,
            version_number=next_ver,
            origin=origin,
            edited_by=edited_by,
            edit_reason=edit_reason,
            content_markdown=content_markdown,
            content_blocks=content_blocks,
            validation_snapshot=evidence_summary,
        )
        self.db.add(ver_row)

        # Refresh claims bound to this section cleanly
        if claims_payload is not None:
            for old_c in list(
                self.db.scalars(select(ReportClaim).where(ReportClaim.section_id == section.id)).all()
            ):
                self.db.delete(old_c)
            self.db.flush()
            for cp in claims_payload:
                self.db.add(ReportClaim(report_id=report_id, section_id=section.id, **cp))

        self.db.commit()
        self.db.refresh(section)
        return section

    def get_section(self, section_id: str) -> Optional[ReportSection]:
        return self.db.get(ReportSection, section_id)

    def get_section_by_key(self, report_id: str, section_key: str) -> Optional[ReportSection]:
        return self.db.scalars(
            select(ReportSection).where(
                ReportSection.report_id == report_id,
                ReportSection.section_key == section_key,
            )
        ).first()

    def replace_citations(self, report_id: str, citation_rows: List[Dict[str, Any]]) -> List[ReportCitation]:
        for old in list(
            self.db.scalars(select(ReportCitation).where(ReportCitation.report_id == report_id)).all()
        ):
            self.db.delete(old)
        self.db.flush()
        created: List[ReportCitation] = []
        for row in citation_rows:
            cit = ReportCitation(report_id=report_id, **row)
            self.db.add(cit)
            created.append(cit)
        self.db.commit()
        return created

    def save_validation_result(self, report_id: str, payload: Dict[str, Any]) -> ReportValidationResult:
        res = ReportValidationResult(report_id=report_id, **payload)
        self.db.add(res)
        self.db.commit()
        self.db.refresh(res)
        return res

    def get_latest_validation(self, report_id: str) -> Optional[ReportValidationResult]:
        stmt = (
            select(ReportValidationResult)
            .where(ReportValidationResult.report_id == report_id)
            .order_by(desc(ReportValidationResult.validated_at))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def record_review(
        self,
        report_id: str,
        reviewer_id: str,
        action: str,
        section_id: Optional[str] = None,
        comment: Optional[str] = None,
        snapshot: Optional[Dict[str, Any]] = None,
    ) -> ReportReview:
        rev = ReportReview(
            report_id=report_id,
            section_id=section_id,
            reviewer_id=reviewer_id,
            action=action,
            comment=comment,
            snapshot=snapshot or {},
        )
        self.db.add(rev)
        self.db.commit()
        self.db.refresh(rev)
        return rev

    def save_export(self, payload: Dict[str, Any]) -> ReportExport:
        exp = ReportExport(**payload)
        self.db.add(exp)
        self.db.commit()
        self.db.refresh(exp)
        return exp

    def get_export(self, export_id: str) -> Optional[ReportExport]:
        return self.db.get(ReportExport, export_id)

    def list_exports(self, report_id: str) -> List[ReportExport]:
        stmt = (
            select(ReportExport)
            .where(ReportExport.report_id == report_id)
            .order_by(desc(ReportExport.created_at))
        )
        return list(self.db.scalars(stmt).all())
