# Contradiction Analysis Methodology (Phase 6)

## 1. Context-Aware Cross-Paper Comparison

`ContradictionAnalysisAgent` compares opposing or divergent evidence relationships across distinct publications for a given `ResearchClaim` without prematurely classifying experimental setup variations as direct empirical contradictions.

For every publication pair `(Publication A, Publication B)`, the agent queries the Phase 3 Evidence Graph (`USES_METHOD`, `USES_MODEL`, `USES_DATASET`, `EVALUATED_USING`) to compare:
- Methodological architectures (`methodological_differences`)
- Evaluated benchmarks and datasets (`dataset_differences`)
- Reported evaluation metrics (`evaluation_differences`)

---

## 2. Contradiction Categories (6 Types)

1. **`different_research_scopes`**: One study provides qualifying scope boundaries against another's claim (`verification_status="context_resolved"`).
2. **`context_dependent_disagreement`**: Publications report opposing outcomes while evaluating different datasets or metrics (e.g., `PubMedQA` vs `arXiv-CS-Review`). Classified as context-dependent variation rather than direct refutation (`verification_status="context_resolved"`).
3. **`direct_methodological_contradiction`**: Distinct methodological architectures directly oppose each other on the same claim assertion (`verification_status="confirmed_contradiction"`).
4. **`contradictory_empirical_findings`**: Opposing full-text verified passages under comparable datasets/scope (`verification_status="confirmed_contradiction"`).
5. **`apparent_contradiction_requiring_review`**: At least one publication relies on Level 3 abstract-level evidence; requires human inspection of full text (`verification_status="unresolved"`).
6. **`conflicting_interpretations`**: Opposing conclusions without identifiable experimental parameter differences (`verification_status="unresolved"`).

The analyzer never invents post-hoc rationalizations; when cause is uncertain, it sets `verification_status="unresolved"`.
