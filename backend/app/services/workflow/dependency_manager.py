"""Dependency Graph Manager & Downstream Invalidation Calculator (Phase 10)."""

from typing import Dict, List, Set
from backend.app.services.workflow.workflow_state_machine import STAGE_ORDER_MAP, WORKFLOW_STAGES


STAGE_DEPENDENCIES: Dict[str, List[str]] = {
    str(s["stage_key"]): list(s["depends_on"]) for s in WORKFLOW_STAGES
}


# Mapping from human intervention / artifact edit target to invalidated stages
INTERVENTION_STAGE_IMPACT: Dict[str, List[str]] = {
    "adjust_scope_or_criteria": ["plan_strategy"],
    "edit_strategy_queries": ["retrieve_literature"],
    "add_user_paper": ["screen_literature"],
    "screening_override": ["retrieve_documents"],
    "upload_paper_pdf": ["extract_evidence"],
    "edit_extracted_evidence": ["build_evidence_graph"],
    "edit_candidate_gap": ["retrieve_counterevidence"],
    "override_counterevidence": ["verify_claims"],
    "override_claim_verification": ["assess_gaps"],
    "reject_claim_relationship": ["verify_claims"],
    "reclassify_gap_assessment": ["generate_report"],
    "edit_report_section": ["final_approval_gate"],
    "approve_stage": [],
    "reject_stage": [],
}


class DependencyManager:
    """Computes topological dependencies and minimal selective recomputation subsets."""

    @staticmethod
    def get_direct_downstream(stage_key: str) -> List[str]:
        return [
            str(s["stage_key"])
            for s in WORKFLOW_STAGES
            if stage_key in (s["depends_on"] or [])
        ]

    @classmethod
    def get_transitive_downstream(cls, root_stages: List[str], include_roots: bool = True) -> List[str]:
        """Returns ordered minimal set of stages affected by edits at `root_stages`."""
        affected: Set[str] = set()
        queue = list(root_stages)
        while queue:
            curr = queue.pop(0)
            if curr not in STAGE_ORDER_MAP:
                continue
            if include_roots or curr not in root_stages:
                affected.add(curr)
            for child in cls.get_direct_downstream(curr):
                if child not in affected:
                    affected.add(child)
                    queue.append(child)
        return sorted(affected, key=lambda k: STAGE_ORDER_MAP.get(k, 999))

    @classmethod
    def compute_recomputation_plan(
        cls,
        intervention_type: str,
        explicit_start_stage: str | None = None,
    ) -> Dict[str, object]:
        """Determines root stage(s) to invalidate and downstream cascade order."""
        roots = (
            [explicit_start_stage]
            if explicit_start_stage and explicit_start_stage in STAGE_ORDER_MAP
            else list(INTERVENTION_STAGE_IMPACT.get(intervention_type, []))
        )
        affected = cls.get_transitive_downstream(roots, include_roots=True) if roots else []
        all_keys = [str(s["stage_key"]) for s in WORKFLOW_STAGES]
        preserved = [k for k in all_keys if k not in set(affected)]
        return {
            "intervention_type": intervention_type,
            "root_stages": roots,
            "affected_stages": affected,
            "preserved_upstream_stages": preserved,
        }
