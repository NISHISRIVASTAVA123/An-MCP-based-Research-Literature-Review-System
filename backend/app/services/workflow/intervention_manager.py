"""Validated Human-in-the-Loop Intervention Manager & Safe Instruction Parser (Phase 10F / 11R-A)."""

import hashlib
import json
import re
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.models.base import generate_uuid, utc_now
from backend.app.models.claim_verification import (
    ClaimEvidenceRelationship,
    ClaimVerificationAssessment,
    ResearchClaim,
)
from backend.app.models.counterevidence import (
    CounterevidenceAssessment,
    CounterevidencePublication,
)
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import EvidencePassage, EvidenceRecord, ExtractionRun
from backend.app.models.gap_assessment import ResearchGapAssessment
from backend.app.models.paper import Paper
from backend.app.models.report import ReportSection, ResearchReport
from backend.app.models.research_request import ResearchRequest
from backend.app.models.screening import ScreeningDecision, ScreeningRun
from backend.app.models.search_strategy import SearchStrategy, StrategyQuery
from backend.app.models.synthesis import CandidateResearchGap, SynthesisRun
from backend.app.models.workflow import ArtifactLineageRecord, HumanIntervention, ResearchWorkflowRun
from backend.app.services.assessment.gap_assessment_engine import VALID_CLASSIFICATIONS
from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository
from backend.app.services.persistence.counterevidence_repository import CounterevidenceRepository
from backend.app.services.persistence.evidence_repository import EvidenceRepository
from backend.app.services.persistence.gap_assessment_repository import GapAssessmentRepository
from backend.app.services.persistence.project_mutation import project_mutation
from backend.app.services.persistence.repositories import StrategyRepository
from backend.app.services.persistence.screening_repository import ScreeningRepository
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.reporting.report_orchestrator import ReportOrchestrator
from backend.app.services.workflow.artifact_lineage import ArtifactLineageService
from backend.app.services.workflow.checkpoint_manager import CheckpointManager
from backend.app.services.workflow.dependency_manager import DependencyManager
from backend.app.services.workflow.workflow_state_machine import (
    RUN_TERMINAL_STATES,
    STAGE_ORDER_MAP,
)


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

UNSAFE_INTERVENTION_RUN_STATES = {"queued", "running", "pausing", "cancelling"}
CLAIM_OUTCOMES = {
    "supported", "partially_supported", "contradicted", "conflicting_evidence",
    "qualified", "insufficient_evidence",
}


class VersionConflictError(RuntimeError):
    """Raised when applying an intervention whose preview version token is stale or missing."""


class WorkflowBoundaryError(RuntimeError):
    """Raised when attempting an intervention while a workflow worker is active or not at a safe pause boundary."""


class CrossProjectOwnershipError(PermissionError):
    """Raised when a target artifact belongs to another research request or when another workflow owns the project."""


