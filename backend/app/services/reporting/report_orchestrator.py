"""Research Report Orchestrator (Phase 8).

Coordinates the full Phase 8 lifecycle cleanly on top of Phases 1–7 outputs:
prerequisites -> report creation -> outline generation/approval ->
section-by-section AST writing -> citation scanning -> evidence grounding &
12-dimension quality validation -> human editing/regeneration -> staleness
checking -> finalization -> multi-format export.
"""

from datetime import datetime, timezone
import hashlib
import json
from typing import Dict, Any, List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.report import (
    ResearchReport,
    ReportOutline,
    ReportSection,
    ReportValidationResult,
    ReportExport,
)
from backend.app.services.persistence.report_repository import ReportRepository
from backend.app.services.reporting.context_service import ResearchContextService
from backend.app.services.reporting.outline_service import ReportOutlineService
from backend.app.services.reporting.writing_agent import AcademicWritingAgent
from backend.app.services.reporting.citation_service import CitationService, SUPPORTED_CITATION_STYLES
from backend.app.services.reporting.validation_and_quality_service import ReportValidationService
from backend.app.services.reporting.export_service import ReportExportService
from backend.app.services.reporting.snapshot_and_readiness_service import CanonicalSnapshotAndReadinessService


class ReportOrchestrator:
    """End-to-end stateful manager for Phase 8 Academic Research Reports."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = ReportRepository(db)
        self.ctx_svc = ResearchContextService(db)
        self.outline_svc = ReportOutlineService()
        self.writer = AcademicWritingAgent(db=db)
        self.citation_svc = CitationService(db)
        self.validator = ReportValidationService(db)
        self.exporter = ReportExportService(self.citation_svc)
        self.snapshot_svc = CanonicalSnapshotAndReadinessService(db)

    def check_prerequisites(self, request_id: str) -> Dict[str, Any]:
        return self.ctx_svc.inspect_prerequisites(request_id)

    def create_report(
        self,
        request_id: str,
        title: Optional[str] = None,
        subtitle: Optional[str] = None,
        report_scope: str = "complete_report",
        report_depth: str = "standard",
        citation_style: str = "APA",
        language: str = "en",
        included_sections: Optional[List[str]] = None,
        author_metadata: Optional[Dict[str, Any]] = None,
    ) -> ResearchReport:
        ctx = self.ctx_svc.prepare_context(request_id)
        req = ctx["request"]
        prereq = ctx["prerequisites"]
        style = citation_style if citation_style in SUPPORTED_CITATION_STYLES else "APA"

        rep_title = title or f"Autonomous Literature Review & Research Gap Assessment: {req.topic}"
        raw_snap = ctx.get("snapshot") or self.snapshot_svc.build_snapshot_and_readiness(request_id)
        rd = raw_snap["readiness"]
        snap = {
            "latest_upstream_ts": ctx["latest_upstream_ts"].isoformat() if ctx["latest_upstream_ts"] else None,
            "snapshot_hash": raw_snap["snapshot_hash"],
            "population_counts": raw_snap["population_counts"],
            "provider_summary": raw_snap["provider_summary"],
            "upstream_versions": raw_snap["upstream_versions"],
            "papers_count": prereq["papers_count"],
            "included_papers_count": prereq["included_papers_count"],
            "gaps_count": prereq["candidate_gaps_count"],
            "gap_assessments_count": prereq["gap_assessments_count"],
            "missing_phases": prereq["missing_phases"],
            "warnings": prereq["warnings"],
        }

        report = self.repo.create_report({
            "research_request_id": request_id,
            "title": rep_title[:400],
            "subtitle": subtitle[:400] if subtitle else None,
            "report_scope": report_scope,
            "report_depth": report_depth,
            "citation_style": style,
            "language": language,
            "included_sections": included_sections or [],
            "author_metadata": author_metadata or {},
            "configuration_snapshot": {
                "scope": report_scope,
                "depth": report_depth,
                "citation_style": style,
                "language": language,
            },
            "source_snapshot": snap,
            "readiness_status": rd["readiness_status"],
            "evidence_adequacy_status": rd["evidence_adequacy_status"],
            "status": "draft",
            "generation_stage": "prerequisites_checked",
            "is_partial": report_scope != "complete_report",
        })
        persisted_snap = self.snapshot_svc.persist_snapshot(request_id, report_id=report.id, snapshot_dict=raw_snap)
        report.snapshot_id = persisted_snap.id
        self.db.commit()

        # Pre-generate initial editable outline immediately
        outline_data = self.outline_svc.build_outline(ctx, report_scope, included_sections)
        self.repo.save_outline(
            report.id,
            outline_data["sections_spec"],
            outline_data["missing_data_warnings"],
            approve=False,
        )
        self.db.refresh(report)
        return report

    def generate_outline(self, report_id: str) -> ReportOutline:
        rep = self._require_editable_report(report_id)
        ctx = self.ctx_svc.prepare_context(rep.research_request_id)
        outline_data = self.outline_svc.build_outline(ctx, rep.report_scope, rep.included_sections or None)
        return self.repo.save_outline(
            rep.id,
            outline_data["sections_spec"],
            outline_data["missing_data_warnings"],
            approve=False,
        )

    def update_outline(
        self,
        report_id: str,
        sections_spec: List[Dict[str, Any]],
        approve: bool = False,
        approved_by: Optional[str] = "researcher",
    ) -> ReportOutline:
        rep = self._require_editable_report(report_id)
        latest = self.repo.get_latest_outline(report_id)
        warnings = latest.missing_data_warnings if latest else []
        out = self.repo.save_outline(rep.id, sections_spec, warnings, approve=approve, approved_by=approved_by)
        if approve:
            self.repo.record_review(rep.id, approved_by or "researcher", "approve_outline", comment="Outline approved")
        return out

    def generate_complete_report(
        self,
        report_id: str,
        use_llm: bool = False,
        fail_on_section_keys: Optional[set] = None,
    ) -> ResearchReport:
        """Generates all included outline sections cleanly with partial failure isolation & validation."""
        rep = self._require_editable_report(report_id)
        initial_status = self.db.execute(
            select(ResearchReport.status).where(ResearchReport.id == rep.id)
        ).scalar_one_or_none()
        if initial_status == "cancelled":
            self.db.refresh(rep)
            return rep

        ctx = self.ctx_svc.prepare_context(rep.research_request_id)

        outline = self.repo.get_latest_outline(rep.id)
        if not outline:
            outline = self.generate_outline(rep.id)
        elif not outline.is_approved:
            # Keep outline synchronized if report_scope changed before explicit approval
            expected = self.outline_svc.build_outline(ctx, rep.report_scope, rep.included_sections or None)["sections_spec"]
            if [s["section_key"] for s in expected] != [s["section_key"] for s in (outline.sections_spec or [])]:
                outline = self.generate_outline(rep.id)

        pre_loop_status = self.db.execute(
            select(ResearchReport.status).where(ResearchReport.id == rep.id)
        ).scalar_one_or_none()
        if pre_loop_status == "cancelled":
            self.db.refresh(rep)
            return rep

        specs = [s for s in (outline.sections_spec or []) if s.get("included", True)]
        rep.status = "generating_sections"
        rep.generation_stage = "generating_sections"
        rep.error_details = None
        self.db.commit()

        failed_sections: List[str] = []
        cancelled = False
        for spec in specs:
            current_status = self.db.execute(
                select(ResearchReport.status).where(ResearchReport.id == rep.id)
            ).scalar_one_or_none()
            if current_status == "cancelled":
                cancelled = True
                break
            skey = spec["section_key"]
            if fail_on_section_keys and skey in fail_on_section_keys:
                failed_sections.append(skey)
                self.repo.upsert_section(
                    report_id=rep.id,
                    section_key=skey,
                    title=spec["title"],
                    order_index=spec["order_index"],
                    is_mandatory=bool(spec.get("is_mandatory", True)),
                    content_markdown="",
                    content_blocks=[],
                    evidence_summary={"error": True},
                    limitations_disclosed=["Section generation failed and requires retry."],
                    origin="system_generated",
                    claims_payload=[],
                    status="failed",
                    error_message=f"Simulated or provider failure while generating '{skey}'.",
                )
                continue

            try:
                built = self.writer.generate_section(rep, spec, ctx, use_llm=use_llm)
                self.repo.upsert_section(
                    report_id=rep.id,
                    section_key=built["section_key"],
                    title=built["title"],
                    order_index=built["order_index"],
                    is_mandatory=built["is_mandatory"],
                    content_markdown=built["content_markdown"],
                    content_blocks=built["content_blocks"],
                    evidence_summary=built["evidence_summary"],
                    limitations_disclosed=built["limitations_disclosed"],
                    origin="system_generated",
                    claims_payload=built["claims_payload"],
                    status="generated",
                )
            except Exception as exc:
                failed_sections.append(skey)
                self.repo.upsert_section(
                    report_id=rep.id,
                    section_key=skey,
                    title=spec["title"],
                    order_index=spec["order_index"],
                    is_mandatory=bool(spec.get("is_mandatory", True)),
                    content_markdown="",
                    content_blocks=[],
                    evidence_summary={"error": True},
                    limitations_disclosed=[str(exc)],
                    origin="system_generated",
                    claims_payload=[],
                    status="failed",
                    error_message=str(exc),
                )

        # Populate report keywords & snapshot
        kw_sec = self.repo.get_section_by_key(rep.id, "keywords")
        if kw_sec and "**Keywords:**" in kw_sec.content_markdown:
            raw_kw = kw_sec.content_markdown.split("**Keywords:**", 1)[-1].strip()
            rep.keywords = [k.strip() for k in raw_kw.split(";") if k.strip() and k.strip() != "Not reported"]

        if cancelled:
            self.db.refresh(rep)
            rep.status = "cancelled"
            rep.generation_stage = "cancelled_by_user"
            self.db.commit()
            self.db.refresh(rep)
            return rep

        rep.is_partial = (rep.report_scope != "complete_report") or bool(failed_sections)
        if failed_sections:
            rep.status = "partially_generated"
            rep.generation_stage = "partial_generation_with_errors"
            rep.error_details = f"Failed sections: {', '.join(failed_sections)}"
        else:
            rep.generation_stage = "validating"

        self.db.commit()
        self.db.refresh(rep)

        # Always run citation scan & validation suite cleanly
        val = self.validate_report(rep.id, ctx=ctx)
        self.db.refresh(rep)
        if not failed_sections:
            rep.status = "validated" if val.can_finalize else "needs_review"
            rep.generation_stage = "validation_complete"
            self.db.commit()
            self.db.refresh(rep)

        return rep

    def generate_single_section(self, report_id: str, section_key: str, use_llm: bool = False) -> ReportSection:
        rep = self._require_editable_report(report_id)
        ctx = self.ctx_svc.prepare_context(rep.research_request_id)
        outline = self.repo.get_latest_outline(rep.id) or self.generate_outline(rep.id)
        spec = next((s for s in outline.sections_spec if s["section_key"] == section_key), None)
        if not spec:
            raise ValueError(f"Section key '{section_key}' not found in report outline.")

        built = self.writer.generate_section(rep, spec, ctx, use_llm=use_llm)
        sec = self.repo.upsert_section(
            report_id=rep.id,
            section_key=built["section_key"],
            title=built["title"],
            order_index=built["order_index"],
            is_mandatory=built["is_mandatory"],
            content_markdown=built["content_markdown"],
            content_blocks=built["content_blocks"],
            evidence_summary=built["evidence_summary"],
            limitations_disclosed=built["limitations_disclosed"],
            origin="regenerated" if self.repo.get_section_by_key(rep.id, section_key) else "system_generated",
            claims_payload=built["claims_payload"],
            status="generated",
        )
        # Re-run citations + validation without clobbering user edits elsewhere
        self.validate_report(rep.id, ctx=ctx)
        return sec

    def edit_section(
        self,
        report_id: str,
        section_id: str,
        content_markdown: str,
        title: Optional[str] = None,
        edited_by: str = "researcher",
        edit_reason: Optional[str] = "Manual refinement",
    ) -> ReportSection:
        rep = self._require_editable_report(report_id)
        sec = self.repo.get_section(section_id)
        if not sec or sec.report_id != rep.id:
            raise ValueError(f"ReportSection '{section_id}' not found on report '{report_id}'.")

        ctx = self.ctx_svc.prepare_context(rep.research_request_id)
        new_title = title or sec.title
        blocks = [{"type": "heading", "level": 2, "text": new_title}]
        for para in content_markdown.split("\n\n"):
            p_clean = para.strip()
            if p_clean and not p_clean.startswith("#"):
                blocks.append({"type": "paragraph", "text": p_clean})

        # Keep existing provenance claims OR flag if unsupported overclaims injected
        sec_val = self.validator.validate_single_section_content(content_markdown, set(ctx["paper_map"].keys()))
        claims_payload = []
        for old_c in sec.claims:
            claims_payload.append({
                "claim_text": old_c.claim_text,
                "claim_category": old_c.claim_category,
                "verification_status": old_c.verification_status,
                "support_status": "unsupported_flagged" if sec_val["overclaims"] else old_c.support_status,
                "confidence": old_c.confidence,
                "source_research_claim_ids": old_c.source_research_claim_ids,
                "source_gap_ids": old_c.source_gap_ids,
                "evidence_record_ids": old_c.evidence_record_ids,
                "graph_node_ids": old_c.graph_node_ids,
                "paper_ids": old_c.paper_ids,
                "supporting_evidence_ids": old_c.supporting_evidence_ids,
                "contradicting_evidence_ids": old_c.contradicting_evidence_ids,
                "qualifying_evidence_ids": old_c.qualifying_evidence_ids,
                "source_locations": old_c.source_locations,
                "provenance_metadata": old_c.provenance_metadata,
            })

        updated = self.repo.upsert_section(
            report_id=rep.id,
            section_key=sec.section_key,
            title=new_title,
            order_index=sec.order_index,
            is_mandatory=sec.is_mandatory,
            content_markdown=content_markdown,
            content_blocks=blocks,
            evidence_summary=sec_val,
            limitations_disclosed=sec.limitations_disclosed,
            origin="user_edited",
            edited_by=edited_by,
            edit_reason=edit_reason,
            claims_payload=claims_payload,
            status="edited",
        )
        self.repo.record_review(rep.id, edited_by, "edit_section", section_id=updated.id, comment=edit_reason)
        self.validate_report(rep.id, ctx=ctx)
        return updated

    def validate_report(
        self,
        report_id: str,
        ctx: Optional[Dict[str, Any]] = None,
        acknowledged_warnings: Optional[List[str]] = None,
    ) -> ReportValidationResult:
        rep = self._require_report(report_id)
        if rep.status == "finalized":
            validation = self.repo.get_latest_validation(report_id)
            if validation is None:
                raise ValueError("The finalized report has no stored validation result.")
            return validation
        if ctx is None:
            ctx = self.ctx_svc.prepare_context(rep.research_request_id)

        # 1. Scan & refresh citations cleanly
        cit_rows, cit_summary = self.citation_svc.scan_and_build_citations(rep, ctx["papers"])
        self.repo.replace_citations(rep.id, cit_rows)
        self.db.refresh(rep)

        # 2. Refresh References section text in selected citation style
        ref_sec = self.repo.get_section_by_key(rep.id, "references")
        if ref_sec:
            bib_md, bib_blocks = self.citation_svc.build_bibliography_markdown(rep.citations, rep.citation_style)
            ref_sec.content_markdown = f"## {ref_sec.title}\n\n{bib_md}"
            ref_sec.content_blocks = [{"type": "heading", "level": 2, "text": ref_sec.title}, *bib_blocks]
            self.db.commit()
            self.db.refresh(rep)

        # 3. Full validation + 12-dim quality assessment
        val_data = self.validator.run_full_validation(rep, ctx, cit_summary, acknowledged_warnings)
        saved_val = self.repo.save_validation_result(rep.id, val_data)

        if rep.status not in ("finalized", "partially_generated", "cancelled"):
            rep.status = "validated" if saved_val.can_finalize else "needs_review"
            self.db.commit()

        return saved_val

    def change_citation_style(self, report_id: str, citation_style: str) -> ResearchReport:
        rep = self._require_editable_report(report_id)
        if citation_style not in SUPPORTED_CITATION_STYLES:
            raise ValueError(f"Unsupported citation style '{citation_style}'. Choose one of: {SUPPORTED_CITATION_STYLES}")
        rep.citation_style = citation_style
        ref_sec = self.repo.get_section_by_key(rep.id, "references")
        if ref_sec:
            bib_md, bib_blocks = self.citation_svc.build_bibliography_markdown(rep.citations, citation_style)
            ref_sec.content_markdown = f"## {ref_sec.title}\n\n{bib_md}"
            ref_sec.content_blocks = [{"type": "heading", "level": 2, "text": ref_sec.title}, *bib_blocks]
        self.db.commit()
        self.db.refresh(rep)
        return rep

    def finalize_report(
        self,
        report_id: str,
        reviewer_id: str = "researcher",
        acknowledged_warnings: Optional[List[str]] = None,
        comment: Optional[str] = None,
    ) -> ResearchReport:
        from backend.app.models.workflow import ArtifactLineageRecord
        from backend.app.services.persistence.project_mutation import project_mutation
        from backend.app.services.persistence.workflow_repository import WorkflowRepository

        request_id = self._require_report(report_id).research_request_id
        with project_mutation(self.db, request_id=request_id) as unit:
            if WorkflowRepository(unit).get_blocking_run_for_request(request_id) or unit.scalar(
                select(ArtifactLineageRecord.id)
                .where(
                    ArtifactLineageRecord.research_request_id == request_id,
                    ArtifactLineageRecord.stage_key == "generate_report",
                    ArtifactLineageRecord.artifact_id == report_id,
                )
                .limit(1)
            ):
                raise ValueError("Workflow-owned reports require workflow final approval.")
            ReportOrchestrator(unit)._finalize_report(report_id, reviewer_id, acknowledged_warnings, comment)
        return self.repo.get_report(report_id)

    def _finalize_report(
        self,
        report_id: str,
        reviewer_id: str,
        acknowledged_warnings: Optional[List[str]],
        comment: Optional[str],
        *,
        require_acknowledgment: bool = False,
    ) -> ResearchReport:
        rep = self._require_editable_report(report_id)
        if rep.status in ("generating_sections", "cancelled"):
            raise ValueError(f"Cannot finalize a report in status '{rep.status}'.")
        self.check_and_mark_staleness(rep.research_request_id)
        self.db.refresh(rep)
        val = self.validate_report(rep.id, acknowledged_warnings=acknowledged_warnings)
        if not val.can_finalize:
            reasons = val.critical_failures or (["Report is marked stale after upstream changes."] if rep.is_stale else ["Validation did not pass."])
            raise ValueError("Cannot finalize report due to mandatory validation gates: " + "; ".join(reasons))
        if require_acknowledgment and set(val.warnings or []) - set(acknowledged_warnings or []):
            raise ValueError("Acknowledge all report validation warnings before final approval.")

        rep.status = "finalized"
        rep.generation_stage = "finalized"
        rep.finalized_at = datetime.now(timezone.utc)
        self.db.commit()
        self.repo.record_review(rep.id, reviewer_id, "finalize_report", comment=comment or "Report validated and finalized.")
        self.db.refresh(rep)
        return rep

    def reviewed_revision_hash(self, rep: ResearchReport) -> str:
        """Identify the scientific source and exact manuscript presented for review."""
        manuscript = {
            "id": rep.id,
            "version": rep.report_version,
            "title": rep.title,
            "subtitle": rep.subtitle,
            "citation_style": rep.citation_style,
            "language": rep.language,
            "keywords": rep.keywords,
            "author_metadata": rep.author_metadata,
            "source_snapshot": rep.source_snapshot,
            "sections": [
                [
                    section.id, section.section_key, section.title, section.order_index,
                    section.current_version_number, section.content_markdown,
                    self.render_section_markdown(rep, section),
                ]
                for section in sorted(rep.sections, key=lambda item: (item.order_index, item.id))
            ],
        }
        return hashlib.sha256(json.dumps(manuscript, sort_keys=True).encode("utf-8")).hexdigest()

    def export_report(
        self,
        report_id: str,
        export_format: str = "markdown",
        citation_style: Optional[str] = None,
    ) -> ReportExport:
        rep = self._require_report(report_id)
        ctx = self.ctx_svc.prepare_context(rep.research_request_id) if str(export_format).lower().startswith("audit_") else None
        result = self.exporter.export_report(rep, export_format=export_format, citation_style=citation_style, ctx=ctx)
        saved = self.repo.save_export({
            "report_id": rep.id,
            "report_version": rep.report_version,
            **result,
        })
        if rep.status == "finalized" and result["status"] == "completed":
            rep.generation_stage = "exported"
            self.db.commit()
        return saved

    def check_and_mark_staleness(self, request_id: str) -> int:
        reports = self.repo.list_reports(request_id)
        if not reports:
            return 0
        ctx = self.ctx_svc.prepare_context(request_id)
        latest_ts = ctx["latest_upstream_ts"]
        if not latest_ts:
            return 0

        marked = 0
        for rep in reports:
            if not rep.is_current:
                continue
            ref_ts = rep.created_at
            if ref_ts and latest_ts > ref_ts:
                rep.is_stale = True
                rep.stale_reason = "Newer Phases 1–7 publications, counterevidence, claim verifications, or gap assessments were saved after this report version was created."
                marked += 1
        if marked:
            self.db.commit()
        return marked

    def cancel_report(self, report_id: str) -> ResearchReport:
        rep = self._require_editable_report(report_id)
        rep.status = "cancelled"
        rep.generation_stage = "cancelled_by_user"
        self.db.commit()
        self.db.refresh(rep)
        return rep

    def render_section_markdown(self, rep: ResearchReport, sec: ReportSection) -> str:
        return self.citation_svc.render_text_with_style(sec.content_markdown or "", rep.citations, rep.citation_style)

    def _require_report(self, report_id: str) -> ResearchReport:
        rep = self.repo.get_report(report_id)
        if not rep:
            raise ValueError(f"ResearchReport '{report_id}' not found.")
        return rep

    def _require_editable_report(self, report_id: str) -> ResearchReport:
        report = self._require_report(report_id)
        if report.status == "finalized":
            raise ValueError("Finalized reports are immutable. Create a new manuscript version to revise this report.")
        return report
