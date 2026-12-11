# Benchmark Dataset Expansion & Annotation Protocol

## 1. Pilot vs. Expanded Benchmark
* **Pilot Dataset (`ds-cs-ai-graphs`, `ds-health-clinical-nlp`, `ds-climate-remote-sensing`, `ds-se-program-repair`):** `4` domains, `8` annotated candidate gaps. Used strictly for software validation, connectivity testing, and pilot checks.
* **Research Evaluation Target:** `40–60` independently reviewed candidate gaps (`100+` for future journal submission) across all `6` canonical classifications (`strong_research_opportunity`, `promising_requires_further_investigation`, `partially_addressed_research_gap`, `already_addressed_or_substantially_resolved`, `insufficiently_supported_research_gap`, `inconclusive_due_to_insufficient_coverage`), covering abstract-only cases, missing PDFs, contradictory findings, outdated limitations, and synonym variations.

## 2. Required Fields per `BenchmarkAnnotation` Case
* `target_ref` (`candidate_gap_id`), `expected_label` (one of the 6 canonical labels), `expected_metadata` (`expected_is_gap`, `expected_rank`, `ce_mode`), `annotator_id`, `annotator_type`, optional `agreement_group` and `notes`.
* Counterevidence cases must register `target_entity_type="counterevidence"` with `target_ref="{gap_ref}:{paper_ref}"`.

## 3. Annotation Integrity Rules
1. Never promote unreviewed LLM outputs as ground-truth annotations.
2. Freeze datasets (`is_frozen=True`) and separate development prompts from held-out evaluation splits.
3. Prefer dual independent annotators with adjudication records and retain inter-rater disagreement metrics via `HumanEvaluationRecord` (`Cohen's kappa` / `Fleiss' kappa`).
4. Repeated experimental runs over the same `8` pilot items do not increase independent sample size ($N$).
