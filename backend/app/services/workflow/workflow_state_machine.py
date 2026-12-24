"""Workflow State Machine, Approval Policies, and Canonical Stage Catalog (Phase 10)."""

from typing import Dict, List, Optional, Set, Tuple


RUN_TERMINAL_STATES: Set[str] = {"completed", "completed_with_warnings", "completed_insufficient_evidence", "cancelled"}
RUN_ACTIVE_STATES: Set[str] = {"queued", "running", "pausing", "cancelling"}
RUN_LOCK_STATES: Set[str] = RUN_ACTIVE_STATES | {
    "paused",
    "paused_budget_limit",
    "waiting_for_approval",
    "waiting_for_human_input",
    "interrupted_by_restart",
}
RUN_RESUMABLE_STATES: Set[str] = {
    "created",
    "paused",
    "paused_budget_limit",
    "waiting_for_approval",
    "waiting_for_human_input",
    "failed",
    "interrupted_by_restart",
}

VALID_RUN_TRANSITIONS: Dict[str, Set[str]] = {
    "created": {"queued", "running", "cancelled", "failed"},
    "queued": {"running", "pausing", "paused", "cancelling", "cancelled", "failed", "interrupted_by_restart"},
    "running": {
        "waiting_for_approval",
        "waiting_for_human_input",
        "pausing",
        "paused",
        "paused_budget_limit",
        "cancelling",
        "cancelled",
        "completed",
        "completed_with_warnings",
        "completed_insufficient_evidence",
        "failed",
        "interrupted_by_restart",
    },
    "pausing": {
        "paused",
        "paused_budget_limit",
        "cancelling",
        "cancelled",
        "completed",
        "completed_with_warnings",
        "completed_insufficient_evidence",
        "failed",
        "interrupted_by_restart",
    },
    "waiting_for_approval": {
        "queued",
        "running",
        "paused",
        "cancelling",
        "cancelled",
        "completed",
        "completed_with_warnings",
        "completed_insufficient_evidence",
        "interrupted_by_restart",
    },
    "waiting_for_human_input": {"queued", "running", "paused", "cancelling", "cancelled", "interrupted_by_restart"},
    "paused": {"queued", "running", "cancelling", "cancelled", "waiting_for_approval"},
    "paused_budget_limit": {"queued", "running", "cancelling", "cancelled"},
    "interrupted_by_restart": {"queued", "running", "paused", "cancelled"},
    "failed": {"queued", "running", "cancelled"},
    "cancelling": {"cancelled", "interrupted_by_restart"},
    "cancelled": set(),
    "completed": set(),
    "completed_with_warnings": {"queued", "running"},
    "completed_insufficient_evidence": {"queued", "running"},
}


# Canonical ordered dependency graph across Phases 1–8
WORKFLOW_STAGES: List[Dict[str, object]] = [
    {
        "stage_key": "plan_strategy",
        "phase_number": 1,
        "display_name": "Plan Research Search Strategy",
        "execution_order": 1,
        "depends_on": [],
    },
    {
        "stage_key": "retrieve_literature",
        "phase_number": 1,
        "display_name": "Multi-Provider Literature Retrieval",
        "execution_order": 2,
        "depends_on": ["plan_strategy"],
    },
    {
        "stage_key": "screen_literature",
        "phase_number": 2,
        "display_name": "PRISMA Literature Screening",
        "execution_order": 3,
        "depends_on": ["retrieve_literature"],
    },
    {
        "stage_key": "retrieve_documents",
        "phase_number": 2,
        "display_name": "Permitted Open-Access PDF Retrieval",
        "execution_order": 4,
        "depends_on": ["screen_literature"],
    },
    {
        "stage_key": "extract_evidence",
        "phase_number": 2,
        "display_name": "Structured Scientific Evidence Extraction",
        "execution_order": 5,
        "depends_on": ["retrieve_documents"],
    },
    {
        "stage_key": "build_evidence_graph",
        "phase_number": 3,
        "display_name": "Evidence Knowledge Graph Construction & Validation",
        "execution_order": 6,
        "depends_on": ["extract_evidence"],
    },
    {
        "stage_key": "synthesize_literature",
        "phase_number": 4,
        "display_name": "Literature Synthesis & Candidate Gap Generation",
        "execution_order": 7,
        "depends_on": ["build_evidence_graph"],
    },
    {
        "stage_key": "retrieve_counterevidence",
        "phase_number": 5,
        "display_name": "Adversarial Counterevidence Retrieval",
        "execution_order": 8,
        "depends_on": ["synthesize_literature"],
    },
    {
        "stage_key": "verify_claims",
        "phase_number": 6,
        "display_name": "Atomic Claim Decomposition & Graph Verification",
        "execution_order": 9,
        "depends_on": ["retrieve_counterevidence"],
    },
    {
        "stage_key": "assess_gaps",
        "phase_number": 7,
        "display_name": "Coverage Audit & Gap Classification",
        "execution_order": 10,
        "depends_on": ["verify_claims"],
    },
    {
        "stage_key": "generate_report",
        "phase_number": 8,
        "display_name": "Validated Draft Manuscript & Snapshot Generation",
        "execution_order": 11,
        "depends_on": ["assess_gaps"],
    },
    {
        "stage_key": "final_approval_gate",
        "phase_number": 8,
        "display_name": "Human Final Approval Gate (Pre-Finalization)",
        "execution_order": 12,
        "depends_on": ["generate_report"],
    },
]

