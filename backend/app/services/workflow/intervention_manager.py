"""Validated Human-in-the-Loop Intervention Manager & Safe Instruction Parser (Phase 10F)."""

import hashlib
import json
import re
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.models.base import generate_uuid, utc_now
from backend.app.models.claim_verification import ClaimEvidenceRelationship
from backend.app.models.paper import Paper
from backend.app.models.report import ResearchReport
from backend.app.models.research_request import ResearchRequest
from backend.app.models.screening import ScreeningDecision, ScreeningRun
from backend.app.models.search_strategy import StrategyQuery
from backend.app.models.synthesis import CandidateResearchGap, SynthesisRun
from backend.app.models.workflow import HumanIntervention
from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository
from backend.app.services.persistence.counterevidence_repository import CounterevidenceRepository
from backend.app.services.persistence.evidence_repository import EvidenceRepository
from backend.app.services.persistence.gap_assessment_repository import GapAssessmentRepository
from backend.app.services.persistence.repositories import StrategyRepository
from backend.app.services.persistence.screening_repository import ScreeningRepository
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
from backend.app.services.workflow.artifact_lineage import ArtifactLineageService
from backend.app.services.workflow.checkpoint_manager import CheckpointManager
from backend.app.services.workflow.dependency_manager import DependencyManager
from backend.app.services.workflow.workflow_state_machine import STAGE_ORDER_MAP


UNSAFE_INSTRUCTION_PATTERNS = (
    r"\bbypass\b",
    r"\bskip\s+(counterevidence|verification|validation|gates?)\b",
    r"\bforce\s+novel",
    r"\bfabricate\b",
    r"\bignore\s+citations?\b",
    r"\bfinalize\s+without\b",
)

SUPPORTED_INTERVENTIONS = {
    "edit_strategy_queries",
    "screening_override",
    "add_user_paper",
    "upload_paper_pdf",
    "edit_extracted_evidence",
    "edit_candidate_gap",
    "override_counterevidence",
    "override_claim_verification",
    "reject_claim_relationship",
    "reclassify_gap_assessment",
    "edit_report_section",
    "adjust_scope_or_criteria",
    "natural_language_instruction",
}


class VersionConflictError(RuntimeError):
    """Raised when applying an intervention whose preview version token is stale (HITL-07)."""
    pass


