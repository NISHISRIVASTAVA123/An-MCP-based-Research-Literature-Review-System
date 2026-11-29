# Phase 9 Known Limitations & Threats to Validity

1. **Frozen Multi-Domain Scale vs External Large-Scale Corpora**:
   - Quantitative benchmarks use 4 frozen curated datasets (`ds-cs-ai-graphs`, `ds-health-clinical-nlp`, `ds-climate-remote-sensing`, `ds-se-program-repair`) totaling `8` unique ground-truth gap items (`12` paired evaluations across `3` repetitions).
   - While paired permutation tests show statistical significance against Baselines (`p = 0.003`) and Counterevidence ablation (`p = 0.007`), exact `McNemar` tests carry explicit `low_power_warning = True` when `N < 15`.
2. **External Hosted LLM APIs & External Baseline E**:
   - No paid OpenAI/Anthropic/Groq API credentials are bundled in `.env`. Therefore `llm_tokens_used` and `llm_cost_usd` remain explicitly `null` alongside conservative local payload token estimates (`~21.5k` est.), and external commercial tool `Baseline E` cannot be executed locally.
3. **Human Evaluation Pending Real Annotations**:
   - The 10-dimension blinded rubric UI (`EvaluationDashboardView.tsx`) and Kappa engine are operational, yet `submissions_count = 0` (`pending_human_annotation`) because no external domain experts have submitted ratings yet.
4. **Honest Classification Conservatism (`0.7917`) & Graph Fallback Behavior (`0.7917`)**:
   - Phase 7's lexical domain matcher conservatively downgraded two CS/SE strong opportunities lacking explicit surface domain tokens in short abstracts to `promising_requires_further_investigation` (`0.000` false gap rate).
   - `ablation_no_evidence_graph` matched `0.7917` because Phase 2 `EvidenceRecord` fallbacks still supply method/dataset counts when `GraphNode` entities are stripped; graph value is structural provenance and multi-hop contradiction linking rather than single-hop scalar counts.
5. **Single-User Local Research Workbench**:
   - Backend APIs do not enforce JWT authentication, matching Phases 1–8 workbench architecture.
