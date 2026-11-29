# Phase 9 Experimental Design & Methodology

## 1. Research Questions (RQ1–RQ8)
- **RQ1 — Overall System Effectiveness**: How effectively does the integrated Phases 1–8 framework execute autonomous screening, evidence extraction, graph construction, synthesis, counterevidence retrieval, claim verification, gap classification, and report generation across distinct scientific domains?
- **RQ2 — Evidence Traceability**: To what extent does the framework preserve verbatim claim-to-evidence links, citation precision/recall, and unresolved-citation rejection relative to unverified summary baselines?
- **RQ3 — Research-Gap Assessment Quality**: Does combining Phase 5 counterevidence + Phase 6 claim verification + Phase 7 coverage gates improve accuracy and Macro-F1 while reducing False Novelty Rate compared with unverified baselines?
- **RQ4 — Counterevidence Effectiveness**: How accurately and completely does Phase 5 counterevidence retrieval detect `direct_counterevidence` and `partial_counterevidence` studies without conflating topically adjacent work?
- **RQ5 — Multi-Agent Decomposition & Ablation Contribution**: Which specialized components (Counterevidence, Claim Verification, Coverage Gates, Evidence Graph) provide the greatest accuracy/false-novelty improvement vs execution latency & memory overhead?
- **RQ6 — MCP Architecture Contribution**: What latency, schema-validation reliability, and error-recovery trade-offs arise from calling tools via FastMCP (`mcp_server`) compared with direct Python service calls?
- **RQ7 — Literature Coverage Sensitivity**: How do `high_coverage`, `moderate_coverage`, `low_coverage`, missing PDFs, and restricted database subsets affect false gap rates vs honest `inconclusive_due_to_insufficient_coverage` routing?
- **RQ8 — Report-Generation Reliability**: Do Phase 8 quality gates catch unresolved citations, overclaims, and counterevidence omissions while maintaining full section/claim traceability?

---

## 2. Independent & Dependent Variables
- **Independent Variables**:
  1. System configuration (`full_framework` vs Baselines `B`/`C`/`D` vs 6 controlled ablations).
  2. Benchmark corpus dataset (`cs_ai_evidence_graphs`, `health_clinical_nlp`, `climate_remote_sensing`, `se_automated_program_repair`).
  3. Coverage regime (`high_coverage` vs `low_coverage` / stress injection conditions).
  4. Orchestration layer (`mcp_tool_dispatch` vs `direct_service_call`).
- **Dependent Variables**:
  - Classification Accuracy, Macro-F1, **False Research-Gap / False Novelty Rate**, Counterevidence Recall & Precision, Claim Verification Accuracy & F1, Evidence Grounding Rate, Citation Integrity Rate, **Brier Score & ECE (Expected Calibration Error)**, End-to-End Runtime (ms, P50/P95), Peak RSS Memory Delta (`psutil`), DB Query Count, Payload Character/Token-Equivalent Estimate (`len/4`), and MCP Tool Invocation Success/Latency.

---

## 3. Data Leakage Controls & Baseline Fairness
1. **Frozen Curated Multi-Domain Corpus**: Four distinct domain benchmark datasets are stored with explicit provenance tags (`curated_evaluation_corpus`) and never read from `literature_review.db` dev tables.
2. **Same Retrieval Corpus & Controlled Conditions**: Baselines B, C, D and all 6 ablations operate over the identical candidate paper set, identical candidate gaps, and identical ground-truth annotations on deterministic offline engines (`model_version` & random seed recorded on every `ExperimentRun`). No stronger external LLM is hidden inside any comparison arm; live `.env` LLM comparisons remain explicitly optional and tracked as a distinct model condition if enabled.
3. **Zero Fabrication Policy**: Missing measurements (e.g., hosted API dollar cost or unsubmitted human evaluator scores) are recorded as `null` / `"unavailable_without_api_key"` or `"pending_human_annotation"`—never guessed or synthesized.