class InterventionManager:
    """Validates human inputs, analyzes dependency impact, applies edits safely, and triggers selective recomputation."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = WorkflowRepository(db)

    def compute_version_token(self, workflow_run_id: str) -> str:
        """Computes a stable optimistic-concurrency digest over workflow & mutable scientific artifacts."""
        run = self.repo.get_run(workflow_run_id)
        if not run:
            raise ValueError(f"Workflow run '{workflow_run_id}' not found.")
        req = self.db.get(ResearchRequest, run.research_request_id)
        sr = self.db.scalars(
            select(ScreeningRun).where(ScreeningRun.request_id == run.research_request_id).order_by(desc(ScreeningRun.executed_at)).limit(1)
        ).first()
        syn = self.db.scalars(
            select(SynthesisRun).where(SynthesisRun.research_request_id == run.research_request_id).order_by(desc(SynthesisRun.run_number)).limit(1)
        ).first()
        gaps = list(
            self.db.scalars(
                select(CandidateResearchGap).where(CandidateResearchGap.research_request_id == run.research_request_id).order_by(CandidateResearchGap.id.asc())
            ).all()
        )
        rep = self.db.scalars(
            select(ResearchReport).where(ResearchReport.research_request_id == run.research_request_id).order_by(desc(ResearchReport.created_at)).limit(1)
        ).first()
        snap = {
            "run_status": run.status,
            "req_years": [req.start_year, req.end_year] if req else None,
            "sr_id": sr.id if sr else None,
            "syn_id": syn.id if syn else None,
            "gaps": [(g.id, g.title, g.human_review_status) for g in gaps],
            "report": [rep.id, rep.report_version, rep.status] if rep else None,
        }
        return hashlib.sha256(json.dumps(snap, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:24]

    def parse_natural_language_instruction(self, raw_instruction: str) -> Tuple[Optional[str], Dict[str, Any], List[str]]:
        """Safely maps natural-language researcher instructions into typed validated actions."""
        text = (raw_instruction or "").strip()
        if not text:
            return None, {}, ["Instruction text cannot be empty."]

        low = text.lower()
        for pat in UNSAFE_INSTRUCTION_PATTERNS:
            if re.search(pat, low):
                return None, {}, [
                    f"Unsafe instruction rejected: scientific integrity gates and validation cannot be bypassed ({pat})."
                ]

        # Pattern 1: "include paper <id>" or "exclude paper <id>"
        m_screen = re.match(r"^(include|exclude)\s+paper\s+([A-Za-z0-9_.:-]+)(?:\s*[:\-]\s*(.+))?$", text, re.IGNORECASE)
        if m_screen:
            action = "included" if m_screen.group(1).lower() == "include" else "excluded"
            return "screening_override", {
                "paper_id": m_screen.group(2).strip(),
                "decision": action,
                "reviewer_notes": (m_screen.group(3) or f"Natural-language instruction: {text}").strip(),
            }, []

        # Pattern 2: "set year range YYYY-YYYY"
        m_years = re.search(r"year\s*range\s*(\d{4})\s*[-–to]+\s*(\d{4})", low)
        if m_years:
            y1, y2 = int(m_years.group(1)), int(m_years.group(2))
            if y1 > y2 or y1 < 1900 or y2 > 2100:
                return None, {}, [f"Invalid publication year range: {y1}-{y2}."]
            return "adjust_scope_or_criteria", {"start_year": y1, "end_year": y2}, []

        # Pattern 3: "add keyword <term>" or "add query <term>"
        m_kw = re.match(r"^add\s+(?:keyword|query)\s+[\"']?(.+?)[\"']?$", text, re.IGNORECASE)
        if m_kw and len(m_kw.group(1).strip()) >= 2:
            return "edit_strategy_queries", {"add_query_text": m_kw.group(1).strip()}, []

        # Pattern 4: "recompute from <stage_key>" / "rerun from <stage_key>"
        m_re = re.match(r"^(?:recompute|rerun|restart)\s+from\s+([a-z0-9_]+)$", low)
        if m_re:
            sk = m_re.group(1).strip()
            if sk not in STAGE_ORDER_MAP:
                return None, {}, [f"Unknown workflow stage key '{sk}'."]
            return "adjust_scope_or_criteria", {"explicit_start_stage": sk, "notes": text}, []

        return None, {}, [
            "Instruction could not be mapped to a supported deterministic action. "
            "Try structured actions (e.g., 'include paper <id>', 'exclude paper <id>', "
            "'set year range 2020-2026', 'add keyword <term>', or 'recompute from <stage_key>')."
        ]

    def validate_and_analyze_impact(
        self,
        workflow_run_id: str,
        intervention_type: str,
        target_entity_type: Optional[str],
        target_entity_id: Optional[str],
        raw_instruction: Optional[str],
        structured_payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Performs dry-run validation & dependency impact analysis without modifying domain data."""
        run = self.repo.get_run(workflow_run_id)
        if not run:
            raise ValueError(f"Workflow run '{workflow_run_id}' not found.")

        errors: List[str] = []
        resolved_type = intervention_type
        payload = dict(structured_payload or {})

        if intervention_type not in SUPPORTED_INTERVENTIONS:
            errors.append(f"Unsupported intervention type '{intervention_type}'.")

        if intervention_type == "natural_language_instruction":
            parsed_type, parsed_payload, parse_errs = self.parse_natural_language_instruction(raw_instruction or "")
            if parse_errs:
                errors.extend(parse_errs)
            else:
                assert parsed_type is not None
                resolved_type = parsed_type
                payload = {**parsed_payload, **payload}

        # Domain-specific schema validation
        if resolved_type == "screening_override":
            dec = payload.get("decision")
            pid = target_entity_id or payload.get("paper_id")
            if dec not in ("included", "excluded", "needs_human_review"):
                errors.append("decision must be one of: included, excluded, needs_human_review.")
            if not pid or not self.db.get(Paper, pid):
                errors.append(f"Target Paper '{pid}' not found.")
        elif resolved_type == "add_user_paper":
            if not str(payload.get("title") or "").strip():
                errors.append("title is required when adding a user paper.")
        elif resolved_type == "adjust_scope_or_criteria":
            sy = payload.get("start_year")
            ey = payload.get("end_year")
            if sy is not None and ey is not None and int(sy) > int(ey):
                errors.append(f"start_year ({sy}) cannot exceed end_year ({ey}).")
        elif resolved_type == "edit_strategy_queries":
            if not payload.get("queries") and not payload.get("add_query_text"):
                errors.append("Either queries list or add_query_text is required.")
        elif resolved_type == "edit_candidate_gap":
            gid = target_entity_id or payload.get("gap_id")
            if not gid or not self.db.get(CandidateResearchGap, gid):
                errors.append(f"Target CandidateResearchGap '{gid}' not found.")
        elif resolved_type == "override_counterevidence":
            aid = target_entity_id or payload.get("assessment_id")
            if not aid or not CounterevidenceRepository(self.db).get_assessment_by_id(aid):
                errors.append(f"Target CounterevidenceAssessment '{aid}' not found.")
        elif resolved_type == "override_claim_verification":
            aid = target_entity_id or payload.get("assessment_id")
            if not aid or not ClaimVerificationRepository(self.db).get_assessment(aid):
                errors.append(f"Target ClaimVerificationAssessment '{aid}' not found.")
        elif resolved_type == "reject_claim_relationship":
            rid = target_entity_id or payload.get("relationship_id")
            if not rid or not ClaimVerificationRepository(self.db).get_relationship(rid):
                errors.append(f"Target ClaimEvidenceRelationship '{rid}' not found.")
        elif resolved_type == "reclassify_gap_assessment":
            aid = target_entity_id or payload.get("assessment_id")
            if not aid or not GapAssessmentRepository(self.db).get_gap_assessment(aid):
                errors.append(f"Target ResearchGapAssessment '{aid}' not found.")
        elif resolved_type == "edit_report_section":
            if not payload.get("report_id") or not (target_entity_id or payload.get("section_key")):
                errors.append("report_id and section_key are required for edit_report_section.")

        plan = DependencyManager.compute_recomputation_plan(
            resolved_type,
            explicit_start_stage=payload.get("explicit_start_stage"),
        )
        return {
            "is_valid": len(errors) == 0,
            "validation_errors": errors,
            "resolved_intervention_type": resolved_type,
            "normalized_payload": payload,
            "impact_analysis": plan,
            "preview_snapshot_hash": self.compute_version_token(workflow_run_id),
        }

    def apply_intervention(
        self,
        workflow_run_id: str,
        intervention_type: str,
        target_entity_type: Optional[str] = None,
        target_entity_id: Optional[str] = None,
        raw_instruction: Optional[str] = None,
        structured_payload: Optional[Dict[str, Any]] = None,
        expected_version_token: Optional[str] = None,
        submitted_by: str = "researcher",
    ) -> HumanIntervention:
        """Validates, checks stale-preview token, records & applies edit, and invalidates ONLY affected downstream stages."""
        run = self.repo.get_run(workflow_run_id)
        if not run:
            raise ValueError(f"Workflow run '{workflow_run_id}' not found.")

        if expected_version_token:
            current_token = self.compute_version_token(workflow_run_id)
            if expected_version_token != current_token:
                msg = (
                    f"Stale intervention conflict: preview token '{expected_version_token}' does not match "
                    f"current state '{current_token}'. Refresh impact preview before applying."
                )
                self.repo.create_intervention(
                    workflow_run_id=workflow_run_id,
                    research_request_id=run.research_request_id,
                    intervention_type=intervention_type,
                    target_entity_type=target_entity_type,
                    target_entity_id=target_entity_id,
                    raw_instruction=raw_instruction,
                    structured_payload=structured_payload or {},
                    validation_status="conflict",
                    validation_errors=[msg],
                    impact_analysis={},
                    status="rejected",
                    submitted_by=submitted_by,
                )
                raise VersionConflictError(msg)

        analysis = self.validate_and_analyze_impact(
            workflow_run_id=workflow_run_id,
            intervention_type=intervention_type,
            target_entity_type=target_entity_type,
            target_entity_id=target_entity_id,
            raw_instruction=raw_instruction,
            structured_payload=structured_payload or {},
        )

        if not analysis["is_valid"]:
            rec = self.repo.create_intervention(
                workflow_run_id=workflow_run_id,
                research_request_id=run.research_request_id,
                intervention_type=intervention_type,
                target_entity_type=target_entity_type,
                target_entity_id=target_entity_id,
                raw_instruction=raw_instruction,
                structured_payload=structured_payload or {},
                validation_status="rejected",
                validation_errors=analysis["validation_errors"],
                impact_analysis=analysis["impact_analysis"],
                status="rejected",
                submitted_by=submitted_by,
            )
            self.repo.append_event(
                workflow_run_id,
                "intervention_rejected",
                f"Human intervention '{intervention_type}' rejected: {'; '.join(analysis['validation_errors'])}",
                severity="warning",
                payload={"intervention_id": rec.id, "errors": analysis["validation_errors"]},
            )
            return rec

        resolved_type = analysis["resolved_intervention_type"]
        payload = analysis["normalized_payload"]
        req_id = run.research_request_id

        # Apply validated domain mutation non-destructively
        self._apply_domain_change(req_id, resolved_type, target_entity_id, payload, submitted_by)

        # Compute & execute minimal selective invalidation on workflow graph
        plan = analysis["impact_analysis"]
        root_stages: List[str] = list(plan.get("root_stages") or [])
        invalidation_res = (
            ArtifactLineageService(self.db).invalidate_downstream_for_stages(
                workflow_run_id=workflow_run_id,
                root_stages=root_stages,
                reason=f"Human intervention ({resolved_type})",
            )
            if root_stages
            else {"affected_stages": [], "preserved_stages": []}
        )
        CheckpointManager(self.db).supersede_checkpoints_for_stages(
            workflow_run_id, invalidation_res.get("affected_stages", [])
        )

        rec = self.repo.create_intervention(
            workflow_run_id=workflow_run_id,
            research_request_id=req_id,
            intervention_type=resolved_type,
            target_entity_type=target_entity_type,
            target_entity_id=target_entity_id,
            raw_instruction=raw_instruction,
            structured_payload=payload,
            validation_status="valid",
            validation_errors=[],
            impact_analysis={**plan, **invalidation_res},
            status="applied",
            submitted_by=submitted_by,
            applied_at=utc_now(),
        )
        self.repo.append_event(
            workflow_run_id,
            "intervention_submitted",
            f"Applied validated intervention '{resolved_type}' by {submitted_by}.",
            payload={"intervention_id": rec.id, "affected_stages": plan.get("affected_stages", [])},
        )
        if plan.get("affected_stages"):
            self.repo.append_event(
                workflow_run_id,
                "recomputation_planned",
                f"Selective recomputation invalidated stages: {', '.join(plan['affected_stages'])}.",
                payload=invalidation_res,
            )
        return rec

    def discard_intervention(
        self,
        workflow_run_id: str,
        raw_instruction: Optional[str] = None,
        discarded_by: str = "researcher",
        reason: str = "Discarded by researcher",
    ) -> HumanIntervention:
        """Discards a proposed intervention cleanly with zero domain mutation and zero stage invalidation."""
        run = self.repo.get_run(workflow_run_id)
        if not run:
            raise ValueError(f"Workflow run '{workflow_run_id}' not found.")
        rec = self.repo.create_intervention(
            workflow_run_id=workflow_run_id,
            research_request_id=run.research_request_id,
            intervention_type="discarded_proposal",
            raw_instruction=raw_instruction,
            structured_payload={"reason": reason},
            validation_status="discarded",
            validation_errors=[],
            impact_analysis={"affected_stages": [], "preserved_upstream_stages": []},
            status="discarded",
            submitted_by=discarded_by,
        )
        self.repo.append_event(
            workflow_run_id,
            "intervention_discarded",
            f"Proposed intervention discarded by {discarded_by}: {reason}. Existing checkpoints preserved.",
            payload={"intervention_id": rec.id},
        )
        return rec

    def _apply_domain_change(
        self,
        request_id: str,
        resolved_type: str,
        target_entity_id: Optional[str],
        payload: Dict[str, Any],
        submitted_by: str,
    ) -> None:
        if resolved_type == "screening_override":
            pid = target_entity_id or str(payload["paper_id"])
            srepo = ScreeningRepository(self.db)
            latest_run = srepo.get_latest_run(request_id)
            if latest_run:
                dec = self.db.scalars(
                    select(ScreeningDecision).where(
                        ScreeningDecision.run_id == latest_run.id,
                        ScreeningDecision.paper_id == pid,
                    ).limit(1)
                ).first()
                if dec:
                    srepo.override_decision(
                        dec.id,
                        new_decision=payload["decision"],
                        reviewer_notes=payload.get("reviewer_notes", "Workflow human override"),
                    )
        elif resolved_type == "add_user_paper":
            title = str(payload["title"]).strip()
            paper = Paper(
                id=f"user-paper-{generate_uuid()[:12]}",
                request_id=request_id,
                title=title,
                normalized_title=" ".join(title.lower().split()),
                authors=payload.get("authors") or [],
                abstract=payload.get("abstract"),
                publication_year=payload.get("publication_year"),
                doi=payload.get("doi"),
                keywords=payload.get("keywords") or [],
                has_abstract=bool(payload.get("abstract")),
                paper_origin="initial_search",
            )
            self.db.add(paper)
            self.db.commit()
        elif resolved_type == "edit_strategy_queries":
            srepo = StrategyRepository(self.db)
            strat = srepo.get_by_request_id(request_id)
            if strat:
                if payload.get("add_query_text"):
                    dbs = payload.get("databases") or ["openalex"]
                    for db_name in dbs:
                        self.db.add(
                            StrategyQuery(
                                strategy_id=strat.id,
                                target_database=db_name,
                                query_text=str(payload["add_query_text"]).strip(),
                                rationale="Added by human intervention",
                                is_enabled=True,
                                order_index=len(strat.queries) + 1,
                            )
                        )
                    self.db.commit()
                if isinstance(payload.get("queries"), list):
                    srepo.update_queries(strat.id, payload["queries"])
        elif resolved_type == "adjust_scope_or_criteria":
            req = self.db.get(ResearchRequest, request_id)
            if req:
                if payload.get("start_year") is not None:
                    req.start_year = int(payload["start_year"])
                if payload.get("end_year") is not None:
                    req.end_year = int(payload["end_year"])
                if payload.get("inclusion_criteria") is not None:
                    req.inclusion_criteria = list(payload["inclusion_criteria"])
                if payload.get("exclusion_criteria") is not None:
                    req.exclusion_criteria = list(payload["exclusion_criteria"])
                self.db.commit()
        elif resolved_type == "edit_extracted_evidence":
            eid = target_entity_id or payload.get("evidence_record_id")
            ev_repo = EvidenceRepository(self.db)
            rec = ev_repo.get_latest_evidence_by_paper(str(eid)) if eid else None
            if rec:
                rec.is_human_edited = True
                if payload.get("human_notes") is not None:
                    rec.human_notes = str(payload["human_notes"])
                self.db.commit()
        elif resolved_type == "edit_candidate_gap":
            gid = target_entity_id or str(payload["gap_id"])
            gap = self.db.get(CandidateResearchGap, gid)
            if gap:
                if payload.get("title"):
                    gap.title = str(payload["title"]).strip()[:300]
                if payload.get("description"):
                    gap.description = str(payload["description"]).strip()
                gap.human_review_status = "edited"
                self.db.commit()
        elif resolved_type == "override_counterevidence":
            aid = target_entity_id or str(payload["assessment_id"])
            CounterevidenceRepository(self.db).update_assessment_review(
                assessment_id=aid,
                relevance_classification=payload["relevance_classification"],
                reviewer_reference=submitted_by,
                reviewer_notes=payload.get("reviewer_notes", "Human override via workflow intervention"),
                impact_classification=payload.get("impact_classification"),
            )
        elif resolved_type == "override_claim_verification":
            aid = target_entity_id or str(payload["assessment_id"])
            ClaimVerificationRepository(self.db).record_human_review(
                assessment_id=aid,
                reviewer_id=submitted_by,
                action=payload.get("action", "override_outcome"),
                revised_outcome=payload.get("revised_outcome"),
                reviewer_comment=payload.get("reviewer_comment", "Override via workflow intervention"),
            )
        elif resolved_type == "reject_claim_relationship":
            rid = target_entity_id or str(payload["relationship_id"])
            ClaimVerificationRepository(self.db).update_relationship_rejection(
                rid,
                reject=True,
                reviewer_notes=payload.get("reviewer_notes", f"Rejected via intervention by {submitted_by}"),
            )
        elif resolved_type == "reclassify_gap_assessment":
            aid = target_entity_id or str(payload["assessment_id"])
            GapAssessmentRepository(self.db).record_human_review(
                assessment_id=aid,
                reviewer_id=submitted_by,
                action=payload.get("action", "reclassify"),
                revised_classification=payload.get("revised_classification"),
                revised_description=payload.get("revised_description"),
                reviewer_comment=payload.get("reviewer_comment", "Reclassified via workflow intervention"),
            )
        elif resolved_type == "edit_report_section":
            rep_id = str(payload["report_id"])
            skey = target_entity_id or str(payload["section_key"])
            ReportOrchestrator(self.db).edit_section(
                report_id=rep_id,
                section_key=skey,
                content_markdown=str(payload.get("content_markdown", "")),
                edited_by=submitted_by,
                edit_reason=payload.get("edit_reason", "Human report edit"),
            )