STAGE_ORDER_MAP: Dict[str, int] = {str(s["stage_key"]): int(s["execution_order"]) for s in WORKFLOW_STAGES}


# Unified Approval Policies implementing Modes A (Autonomous), B (Collaborative), C (Guided)
APPROVAL_POLICIES: Dict[str, Dict[str, object]] = {
    "auto_draft": {
        "execution_mode": "autonomous",
        "description": "Autonomous end-to-end execution stopping only at mandatory safety / final approval gates.",
        "gate_after_stages": ["generate_report"],
    },
    "review_strategy": {
        "execution_mode": "collaborative",
        "description": "Pauses after search strategy planning and before report finalization.",
        "gate_after_stages": ["plan_strategy", "generate_report"],
    },
    "collaborative": {
        "execution_mode": "collaborative",
        "description": "Pauses after strategy planning, screening, gap assessment, and draft report generation.",
        "gate_after_stages": ["plan_strategy", "screen_literature", "assess_gaps", "generate_report"],
    },
    "strict_checkpoints": {
        "execution_mode": "collaborative",
        "description": "Pauses after strategy, screening, candidate gap synthesis, counterevidence, verification, gaps, and report.",
        "gate_after_stages": [
            "plan_strategy",
            "screen_literature",
            "synthesize_literature",
            "retrieve_counterevidence",
            "verify_claims",
            "assess_gaps",
            "generate_report",
        ],
    },
    "guided": {
        "execution_mode": "guided",
        "description": "Step-by-step confirmation between major scientific stages using the shared engine.",
        "gate_after_stages": [str(s["stage_key"]) for s in WORKFLOW_STAGES if s["stage_key"] != "final_approval_gate"],
    },
}

DEFAULT_POLICY_FOR_MODE: Dict[str, str] = {
    "autonomous": "auto_draft",
    "collaborative": "collaborative",
    "guided": "guided",
}


def resolve_execution_policy(
    execution_mode: str = "autonomous",
    approval_policy: Optional[str] = None,
    custom_checkpoint_overrides: Optional[Dict[str, object]] = None,
) -> Tuple[str, str, Set[str]]:
    """Normalizes mode + policy + custom gate overrides on the shared workflow engine."""
    policy_key = approval_policy or DEFAULT_POLICY_FOR_MODE.get(execution_mode, "auto_draft")
    if policy_key not in APPROVAL_POLICIES:
        raise ValueError(f"Unsupported approval policy '{policy_key}'.")

    policy_def = APPROVAL_POLICIES[policy_key]
    resolved_mode = execution_mode or str(policy_def["execution_mode"])
    gates: Set[str] = set(policy_def["gate_after_stages"])  # type: ignore[arg-type]

    # Mandatory pre-finalization approval gate cannot be bypassed automatically
    gates.add("generate_report")

    if custom_checkpoint_overrides:
        extra = custom_checkpoint_overrides.get("gate_after_stages")
        if isinstance(extra, list):
            for sk in extra:
                if sk in STAGE_ORDER_MAP:
                    gates.add(str(sk))
        disabled = custom_checkpoint_overrides.get("disable_gates")
        if isinstance(disabled, list) and resolved_mode != "guided":
            for sk in disabled:
                if sk != "generate_report":
                    gates.discard(str(sk))

    return resolved_mode, policy_key, gates


def validate_run_transition(current_status: str, target_status: str) -> None:
    """Validates workflow run state machine transitions strictly."""
    if current_status == target_status:
        return
    allowed = VALID_RUN_TRANSITIONS.get(current_status, set())
    if target_status not in allowed:
        raise ValueError(
            f"Invalid workflow state transition '{current_status}' -> '{target_status}'. Allowed: {sorted(allowed)}"
        )
