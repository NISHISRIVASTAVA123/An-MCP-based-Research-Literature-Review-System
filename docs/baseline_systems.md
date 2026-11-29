# Baseline Systems & Fairness Protocol (Phase 9)

Implemented in [`baselines_and_ablations.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/evaluation/baselines_and_ablations.py).

## Comparative Configurations Under Controlled Conditions
All baselines execute against the **identical frozen corpus**, **identical gap targets**, and **deterministic local execution environment (`seed=42`, `llm_enabled=False`)** inside isolated ephemeral SQLite instances:
- **`full_framework`**: Executes full Phases 1–8 workflow (Evidence Graph + Phase 5 Counterevidence + Phase 6 Claim Verification + Phase 7 8-dim Coverage Gates + Phase 8 Traceable AST Report & 12-dim Quality Validation).
- **`baseline_d_summary`**: Literature retrieval + basic summarization without Counterevidence, Verification, Coverage Gates, or Evidence Graph (`179.6 ms`, `False Gap Rate = 1.000`).
- **`baseline_c_sequential`**: Sequential synthesis & paper-count threshold heuristic without Phase 5–7 verification/gates (`188.6 ms`, `False Gap Rate = 1.000`).
- **`baseline_b_single_pass`**: Monolithic single-pass heuristic without specialized phase decomposition (`166.3 ms`, `False Gap Rate = 1.000`).
- **External Commercial Tools (`Baseline E`) & Live Hosted LLM Costs**: Deliberately omitted from fabricated scoring because external commercial credentials and paid API keys are not present in `.env`; logged transparently as `is_available = False`.