class InterventionManager:
    """Validates human inputs, enforces project & boundary safety, applies edits, and triggers selective recomputation."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = WorkflowRepository(db)

    def _get_target_request_id(self, entity_type: str, entity_id: str) -> Tuple[bool, Optional[str]]:
        """Resolves owning research_request_id for any supported scientific artifact type."""
        et = (entity_type or "").lower()
        if et == "paper":
            obj = self.db.get(Paper, entity_id)
            return (obj is not None, obj.request_id if obj else None)
        if et == "screening_decision":
            dec = self.db.get(ScreeningDecision, entity_id)
            if not dec:
                return (False, None)
            sr = self.db.get(ScreeningRun, dec.run_id)
            return (True, sr.request_id if sr else None)
        if et == "search_strategy":
            st = self.db.get(SearchStrategy, entity_id)
            return (st is not None, st.request_id if st else None)
        if et == "strategy_query":
            sq = self.db.get(StrategyQuery, entity_id)
            if not sq:
                return (False, None)
            st = self.db.get(SearchStrategy, sq.strategy_id)
            return (True, st.request_id if st else None)
        if et == "fulltext_document":
            doc = self.db.get(FulltextDocument, entity_id)
            if not doc:
                return (False, None)
            p = self.db.get(Paper, doc.paper_id)
            return (True, p.request_id if p else None)
        if et == "extraction_run":
            er = self.db.get(ExtractionRun, entity_id)
            if not er:
                return (False, None)
            p = self.db.get(Paper, er.paper_id)
            return (True, p.request_id if p else None)
        if et == "evidence_record":
            ev = self.db.get(EvidenceRecord, entity_id)
            if not ev:
                return (False, None)
            p = self.db.get(Paper, ev.paper_id)
            return (True, p.request_id if p else None)
        if et == "evidence_passage":
            pas = self.db.get(EvidencePassage, entity_id)
            if not pas:
                return (False, None)
            p = self.db.get(Paper, pas.paper_id)
            return (True, p.request_id if p else None)
        if et == "candidate_gap":
            gap = self.db.get(CandidateResearchGap, entity_id)
            return (gap is not None, gap.research_request_id if gap else None)
        if et == "counterevidence_publication":
            pub = self.db.get(CounterevidencePublication, entity_id)
            if not pub:
                return (False, None)
            gap = self.db.get(CandidateResearchGap, pub.candidate_gap_id)
            return (True, gap.research_request_id if gap else None)
        if et == "counterevidence_assessment":
            cea = self.db.get(CounterevidenceAssessment, entity_id)
            if not cea:
                return (False, None)
            gap = self.db.get(CandidateResearchGap, cea.candidate_gap_id)
            return (True, gap.research_request_id if gap else None)
        if et == "research_claim":
            rc = self.db.get(ResearchClaim, entity_id)
            return (rc is not None, rc.research_request_id if rc else None)
        if et == "claim_verification_assessment":
            ca = self.db.get(ClaimVerificationAssessment, entity_id)
            if not ca:
                return (False, None)
            rc = self.db.get(ResearchClaim, ca.claim_id)
            return (True, rc.research_request_id if rc else None)
        if et == "claim_relationship":
            rel = self.db.get(ClaimEvidenceRelationship, entity_id)
            if not rel:
                return (False, None)
            rc = self.db.get(ResearchClaim, rel.claim_id)
            return (True, rc.research_request_id if rc else None)
        if et == "gap_assessment":
            ga = self.db.get(ResearchGapAssessment, entity_id)
            return (ga is not None, ga.research_request_id if ga else None)
        if et == "research_report":
            rep = self.db.get(ResearchReport, entity_id)
            return (rep is not None, rep.research_request_id if rep else None)
        if et == "report_section":
            sec = self.db.get(ReportSection, entity_id)
            if not sec:
                return (False, None)
            rep = self.db.get(ResearchReport, sec.report_id)
            return (True, rep.research_request_id if rep else None)
        if et == "artifact_lineage":
            al = self.db.get(ArtifactLineageRecord, entity_id)
            return (al is not None, al.research_request_id if al else None)
        return (False, None)

    def _assert_workflow_can_mutate(self, run: ResearchWorkflowRun) -> None:
        """Enforces workflow authority and safe pause boundary prior to mutating scientific records."""
        if run.status in RUN_TERMINAL_STATES:
            raise CrossProjectOwnershipError(
                f"Historical workflow '{run.id}' (status={run.status}) cannot mutate project state."
            )
        owner = (
            self.repo.get_blocking_run_for_request(run.research_request_id)
            or self.repo.get_latest_run_for_request(run.research_request_id)
        )
        if owner is not None and owner.id != run.id:
            raise CrossProjectOwnershipError(
                f"Workflow '{run.id}' cannot mutate project '{run.research_request_id}' owned by '{owner.id}'."
            )

    def _assert_safe_boundary(self, run: ResearchWorkflowRun) -> None:
        """Ensures active workers have paused cleanly and no in-flight stage is executing."""
        in_flight_stage = any(st.status == "running" for st in (run.stages or []))
        if run.status in UNSAFE_INTERVENTION_RUN_STATES or run.worker_owner is not None or in_flight_stage:
            raise WorkflowBoundaryError(
                f"Workflow '{run.id}' is not at a safe intervention boundary "
                f"(status={run.status}, worker_lease_held={run.worker_owner is not None}, in_flight_stage={in_flight_stage}). "
                "Pause workflow and wait for status 'paused' or 'waiting_for_approval' before applying interventions."
            )

    def _validate_cross_project_refs(
        self,
        run: ResearchWorkflowRun,
        resolved_type: str,
        target_entity_type: Optional[str],
        target_entity_id: Optional[str],
        payload: Dict[str, Any],
    ) -> List[str]:
        """Checks every referenced target ID and nested payload ID for project ownership and conflicts."""
        errors: List[str] = []
        req_id = run.research_request_id

        # Check explicit target conflict with payload IDs
        conflict_pairs = [
            ("paper", ["paper_id"]),
            ("candidate_gap", ["gap_id"]),
            ("counterevidence_assessment", ["assessment_id"]),
            ("claim_verification_assessment", ["assessment_id"]),
            ("claim_relationship", ["relationship_id"]),
            ("gap_assessment", ["assessment_id"]),
            ("evidence_passage", ["passage_id"]),
            ("evidence_record", ["evidence_record_id"]),
            ("report_section", ["section_id"]),
        ]
        norm_target_type = (target_entity_type or "").lower()
        for expected_et, keys in conflict_pairs:
            for k in keys:
                pval = payload.get(k)
                if pval and target_entity_id and (not norm_target_type or norm_target_type == expected_et):
                    if str(pval) != str(target_entity_id):
                        errors.append(
                            f"Conflicting target identifier: target_entity_id '{target_entity_id}' disagrees with payload.{k} '{pval}'."
                        )

        checks: List[Tuple[str, str]] = []
        if target_entity_id:
            inferred_type = norm_target_type
            if not inferred_type:
                inferred_type = {
                    "screening_override": "paper",
                    "upload_paper_pdf": "paper",
                    "edit_candidate_gap": "candidate_gap",
                    "override_counterevidence": "counterevidence_assessment",
                    "override_claim_verification": "claim_verification_assessment",
                    "reject_claim_relationship": "claim_relationship",
                    "reclassify_gap_assessment": "gap_assessment",
                    "edit_extracted_evidence": "evidence_passage" if payload.get("passage_id") else "evidence_record",
                    "edit_report_section": "report_section",
                }.get(resolved_type, "")
            if inferred_type:
                checks.append((inferred_type, str(target_entity_id)))

        payload_id_map = [
            ("paper_id", "paper"),
            ("screening_decision_id", "screening_decision"),
            ("strategy_id", "search_strategy"),
            ("query_id", "strategy_query"),
            ("document_id", "fulltext_document"),
            ("extraction_run_id", "extraction_run"),
            ("evidence_record_id", "evidence_record"),
            ("passage_id", "evidence_passage"),
            ("gap_id", "candidate_gap"),
            ("counterevidence_publication_id", "counterevidence_publication"),
            ("claim_id", "research_claim"),
            ("relationship_id", "claim_relationship"),
            ("report_id", "research_report"),
            ("section_id", "report_section"),
            ("lineage_id", "artifact_lineage"),
        ]
        for key, etype in payload_id_map:
            val = payload.get(key)
            if val:
                checks.append((etype, str(val)))

        if payload.get("assessment_id"):
            atype = {
                "override_counterevidence": "counterevidence_assessment",
                "override_claim_verification": "claim_verification_assessment",
                "reclassify_gap_assessment": "gap_assessment",
            }.get(resolved_type)
            if atype:
                checks.append((atype, str(payload["assessment_id"])))

        for etype, eid in checks:
            exists, owner_req_id = self._get_target_request_id(etype, eid)
            if exists and owner_req_id != req_id:
                raise CrossProjectOwnershipError(
                    f"Cross-project intervention forbidden: {etype} '{eid}' belongs to another research project."
                )

        # Verify section belongs to report_id when both given
        if payload.get("report_id") and payload.get("section_id"):
            sec = self.db.get(ReportSection, str(payload["section_id"]))
            if sec and sec.report_id != str(payload["report_id"]):
                errors.append(
                    f"ReportSection '{sec.id}' does not belong to ResearchReport '{payload['report_id']}'."
                )

        return errors

    def compute_version_token(
        self,
        workflow_run_id: str,
        *,
        intervention_type: Optional[str] = None,
        target_entity_type: Optional[str] = None,
        target_entity_id: Optional[str] = None,
        normalized_payload: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Computes a mutation-bound optimistic-concurrency digest covering ALL mutable project state."""
        run = self.repo.get_run(workflow_run_id)
        if not run:
            raise ValueError(f"Workflow run '{workflow_run_id}' not found.")
        req_id = run.research_request_id
        req = self.db.get(ResearchRequest, req_id)
        papers = list(self.db.scalars(select(Paper).where(Paper.request_id == req_id).order_by(Paper.id.asc())).all())
        strat = self.db.scalars(select(SearchStrategy).where(SearchStrategy.request_id == req_id).limit(1)).first()
        queries = (
            list(
                self.db.scalars(
                    select(StrategyQuery).where(StrategyQuery.strategy_id == strat.id).order_by(StrategyQuery.id.asc())
                ).all()
            )
            if strat
            else []
        )
        sr = self.db.scalars(
            select(ScreeningRun).where(ScreeningRun.request_id == req_id).order_by(desc(ScreeningRun.executed_at)).limit(1)
        ).first()
        sdecs = (
            list(
                self.db.scalars(
                    select(ScreeningDecision)
                    .where(ScreeningDecision.run_id == sr.id)
                    .order_by(ScreeningDecision.id.asc())
                ).all()
            )
            if sr
            else []
        )
        docs = list(
            self.db.scalars(
                select(FulltextDocument)
                .join(Paper, FulltextDocument.paper_id == Paper.id)
                .where(Paper.request_id == req_id)
                .order_by(FulltextDocument.id.asc())
            ).all()
        )
        evs = list(
            self.db.scalars(
                select(EvidenceRecord)
                .join(Paper, EvidenceRecord.paper_id == Paper.id)
                .where(Paper.request_id == req_id)
                .order_by(EvidenceRecord.id.asc())
            ).all()
        )
        passages = list(
            self.db.scalars(
                select(EvidencePassage)
                .join(Paper, EvidencePassage.paper_id == Paper.id)
                .where(Paper.request_id == req_id)
                .order_by(EvidencePassage.id.asc())
            ).all()
        )
        syn = self.db.scalars(
            select(SynthesisRun).where(SynthesisRun.research_request_id == req_id).order_by(desc(SynthesisRun.run_number)).limit(1)
        ).first()
        gaps = list(
            self.db.scalars(
                select(CandidateResearchGap)
                .where(CandidateResearchGap.research_request_id == req_id)
                .order_by(CandidateResearchGap.id.asc())
            ).all()
        )
        ce_assessments = list(
            self.db.scalars(
                select(CounterevidenceAssessment)
                .join(CandidateResearchGap, CounterevidenceAssessment.candidate_gap_id == CandidateResearchGap.id)
                .where(CandidateResearchGap.research_request_id == req_id)
                .order_by(CounterevidenceAssessment.id.asc())
            ).all()
        )
        claims = list(
            self.db.scalars(
                select(ResearchClaim)
                .where(ResearchClaim.research_request_id == req_id)
                .order_by(ResearchClaim.id.asc())
            ).all()
        )
        claim_rels = list(
            self.db.scalars(
                select(ClaimEvidenceRelationship)
                .join(ResearchClaim, ClaimEvidenceRelationship.claim_id == ResearchClaim.id)
                .where(ResearchClaim.research_request_id == req_id)
                .order_by(ClaimEvidenceRelationship.id.asc())
            ).all()
        )
        claim_ass = list(
            self.db.scalars(
                select(ClaimVerificationAssessment)
                .join(ResearchClaim, ClaimVerificationAssessment.claim_id == ResearchClaim.id)
                .where(ResearchClaim.research_request_id == req_id)
                .order_by(ClaimVerificationAssessment.id.asc())
            ).all()
        )
        gap_ass = list(
            self.db.scalars(
                select(ResearchGapAssessment)
                .where(ResearchGapAssessment.research_request_id == req_id)
                .order_by(ResearchGapAssessment.id.asc())
            ).all()
        )
        reports = list(
            self.db.scalars(
                select(ResearchReport)
                .where(ResearchReport.research_request_id == req_id)
                .order_by(ResearchReport.id.asc())
            ).all()
        )
        sections = list(
            self.db.scalars(
                select(ReportSection)
                .join(ResearchReport, ReportSection.report_id == ResearchReport.id)
                .where(ResearchReport.research_request_id == req_id)
                .order_by(ReportSection.id.asc())
            ).all()
        )
        lineage = list(
            self.db.scalars(
                select(ArtifactLineageRecord)
                .where(ArtifactLineageRecord.workflow_run_id == workflow_run_id)
                .order_by(ArtifactLineageRecord.id.asc())
            ).all()
        )
        last_applied = self.db.scalar(
            select(HumanIntervention.id)
            .where(HumanIntervention.workflow_run_id == workflow_run_id, HumanIntervention.status == "applied")
            .order_by(HumanIntervention.applied_at.desc(), HumanIntervention.id.desc())
            .limit(1)
        )

        snap = {
            "request_id": req_id,
            "workflow_run_id": workflow_run_id,
            "run_status": run.status,
            "worker_owner": run.worker_owner,
            "last_applied_intervention_id": last_applied,
            "req_config": (
                {
                    "years": [req.start_year, req.end_year],
                    "max_papers": req.max_papers,
                    "inclusion": req.inclusion_criteria,
                    "exclusion": req.exclusion_criteria,
                    "dbs": req.preferred_databases,
                    "pub_types": req.publication_types,
                }
                if req
                else None
            ),
            "papers": [(p.id, p.title, p.has_pdf) for p in papers],
            "queries": [(q.id, q.target_database, q.query_text, q.is_enabled) for q in queries],
            "sr_id": sr.id if sr else None,
            "sdecs": [(d.id, d.decision, d.reviewer_notes, d.is_human_override) for d in sdecs],
            "docs": [(d.id, d.paper_id, d.extraction_status, d.file_hash_sha256) for d in docs],
            "evs": [(e.id, e.is_human_edited, e.human_notes) for e in evs],
            "passages": [(p.id, p.verification_status, p.user_notes, p.statement) for p in passages],
            "syn_id": syn.id if syn else None,
            "gaps": [(g.id, g.title, g.description, g.human_review_status) for g in gaps],
            "ce_ass": [(c.id, c.relevance_classification, c.impact_classification, c.human_review_status) for c in ce_assessments],
            "claims": [(c.id, c.claim_text) for c in claims],
            "claim_rels": [(r.id, r.is_rejected_by_reviewer, r.verification_status) for r in claim_rels],
            "claim_ass": [(a.id, a.verification_outcome, a.human_review_status) for a in claim_ass],
            "gap_ass": [(a.id, a.final_classification, a.human_review_status, a.is_stale) for a in gap_ass],
            "reports": [(r.id, r.report_version, r.status, r.is_stale) for r in reports],
            "sections": [
                (s.id, s.section_key, s.current_version_number, hashlib.sha256((s.content_markdown or "").encode("utf-8")).hexdigest()[:12])
                for s in sections
            ],
            "lineage": [(al.artifact_id, al.version, al.is_current) for al in lineage],
            "mutation_binding": {
                "intervention_type": intervention_type or "",
                "target_entity_type": target_entity_type or "",
                "target_entity_id": str(target_entity_id or ""),
                "normalized_payload": normalized_payload or {},
            },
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

        m_screen = re.match(r"^(include|exclude)\s+paper\s+([A-Za-z0-9_.:-]+)(?:\s*[:\-]\s*(.+))?$", text, re.IGNORECASE)
        if m_screen:
            action = "included" if m_screen.group(1).lower() == "include" else "excluded"
            return "screening_override", {
                "paper_id": m_screen.group(2).strip(),
                "decision": action,
                "reviewer_notes": (m_screen.group(3) or f"Natural-language instruction: {text}").strip(),
            }, []

        m_years = re.search(r"year\s*range\s*(\d{4})\s*[-–to]+\s*(\d{4})", low)
        if m_years:
            y1, y2 = int(m_years.group(1)), int(m_years.group(2))
            if y1 > y2 or y1 < 1900 or y2 > 2100:
                return None, {}, [f"Invalid publication year range: {y1}-{y2}."]
            return "adjust_scope_or_criteria", {"start_year": y1, "end_year": y2}, []

        m_kw = re.match(r"^add\s+(?:keyword|query)\s+[\"']?(.+?)[\"']?$", text, re.IGNORECASE)
        if m_kw and len(m_kw.group(1).strip()) >= 2:
            return "edit_strategy_queries", {"add_query_text": m_kw.group(1).strip()}, []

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
        """Performs dry-run validation, cross-project verification & impact analysis without mutating domain data."""
        run = self.repo.get_run(workflow_run_id)
        if not run:
            raise ValueError(f"Workflow run '{workflow_run_id}' not found.")
        self._assert_workflow_can_mutate(run)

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

        # Normalize legacy field aliases cleanly in preview so token binds normalized payload
        if resolved_type == "edit_candidate_gap":
            if "revised_title" in payload and not payload.get("title"):
                payload["title"] = payload["revised_title"]
            if "revised_description" in payload and not payload.get("description"):
                payload["description"] = payload["revised_description"]
        elif resolved_type == "override_counterevidence":
            if "override_relevance" in payload and not payload.get("relevance_classification"):
                payload["relevance_classification"] = payload["override_relevance"]
        elif resolved_type == "override_claim_verification":
            aliases = {"refuted": "contradicted", "contested": "conflicting_evidence"}
            outcome = payload.get("revised_outcome")
            if isinstance(outcome, str) and outcome in aliases:
                payload["revised_outcome"] = aliases[outcome]

        errors.extend(
            self._validate_cross_project_refs(run, resolved_type, target_entity_type, target_entity_id, payload)
        )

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
        elif resolved_type == "upload_paper_pdf":
            pid = target_entity_id or payload.get("paper_id")
            if not pid or not self.db.get(Paper, pid):
                errors.append(f"Target Paper '{pid}' not found for PDF upload.")
            if not payload.get("staged_upload_id"):
                errors.append("staged_upload_id is required from workflow PDF upload staging.")
        elif resolved_type == "adjust_scope_or_criteria":
            request = self.db.get(ResearchRequest, run.research_request_id)
            try:
                sy = int(payload["start_year"]) if payload.get("start_year") is not None else request.start_year
                ey = int(payload["end_year"]) if payload.get("end_year") is not None else request.end_year
                if not 1900 <= sy <= ey <= 2100:
                    errors.append("Provide a valid publication year range (1900–2100, start <= end).")
            except (TypeError, ValueError, OverflowError):
                errors.append("Publication years must be integers.")
            for key in ("inclusion_criteria", "exclusion_criteria"):
                values = payload.get(key)
                if values is not None and (not isinstance(values, list) or not all(isinstance(v, str) for v in values)):
                    errors.append(f"{key} must be a list of strings.")
            stage_key = payload.get("explicit_start_stage")
            if stage_key is not None and (not isinstance(stage_key, str) or stage_key not in STAGE_ORDER_MAP):
                errors.append("The requested recomputation stage is unknown.")
            allowed_scope_keys = {"start_year", "end_year", "inclusion_criteria", "exclusion_criteria", "explicit_start_stage", "notes"}
            unknown_keys = set(payload.keys()) - allowed_scope_keys
            if unknown_keys:
                errors.append(f"Unsupported scope/criteria keys: {', '.join(sorted(unknown_keys))}.")
        elif resolved_type == "edit_strategy_queries":
            if not payload.get("queries") and not payload.get("add_query_text"):
                errors.append("Either queries list or add_query_text is required.")
        elif resolved_type == "edit_extracted_evidence":
            pas_id = payload.get("passage_id") or (target_entity_id if (target_entity_type or "").lower() == "evidence_passage" else None)
            if pas_id:
                if not self.db.get(EvidencePassage, pas_id):
                    errors.append(f"Target EvidencePassage '{pas_id}' not found.")
                vs = payload.get("verification_status")
                if vs and vs not in ("machine_extracted", "user_verified", "flagged_incorrect", "unsupported_needs_review"):
                    errors.append("Invalid verification_status value.")
            else:
                eid = target_entity_id or payload.get("evidence_record_id")
                if not eid or not self.db.get(EvidenceRecord, eid):
                    errors.append(f"Target EvidenceRecord '{eid}' not found.")
        elif resolved_type == "edit_candidate_gap":
            gid = target_entity_id or payload.get("gap_id")
            if not gid or not self.db.get(CandidateResearchGap, gid):
                errors.append(f"Target CandidateResearchGap '{gid}' not found.")
            if not payload.get("title") and not payload.get("description"):
                errors.append("Updated title or description is required for edit_candidate_gap.")
        elif resolved_type == "override_counterevidence":
            aid = target_entity_id or payload.get("assessment_id")
            if not aid or not CounterevidenceRepository(self.db).get_assessment_by_id(aid):
                errors.append(f"Target CounterevidenceAssessment '{aid}' not found.")
            valid_rel = {"direct_counterevidence", "partial_counterevidence", "related_evidence", "not_relevant", "insufficient_information"}
            if payload.get("relevance_classification") not in valid_rel:
                errors.append(f"relevance_classification must be one of: {', '.join(sorted(valid_rel))}.")
        elif resolved_type == "override_claim_verification":
            aid = target_entity_id or payload.get("assessment_id")
            if not aid or not ClaimVerificationRepository(self.db).get_assessment(aid):
                errors.append(f"Target ClaimVerificationAssessment '{aid}' not found.")
            action = payload.get("action", "override_outcome")
            if action not in ("confirm", "override_outcome", "reject_evidence", "flag_for_investigation", "edit_claim"):
                errors.append("Invalid claim review action.")
            outcome = payload.get("revised_outcome")
            if action == "override_outcome" or outcome is not None:
                if not isinstance(outcome, str) or outcome not in CLAIM_OUTCOMES:
                    errors.append("Choose a valid revised claim verification outcome.")
        elif resolved_type == "reject_claim_relationship":
            rid = target_entity_id or payload.get("relationship_id")
            if not rid or not ClaimVerificationRepository(self.db).get_relationship(rid):
                errors.append(f"Target ClaimEvidenceRelationship '{rid}' not found.")
            if payload.get("reject") is not None and not isinstance(payload.get("reject"), bool):
                errors.append("reject must be a boolean.")
        elif resolved_type == "reclassify_gap_assessment":
            aid = target_entity_id or payload.get("assessment_id")
            if not aid or not GapAssessmentRepository(self.db).get_gap_assessment(aid):
                errors.append(f"Target ResearchGapAssessment '{aid}' not found.")
            classification = payload.get("revised_classification")
            if payload.get("action", "reclassify") == "reclassify" or classification is not None:
                if classification not in VALID_CLASSIFICATIONS:
                    errors.append("Choose a valid revised research gap classification.")
        elif resolved_type == "edit_report_section":
            rep_id = payload.get("report_id")
            sec_id = payload.get("section_id") or target_entity_id
            skey = payload.get("section_key")
            if not rep_id or (not sec_id and not skey):
                errors.append("report_id and section_id or section_key are required for edit_report_section.")
            elif not self.db.get(ResearchReport, str(rep_id)):
                errors.append(f"Target ResearchReport '{rep_id}' not found.")
            if not isinstance(payload.get("content_markdown"), str) or not payload["content_markdown"].strip():
                errors.append("Updated section markdown content cannot be empty.")

        plan = DependencyManager.compute_recomputation_plan(
            resolved_type,
            explicit_start_stage=(
                payload.get("explicit_start_stage") if isinstance(payload.get("explicit_start_stage"), str) else None
            ),
        )
        token = self.compute_version_token(
            workflow_run_id,
            intervention_type=resolved_type,
            target_entity_type=target_entity_type,
            target_entity_id=target_entity_id,
            normalized_payload=payload,
        )
        return {
            "is_valid": len(errors) == 0,
            "validation_errors": errors,
            "resolved_intervention_type": resolved_type,
            "normalized_payload": payload,
            "impact_analysis": plan,
            "preview_snapshot_hash": token,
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
        *,
        allow_internal_without_token: bool = False,
    ) -> HumanIntervention:
        """Apply the edit, invalidation, checkpoints and audit as one durable operation."""
        conflict = None
        with project_mutation(self.db, run_id=workflow_run_id) as unit:
            try:
                rec = InterventionManager(unit)._apply_intervention(
                    workflow_run_id, intervention_type, target_entity_type, target_entity_id,
                    raw_instruction, structured_payload, expected_version_token, submitted_by,
                    allow_internal_without_token=allow_internal_without_token,
                )
                intervention_id = rec.id
            except VersionConflictError as exc:
                # Persist the rejected audit attempt without any domain change.
                conflict = exc
        if conflict is not None:
            raise conflict
        return self.db.get(HumanIntervention, intervention_id)

    def _apply_intervention(
        self,
        workflow_run_id: str,
        intervention_type: str,
        target_entity_type: Optional[str],
        target_entity_id: Optional[str],
        raw_instruction: Optional[str],
        structured_payload: Optional[Dict[str, Any]],
        expected_version_token: Optional[str],
        submitted_by: str,
        *,
        allow_internal_without_token: bool,
    ) -> HumanIntervention:
        """Validates ownership, safe execution boundary & mandatory preview token before applying mutation."""
        run = self.repo.get_run(workflow_run_id)
        if not run:
            raise ValueError(f"Workflow run '{workflow_run_id}' not found.")

        self._assert_workflow_can_mutate(run)
        self._assert_safe_boundary(run)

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
        current_token = analysis["preview_snapshot_hash"]

        if not allow_internal_without_token:
            if not expected_version_token or not str(expected_version_token).strip():
                msg = (
                    "Missing preview confirmation token (expected_version_token). "
                    "Generate an impact preview and confirm before applying interventions."
                )
                self.repo.create_intervention(
                    workflow_run_id=workflow_run_id,
                    research_request_id=run.research_request_id,
                    intervention_type=resolved_type,
                    target_entity_type=target_entity_type,
                    target_entity_id=target_entity_id,
                    raw_instruction=raw_instruction,
                    structured_payload=payload,
                    validation_status="conflict",
                    validation_errors=[msg],
                    impact_analysis={},
                    status="rejected",
                    submitted_by=submitted_by,
                )
                raise VersionConflictError(msg)

            if expected_version_token != current_token:
                msg = (
                    f"Stale intervention conflict: preview token '{expected_version_token}' does not match "
                    f"current state '{current_token}'. Refresh impact preview before applying."
                )
                self.repo.create_intervention(
                    workflow_run_id=workflow_run_id,
                    research_request_id=run.research_request_id,
                    intervention_type=resolved_type,
                    target_entity_type=target_entity_type,
                    target_entity_id=target_entity_id,
                    raw_instruction=raw_instruction,
                    structured_payload=payload,
                    validation_status="conflict",
                    validation_errors=[msg],
                    impact_analysis={},
                    status="rejected",
                    submitted_by=submitted_by,
                )
                raise VersionConflictError(msg)

        req_id = run.research_request_id
        changed = self._apply_domain_change(req_id, workflow_run_id, resolved_type, target_entity_id, payload, submitted_by)
        if not changed:
            msg = f"Intervention '{resolved_type}' produced no persisted domain change."
            rec = self.repo.create_intervention(
                workflow_run_id=workflow_run_id,
                research_request_id=req_id,
                intervention_type=resolved_type,
                target_entity_type=target_entity_type,
                target_entity_id=target_entity_id,
                raw_instruction=raw_instruction,
                structured_payload=payload,
                validation_status="rejected",
                validation_errors=[msg],
                impact_analysis=analysis["impact_analysis"],
                status="rejected",
                submitted_by=submitted_by,
            )
            return rec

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
        workflow_run_id: str,
        resolved_type: str,
        target_entity_id: Optional[str],
        payload: Dict[str, Any],
        submitted_by: str,
    ) -> bool:
        if resolved_type == "screening_override":
            pid = target_entity_id or str(payload["paper_id"])
            return ScreeningRepository(self.db).update_human_override(
                paper_id=pid,
                new_decision=payload["decision"],
                reviewer_notes=payload.get("reviewer_notes", "Workflow human override"),
            ) is not None

        if resolved_type == "add_user_paper":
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
                paper_origin="manual",
            )
            self.db.add(paper)
            self.db.commit()
            return True

        if resolved_type == "edit_strategy_queries":
            srepo = StrategyRepository(self.db)
            strat = srepo.get_by_request_id(request_id)
            if not strat:
                return False
            changed = False
            if payload.get("add_query_text"):
                dbs = payload.get("databases") or ["openalex"]
                for db_name in dbs:
                    self.db.add(
                        StrategyQuery(
                            strategy_id=strat.id,
                            target_database=db_name,
                            query_text=str(payload["add_query_text"]).strip(),
                            is_enabled=True,
                            order_index=len(strat.queries) + 1,
                        )
                    )
                self.db.commit()
                changed = True
            if isinstance(payload.get("queries"), list):
                srepo.update_queries(strat.id, payload["queries"])
                changed = True
            return changed

        if resolved_type == "adjust_scope_or_criteria":
            req = self.db.get(ResearchRequest, request_id)
            if not req:
                return False
            changed = False
            if payload.get("start_year") is not None:
                req.start_year = int(payload["start_year"])
                changed = True
            if payload.get("end_year") is not None:
                req.end_year = int(payload["end_year"])
                changed = True
            if payload.get("inclusion_criteria") is not None:
                req.inclusion_criteria = list(payload["inclusion_criteria"])
                changed = True
            if payload.get("exclusion_criteria") is not None:
                req.exclusion_criteria = list(payload["exclusion_criteria"])
                changed = True
            if payload.get("explicit_start_stage"):
                changed = True
            self.db.commit()
            return changed

        if resolved_type == "edit_extracted_evidence":
            pas_id = payload.get("passage_id") or target_entity_id
            pas = self.db.get(EvidencePassage, str(pas_id)) if pas_id else None
            if pas:
                if payload.get("verification_status"):
                    pas.verification_status = str(payload["verification_status"])
                if payload.get("statement"):
                    pas.statement = str(payload["statement"]).strip()
                if payload.get("user_notes") is not None:
                    pas.user_notes = str(payload["user_notes"])
                rec = self.db.get(EvidenceRecord, pas.evidence_record_id)
                if rec:
                    rec.is_human_edited = True
                    rec.updated_at = utc_now()
                self.db.commit()
                return True
            eid = payload.get("evidence_record_id") or target_entity_id
            rec = self.db.get(EvidenceRecord, str(eid)) if eid else None
            if rec:
                rec.is_human_edited = True
                if payload.get("human_notes") is not None:
                    rec.human_notes = str(payload["human_notes"])
                self.db.commit()
                return True
            return False

        if resolved_type == "edit_candidate_gap":
            gid = target_entity_id or str(payload["gap_id"])
            gap = self.db.get(CandidateResearchGap, gid)
            if not gap:
                return False
            if payload.get("title"):
                gap.title = str(payload["title"]).strip()[:300]
            if payload.get("description"):
                gap.description = str(payload["description"]).strip()
            gap.human_review_status = "edited"
            gap.updated_at = utc_now()
            self.db.commit()
            return True

        if resolved_type == "override_counterevidence":
            aid = target_entity_id or str(payload["assessment_id"])
            CounterevidenceRepository(self.db).update_assessment_review(
                assessment_id=aid,
                relevance_classification=payload["relevance_classification"],
                reviewer_reference=submitted_by,
                reviewer_notes=payload.get("reviewer_notes", "Human override via workflow intervention"),
                impact_classification=payload.get("impact_classification"),
            )
            return True

        if resolved_type == "override_claim_verification":
            aid = target_entity_id or str(payload["assessment_id"])
            ClaimVerificationRepository(self.db).record_human_review(
                assessment_id=aid,
                reviewer_id=submitted_by,
                action=payload.get("action", "override_outcome"),
                revised_outcome=payload.get("revised_outcome"),
                reviewer_comment=payload.get("reviewer_comment", "Override via workflow intervention"),
            )
            return True

        if resolved_type == "reject_claim_relationship":
            rid = target_entity_id or str(payload["relationship_id"])
            reject_flag = bool(payload.get("reject", True))
            ClaimVerificationRepository(self.db).update_relationship_rejection(
                rid,
                reject=reject_flag,
                reviewer_notes=payload.get(
                    "reviewer_notes",
                    f"{'Rejected' if reject_flag else 'Restored'} via intervention by {submitted_by}",
                ),
            )
            return True

        if resolved_type == "reclassify_gap_assessment":
            aid = target_entity_id or str(payload["assessment_id"])
            GapAssessmentRepository(self.db).record_human_review(
                assessment_id=aid,
                reviewer_id=submitted_by,
                action=payload.get("action", "reclassify"),
                revised_classification=payload.get("revised_classification"),
                revised_description=payload.get("revised_description"),
                reviewer_comment=payload.get("reviewer_comment", "Reclassified via workflow intervention"),
            )
            return True

        if resolved_type == "edit_report_section":
            rep_id = str(payload["report_id"])
            sec_id = payload.get("section_id") or target_entity_id
            sec = self.db.get(ReportSection, str(sec_id)) if sec_id else None
            if not sec and payload.get("section_key"):
                sec = self.db.scalars(
                    select(ReportSection).where(
                        ReportSection.report_id == rep_id,
                        ReportSection.section_key == str(payload["section_key"]),
                    ).limit(1)
                ).first()
            if not sec or sec.report_id != rep_id:
                return False
            ReportOrchestrator(self.db).edit_section(
                report_id=rep_id,
                section_id=sec.id,
                content_markdown=str(payload.get("content_markdown", "")),
                edited_by=submitted_by,
                edit_reason=payload.get("edit_reason", "Human report edit"),
            )
            return True

        if resolved_type == "upload_paper_pdf":
            from backend.app.services.workflow.pdf_staging import consume_staged_pdf_for_paper

            pid = target_entity_id or str(payload["paper_id"])
            staged_id = str(payload["staged_upload_id"])
            return consume_staged_pdf_for_paper(
                db=self.db,
                workflow_run_id=workflow_run_id,
                paper_id=pid,
                staged_upload_id=staged_id,
            )

        raise ValueError(f"Unsupported or unimplemented intervention type '{resolved_type}'.")
