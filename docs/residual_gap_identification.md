# Residual Research-Gap Identification & Non-Destructive Refinement (Phase 7)

Implemented in [`backend/app/services/assessment/residual_gap_service.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/assessment/residual_gap_service.py).

## 1. Purpose
Broad baseline candidate gaps generated in Phase 4 are often **partially challenged or narrowed** after Phase 5 counterevidence discovery and Phase 6 atomic claim verification. Rather than either discarding a partially challenged gap completely or keeping an inaccurately broad claim, Phase 7 extracts a traceable **Residual Research Gap**.

## 2. Non-Destructive Preservation Contract
- Phase 4 `CandidateResearchGap.title` and `CandidateResearchGap.description` are **never mutated or overwritten** by Phase 7.
- Both `original_gap_description` and `refined_gap_description` are persisted side-by-side inside `residual_research_gaps` with monotonically incrementing `version` numbers across reassessments.

## 3. Claim & Counterevidence Partitioning Logic
For a given `CandidateResearchGap`, `ResidualGapService.analyze_residual_gap()` inspects:
- **Phase 6 Current `ClaimVerificationAssessment` verdicts**:
  - `contradicted` -> Added to `contradicted_claims` & `addressed_components`.
  - `qualified` -> Added to `qualified_claims` & narrowed in `remaining_unexplored_components`.
  - `supported` / `partially_supported` -> Added to `remaining_supported_claims` & `remaining_unexplored_components`.
  - `conflicting_evidence` / `insufficient_evidence` / `unassessed` -> Added to `unresolved_claims` & flagged for further resolution.
- **Phase 5 `CounterevidenceAssessment` records**:
  - Any `direct_counterevidence` or `partial_counterevidence` paper extracts its `actual_contribution_identified` into `addressed_components` and its citation into `relevant_counterevidence`.
- **Phase 4 `GapEvidenceLink` passages**:
  - Preserved in `supporting_evidence_references` alongside source paper titles.
- **Coverage Gaps**:
  - Phase 7 `LiteratureCoverageAssessment.limitations` are carried into `residual_research_gaps.coverage_limitations`.

## 4. Refined Description Synthesis
- **If `addressed_components` and `remaining_unexplored_components` both exist**: Formulates `"Refined from '<Title>': Although <existing contributions>, meaningful gaps remain regarding: <unexplored components>."`
- **If everything was refuted and zero unexplored components remain**: Explicitly reports narrowed status reflecting direct counterevidence contradiction.
- **If unchallenged and supported claims persist**: Produces a verified residual formulation anchoring surviving claims to retrieved domain evidence.
