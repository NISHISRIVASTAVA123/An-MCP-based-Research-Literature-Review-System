"""Artifact Provenance Lineage & Selective Recomputation Manager (Phase 10D)."""

from typing import Any, Dict, List, Optional
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.app.models.gap_assessment import ResearchGapAssessment
from backend.app.models.report import ResearchReport
from backend.app.models.workflow import ArtifactLineageRecord, WorkflowStageExecution
from backend.app.services.persistence.workflow_repository import WorkflowRepository
from backend.app.services.workflow.dependency_manager import DependencyManager


STAGE_ARTIFACT_TYPE_MAP: Dict[str, str] = {
    "plan_strategy": "search_strategy",
    "retrieve_literature": "canonical_paper_batch",
    "screen_literature": "screening_run",
    "retrieve_documents": "fulltext_document",
    "extract_evidence": "evidence_record",
    "build_evidence_graph": "graph_build_run",
    "synthesize_literature": "synthesis_run",
    "retrieve_counterevidence": "counterevidence_search_run",
    "verify_claims": "claim_verification_run",
    "assess_gaps": "research_gap_assessment",
    "generate_report": "research_report",
    "final_approval_gate": "final_approval",
}


class ArtifactLineageService:
    """Maintains versioned lineage chains and selectively invalidates downstream stages."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = WorkflowRepository(db)

    def record_stage_outputs(
        self,
        workflow_run_id: str,
        research_request_id: str,
        stage: WorkflowStageExecution,
        artifact_ids: List[str],
        input_hash: Optional[str] = None,
    ) -> List[ArtifactLineageRecord]:
        artifact_type = STAGE_ARTIFACT_TYPE_MAP.get(stage.stage_key, stage.stage_key)
        parent_ids: List[str] = []
        for dep_key in stage.depends_on or []:
            dep_stage = self.repo.get_stage(workflow_run_id, dep_key)
            if dep_stage and dep_stage.output_artifact_ids:
                parent_ids.extend(list(dep_stage.output_artifact_ids[:10]))

        # Mark prior current records for this stage superseded cleanly
        prior_stmt = select(ArtifactLineageRecord).where(
            ArtifactLineageRecord.workflow_run_id == workflow_run_id,
            ArtifactLineageRecord.stage_key == stage.stage_key,
        )
        prior_rows = list(self.db.scalars(prior_stmt).all())
        max_ver = max([r.version for r in prior_rows], default=0)
        new_ver = max_ver + 1

        first_new_id = artifact_ids[0] if artifact_ids else None
        for prev in prior_rows:
            if prev.is_current:
                prev.is_current = False
            if first_new_id and prev.version == max_ver and prev.superseded_by_id is None:
                prev.superseded_by_id = first_new_id

        created: List[ArtifactLineageRecord] = []
        targets = artifact_ids if artifact_ids else [f"{stage.stage_key}:empty:v{new_ver}"]
        for aid in targets[:50]:
            rec = ArtifactLineageRecord(
                workflow_run_id=workflow_run_id,
                research_request_id=research_request_id,
                stage_key=stage.stage_key,
                artifact_type=artifact_type,
                artifact_id=aid,
                version=new_ver,
                is_current=True,
                parent_artifact_ids=parent_ids[:20],
                input_hash=input_hash,
            )
            self.db.add(rec)
            created.append(rec)

        self.db.commit()
        for rec in created:
            self.db.refresh(rec)
        return created

    def invalidate_downstream_for_stages(
        self,
        workflow_run_id: str,
        root_stages: List[str],
        reason: str = "Upstream intervention invalidation",
    ) -> Dict[str, Any]:
        """Marks ONLY downstream dependent stages stale without discarding preserved upstream stages."""
        affected = DependencyManager.get_transitive_downstream(root_stages, include_roots=True)
        affected_set = set(affected)
        stages = self.repo.get_stages(workflow_run_id)
        marked_stale: List[str] = []
        preserved: List[str] = []

        for st in stages:
            if st.stage_key in affected_set:
                if st.status != "pending":
                    self.repo.update_stage_status(
                        st.id,
                        "stale",
                        warnings=list(st.warnings or []) + [f"Invalidated: {reason}"],
                    )
                marked_stale.append(st.stage_key)
            else:
                preserved.append(st.stage_key)

        self.db.execute(
            update(ArtifactLineageRecord)
            .where(
                ArtifactLineageRecord.workflow_run_id == workflow_run_id,
                ArtifactLineageRecord.stage_key.in_(affected),
                ArtifactLineageRecord.is_current.is_(True),
            )
            .values(is_current=False)
        )
        run = self.repo.get_run(workflow_run_id)
        for stage_key, artifact in (
            ("assess_gaps", ResearchGapAssessment),
            ("generate_report", ResearchReport),
        ):
            if stage_key in affected_set:
                self.db.execute(
                    update(artifact)
                    .where(artifact.research_request_id == run.research_request_id, artifact.is_current.is_(True))
                    .values(is_stale=True)
                )
        self.db.commit()

        return {
            "root_stages": root_stages,
            "affected_stages": affected,
            "marked_stale_stages": marked_stale,
            "preserved_stages": preserved,
        }
