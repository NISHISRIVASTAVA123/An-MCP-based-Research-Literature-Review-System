# Ablation Study Methodology & Observed Findings

Implemented in [`baselines_and_ablations.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/evaluation/baselines_and_ablations.py).

## Controlled Ablation Configurations
- `ablation_no_counterevidence`: Omits Phase 5 counterevidence search & assessments cleanly -> **`False Gap Rate` jumps `0.000 -> 0.750`**, confirming Phase 5 is critical to refuting solved problems.
- `ablation_no_claim_verification`: Omits Phase 6 atomic verification assessments -> exact Gap Accuracy drops `0.792 -> 0.583`.
- `ablation_no_coverage_gates`: Bypasses Phase 7 non-compensatory coverage gates in favor of naive composite score averaging -> **`False Gap Rate` jumps `0.000 -> 0.250`** on sparse arXiv climate fixtures.
- `ablation_no_evidence_graph`: Omits Phase 3 `GraphNode` projections -> accuracy held steady at `0.792` because `LiteratureCoverageService` retains Phase 2 `EvidenceRecord` fallbacks (reported transparently without inflating Graph claims).
- `ablation_no_mcp_orchestration`: Executes direct Python orchestrators cleanly instead of FastMCP wrappers (`1205.5 ms` direct vs `1669.3 ms` MCP dispatch, identical `0.792` accuracy).
