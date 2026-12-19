"""Centralized Phase 9 Metric Metadata Registry & Configuration Display Catalog.

Single authoritative presentation contract for every metric computed, persisted,
or exported across Phase 9 without altering any underlying mathematical formulas,
database column names, or experimental outputs.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

PRESERVED_ACRONYMS: Dict[str, str] = {
    "llm": "LLM",
    "mcp": "MCP",
    "f1": "F1",
    "fgr": "FGR",
    "mrr": "MRR",
    "ndcg": "nDCG",
    "ece": "ECE",
    "doi": "DOI",
    "p95": "P95",
    "p50": "P50",
    "api": "API",
    "usd": "USD",
    "mb": "MB",
    "ms": "ms",
    "sql": "SQL",
    "db": "DB",
    "ci": "CI",
    "rq": "RQ",
    "ce": "Counterevidence",
}

CONFIGURATION_METADATA: Dict[str, Dict[str, Any]] = {
    "full_framework": {
        "id": "full_framework",
        "display_name": "Full Proposed Framework",
        "short_name": "Full Framework",
        "category": "Proposed System",
        "is_live_llm": False,
        "component_removed": None,
        "description": (
            "Integrated multi-agent MCP architecture executing Phases 1–8: retrieval, screening, "
            "Evidence Knowledge Graph construction, synthesis, adversarial counterevidence search, "
            "atomic claim verification, and non-compensatory coverage-aware decision gates."
        ),
    },
    "baseline_b_single_pass": {
        "id": "baseline_b_single_pass",
        "display_name": "Baseline B — Single-Pass Approach",
        "short_name": "Baseline B (Single-Pass)",
        "category": "Deterministic Heuristic Baseline",
        "is_live_llm": False,
        "component_removed": "Adversarial counterevidence, claim verification, evidence graph & coverage gates",
        "description": (
            "Deterministic single-pass heuristic predicting research-gap status solely from initial "
            "supporting counts without Phase 5 counterevidence lookup, Phase 6 verification, or Phase 7 coverage gates."
        ),
    },
    "baseline_c_sequential": {
        "id": "baseline_c_sequential",
        "display_name": "Baseline C — Sequential Approach",
        "short_name": "Baseline C (Sequential)",
        "category": "Deterministic Heuristic Baseline",
        "is_live_llm": False,
        "component_removed": "Coverage-aware gates & adversarial counterevidence verification",
        "description": (
            "Deterministic sequential pipeline lacking explicit adversarial counterevidence verification "
            "and non-compensatory coverage gating."
        ),
    },
    "baseline_d_summary": {
        "id": "baseline_d_summary",
        "display_name": "Baseline D — Summary-Only Approach",
        "short_name": "Baseline D (Summary-Only)",
        "category": "Deterministic Heuristic Baseline",
        "is_live_llm": False,
        "component_removed": "Graph grounding, counterevidence retrieval, verification & coverage audit",
        "description": (
            "Deterministic abstract/summary-only baseline simulating unverified summarization workflows "
            "without passage provenance, counterevidence refutation checks, or coverage auditing."
        ),
    },
    "live_llm_single_pass": {
        "id": "live_llm_single_pass",
        "display_name": "Baseline E — Live LLM Single-Pass Prompt",
        "short_name": "Baseline E (Live LLM Single-Pass)",
        "category": "Hosted/Local Live LLM Baseline",
        "is_live_llm": True,
        "component_removed": "MCP tool orchestration, Phase 5 retrieval & Phase 7 deterministic gates",
        "description": (
            "Actual hosted/local LLM inference given a single prompt over isolated `<UNTRUSTED_CORPUS_JSON>` "
            "evidence and constrained to structured JSON classification across the 6 Phase 7 classes."
        ),
    },
    "live_llm_structured": {
        "id": "live_llm_structured",
        "display_name": "Baseline F — Live LLM Structured Decomposition",
        "short_name": "Baseline F (Live LLM Structured)",
        "category": "Hosted/Local Live LLM Baseline",
        "is_live_llm": True,
        "component_removed": "Live Phase 5 academic counterevidence retrieval & Phase 7 deterministic coverage gates",
        "description": (
            "Actual hosted/local LLM inference using two-step structured reasoning (sub-claim analysis -> "
            "verdict) over fixed corpus evidence without external Phase 5 search or Phase 7 coverage gates."
        ),
    },
    "ablation_no_counterevidence": {
        "id": "ablation_no_counterevidence",
        "display_name": "Without Counterevidence Retrieval",
        "short_name": "No Counterevidence",
        "category": "Controlled Ablation",
        "is_live_llm": False,
        "component_removed": "Phase 5 Adversarial Counterevidence Search & Relevance Assessment",
        "description": (
            "Identical to Full Proposed Framework except Phase 5 counterevidence search and relevance "
            "assessments are omitted before claim verification and Phase 7 classification."
        ),
    },
    "ablation_no_claim_verification": {
        "id": "ablation_no_claim_verification",
        "display_name": "Without Claim Verification",
        "short_name": "No Claim Verification",
        "category": "Controlled Ablation",
        "is_live_llm": False,
        "component_removed": "Phase 6 Atomic Claim Decomposition & Graph Contradiction Verification",
        "description": (
            "Identical to Full Proposed Framework except Phase 6 atomic claim decomposition and evidence "
            "classification are bypassed."
        ),
    },
    "ablation_no_coverage_gates": {
        "id": "ablation_no_coverage_gates",
        "display_name": "Without Coverage-Aware Decision Gates",
        "short_name": "No Coverage Gates",
        "category": "Controlled Ablation",
        "is_live_llm": False,
        "component_removed": "Phase 7 Non-Compensatory Literature Coverage Gates",
        "description": (
            "Identical to Full Proposed Framework except Phase 7 non-compensatory coverage gates are "
            "disabled, classifying purely from unconstrained composite score and counterevidence resistance."
        ),
    },
    "ablation_no_evidence_graph": {
        "id": "ablation_no_evidence_graph",
        "display_name": "Without Evidence Knowledge Graph",
        "short_name": "No Evidence Graph",
        "category": "Controlled Ablation",
        "is_live_llm": False,
        "component_removed": "Phase 3 Canonical Evidence Knowledge Graph Traversal",
        "description": (
            "Identical to Full Proposed Framework except Phase 3 canonical entity/claim graph "
            "construction is omitted."
        ),
    },
    "ablation_no_specialized_agents": {
        "id": "ablation_no_specialized_agents",
        "display_name": "Without Specialized Agents",
        "short_name": "No Specialized Agents",
        "category": "Controlled Ablation",
        "is_live_llm": False,
        "component_removed": "Phase-separated specialized agent orchestration",
        "description": (
            "Ablated configuration testing unified execution without specialized phase-specific agent boundaries."
        ),
    },
    "ablation_no_mcp_orchestration": {
        "id": "ablation_no_mcp_orchestration",
        "display_name": "Without MCP Orchestration (Direct Calls)",
        "short_name": "Direct Calls (No MCP)",
        "category": "Controlled Ablation",
        "is_live_llm": False,
        "component_removed": "FastMCP JSON-RPC dispatch wrapper",
        "description": (
            "Direct Python service calls bypassing FastMCP schema validation and tool dispatch to isolate "
            "MCP orchestration serialization overhead."
        ),
    },
    "pending_human_annotation": {
        "id": "pending_human_annotation",
        "display_name": "Awaiting Human Evaluation",
        "short_name": "Awaiting Human Eval",
        "category": "Status",
        "is_live_llm": False,
        "component_removed": None,
        "description": "No blinded human reviewer submissions have been recorded yet; synthetic ratings are never generated.",
    },
    "annotated": {
        "id": "annotated",
        "display_name": "Human Evaluation Recorded",
        "short_name": "Annotated",
        "category": "Status",
        "is_live_llm": False,
        "component_removed": None,
        "description": "Genuine blinded human reviewer scores have been persisted in SQLite.",
    },
}


def format_fallback_metric_name(metric_id: str) -> str:
    """Produces a readable scientific fallback label without breaking known acronyms."""
    raw = (metric_id or "").strip()
    if not raw:
        return "Unknown Metric"
    if raw == "cohens_d":
        return "Cohen's d Effect Size"
    if raw == "cohens_kappa":
        return "Cohen's Kappa (κ)"
    if raw == "fleiss_kappa":
        return "Fleiss' Kappa (κ)"
    if raw == "p_value":
        return "Statistical Significance (p-value)"
    if raw == "adjusted_p_value":
        return "Adjusted p-value"
    parts = [p for p in re.split(r"[_\-\s]+", raw) if p]
    out: List[str] = []
    for p in parts:
        pl = p.lower()
        if pl in PRESERVED_ACRONYMS:
            out.append(PRESERVED_ACRONYMS[pl])
        else:
            out.append(p.capitalize())
    return " ".join(out)


def _m(
    *,
    id: str,
    slug: str,
    display_name: str,
    short_name: str,
    abbreviation: str,
    category: str,
    summary: str,
    detailed_description: str,
    purpose: str,
    formula: str,
    formula_latex: str,
    formula_variables: List[Dict[str, str]],
    calculation_methodology: str,
    interpretation_guidelines: List[str],
    calculation_example: Dict[str, Any],
    research_question_ids: List[str],
    limitations: List[str],
    related_metric_ids: List[str],
    unit: str,
    value_type: str,
    valid_range: Optional[Dict[str, Any]],
    preferred_direction: str,
    backend_source: str,
    availability_conditions: List[str],
    aliases: Optional[List[str]] = None,
    source_references: Optional[List[Dict[str, str]]] = None,
    existing_eval_locations: Optional[List[str]] = None,
    existing_export_locations: Optional[List[str]] = None,
    methodology_version: str = "phase9-v1.1",
) -> Dict[str, Any]:
    return {
        "id": id,
        "slug": slug,
        "aliases": aliases or [],
        "displayName": display_name,
        "shortName": short_name,
        "abbreviation": abbreviation,
        "category": category,
        "summary": summary,
        "detailedDescription": detailed_description,
        "purpose": purpose,
        "formula": formula,
        "formulaLatex": formula_latex,
        "formulaVariables": formula_variables,
        "calculationMethodology": calculation_methodology,
        "unit": unit,
        "valueType": value_type,
        "validRange": valid_range,
        "preferredDirection": preferred_direction,
        "interpretationGuidelines": interpretation_guidelines,
        "calculationExample": calculation_example,
        "researchQuestionIds": research_question_ids,
        "limitations": limitations,
        "relatedMetricIds": related_metric_ids,
        "sourceReferences": source_references or [
            {"title": "MetricsService & StatisticalAnalysisService (Phase 9 Implementation)", "ref": backend_source}
        ],
        "availabilityConditions": availability_conditions,
        "backendSource": backend_source,
        "existingFrontendLocations": existing_eval_locations or ["Phase 9 Evaluation Dashboard"],
        "existingExportLocations": existing_export_locations or ["JSON", "CSV", "Markdown", "PDF"],
        "methodologyVersion": methodology_version,
        # Preserve backward-compatible keys consumed by legacy API clients/tests:
        "range": (
            f"{valid_range['min']} - {valid_range['max']}" + (" (lower is better)" if preferred_direction == "lower" else "")
            if valid_range and valid_range.get("min") is not None and valid_range.get("max") is not None
            else "Unbounded / context-dependent"
        ),
        "interpretation": summary,
    }


METRIC_DEFINITIONS: List[Dict[str, Any]] = [
    # ------------------------------------------------------------------
    # 1. Research-Gap Assessment & Classification
    # ------------------------------------------------------------------
    _m(
        id="false_gap_rate",
        slug="false-research-gap-rate",
        aliases=["fgr", "false_novelty_rate"],
        display_name="False Research-Gap Rate (FGR)",
        short_name="False Gap Rate",
        abbreviation="FGR",
        category="Research-Gap Assessment",
        summary="Proportion of reference non-gap cases (already addressed, insufficiently supported, or inconclusive) falsely promoted as strong or promising research opportunities.",
        detailed_description=(
            "Measures the system's false-positive novelty promotion rate over negative ground-truth cases. "
            "Specifically, every benchmark candidate gap marked expected_is_gap = False represents a hypothesis "
            "that should NOT be promoted as a strong or promising opportunity (e.g., already solved in existing "
            "literature, lacking empirical coverage, or partially addressed only). FGR computes how many of those "
            "eligible non-gap cases were erroneously classified into positive opportunity tiers "
            "('strong_research_opportunity' or 'promising_requires_further_investigation')."
        ),
        purpose=(
            "Primary hypothesis metric evaluating whether adversarial counterevidence retrieval (Phase 5), "
            "claim verification (Phase 6), and non-compensatory coverage gates (Phase 7) prevent false research-gap promotion."
        ),
        formula="FGR = FP_strong_or_promising / N_non_gap",
        formula_latex=r"\text{FGR} = \frac{\text{FP}_{\text{strong\_or\_promising}}}{N_{\text{non\_gap}}}",
        formula_variables=[
            {"symbol": "FP_strong_or_promising", "definition": "Count of eligible reference non-gap instances predicted as strong_research_opportunity or promising_requires_further_investigation", "unit": "count", "interpretation": "Fewer false promotions produce lower FGR"},
            {"symbol": "N_non_gap", "definition": "Total count of eligible reference instances with expected_is_gap = False", "unit": "count", "interpretation": "Denominator population (false-positive-rate style, NOT predicted positives)"},
        ],
        calculation_methodology=(
            "Computed in MetricsService.false_gap_rate(expected_is_gap, predicted_classes). "
            "For every annotation in the dataset where expected_metadata.expected_is_gap is False (including "
            "already_addressed_or_substantially_resolved, insufficiently_supported_research_gap, inconclusive_due_to_insufficient_coverage, "
            "and partially_addressed_research_gap), counts predictions falling inside "
            "{'strong_research_opportunity', 'promising_requires_further_investigation'}. If N_non_gap == 0, returns None "
            "(unavailable/undefined rather than 0.0)."
        ),
        interpretation_guidelines=[
            "Lower values are strictly preferred (0.0000 indicates zero false-positive gap promotions on the evaluated benchmark).",
            "Always interpret alongside Genuine Opportunity Recall so a low FGR is not trivially achieved by abstaining or rejecting everything.",
            "This metric follows a false-positive rate formulation over non-gap ground-truth cases—do not confuse its denominator with False Discovery Rate (predicted positives).",
            "A 0% FGR on curated fixed corpora does not prove zero false gaps on unseen open-world literature.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Suppose 4 eligible reference non-gap cases exist, and a model promotes 3 of them as strong or promising opportunities while correctly withholding 1.",
            "steps": ["N_non_gap = 4", "FP_strong_or_promising = 3", "FGR = 3 / 4 = 0.75 (75%)"],
            "result": "0.75 (75%)",
        },
        research_question_ids=["RQ1", "RQ3", "RQ4", "RQ5"],
        limitations=[
            "Depends directly on the binary expected_is_gap ground-truth boundary in frozen benchmark annotations.",
            "Controlled benchmarks may contain fewer ambiguous borderline cases than noisy real-world corpora.",
        ],
        related_metric_ids=["gap_accuracy", "genuine_gap_recall", "counterevidence_recall", "abstention_rate"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="lower",
        backend_source="MetricsService.false_gap_rate (backend/app/services/evaluation/metrics_service.py)",
        availability_conditions=["Requires >= 1 benchmark gap annotation with expected_is_gap = False."],
        existing_eval_locations=["Overview Chart", "Overview Comparison Table", "Metric Cards", "Case Comparison"],
    ),
    _m(
        id="gap_accuracy",
        slug="gap-classification-accuracy",
        aliases=["gap_classification_accuracy", "accuracy"],
        display_name="Research-Gap Classification Accuracy",
        short_name="Classification Accuracy",
        abbreviation="Acc",
        category="Research-Gap Assessment",
        summary="Exact agreement fraction between predicted Phase 7 classifications and reference 6-class ground-truth labels.",
        detailed_description=(
            "Measures the fraction of evaluated candidate research gaps whose predicted category matches the exact "
            "reference classification across all six canonical categories: strong_research_opportunity, "
            "promising_requires_further_investigation, partially_addressed_research_gap, "
            "already_addressed_or_substantially_resolved, insufficiently_supported_research_gap, and "
            "inconclusive_due_to_insufficient_coverage."
        ),
        purpose="Quantifies fine-grained 6-way classification precision across all gap states rather than binary novelty alone.",
        formula="Accuracy = Correct_Predictions / Total_Evaluated_Gaps",
        formula_latex=r"\text{Accuracy} = \frac{\sum_{i=1}^{N} \mathbb{I}(\hat{y}_i = y_i)}{N}",
        formula_variables=[
            {"symbol": "y_hat_i", "definition": "Predicted classification for gap i", "unit": "class label", "interpretation": "Exact string category predicted by evaluated configuration"},
            {"symbol": "y_i", "definition": "Expert reference classification for gap i", "unit": "class label", "interpretation": "Withheld ground-truth label from BenchmarkAnnotation"},
            {"symbol": "N", "definition": "Number of evaluated gap annotations in sample", "unit": "count", "interpretation": "Total evaluated instances (or completed instances for valid-subset accuracy)"},
        ],
        calculation_methodology=(
            "Computed via MetricsService.classification_accuracy_and_macro_f1(y_true, y_pred). Counts exact label "
            "equality (y_pred == y_true) divided by len(y_true). Missing predictions fall back to "
            "'insufficiently_supported_research_gap' in deterministic runs or are excluded from valid-case denominator "
            "in Live LLM runs (see Overall Planned-Case Accuracy)."
        ),
        interpretation_guidelines=[
            "Higher values are preferred (0.0 to 1.0 / 0% to 100%).",
            "A conservative system can intentionally trade exact accuracy (e.g., routing a strong opportunity to 'promising_requires_further_investigation') to keep False Research-Gap Rate near zero.",
            "Accuracy alone can hide minority-class misses when classes are imbalanced; inspect Macro-Averaged F1 Score alongside Accuracy.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Out of 8 evaluated candidate gaps, 6 match the exact reference category and 2 differ.",
            "steps": ["Correct matches = 6", "N = 8", "Accuracy = 6 / 8 = 0.75 (75.0%)"],
            "result": "0.75 (75.0%)",
        },
        research_question_ids=["RQ3", "RQ4", "RQ5"],
        limitations=[
            "Does not award partial credit between adjacent conservative labels (e.g., strong vs. promising).",
            "Does not distinguish harmless conservative errors from harmful false-positive gap promotions—inspect FGR for risk direction.",
        ],
        related_metric_ids=["false_gap_rate", "gap_macro_f1", "overall_planned_accuracy", "cohens_d"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="MetricsService.classification_accuracy_and_macro_f1",
        availability_conditions=["Requires >= 1 benchmark gap annotation."],
    ),
    _m(
        id="overall_planned_accuracy",
        slug="overall-planned-case-accuracy",
        aliases=[],
        display_name="Overall Planned-Case Accuracy",
        short_name="Planned Accuracy",
        abbreviation="PlanAcc",
        category="Research-Gap Assessment",
        summary="Classification accuracy penalizing incomplete, timed-out, or unparsed responses over all planned benchmark items.",
        detailed_description=(
            "Counts uncompleted, errored, or schema-invalid benchmark cases (for example during Live LLM API failures "
            "or quota pauses) as incorrect predictions in the denominator, preventing selective reporting over only "
            "completed responses."
        ),
        purpose="Ensures fair comparison between deterministic pipelines and external LLM APIs that may skip or fail queries.",
        formula="Overall Planned Accuracy = Exact_Matches / Total_Planned_Cases",
        formula_latex=r"\text{Planned Acc} = \frac{\text{Correct Completed Cases}}{N_{\text{planned}}}",
        formula_variables=[
            {"symbol": "Correct Completed Cases", "definition": "Cases that completed validly AND matched ground truth", "unit": "count", "interpretation": "Numerator matching exact reference class"},
            {"symbol": "N_planned", "definition": "Total planned candidate gaps across evaluated datasets", "unit": "count", "interpretation": "Includes errored/uncompleted Live LLM cases"},
        ],
        calculation_methodology="Computed in LiveLLMBaselineService and BaselineAndAblationRunner; equals Classification Accuracy when Valid Response Rate is 1.0.",
        interpretation_guidelines=[
            "Higher values are preferred.",
            "Compare against Research-Gap Classification Accuracy: divergence signals incomplete API execution or schema validation failures.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "8 planned cases: 6 completed (3 right, 3 wrong) and 2 failed due to rate limit.",
            "steps": ["Valid-only Accuracy = 3/6 = 50.0%", "Overall Planned Accuracy = 3/8 = 37.5%"],
            "result": "0.375 (37.5%)",
        },
        research_question_ids=["RQ4", "RQ8"],
        limitations=["Penalizes transient network/rate-limit interruptions identically to wrong reasoning unless resumed."],
        related_metric_ids=["gap_accuracy", "valid_response_rate", "completion_rate"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="LiveLLMBaselineService.execute_dataset_configuration",
        availability_conditions=["Requires >= 1 planned benchmark case."],
    ),
    _m(
        id="gap_macro_f1",
        slug="macro-f1-score",
        aliases=["macro_f1"],
        display_name="Macro-Averaged F1 Score",
        short_name="Macro-F1",
        abbreviation="Macro-F1",
        category="Research-Gap Assessment",
        summary="Unweighted arithmetic mean of per-class F1 scores across all observed reference gap categories.",
        detailed_description=(
            "Computes precision, recall, and harmonic F1 independently for each reference gap classification label "
            "present in ground truth (`y_true`), then takes their unweighted mean. Equal weighting prevents frequent "
            "classes from masking poor performance on rare categories such as 'already_addressed' or 'inconclusive'."
        ),
        purpose="Measures balanced multi-class performance across the 6 gap classification tiers under small or skewed label distributions.",
        formula="Macro-F1 = (1 / |C_ref|) * sum_{c in C_ref} (2 * P_c * R_c) / (P_c + R_c)",
        formula_latex=r"\text{Macro-F1} = \frac{1}{|C_{\text{ref}}|} \sum_{c \in C_{\text{ref}}} \frac{2 \, P_c \, R_c}{P_c + R_c}",
        formula_variables=[
            {"symbol": "C_ref", "definition": "Set of distinct classification labels observed in ground-truth y_true", "unit": "classes", "interpretation": "Only classes present in reference annotations contribute to average"},
            {"symbol": "P_c", "definition": "Per-class Precision = TP_c / (TP_c + FP_c)", "unit": "ratio", "interpretation": "0.0 if class c has zero predicted positives"},
            {"symbol": "R_c", "definition": "Per-class Recall = TP_c / (TP_c + FN_c)", "unit": "ratio", "interpretation": "Fraction of true class c instances recovered"},
        ],
        calculation_methodology=(
            "Implemented in MetricsService.classification_accuracy_and_macro_f1. Iterates over sorted(set(y_true) | set(y_pred)), "
            "computes per-class TP/FP/FN, sets F1_c = 0.0 when P_c + R_c == 0, and averages F1_c strictly across classes appearing in y_true."
        ),
        interpretation_guidelines=[
            "Higher values are preferred (0.0 to 1.0).",
            "A configuration that predicts only 1 class gets low Macro-F1 even if overall Accuracy looks moderate.",
            "On small datasets where some classes have only 1–2 examples, a single misclassification shifts Macro-F1 substantially.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "3 reference classes have F1 scores 1.00, 0.67, and 0.00.",
            "steps": ["Sum = 1.67", "Classes in y_true = 3", "Macro-F1 = 1.67 / 3 = 0.5567"],
            "result": "0.5567",
        },
        research_question_ids=["RQ3", "RQ4", "RQ5"],
        limitations=["With small domain corpora (e.g., 2 gaps per domain), classes absent in a single dataset are excluded from that dataset's Macro-F1."],
        related_metric_ids=["gap_accuracy", "f1_score", "false_gap_rate"],
        unit="score",
        value_type="decimal",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="MetricsService.classification_accuracy_and_macro_f1",
        availability_conditions=["Requires >= 1 benchmark gap annotation."],
    ),
    _m(
        id="genuine_gap_recall",
        slug="genuine-opportunity-recall",
        aliases=[],
        display_name="Genuine Opportunity Recall",
        short_name="Genuine Opp. Recall",
        abbreviation="OppRec",
        category="Research-Gap Assessment",
        summary="Fraction of true positive research opportunities (`expected_is_gap = True`) successfully retained in positive opportunity classes.",
        detailed_description=(
            "Acts as a non-degeneracy safeguard alongside False Research-Gap Rate: evaluates whether the system still "
            "identifies genuinely valid opportunities (`strong_research_opportunity` or "
            "`promising_requires_further_investigation`) instead of trivially predicting 'inconclusive' or 'already_addressed' everywhere."
        ),
        purpose="Ensures low FGR comes from targeted rejection of invalid gaps rather than blind over-rejection.",
        formula="Genuine Opportunity Recall = TP_strong_or_promising / Total_Reference_Opportunities",
        formula_latex=r"\text{Genuine Recall} = \frac{\text{TP}_{\text{strong\_or\_promising}}}{\text{Total Reference Opportunities}}",
        formula_variables=[
            {"symbol": "TP_strong_or_promising", "definition": "Reference cases with expected_is_gap=True predicted as strong or promising opportunity", "unit": "count", "interpretation": "Recovered true gaps"},
            {"symbol": "Total Reference Opportunities", "definition": "Total benchmark cases where expected_is_gap = True", "unit": "count", "interpretation": "All valid opportunity instances"},
        ],
        calculation_methodology="Implemented in MetricsService.genuine_gap_recall_and_precision; returns None if dataset has zero true opportunities.",
        interpretation_guidelines=[
            "Higher values are preferred.",
            "Must be read as a pair with False Research-Gap Rate (FGR): an ideal framework maximizes Genuine Opportunity Recall while keeping FGR near 0.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Out of 4 genuine opportunities, the system retains 3 and over-conservatively downgrades 1.",
            "steps": ["TP = 3, Total True Opportunities = 4", "Genuine Opportunity Recall = 3 / 4 = 0.75 (75%)"],
            "result": "0.75 (75%)",
        },
        research_question_ids=["RQ3", "RQ4", "RQ5"],
        limitations=["Conservative lexical/coverage checks on short abstracts can reduce recall even when true gaps exist."],
        related_metric_ids=["false_gap_rate", "genuine_gap_precision", "abstention_rate"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="MetricsService.genuine_gap_recall_and_precision",
        availability_conditions=["Requires >= 1 benchmark case with expected_is_gap = True."],
    ),
    _m(
        id="genuine_gap_precision",
        slug="genuine-opportunity-precision",
        aliases=[],
        display_name="Genuine Opportunity Precision",
        short_name="Genuine Opp. Precision",
        abbreviation="OppPrec",
        category="Research-Gap Assessment",
        summary="Proportion of predicted positive opportunities that correspond to genuine reference research opportunities.",
        detailed_description=(
            "Measures trustworthiness of positive opportunity recommendations: among all candidate gaps classified into "
            "'strong_research_opportunity' or 'promising_requires_further_investigation', how many truly have "
            "expected_is_gap = True."
        ),
        purpose="Evaluates reliability of positive research recommendations presented to researchers.",
        formula="Genuine Opportunity Precision = TP_strong_or_promising / Total_Predicted_Opportunities",
        formula_latex=r"\text{Genuine Precision} = \frac{\text{TP}_{\text{strong\_or\_promising}}}{\text{Total Predicted Opportunities}}",
        formula_variables=[
            {"symbol": "TP_strong_or_promising", "definition": "Correctly predicted genuine research opportunities", "unit": "count", "interpretation": "Validated opportunities"},
            {"symbol": "Total Predicted Opportunities", "definition": "Total predictions assigned strong or promising class", "unit": "count", "interpretation": "Returns None if 0 opportunities were predicted"},
        ],
        calculation_methodology="Implemented in MetricsService.genuine_gap_recall_and_precision; returns None if predicted positives == 0.",
        interpretation_guidelines=[
            "Higher values are preferred (1.0 means zero false discoveries among promoted opportunities).",
            "Undefined/Not applicable if a configuration made zero positive opportunity predictions.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "A system promotes 2 gaps: 2 are genuine and 0 are false positives.",
            "steps": ["TP = 2, Predicted Positives = 2", "Precision = 2 / 2 = 1.00 (100%)"],
            "result": "1.00 (100%)",
        },
        research_question_ids=["RQ3", "RQ4"],
        limitations=["Sensitive to small denominator counts when only a handful of gaps are promoted."],
        related_metric_ids=["false_gap_rate", "genuine_gap_recall", "gap_macro_f1"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="MetricsService.genuine_gap_recall_and_precision",
        availability_conditions=["Requires >= 1 positive opportunity prediction."],
    ),
    _m(
        id="abstention_rate",
        slug="inconclusive-abstention-rate",
        aliases=[],
        display_name="Inconclusive Abstention Rate",
        short_name="Abstention Rate",
        abbreviation="Abst",
        category="Research-Gap Assessment",
        summary="Share of candidate gaps routed to 'inconclusive_due_to_insufficient_coverage' rather than guessing under missing evidence.",
        detailed_description=(
            "Quantifies how often the configuration refrains from issuing a decisive novelty claim when literature "
            "coverage, full-text access, or evidence strength is inadequate."
        ),
        purpose="Measures conservative epistemic humility versus overconfident guessing; context-dependent rather than higher/lower optimal.",
        formula="Abstention Rate = Count(inconclusive_due_to_insufficient_coverage) / Total_Evaluated_Gaps",
        formula_latex=r"\text{Abstention Rate} = \frac{|\{\hat{y}_i = \text{inconclusive\_due\_to\_insufficient\_coverage}\}|}{N}",
        formula_variables=[
            {"symbol": "inconclusive count", "definition": "Predictions assigned inconclusive_due_to_insufficient_coverage", "unit": "count", "interpretation": "Appropriate when coverage is low; harmful if overly conservative on strong gaps"},
            {"symbol": "N", "definition": "Total evaluated cases", "unit": "count", "interpretation": "Population size"},
        ],
        calculation_methodology="Computed as fraction of predictions equal to 'inconclusive_due_to_insufficient_coverage'.",
        interpretation_guidelines=[
            "Context-dependent: high abstention is desirable on low-coverage corpora and undesirable on well-evidenced opportunities.",
            "Always interpret alongside Classification Accuracy and Genuine Opportunity Recall.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Out of 8 evaluated candidate gaps (2 of which genuinely lack coverage), 2 are classified as inconclusive.",
            "steps": ["Inconclusive = 2, N = 8", "Abstention Rate = 2 / 8 = 0.25 (25%)"],
            "result": "0.25 (25%)",
        },
        research_question_ids=["RQ7", "RQ8"],
        limitations=["Context-dependent metric; abstaining on all gaps would yield 1.0 abstention and low utility."],
        related_metric_ids=["false_gap_rate", "genuine_gap_recall", "gap_accuracy"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="context_dependent",
        backend_source="BaselineAndAblationRunner & LiveLLMBaselineService",
        availability_conditions=["Requires >= 1 evaluated candidate gap."],
    ),
    # ------------------------------------------------------------------
    # 2. Counterevidence & Claim Verification
    # ------------------------------------------------------------------
    _m(
        id="counterevidence_recall",
        slug="counterevidence-recall",
        aliases=[],
        display_name="Counterevidence Recall",
        short_name="Counterevidence Recall",
        abbreviation="CE Rec",
        category="Retrieval Effectiveness",
        summary="Fraction of reference contradictory or qualifying `(gap, paper)` counterevidence pairs successfully surfaced.",
        detailed_description=(
            "Evaluates Phase 5 adversarial counterevidence discovery against expert-annotated contradictory studies. "
            "In deterministic configurations, pairs persisted in CounterevidenceAssessment as direct or partial "
            "counterevidence are matched against expected counterevidence annotations. In Live LLM baselines, cited "
            "contradictory paper IDs matching ground-truth counterevidence references count as recovered."
        ),
        purpose="Measures whether the system uncovers refuting studies that prevent already-solved problems from being misclassified as open gaps.",
        formula="CE Recall = |Detected_CE_Pairs ∩ Reference_CE_Pairs| / |Reference_CE_Pairs|",
        formula_latex=r"\text{CE Recall} = \frac{|\mathcal{C}_{\text{pred}} \cap \mathcal{C}_{\text{ref}}|}{|\mathcal{C}_{\text{ref}}|}",
        formula_variables=[
            {"symbol": "C_pred", "definition": "Set of (gap, paper) pairs identified as direct/partial counterevidence", "unit": "pair set", "interpretation": "Surface set retrieved or cited by configuration"},
            {"symbol": "C_ref", "definition": "Expert-annotated reference counterevidence pairs", "unit": "pair set", "interpretation": "Known challenging studies in corpus"},
        ],
        calculation_methodology="Computed via MetricsService.precision_recall_f1(ce_found_pairs, ce_anns)['recall']. Forced to 0.0 when Phase 5 counterevidence is ablated.",
        interpretation_guidelines=[
            "Higher values are preferred (0.0 to 1.0 / 0% to 100%).",
            "Missing counterevidence directly causes false research gaps on already-solved topics.",
            "In fixed-corpus evaluations, retrieval operates on pre-bundled papers rather than live internet APIs.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "3 reference counterevidence papers exist across evaluated gaps and the pipeline detects 3.",
            "steps": ["TP = 3, Total Reference CE = 3", "CE Recall = 3 / 3 = 1.0 (100%)"],
            "result": "1.00 (100%)",
        },
        research_question_ids=["RQ1", "RQ3", "RQ5"],
        limitations=["Fixed-corpus CE Recall tests identification/attribution within curated corpora, not live academic API availability."],
        related_metric_ids=["counterevidence_precision", "false_gap_rate", "claim_verification_accuracy"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="BaselineAndAblationRunner & LiveLLMBaselineService",
        availability_conditions=["Requires counterevidence annotations or default 1.0 when absent in deterministic mode."],
    ),
    _m(
        id="counterevidence_precision",
        slug="counterevidence-precision",
        aliases=[],
        display_name="Counterevidence Precision",
        short_name="CE Precision",
        abbreviation="CE Prec",
        category="Retrieval Effectiveness",
        summary="Fraction of predicted counterevidence `(gap, paper)` pairs that match annotated reference contradictory studies.",
        detailed_description=(
            "Measures selectivity of counterevidence flagging—how often publications flagged as challenging a candidate "
            "gap actually represent valid counterevidence rather than off-topic false alarms."
        ),
        purpose="Complements Counterevidence Recall by penalizing noisy over-flagging of irrelevant papers as refutations.",
        formula="CE Precision = |Detected_CE_Pairs ∩ Reference_CE_Pairs| / |Detected_CE_Pairs|",
        formula_latex=r"\text{CE Precision} = \frac{|\mathcal{C}_{\text{pred}} \cap \mathcal{C}_{\text{ref}}|}{|\mathcal{C}_{\text{pred}}|}",
        formula_variables=[
            {"symbol": "C_pred", "definition": "Predicted (gap, paper) counterevidence pairs", "unit": "pair set", "interpretation": "Denominator of flagged pairs"},
            {"symbol": "C_ref", "definition": "Annotated ground-truth counterevidence pairs", "unit": "pair set", "interpretation": "Reference set"},
        ],
        calculation_methodology="Computed via MetricsService.precision_recall_f1(ce_found_pairs, ce_anns)['precision'].",
        interpretation_guidelines=["Higher values are preferred.", "Low precision with high recall indicates indiscriminate counterevidence tagging."],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Pipeline flags 4 papers as counterevidence, 3 of which match expert annotations.",
            "steps": ["TP = 3, Predicted CE = 4", "CE Precision = 3 / 4 = 0.75 (75%)"],
            "result": "0.75 (75%)",
        },
        research_question_ids=["RQ1", "RQ5"],
        limitations=["Dependent on expert annotations covering all genuine challenges inside the corpus."],
        related_metric_ids=["counterevidence_recall", "false_gap_rate", "precision_at_k"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="MetricsService.precision_recall_f1",
        availability_conditions=["Requires counterevidence annotations or predicted pairs."],
    ),
    _m(
        id="claim_verification_accuracy",
        slug="claim-verification-accuracy",
        aliases=[],
        display_name="Claim Verification Accuracy",
        short_name="Claim Verif. Acc",
        abbreviation="ClaimAcc",
        category="Evidence Reliability",
        summary="Exact agreement between Phase 6 atomic claim verification verdicts and annotated reference claim verdicts.",
        detailed_description=(
            "Evaluates Phase 6 claim verification accuracy across decomposed claims (comparing predicted outcomes such as "
            "'supported', 'partially_supported', 'contradicted', or 'insufficient_evidence' against annotated truth)."
        ),
        purpose="Validates intermediate atomic claim reasoning before aggregation into final gap classification.",
        formula="Claim Verification Accuracy = Exact_Claim_Matches / Total_Annotated_Claims",
        formula_latex=r"\text{Claim Acc} = \frac{\sum_{j=1}^{M} \mathbb{I}(\hat{v}_j = v_j)}{M}",
        formula_variables=[
            {"symbol": "v_hat_j", "definition": "Phase 6 verification verdict for claim j", "unit": "verdict label", "interpretation": "0.0 when Phase 6 claim verification is ablated or absent (baselines)"},
            {"symbol": "v_j", "definition": "Annotated ground-truth claim verdict", "unit": "verdict label", "interpretation": "Reference claim outcome"},
        ],
        calculation_methodology="Exact fraction of matching claim verdicts in BaselineAndAblationRunner; defaults to 0.0 when claim verification module is absent.",
        interpretation_guidelines=["Higher values are preferred.", "Note that Baseline B/C/D and No-Claim-Verification ablation intentionally record 0.0 because they omit Phase 6 atomic verification."],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "3 out of 4 atomic claims receive the exact reference verification status.",
            "steps": ["Matches = 3, Annotated Claims = 4", "Claim Verification Accuracy = 3 / 4 = 0.75 (75%)"],
            "result": "0.75 (75%)",
        },
        research_question_ids=["RQ2", "RQ5"],
        limitations=["Requires claim-level reference annotations; absent in Live LLM runs that skip intermediate Phase 6 persistence."],
        related_metric_ids=["evidence_grounding_rate", "counterevidence_recall", "gap_accuracy"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="BaselineAndAblationRunner",
        availability_conditions=["Available for configurations executing Phase 6 against claim annotations."],
    ),
    # ------------------------------------------------------------------
    # 3. Evidence Reliability & Citation Integrity
    # ------------------------------------------------------------------
    _m(
        id="evidence_grounding_rate",
        slug="evidence-grounding-rate",
        aliases=[],
        display_name="Evidence Grounding Rate",
        short_name="Evidence Grounding",
        abbreviation="EGR",
        category="Evidence Reliability",
        summary="Share of substantive scientific claims backed by verifiable source passages inside the authorized corpus.",
        detailed_description=(
            "Evaluates passage-level traceability. In deterministic Phase 8 pipeline runs, reads the Phase 8 validation "
            "dimension score (`evidence_grounding.score / 100`) verifying every substantive claim links to persisted "
            "source passages. In Live LLM baselines, mirrors Passage Grounding Validity Rate (`mean_pas`), verifying "
            "supplied verbatim quotations match normalized text inside their attributed paper."
        ),
        purpose="Tests whether low False Research-Gap Rates are backed by verifiable source passages rather than ungrounded assertions.",
        formula="Evidence Grounding Rate = Verified_Grounded_Claims / Total_Substantive_Claims",
        formula_latex=r"\text{Grounding Rate} = \frac{\text{Verified Substantive Claims}}{\text{Total Substantive Claims}}",
        formula_variables=[
            {"symbol": "Verified Substantive Claims", "definition": "Claims/quotations linked to real verifiable passages in source papers", "unit": "count", "interpretation": "Provenance-verified statements"},
            {"symbol": "Total Substantive Claims", "definition": "All substantive scientific statements evaluated in report or LLM response", "unit": "count", "interpretation": "Full claim denominator"},
        ],
        calculation_methodology=(
            "In deterministic configurations: Phase 8 ReportValidationResult quality_dimensions['evidence_grounding']['score'] / 100. "
            "In Live LLM configurations: mean fraction of supplied evidence quotations matching normalized source text inside attributed paper_id."
        ),
        interpretation_guidelines=[
            "Higher values are preferred (0.0 to 1.0).",
            "A 1.00 (100%) Evidence Grounding Rate proves structural passage provenance on the evaluated benchmark, NOT universal scientific truth or absence of errors on unseen corpora.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "A report contains 18 substantive claims, of which 17 carry verified source-passage links.",
            "steps": ["Verified = 17, Total = 18", "Grounding Rate = 17 / 18 = 0.9444 (94.44%)"],
            "result": "0.9444 (94.44%)",
        },
        research_question_ids=["RQ2", "RQ4"],
        limitations=[
            "Passage existence guarantees textual traceability, not logical entailment or experimental reproducibility.",
            "Live LLM semantic entailment requires human or gold passage-relationship annotations.",
        ],
        related_metric_ids=["passage_validity", "citation_precision", "unsupported_claim_rate", "evidence_completeness"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="BaselineAndAblationRunner / LiveLLMBaselineService",
        availability_conditions=["Requires generated Phase 8 report validation or Live LLM evidence output."],
    ),
    _m(
        id="citation_precision",
        slug="citation-precision",
        aliases=[],
        display_name="Citation Precision",
        short_name="Citation Precision",
        abbreviation="CitPrec",
        category="Evidence Reliability",
        summary="Proportion of cited bibliographic references that resolve cleanly to valid authorized corpus papers without fabrication.",
        detailed_description=(
            "Measures citation resolution fidelity. In deterministic pipeline runs, maps directly from Phase 8 "
            "`citation_integrity.score / 100` (all `[CITE:paper_id]` tags resolving to valid corpus records). In Live LLM "
            "baselines, measures valid cited `paper_id` identifiers belonging to the permitted prompt corpus."
        ),
        purpose="Detects fabricated, unresolved, or out-of-scope paper identifiers in automated reports and LLM outputs.",
        formula="Citation Precision = Valid_Resolved_Citations / Total_Emitted_Citations",
        formula_latex=r"\text{Citation Precision} = \frac{\text{Valid Resolved Citations}}{\text{Total Citations}}",
        formula_variables=[
            {"symbol": "Valid Resolved Citations", "definition": "Citations pointing to genuine papers inside the authorized project/corpus", "unit": "count", "interpretation": "Excludes invented or unresolved IDs"},
            {"symbol": "Total Citations", "definition": "Total citation tokens or paper IDs emitted", "unit": "count", "interpretation": "All citation attempts"},
        ],
        calculation_methodology="Deterministic configs read ReportValidationResult.quality_dimensions['citation_integrity']['score'] / 100; Live LLM configs use validate_prediction_evidence Citation Validity.",
        interpretation_guidelines=[
            "Higher values are preferred (1.0 = zero fabricated or unresolved IDs).",
            "A syntactically valid citation confirms the paper exists in the corpus; check Evidence Grounding Rate and Passage Validity to verify textual support.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "A model cites 10 paper IDs, of which 9 exist in the corpus and 1 is hallucinated.",
            "steps": ["Valid = 9, Total = 10", "Citation Precision = 9 / 10 = 0.90 (90%)"],
            "result": "0.90 (90%)",
        },
        research_question_ids=["RQ2", "RQ4"],
        limitations=["Resolution precision does not assess whether the cited paper actually supports the surrounding sentence."],
        related_metric_ids=["citation_validity", "evidence_grounding_rate", "passage_validity", "unsupported_claim_rate"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="BaselineAndAblationRunner / LiveLLMBaselineService",
        availability_conditions=["Requires citation validation output."],
    ),
    _m(
        id="citation_validity",
        slug="citation-validity-rate",
        aliases=[],
        display_name="Citation Validity Rate",
        short_name="Citation Validity",
        abbreviation="CitVal",
        category="Evidence Reliability",
        summary="Fraction of supplied paper IDs present inside the permitted fixed-corpus paper inventory.",
        detailed_description=(
            "Audits every `supporting_evidence` and `contradicting_evidence` entry emitted in structured outputs to "
            "confirm no external or fabricated `paper_id` was invented beyond the permitted benchmark corpus."
        ),
        purpose="Provides zero-fabrication citation integrity verification across both framework and Live LLM baselines.",
        formula="Citation Validity = Valid_Cited_Paper_IDs / Total_Cited_Paper_IDs",
        formula_latex=r"\text{Citation Validity} = \frac{|\text{Cited IDs} \cap \text{Permitted Corpus IDs}|}{|\text{Cited IDs}|}",
        formula_variables=[
            {"symbol": "Cited IDs", "definition": "All paper identifiers cited by the system/model", "unit": "ID set", "interpretation": "Checked individually"},
            {"symbol": "Permitted Corpus IDs", "definition": "Exact paper IDs supplied for the benchmark dataset", "unit": "ID set", "interpretation": "Authorized reference boundary"},
        ],
        calculation_methodology="Computed by validate_prediction_evidence in Live LLM runs and mirrored from Phase 8 citation validation in deterministic runs.",
        interpretation_guidelines=["Higher values are preferred.", "100% Citation Validity indicates strict adherence to supplied IDs under prompt/schema constraints."],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "A structured JSON response cites 4 paper IDs and all 4 appear in the prompt corpus.",
            "steps": ["Valid = 4, Total = 4", "Citation Validity = 4 / 4 = 1.0 (100%)"],
            "result": "1.00 (100%)",
        },
        research_question_ids=["RQ2", "RQ4"],
        limitations=["Verifies ID membership only; inspect Passage Grounding Validity Rate for quote accuracy."],
        related_metric_ids=["citation_precision", "passage_validity", "evidence_grounding_rate"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="validate_prediction_evidence & BaselineAndAblationRunner",
        availability_conditions=["Evaluated across all configurations producing citations."],
    ),
    _m(
        id="passage_validity",
        slug="passage-grounding-validity",
        aliases=[],
        display_name="Passage Grounding Validity Rate",
        short_name="Passage Validity",
        abbreviation="PassVal",
        category="Evidence Reliability",
        summary="Fraction of quoted evidence passages that match normalized text inside their attributed source paper.",
        detailed_description=(
            "Performs normalized substring matching between each claimed quote and the actual abstract/full-text body "
            "of the attributed `paper_id`, separating fabricated quotations and wrong-paper misattribution from faithful grounding."
        ),
        purpose="Strict textual audit detecting fabricated quotes and misattributed paper passages in LLM and framework outputs.",
        formula="Passage Validity = Verified_Attributed_Quotes / Total_Supplied_Quotes",
        formula_latex=r"\text{Passage Validity} = \frac{\text{Normalized Quotes Matched Inside Attributed Paper}}{\text{Total Supplied Quotes}}",
        formula_variables=[
            {"symbol": "Matched Quotes", "definition": "Quotes occurring in the normalized text of the specific paper_id cited", "unit": "count", "interpretation": "Fails if text was altered or pulled from a different paper"},
            {"symbol": "Total Supplied Quotes", "definition": "Count of evidence quotation items audited", "unit": "count", "interpretation": "All returned evidence quotes"},
        ],
        calculation_methodology="Computed per gap prediction by validate_prediction_evidence using whitespace/case-normalized matching, and mirrored from Phase 8 passage grounding in deterministic runs.",
        interpretation_guidelines=["Higher values are preferred.", "100% Passage Validity shows quotes were verbatim-grounded, though semantic entailment still depends on human or reference verification."],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Out of 5 quoted passages in an LLM response, 4 match their attributed paper and 1 is paraphrased/misattributed.",
            "steps": ["Matched = 4, Total = 5", "Passage Validity = 4 / 5 = 0.80 (80%)"],
            "result": "0.80 (80%)",
        },
        research_question_ids=["RQ2", "RQ4"],
        limitations=["Checks normalized string containment rather than deep logical entailment."],
        related_metric_ids=["evidence_grounding_rate", "citation_validity", "evidence_completeness"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="validate_prediction_evidence",
        availability_conditions=["Evaluated across runs returning evidence quotes or Phase 8 passage verification."],
    ),
    _m(
        id="evidence_completeness",
        slug="supporting-evidence-completeness",
        aliases=[],
        display_name="Supporting Evidence Completeness",
        short_name="Evidence Completeness",
        abbreviation="EvComp",
        category="Evidence Reliability",
        summary="Mean structural completeness score of returned evidence objects (`paper_id` + non-empty `quoted_passage` + explanation).",
        detailed_description=(
            "Evaluates whether structured Live LLM evidence justifications provide both an authoritative `paper_id` and "
            "a substantively long `quoted_passage` rather than empty shells."
        ),
        purpose="Detects superficial evidence arrays lacking inspectable verbatim quotes in LLM outputs.",
        formula="Evidence Completeness = Complete_Evidence_Items / Total_Evidence_Items",
        formula_latex=r"\text{Completeness} = \frac{\text{Items With Valid ID \& Quote}}{\text{Total Evidence Items}}",
        formula_variables=[
            {"symbol": "Complete Items", "definition": "Evidence entries supplying both paper_id and substantive quoted passage", "unit": "count", "interpretation": "Inspectable provenance entries"},
            {"symbol": "Total Items", "definition": "All supporting/contradicting entries emitted", "unit": "count", "interpretation": "Audited array length"},
        ],
        calculation_methodology="Computed inside validate_prediction_evidence for Live LLM baselines; unavailable/None for deterministic runs that use full relational `EvidencePassage` tables.",
        interpretation_guidelines=["Higher values are preferred.", "Typically tracked for Live LLM structured schema audits."],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "A model lists 3 evidence references, 2 with quotes and 1 with an empty quote string.",
            "steps": ["Complete = 2, Total = 3", "Completeness = 2 / 3 = 0.6667 (66.7%)"],
            "result": "0.6667 (66.7%)",
        },
        research_question_ids=["RQ2", "RQ4"],
        limitations=["Structural completeness check only; pair with Passage Grounding Validity Rate to verify authenticity."],
        related_metric_ids=["passage_validity", "citation_validity", "evidence_grounding_rate"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="validate_prediction_evidence (backend/app/services/evaluation/live_llm/response_validator.py)",
        availability_conditions=["Available primarily in Live LLM comparative evaluations."],
    ),
    _m(
        id="unsupported_claim_rate",
        slug="unsupported-claim-rate",
        aliases=[],
        display_name="Unsupported Claim Rate",
        short_name="Unsupported Rate",
        abbreviation="UCR",
        category="Evidence Reliability",
        summary="Complement of Evidence Grounding Rate measuring the share of generated report claims lacking verified passage links.",
        detailed_description="Represents `1.0 - Evidence Grounding Rate` over Phase 8 report validation assertions.",
        purpose="Directly flags unverified scientific prose emitted into draft reports.",
        formula="Unsupported Claim Rate = 1.0 - Evidence Grounding Rate",
        formula_latex=r"\text{Unsupported Rate} = 1 - \text{Evidence Grounding Rate}",
        formula_variables=[
            {"symbol": "Evidence Grounding Rate", "definition": "Fraction of substantive claims backed by traceable evidence passages", "unit": "rate", "interpretation": "Complement determines unsupported rate"},
        ],
        calculation_methodology="Computed as round(max(0.0, 1.0 - grounding_rate), 4) inside BaselineAndAblationRunner.",
        interpretation_guidelines=["Lower values are strictly preferred (0.00 = zero ungrounded report claims)."],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "If Evidence Grounding Rate is 0.90, then 10% of substantive claims lack passage backing.",
            "steps": ["1.0 - 0.90 = 0.10 (10%)"],
            "result": "0.10 (10%)",
        },
        research_question_ids=["RQ2", "RQ4"],
        limitations=["Reflects structural link verification; not tracked separately for Live LLM single-pass runs lacking full Phase 8 reports."],
        related_metric_ids=["evidence_grounding_rate", "citation_precision", "false_gap_rate"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="lower",
        backend_source="BaselineAndAblationRunner",
        availability_conditions=["Available when Phase 8 report validation runs."],
    ),
    # ------------------------------------------------------------------
    # 4. Information Retrieval & Ranking
    # ------------------------------------------------------------------
    _m(
        id="ndcg_ranking",
        slug="ndcg-at-k",
        aliases=["ndcg_at_k", "ndcg"],
        display_name="Normalized Discounted Cumulative Gain (nDCG@K)",
        short_name="nDCG@K",
        abbreviation="nDCG@K",
        category="Retrieval Effectiveness",
        summary="Position-weighted ranking quality comparing predicted opportunity priority order against ideal reference gap rankings.",
        detailed_description=(
            "Evaluates how well Phase 7 Research Opportunity Ranking places high-value genuine opportunities ahead of "
            "addressed or weak gaps, applying logarithmic positional discounting (`1 / log2(rank + 1)`) normalized by "
            "the ideal ranking (`IDCG@K`)."
        ),
        purpose="Assesses graded opportunity prioritization quality across ranked candidate research gaps (RQ7).",
        formula="nDCG@K = DCG@K / IDCG@K",
        formula_latex=r"\text{nDCG@}K = \frac{\text{DCG@}K}{\text{IDCG@}K}, \quad \text{DCG@}K = \sum_{i=1}^{K} \frac{\text{rel}_i}{\log_2(i+1)}",
        formula_variables=[
            {"symbol": "rel_i", "definition": "Graded reference relevance score of item ranked at position i (max(1, 4 - expected_rank))", "unit": "relevance score", "interpretation": "Higher relevance at top ranks increases DCG"},
            {"symbol": "i", "definition": "1-based rank index in predicted order", "unit": "position", "interpretation": "Logarithmic discount reduces weight of lower positions"},
            {"symbol": "IDCG@K", "definition": "DCG of ideal reference rank ordering", "unit": "score", "interpretation": "Normalizes score to [0, 1]"},
        ],
        calculation_methodology="Computed via MetricsService.ndcg_at_k(pred_rank_order, rel_scores) where rel_scores = max(1.0, 4.0 - expected_rank).",
        interpretation_guidelines=[
            "Higher values are preferred (1.0 indicates exact agreement with ideal ranking order).",
            "Does not evaluate calibration or whether top-ranked items passed coverage gates—inspect False Research-Gap Rate separately.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Two candidate gaps with true relevances [3, 1]. Predicted order gives relevances [1, 3].",
            "steps": ["DCG = 1/log2(2) + 3/log2(3) = 1.0 + 1.8928 = 2.8928", "IDCG = 3/1 + 1/1.585 = 3.6309", "nDCG = 2.8928 / 3.6309 = 0.7967"],
            "result": "0.7967",
        },
        research_question_ids=["RQ7"],
        limitations=["Sensitive to small candidate counts per domain (typically N=2–4 gaps per domain dataset)."],
        related_metric_ids=["precision_at_k", "recall_at_k", "mrr", "genuine_gap_recall"],
        unit="score",
        value_type="decimal",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="MetricsService.ndcg_at_k",
        availability_conditions=["Available for configurations generating Phase 7 rankings (`ResearchOpportunityRanking`)."],
    ),
    _m(
        id="precision_at_k",
        slug="precision-at-k",
        aliases=[],
        display_name="Precision at K (P@K)",
        short_name="Precision@K",
        abbreviation="P@K",
        category="Retrieval Effectiveness",
        summary="Fraction of top-K retrieved items that are genuinely relevant to the target query or gap.",
        detailed_description="Evaluates top-K literature or counterevidence retrieval precision (`|Relevant ∩ TopK| / |TopK|`).",
        purpose="Standard top-K cutoff precision implemented in MetricsService for retrieval quality evaluation.",
        formula="P@K = |Relevant ∩ TopK| / K",
        formula_latex=r"\text{P@}K = \frac{|\text{Relevant} \cap \text{Top}_K|}{\min(K, |\text{Retrieved}|)}",
        formula_variables=[
            {"symbol": "K", "definition": "Cutoff depth of inspected top results", "unit": "count", "interpretation": "If fewer than K results exist, denominator uses actual retrieved length"},
            {"symbol": "Relevant", "definition": "Set of reference relevant document IDs", "unit": "ID set", "interpretation": "Expert relevance annotations"},
        ],
        calculation_methodology="Implemented in MetricsService.precision_recall_at_k(ranked_ids, relevant_ids, k); divides hits in top_k by len(top_k).",
        interpretation_guidelines=[
            "Higher values are preferred (0.0 to 1.0).",
            "Does not penalize missed relevant items beyond cutoff K; always pair with Recall at K (R@K).",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Top-4 retrieved list ['a', 'b', 'c', 'd'] where reference relevant items are {'a', 'c', 'e'}.",
            "steps": ["Top-4 matches = {'a', 'c'} (2 hits)", "P@4 = 2 / 4 = 0.50 (50%)"],
            "result": "0.50 (50%)",
        },
        research_question_ids=["RQ1"],
        limitations=["Not persisted by default in fixed-corpus gap classification experiments where K-cutoff retrieval rankings are pre-frozen."],
        related_metric_ids=["recall_at_k", "mrr", "ndcg_ranking", "counterevidence_recall"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="MetricsService.precision_recall_at_k",
        availability_conditions=["Computed when ranked retrieval ID lists and relevant sets are supplied."],
    ),
    _m(
        id="recall_at_k",
        slug="recall-at-k",
        aliases=[],
        display_name="Recall at K (R@K)",
        short_name="Recall@K",
        abbreviation="R@K",
        category="Retrieval Effectiveness",
        summary="Fraction of all expert-annotated relevant documents recovered within the top-K retrieved results.",
        detailed_description="Measures coverage completeness of the top-K cutoff window (`|Relevant ∩ TopK| / |Total Relevant|`).",
        purpose="Ensures literature discovery and counterevidence queries capture essential source papers within practical reading limits.",
        formula="R@K = |Relevant ∩ TopK| / |Total Relevant|",
        formula_latex=r"\text{R@}K = \frac{|\text{Relevant} \cap \text{Top}_K|}{|\text{Total Relevant}|}",
        formula_variables=[
            {"symbol": "Total Relevant", "definition": "Total number of ground-truth relevant items in pool", "unit": "count", "interpretation": "If 0, returns 1.0 by convention"},
            {"symbol": "Top_K", "definition": "First K items in ranked result list", "unit": "ID list", "interpretation": "Bounded retrieval window"},
        ],
        calculation_methodology="Implemented in MetricsService.precision_recall_at_k; counts hits in ranked_ids[:max(k,1)] divided by len(relevant_ids).",
        interpretation_guidelines=["Higher values are preferred.", "High recall at large K is easier; inspect together with Precision at K (P@K)."],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "3 total relevant papers exist and 2 appear in the top 4 retrieved papers.",
            "steps": ["Hits in Top-4 = 2, Total Relevant = 3", "R@4 = 2 / 3 = 0.6667 (66.67%)"],
            "result": "0.6667 (66.67%)",
        },
        research_question_ids=["RQ1"],
        limitations=["Requires ground-truth relevant document annotations; computed in unit/IR audits rather than fixed-corpus classification runs."],
        related_metric_ids=["precision_at_k", "mrr", "ndcg_ranking", "counterevidence_recall"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="MetricsService.precision_recall_at_k",
        availability_conditions=["Computed when ranked retrieval ID lists and relevant sets are evaluated."],
    ),
    _m(
        id="mrr",
        slug="mean-reciprocal-rank",
        aliases=[],
        display_name="Mean Reciprocal Rank (MRR)",
        short_name="MRR",
        abbreviation="MRR",
        category="Retrieval Effectiveness",
        summary="Average inverse rank (`1 / rank`) of the first relevant result across retrieval queries.",
        detailed_description=(
            "Measures how early the very first relevant paper appears in ranked search results. Queries returning no "
            "relevant item anywhere contribute 0.0 to the mean."
        ),
        purpose="Evaluates early placement of relevant literature or counterevidence.",
        formula="MRR = (1 / |Q|) * sum_{q in Q} (1 / rank_first_relevant(q))",
        formula_latex=r"\text{MRR} = \frac{1}{|Q|} \sum_{q=1}^{|Q|} \frac{1}{\text{rank}_{1,\text{rel}}(q)}",
        formula_variables=[
            {"symbol": "|Q|", "definition": "Total number of evaluated queries", "unit": "count", "interpretation": "Query sample size"},
            {"symbol": "rank_{1,rel}(q)", "definition": "1-based position of first relevant document for query q", "unit": "rank", "interpretation": "Reciprocal rank is 0 if no relevant document is retrieved"},
        ],
        calculation_methodology="Implemented in MetricsService.mean_reciprocal_rank(ranked_lists, relevant_sets).",
        interpretation_guidelines=["Higher values are preferred (1.0 means first result is always relevant).", "Focuses only on the top relevant hit, ignoring recall of additional relevant studies."],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Query 1 finds a relevant paper at rank 2 (RR=0.5); Query 2 finds one at rank 1 (RR=1.0).",
            "steps": ["MRR = (0.5 + 1.0) / 2 = 0.75"],
            "result": "0.75",
        },
        research_question_ids=["RQ1"],
        limitations=["Ignores multi-document recall after the first relevant hit."],
        related_metric_ids=["ndcg_ranking", "precision_at_k", "recall_at_k"],
        unit="score",
        value_type="decimal",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="MetricsService.mean_reciprocal_rank",
        availability_conditions=["Computed when query-level ranked retrieval lists are evaluated."],
    ),
    _m(
        id="f1_score",
        slug="f1-score",
        aliases=[],
        display_name="F1 Score",
        short_name="F1 Score",
        abbreviation="F1",
        category="Retrieval Effectiveness",
        summary="Harmonic mean of binary Precision and Recall balancing false positives and missed detections.",
        detailed_description="Computes `2 * P * R / (P + R)` for binary set prediction tasks such as counterevidence pair detection.",
        purpose="Single summary balance of precision and recall on binary sets.",
        formula="F1 = 2 * (P * R) / (P + R)",
        formula_latex=r"\text{F1} = \frac{2 \, P \, R}{P + R}",
        formula_variables=[
            {"symbol": "P", "definition": "Precision = TP / (TP + FP)", "unit": "ratio", "interpretation": "Exactness"},
            {"symbol": "R", "definition": "Recall = TP / (TP + FN)", "unit": "ratio", "interpretation": "Completeness"},
        ],
        calculation_methodology="Implemented in MetricsService.precision_recall_f1; returns 0.0 if P + R == 0.",
        interpretation_guidelines=["Higher values are preferred (0.0 to 1.0).", "Penalizes extreme imbalance between precision and recall more heavily than arithmetic mean."],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Precision = 0.80, Recall = 0.60.",
            "steps": ["F1 = 2 * 0.80 * 0.60 / (0.80 + 0.60) = 0.96 / 1.40 = 0.6857"],
            "result": "0.6857",
        },
        research_question_ids=["RQ1", "RQ3"],
        limitations=["Requires balanced attention to Precision and Recall individually when asymmetric error costs exist (e.g., FGR)."],
        related_metric_ids=["gap_macro_f1", "counterevidence_recall", "counterevidence_precision"],
        unit="score",
        value_type="decimal",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="MetricsService.precision_recall_f1",
        availability_conditions=["Computed during binary retrieval / counterevidence audits."],
    ),
    # ------------------------------------------------------------------
    # 5. Confidence Calibration & Statistical Reliability
    # ------------------------------------------------------------------
    _m(
        id="brier_score",
        slug="brier-score",
        aliases=[],
        display_name="Brier Score",
        short_name="Brier Score",
        abbreviation="Brier",
        category="Confidence & Statistical Analysis",
        summary="Mean squared difference between predicted confidence scores and binary classification correctness.",
        detailed_description=(
            "Measures both calibration and sharpness of numeric confidence indicators attached to predictions. "
            "Computes `mean((clipped_confidence - correctness)^2)` across all evaluated cases."
        ),
        purpose="Quantifies how closely reported confidence reflects actual empirical correctness probability (RQ7/RQ8).",
        formula="Brier = (1 / N) * sum_{i=1..N} (confidence_i - correct_i)^2",
        formula_latex=r"\text{Brier} = \frac{1}{N} \sum_{i=1}^{N} (c_i - y_i)^2",
        formula_variables=[
            {"symbol": "c_i", "definition": "Predicted confidence indicator clipped to [0.0, 1.0]", "unit": "confidence", "interpretation": "Model certainty in [0, 1]"},
            {"symbol": "y_i", "definition": "Binary correctness indicator (1 if exact match, else 0)", "unit": "indicator", "interpretation": "Empirical outcome"},
        ],
        calculation_methodology="Implemented in MetricsService.calibration_metrics using binary correctness calibration over NumPy arrays.",
        interpretation_guidelines=[
            "Lower values are preferred (0.0000 = zero squared error; 0.25 corresponds to uninformative 0.5 guessing).",
            "Confidence indicators from deterministic rules or LLMs are heuristic certainty estimates—high accuracy does not guarantee well-calibrated probabilities.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Prediction 1: conf=0.9, correct=1 (err^2=0.01); Prediction 2: conf=0.8, correct=0 (err^2=0.64).",
            "steps": ["Brier = (0.01 + 0.64) / 2 = 0.325"],
            "result": "0.3250",
        },
        research_question_ids=["RQ7", "RQ8"],
        limitations=["Sensitive to small sample sizes; uses binary exact-match correctness rather than full multiclass probability vectors."],
        related_metric_ids=["ece", "gap_accuracy", "bootstrap_ci"],
        unit="score",
        value_type="decimal",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="lower",
        backend_source="MetricsService.calibration_metrics",
        availability_conditions=["Available when predictions supply confidence scores."],
    ),
    _m(
        id="ece",
        slug="expected-calibration-error",
        aliases=[],
        display_name="Expected Calibration Error (ECE)",
        short_name="Calibration Error (ECE)",
        abbreviation="ECE",
        category="Confidence & Statistical Analysis",
        summary="Weighted average discrepancy between predicted confidence and empirical accuracy across 5 uniform confidence bins.",
        detailed_description=(
            "Partitions [0.0, 1.0] into 5 equal-width confidence bins (`0.0–0.2`, `0.2–0.4`, `0.4–0.6`, `0.6–0.8`, `0.8–1.0`). "
            "For each non-empty bin `B_m`, compares mean predicted confidence against observed exact-match accuracy and "
            "weights the absolute gap by `|B_m| / N`."
        ),
        purpose="Audits whether the framework or LLM is overconfident or underconfident relative to true classification accuracy.",
        formula="ECE = sum_{m=1..5} (|B_m| / N) * |acc(B_m) - conf(B_m)|",
        formula_latex=r"\text{ECE} = \sum_{m=1}^{5} \frac{|B_m|}{N} \left| \text{acc}(B_m) - \text{conf}(B_m) \right|",
        formula_variables=[
            {"symbol": "|B_m|", "definition": "Sample count falling inside bin m (out of M = 5 bins)", "unit": "count", "interpretation": "Weights populated bins proportionally"},
            {"symbol": "acc(B_m)", "definition": "Observed fraction of exact matches in bin m", "unit": "rate", "interpretation": "Empirical bin accuracy"},
            {"symbol": "conf(B_m)", "definition": "Mean predicted confidence in bin m", "unit": "confidence", "interpretation": "Expected accuracy if calibrated"},
        ],
        calculation_methodology="Implemented in MetricsService.calibration_metrics(..., n_bins=5). Also outputs per-bin reliability diagram records (`calibration_bins_full`).",
        interpretation_guidelines=[
            "Lower values are preferred (0.0 indicates perfect alignment between confidence and accuracy).",
            "A moderate ECE paired with high Accuracy can result from cautious/underconfident caps (e.g., capping confidence around 0.70 while achieving 100% accuracy in a bin), as well as overconfidence.",
            "With small sample sizes (N=8–12), empty bins and single-item bins create quantization noise.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Bin [0.6-0.8] holds 8 samples with avg_conf=0.71 and empirical acc=1.00.",
            "steps": ["|(1.00 - 0.71)| * (8/8) = 0.29"],
            "result": "0.2900",
        },
        research_question_ids=["RQ7", "RQ8"],
        limitations=["Requires bin-level prediction data (`calibration_bins_full`) for reliability diagram plotting; small N limits bin density."],
        related_metric_ids=["brier_score", "gap_accuracy"],
        unit="score",
        value_type="decimal",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="lower",
        backend_source="MetricsService.calibration_metrics (n_bins=5)",
        availability_conditions=["Available when predictions supply numeric confidence scores."],
    ),
    _m(
        id="p_value",
        slug="statistical-significance-p-value",
        aliases=["mcnemar_p_value", "permutation_p_value"],
        display_name="Statistical Significance (p-value)",
        short_name="p-value (McNemar / Perm)",
        abbreviation="p",
        category="Confidence & Statistical Analysis",
        summary="Exact two-sided binomial McNemar or paired permutation p-value quantifying incompatibility with the null hypothesis of equal accuracy.",
        detailed_description=(
            "Computed via two complementary non-parametric paired tests against `full_framework`: "
            "(1) Exact two-sided binomial McNemar test over discordant paired binary gap correctness counts `(b, c)`; "
            "(2) Non-parametric paired sign-flip permutation test (`1000` iterations, deterministic seed) over paired dataset accuracies. "
            "Neither test assumes Gaussian normality."
        ),
        purpose="Assesses whether observed accuracy differences vs. baselines or ablations exceed random resampling variation.",
        formula="p_McNemar = min(1.0, 2 * sum_{i=0..min(b,c)} C(b+c, i) * 0.5^(b+c))",
        formula_latex=r"p_{\text{McNemar}} = \min\left(1,\; 2 \sum_{i=0}^{\min(b,c)} \binom{b+c}{i} 0.5^{\,b+c}\right)",
        formula_variables=[
            {"symbol": "b", "definition": "Cases where Full Framework is right and Baseline is wrong", "unit": "count", "interpretation": "Favorable discordant pairs"},
            {"symbol": "c", "definition": "Cases where Full Framework is wrong and Baseline is right", "unit": "count", "interpretation": "Unfavorable discordant pairs"},
            {"symbol": "n", "definition": "Total paired observations compared", "unit": "count", "interpretation": "Triggers low_power_warning when n < 15"},
        ],
        calculation_methodology=(
            "Exact McNemar computed by StatisticalAnalysisService.exact_mcnemar_test; permutation p computed via "
            "paired_permutation_test (`(exceed + 1) / (1000 + 1)`). Automatically flags low_power_warning=True if n < 15."
        ),
        interpretation_guidelines=[
            "A p-value measures how incompatible the observed sample is with the null hypothesis—it is NOT the probability that the research hypothesis is true or that the null hypothesis is false.",
            "Statistical significance does not automatically imply large practical or clinical importance; inspect Cohen's d Effect Size and FGR alongside p-values.",
            "Always apply multiple-comparison adjustment (Bonferroni) when comparing multiple baselines simultaneously.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Over N=8 paired gaps, Full Framework succeeds where Baseline D fails b=5 times, and reverse c=0 times (discordant = 5).",
            "steps": ["C(5,0) * 0.5^5 = 1/32 = 0.03125", "Two-sided p = 2 * 0.03125 = 0.0625 (flagged low_power_warning since N < 15)"],
            "result": "0.0625",
        },
        research_question_ids=["RQ3", "RQ4", "RQ5"],
        limitations=["With small N (< 15), statistical power is limited—non-significant p-values do not prove absence of an effect."],
        related_metric_ids=["adjusted_p_value", "cohens_d", "bootstrap_ci"],
        unit="probability",
        value_type="p_value",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="lower",
        backend_source="StatisticalAnalysisService.exact_mcnemar_test & paired_permutation_test",
        availability_conditions=["Requires >= 2 configurations (`full_framework` + comparator) in comparative/ablation experiments."],
    ),
    _m(
        id="adjusted_p_value",
        slug="adjusted-p-value",
        aliases=["p_value_bonferroni"],
        display_name="Adjusted p-value (Bonferroni)",
        short_name="Adjusted p-value",
        abbreviation="p_adj",
        category="Confidence & Statistical Analysis",
        summary="Family-wise error rate corrected McNemar p-value multiplying raw p-values by the number of compared baselines/ablations `m`.",
        detailed_description=(
            "Protects against inflated Type I errors when simultaneously testing `full_framework` against multiple "
            "baselines and ablations inside one experiment (`p_adj = min(1.0, p * m)`)."
        ),
        purpose="Controls family-wise false discoveries across multi-configuration evaluation tables.",
        formula="p_adj = min(1.0, p * m)",
        formula_latex=r"p_{\text{adj}} = \min(1.0,\; p \cdot m)",
        formula_variables=[
            {"symbol": "p", "definition": "Unadjusted McNemar exact two-sided p-value", "unit": "p-value", "interpretation": "Raw test p-value"},
            {"symbol": "m", "definition": "Number of simultaneous paired comparisons against Full Framework", "unit": "count", "interpretation": "Correction factor"},
        ],
        calculation_methodology="Implemented via StatisticalAnalysisService.bonferroni_adjust(raw_pvals).",
        interpretation_guidelines=[
            "Lower values strengthen evidence against the joint null hypothesis under multiple testing.",
            "Bonferroni is conservative on small N (< 15); always check paired effect size (`Cohen's d`) alongside `p_adj`.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Raw McNemar p = 0.0156 across m = 4 simultaneous comparator models.",
            "steps": ["p_adj = min(1.0, 0.0156 * 4) = 0.0624"],
            "result": "0.0624",
        },
        research_question_ids=["RQ3", "RQ4", "RQ5"],
        limitations=["Conservative under correlated comparisons; small sample counts inflate `p_adj` to 1.0 even when raw effects are large."],
        related_metric_ids=["p_value", "cohens_d"],
        unit="probability",
        value_type="p_value",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="lower",
        backend_source="StatisticalAnalysisService.bonferroni_adjust",
        availability_conditions=["Computed whenever McNemar paired comparisons run."],
    ),
    _m(
        id="cohens_d",
        slug="cohens-d-effect-size",
        aliases=["cohens_d_gap_accuracy"],
        display_name="Cohen's d Effect Size",
        short_name="Cohen's d",
        abbreviation="d",
        category="Confidence & Statistical Analysis",
        summary="Standardized paired mean accuracy difference (`mean(A - B) / std(A - B)`) relative to paired sample variability.",
        detailed_description=(
            "Quantifies magnitude and direction of paired gap classification accuracy improvement of `full_framework` "
            "minus a comparator configuration (`a - b`), standardized by the sample standard deviation (`ddof = 1`) "
            "of paired differences."
        ),
        purpose="Distinguishes practical magnitude of improvement from sample-size-dependent p-values.",
        formula="d = mean(A - B) / std(A - B, ddof=1)",
        formula_latex=r"d = \frac{\bar{\Delta}}{s_{\Delta}}, \quad \Delta_i = A_i - B_i",
        formula_variables=[
            {"symbol": "Delta_i", "definition": "Paired accuracy difference (Full Framework minus Comparator) on dataset run i", "unit": "accuracy delta", "interpretation": "Positive means Full Framework outperformed comparator"},
            {"symbol": "s_Delta", "definition": "Sample standard deviation (ddof=1) across paired differences", "unit": "accuracy delta", "interpretation": "Undefined (None) when variance == 0 and mean diff != 0"},
        ],
        calculation_methodology="Implemented via StatisticalAnalysisService.cohens_d_paired(full_acc_vals, base_acc_vals); requires len >= 2.",
        interpretation_guidelines=[
            "Positive sign indicates Full Framework exceeded comparator accuracy; negative sign indicates lower accuracy.",
            "Conventional reference heuristics treat |d| ~ 0.2 small, 0.5 medium, >= 0.8 large, though scientific importance depends on context and error cost.",
            "A large effect size on a lower-is-better metric or wrong direction is not beneficial—verify direction carefully.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Across 4 domains, paired accuracy differences (Full - Baseline D) are [+0.5, +0.5, +1.0, +0.5].",
            "steps": ["mean(Delta) = 0.625", "std(Delta, ddof=1) = 0.25", "Cohen's d = 0.625 / 0.25 = +2.50"],
            "result": "+2.50",
        },
        research_question_ids=["RQ3", "RQ4", "RQ5"],
        limitations=["Requires >= 2 dataset observations per configuration; returns None when all runs tie identically with zero variance or N=1."],
        related_metric_ids=["p_value", "adjusted_p_value", "gap_accuracy"],
        unit="standard deviations",
        value_type="signed_decimal",
        valid_range=None,
        preferred_direction="higher",
        backend_source="StatisticalAnalysisService.cohens_d_paired",
        availability_conditions=["Requires >= 2 paired dataset run measurements per comparator."],
    ),
    _m(
        id="bootstrap_ci",
        slug="bootstrap-confidence-interval",
        aliases=[],
        display_name="Bootstrap Confidence Interval (95% CI)",
        short_name="Bootstrap 95% CI",
        abbreviation="95% CI",
        category="Confidence & Statistical Analysis",
        summary="Non-parametric 95% percentile bootstrap interval (`2.5th`–`97.5th` percentiles over `500` resamples) quantifying estimate uncertainty.",
        detailed_description=(
            "Computed inside `StatisticalAnalysisService.descriptive_stats` for every aggregate metric using `500` "
            "deterministic bootstrap resamples with replacement (`rng = default_rng(seed)`)."
        ),
        purpose="Quantifies empirical sampling variability across domain runs without relying on normal-distribution formulas.",
        formula="CI_95 = [Percentile_2.5(boot_means), Percentile_97.5(boot_means)]",
        formula_latex=r"\text{CI}_{95} = \left[ Q_{0.025}(\bar{X}^*), \; Q_{0.975}(\bar{X}^*) \right]",
        formula_variables=[
            {"symbol": "X_bar^*", "definition": "Mean computed on each of 500 bootstrap resamples of size n", "unit": "metric unit", "interpretation": "Empirical resampling distribution"},
            {"symbol": "n", "definition": "Number of observed values (domains x repetitions)", "unit": "count", "interpretation": "When n=1 or std=0, CI collapses cleanly to [mean, mean]"},
        ],
        calculation_methodology="Computed automatically in StatisticalAnalysisService.descriptive_stats for every metric logged in configuration summary.",
        interpretation_guidelines=[
            "Narrower intervals indicate more consistent performance across domains/runs.",
            "Frequentist interpretation: under repeated sampling from the same procedure, 95% of constructed intervals contain the true mean—do NOT interpret as a 95% probability that a fixed true parameter lies inside one specific interval.",
            "Do not extrapolate intervals where std == 0 or repetition runs repeat frozen identical deterministic datasets.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "500 bootstrap resamples of 4 domain accuracies [0.5, 1.0, 0.75, 1.0] yield 2.5th=0.625, 97.5th=0.9375.",
            "steps": ["Lower bound = 0.6250", "Upper bound = 0.9375"],
            "result": "[0.6250, 0.9375]",
        },
        research_question_ids=["RQ3", "RQ4", "RQ5"],
        limitations=["Repeated deterministic runs produce zero repetition variance (repetitions are not statistically independent samples)."],
        related_metric_ids=["gap_accuracy", "p_value", "classification_consistency"],
        unit="interval",
        value_type="interval",
        valid_range=None,
        preferred_direction="context_dependent",
        backend_source="StatisticalAnalysisService.descriptive_stats",
        availability_conditions=["Calculated when n >= 1 measurements exist for a metric."],
    ),
    _m(
        id="classification_consistency",
        slug="cross-repetition-verdict-consistency",
        aliases=[],
        display_name="Cross-Repetition Verdict Consistency",
        short_name="Repetition Consistency",
        abbreviation="RepCons",
        category="Confidence & Statistical Analysis",
        summary="Fraction of candidate gaps receiving identical classifications across all repeated runs of the same configuration.",
        detailed_description=(
            "Measures run-to-run stability across repetitions (`repetitions >= 2`). Deterministic configurations should "
            "achieve `1.0` consistency, whereas stochastic Live LLM configurations can vary even at `temperature = 0.0`."
        ),
        purpose="Audits stochastic variance of Live LLM baselines and verifies determinism of the offline framework.",
        formula="Consistency = Gaps_With_Unchanged_Label_Across_Reps / Evaluated_Repeated_Gaps",
        formula_latex=r"\text{Consistency} = \frac{|\{g : |\text{unique}(\hat{y}_{g,1..R})| = 1\}|}{N_{\text{repeated}}}",
        formula_variables=[
            {"symbol": "R", "definition": "Number of repetitions (requires R >= 2)", "unit": "runs", "interpretation": "Returns None when repetitions == 1"},
            {"symbol": "y_hat_{g,r}", "definition": "Predicted classification for gap g in repetition r", "unit": "class", "interpretation": "Consistent only when all valid reps match"},
        ],
        calculation_methodology="Implemented via StatisticalAnalysisService.classification_consistency(rep_label_lists); returns None when repetitions < 2.",
        interpretation_guidelines=["Higher values are preferred (1.0 = zero run-to-run drift).", "Unavailable (`Not applicable`) in single-repetition experiments (`repetitions = 1`)."],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Across 2 repetitions of 8 gaps, 7 gaps receive identical labels in both runs and 1 changes.",
            "steps": ["Consistent = 7, Evaluated = 8", "Consistency = 7 / 8 = 0.875 (87.5%)"],
            "result": "0.875 (87.5%)",
        },
        research_question_ids=["RQ8"],
        limitations=["Requires repetitions >= 2; identical runs in deterministic systems reflect code determinism rather than external robustness."],
        related_metric_ids=["gap_accuracy", "bootstrap_ci"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="StatisticalAnalysisService.classification_consistency",
        availability_conditions=["Requires experiment repetitions >= 2."],
    ),
    # ------------------------------------------------------------------
    # 6. Computational Performance, Resources & Cost
    # ------------------------------------------------------------------
    _m(
        id="execution_duration_ms",
        slug="execution-time",
        aliases=["runtime_ms", "runtime_stats"],
        display_name="Execution Time",
        short_name="Execution Time",
        abbreviation="Runtime",
        category="Computational Performance",
        summary="Wall-clock execution latency measured in milliseconds across dataset orchestration and evaluation.",
        detailed_description=(
            "Measured using high-resolution `time.perf_counter()` across complete configuration runs (database seeding, "
            "graph construction, verification, assessment, and report validation) or summed API response latencies for "
            "Live LLM baselines."
        ),
        purpose="Quantifies computational latency trade-offs between lightweight heuristics, the multi-phase framework, and hosted LLM APIs (RQ6).",
        formula="Runtime (ms) = sum_{d in Datasets} (t_end(d) - t_start(d)) * 1000",
        formula_latex=r"T_{\text{ms}} = \sum_{d \in \mathcal{D}} \left( t_{\text{end}}(d) - t_{\text{start}}(d) \right) \times 1000",
        formula_variables=[
            {"symbol": "t_start, t_end", "definition": "Monotonic perf_counter timestamps per dataset execution", "unit": "seconds", "interpretation": "Includes local SQLite in-memory ops for deterministic configs; includes HTTP round-trip latency for Live LLM runs"},
        ],
        calculation_methodology="Recorded per ExperimentRun as `duration_ms` and aggregated via descriptive_stats (`runtime_stats`).",
        interpretation_guidelines=[
            "Lower latency is generally preferred, provided scientific accuracy and False Research-Gap Rate are NOT compromised.",
            "Compare local millisecond latencies carefully against external hosted LLM network round-trips.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "4 domains execute in 420 ms, 380 ms, 410 ms, and 390 ms.",
            "steps": ["Total run duration = 420 + 380 + 410 + 390 = 1600 ms"],
            "result": "1600.0 ms (1.60 s)",
        },
        research_question_ids=["RQ6"],
        limitations=["Hardware load, OS scheduling, and external provider rate-limiting/retries directly affect wall-clock time."],
        related_metric_ids=["mcp_overhead", "memory_mb_delta", "db_query_count", "llm_tokens_used"],
        unit="ms",
        value_type="duration_ms",
        valid_range={"min": 0.0, "max": None},
        preferred_direction="lower",
        backend_source="BaselineAndAblationRunner & LiveLLMBaselineService",
        availability_conditions=["Recorded on every completed ExperimentRun."],
    ),
    _m(
        id="memory_mb_delta",
        slug="memory-usage-change",
        aliases=["memory_delta_mb", "mean_memory_mb"],
        display_name="Process Memory Usage Change",
        short_name="Memory Delta",
        abbreviation="Mem Δ",
        category="Computational Performance",
        summary="Change in process Resident Set Size (RSS) in megabytes (`psutil`) observed from start to end of configuration execution.",
        detailed_description=(
            "Measures `max(0.0, RSS_after - RSS_before)` in MiB using `psutil.Process(os.getpid()).memory_info().rss`. "
            "Captures working-set expansion during in-memory SQLite ORM and report/graph execution."
        ),
        purpose="Monitors memory footprint growth across multi-phase orchestration.",
        formula="Memory Delta (MB) = max(0, (RSS_after - RSS_before) / 1024^2)",
        formula_latex=r"\Delta M_{\text{MB}} = \max\!\left(0,\; \frac{\text{RSS}_{\text{after}} - \text{RSS}_{\text{before}}}{1024^2}\right)",
        formula_variables=[
            {"symbol": "RSS", "definition": "Process Resident Set Size via psutil", "unit": "bytes", "interpretation": "Process delta, NOT total system or peak lifetime allocation"},
        ],
        calculation_methodology="Computed per dataset inside BaselineAndAblationRunner and averaged across datasets per run.",
        interpretation_guidelines=[
            "Lower values indicate smaller incremental memory footprint.",
            "Do NOT interpret RSS delta as absolute peak memory (allocator reuse across sequential runs often shows `0.0 MB` delta).",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Process RSS is 180.0 MB before and 183.4 MB after execution.",
            "steps": ["183.4 - 180.0 = 3.4 MB"],
            "result": "3.40 MB",
        },
        research_question_ids=["RQ6"],
        limitations=["Measures OS RSS delta across Python GC state rather than isolated per-call heap peaks."],
        related_metric_ids=["execution_duration_ms", "db_query_count"],
        unit="MB",
        value_type="memory_mb",
        valid_range={"min": 0.0, "max": None},
        preferred_direction="lower",
        backend_source="BaselineAndAblationRunner (psutil)",
        availability_conditions=["Measured on deterministic configuration runs (`0.0` placeholder on remote HTTP Live LLM runs)."],
    ),
    _m(
        id="db_query_count",
        slug="database-query-count",
        aliases=["mean_db_queries"],
        display_name="SQLite Database Query Count",
        short_name="DB Query Count",
        abbreviation="SQL Queries",
        category="Computational Performance",
        summary="Total SQL statements executed against SQLAlchemy during an evaluated configuration run.",
        detailed_description="Instrumented via SQLAlchemy `before_cursor_execute` event listener on the isolated evaluation engine.",
        purpose="Audits persistence overhead across graph construction, verification, and reporting phases.",
        formula="DB Query Count = sum_{d in Datasets} Count(SQL_Statements_Executed)",
        formula_latex=r"Q_{\text{SQL}} = \sum_{d \in \mathcal{D}} \text{Statements}(d)",
        formula_variables=[
            {"symbol": "Statements(d)", "definition": "SQLite queries intercepted by before_cursor_execute", "unit": "queries", "interpretation": "Context-dependent indicator of persistence intensity"},
        ],
        calculation_methodology="Incremented per SQL cursor execution inside BaselineAndAblationRunner.",
        interpretation_guidelines=[
            "Lower query counts reduce DB I/O, though full provenance tracking legitimately requires more relational writes than summary baselines.",
            "Recorded as 0 on pure remote HTTP Live LLM configurations that do not build local Phases 3–8 tables.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "4 domain evaluations issue ~280 SQLite queries each.",
            "steps": ["Sum = 280 * 4 = 1120 SQL queries"],
            "result": "1120",
        },
        research_question_ids=["RQ6"],
        limitations=["Includes DDL table creation for ephemeral isolated engines in benchmarks."],
        related_metric_ids=["execution_duration_ms", "payload_token_estimate"],
        unit="queries",
        value_type="integer",
        valid_range={"min": 0, "max": None},
        preferred_direction="context_dependent",
        backend_source="BaselineAndAblationRunner (SQLAlchemy event hook)",
        availability_conditions=["Recorded on ExperimentRun."],
    ),
    _m(
        id="payload_token_estimate",
        slug="context-payload-tokens",
        aliases=["mean_payload_tokens"],
        display_name="Context Payload Size (Estimated Tokens)",
        short_name="Payload Tokens (Est.)",
        abbreviation="Payload Tok",
        category="Computational Performance",
        summary="Heuristic character-length token estimate (`chars / 4`) of generated reports or serialized LLM prompt inputs.",
        detailed_description="Tracks text volume handled by each configuration without requiring external tokenizer downloads.",
        purpose="Distinguishes estimated internal payload scale from actual provider-reported Live LLM tokens.",
        formula="Payload Tokens (Est.) = max(1, total_chars // 4)",
        formula_latex=r"\text{Tokens}_{\text{est}} \approx \left\lfloor \frac{\text{Characters}}{4} \right\rfloor",
        formula_variables=[
            {"symbol": "Characters", "definition": "Length of generated markdown report text or prompt corpus input", "unit": "chars", "interpretation": "Approximate ~4 chars/token English heuristic"},
        ],
        calculation_methodology="Computed per ExperimentRun (`payload_token_estimate`).",
        interpretation_guidelines=["Context-dependent approximation—always prefer `Live LLM Token Consumption` for exact provider token billing audits."],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Serialized input text totals 16,000 characters.",
            "steps": ["16000 // 4 = 4000 estimated tokens"],
            "result": "4,000",
        },
        research_question_ids=["RQ6"],
        limitations=["Heuristic `len/4` estimate only; exact BPE token counts depend on provider tokenizer."],
        related_metric_ids=["llm_tokens_used", "execution_duration_ms"],
        unit="tokens (est.)",
        value_type="integer",
        valid_range={"min": 0, "max": None},
        preferred_direction="context_dependent",
        backend_source="BaselineAndAblationRunner / LiveLLMBaselineService",
        availability_conditions=["Recorded on ExperimentRun."],
    ),
    _m(
        id="llm_tokens_used",
        slug="llm-token-consumption",
        aliases=["total_llm_tokens"],
        display_name="LLM Token Consumption",
        short_name="LLM Tokens",
        abbreviation="Tokens",
        category="Computational Performance",
        summary="Actual input + output tokens reported by hosted or local LLM providers during Live LLM benchmark execution.",
        detailed_description=(
            "Exact token usage returned by provider APIs (OpenAI/Groq/Gemini/OpenRouter/Ollama). Strictly `null` (`Not applicable`) "
            "for deterministic offline configurations where zero external LLM requests are made."
        ),
        purpose="Measures computational & quota footprint of Live LLM baselines compared to the zero-token deterministic framework.",
        formula="LLM Tokens Used = sum_{cases} (input_tokens + output_tokens)",
        formula_latex=r"T_{\text{LLM}} = \sum_{i} \left( T_{\text{in},i} + T_{\text{out},i} \right)",
        formula_variables=[
            {"symbol": "T_in,i", "definition": "Provider-reported prompt input tokens for case i", "unit": "tokens", "interpretation": "Prompt + untrusted corpus payload"},
            {"symbol": "T_out,i", "definition": "Provider-reported generated completion tokens for case i", "unit": "tokens", "interpretation": "Structured JSON output"},
        ],
        calculation_methodology="Summed from persisted LiveLLMPrediction rows into `ExperimentRun.llm_tokens_used` and `summary.total_llm_tokens`.",
        interpretation_guidelines=[
            "Lower values reduce rate-limit pressure and API exposure.",
            "Null/Not applicable when no hosted or local LLM was invoked—never fabricate or zero-fill missing provider token counts.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "8 gap evaluations averaging 2,100 input + 250 output tokens each.",
            "steps": ["8 * (2100 + 250) = 18,800 total tokens"],
            "result": "18,800",
        },
        research_question_ids=["RQ4", "RQ6"],
        limitations=["Only available when provider returns token usage metadata during Live LLM runs."],
        related_metric_ids=["hosted_llm_cost_usd", "execution_duration_ms", "payload_token_estimate"],
        unit="tokens",
        value_type="integer",
        valid_range={"min": 0, "max": None},
        preferred_direction="lower",
        backend_source="LiveLLMBaselineService & ExperimentRunner",
        availability_conditions=["Available only for Live LLM configurations reporting usage metadata."],
    ),
    _m(
        id="hosted_llm_cost_usd",
        slug="llm-api-cost",
        aliases=["llm_cost_usd", "cost_usd"],
        display_name="LLM API Cost",
        short_name="LLM Cost (USD)",
        abbreviation="Cost",
        category="Computational Performance",
        summary="Verified monetary USD expenditure for hosted LLM API calls when billing telemetry is explicitly confirmed.",
        detailed_description=(
            "Follows a strict non-fabrication policy: deterministic offline runs incur zero external API charges "
            "(`0 (offline deterministic)`), whereas free-tier/hosted runs without verified invoice/pricing telemetry "
            "explicitly remain `null` (`Unknown / unverified`) rather than displaying guessed dollar estimates."
        ),
        purpose="Provides transparent cost disclosure without fabricated `$0.00` claims on free-tier hosted endpoints.",
        formula="Verified Cost (USD) = sum_{requests} Verified_Billing_Charge_USD (or null if unverified)",
        formula_latex=r"\text{Cost}_{\text{USD}} = \sum_{r} \text{VerifiedCharge}_r \quad (\text{null if unverified})",
        formula_variables=[
            {"symbol": "VerifiedCharge_r", "definition": "Authoritative provider billing amount if available", "unit": "USD", "interpretation": "Never guessed from generic rate tables"},
        ],
        calculation_methodology="Persisted on EvaluationResult (`hosted_llm_cost_usd`, `is_available=False`) whenever external cost cannot be independently verified.",
        interpretation_guidelines=[
            "Do NOT convert unavailable/unverified Live LLM cost into `$0.00` unless offline deterministic execution ran without external APIs.",
            "Infrastructure electricity/compute costs for local execution are not captured by API cost metrics.",
        ],
        calculation_example={
            "label": "Policy Illustration",
            "scenario": "Groq free-tier endpoint returns tokens without invoice USD fields.",
            "steps": ["Status recorded as 'Unknown / unverified' (null) with billing disclosure."],
            "result": "Unverified (null)",
        },
        research_question_ids=["RQ6"],
        limitations=["Hosted free-tier providers generally do not return exact per-request USD invoice fields in chat completions."],
        related_metric_ids=["llm_tokens_used", "execution_duration_ms"],
        unit="USD",
        value_type="currency_usd",
        valid_range={"min": 0.0, "max": None},
        preferred_direction="lower",
        backend_source="ExperimentRunner",
        availability_conditions=["Populated only when authoritative billing telemetry is available."],
    ),
    _m(
        id="mcp_overhead",
        slug="mcp-orchestration-overhead",
        aliases=["mcp_serialization_overhead_ms"],
        display_name="MCP Orchestration Overhead",
        short_name="MCP Overhead",
        abbreviation="MCP Δ",
        category="Computational Performance",
        summary="Mean latency overhead (ms) added by FastMCP schema dispatch and tool wrapping vs. equivalent direct Python calls.",
        detailed_description=(
            "Benchmarks `10` paired iterations calling `LiteratureCoverageService.assess_coverage` directly versus "
            "invoking `tool_assess_literature_coverage` through the FastMCP wrapper inside an isolated SQLite instance, "
            "reporting direct mean, MCP mean, P95 latencies, tool catalog count, and error recovery verification."
        ),
        purpose="Answers RQ6 by proving MCP JSON-RPC orchestration adds minimal serialization overhead while ensuring structured schema validation and error recovery.",
        formula="MCP Overhead (ms) = max(0, mean(MCP_Latencies) - mean(Direct_Latencies))",
        formula_latex=r"\Delta_{\text{MCP}} = \max\!\left(0,\; \bar{L}_{\text{MCP}} - \bar{L}_{\text{Direct}}\right)",
        formula_variables=[
            {"symbol": "L_MCP", "definition": "Mean ms latency of FastMCP tool wrapper calls across 10 iterations", "unit": "ms", "interpretation": "Includes Pydantic/JSON serialization overhead"},
            {"symbol": "L_Direct", "definition": "Mean ms latency of direct Python service calls across 10 paired iterations", "unit": "ms", "interpretation": "Baseline in-process service cost"},
        ],
        calculation_methodology="Computed by McpAndRobustnessEvaluator.benchmark_mcp_architecture() and stored in `statistical_summary.mcp_evaluation`.",
        interpretation_guidelines=[
            "Lower overhead indicates lightweight MCP wrapper serialization.",
            "Do NOT confuse mean overhead with P95 tail latency (`mcp_p95_ms` vs `direct_p95_ms`).",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Direct service mean = 3.5 ms; MCP tool call mean = 5.1 ms across 10 paired calls.",
            "steps": ["Overhead = 5.1 - 3.5 = 1.6 ms"],
            "result": "1.60 ms",
        },
        research_question_ids=["RQ6"],
        limitations=["Micro-benchmarks in-process FastMCP dispatch wrappers rather than external stdio/SSE client network hops."],
        related_metric_ids=["execution_duration_ms", "robustness_pass_rate"],
        unit="ms",
        value_type="duration_ms",
        valid_range={"min": 0.0, "max": None},
        preferred_direction="lower",
        backend_source="McpAndRobustnessEvaluator.benchmark_mcp_architecture",
        availability_conditions=["Available when experiment includes MCP evaluation or when MCP & Stress Audit is run."],
    ),
    # ------------------------------------------------------------------
    # 7. Robustness & Human Evaluation
    # ------------------------------------------------------------------
    _m(
        id="robustness_pass_rate",
        slug="robustness-test-pass-rate",
        aliases=[],
        display_name="Robustness Test Pass Rate",
        short_name="Robustness Pass Rate",
        abbreviation="RobPass",
        category="Robustness & Human Evaluation",
        summary="Fraction of fail-closed stress scenarios passing safely without fabricated novelty claims or corrupted exports.",
        detailed_description=(
            "Tests 3 adversarial failure-injection scenarios in McpAndRobustnessEvaluator: "
            "(1) `empty_corpus_handling` (0 papers triggers insufficient/not_assessable & blocks complete report); "
            "(2) `provider_failure_and_missing_pdf` (3/4 providers failed + missing PDF prevents strong_research_opportunity promotion); "
            "(3) `unresolved_citation_and_export_isolation` (injected bogus `[CITE:bogus-999]` blocks finalization & bad export format fails cleanly without corrupting report status)."
        ),
        purpose="Validates strict fail-closed engineering guarantees under empty, degraded, or malformed states.",
        formula="Robustness Pass Rate = Passed_Stress_Scenarios / Total_Stress_Scenarios",
        formula_latex=r"\text{Robustness Pass Rate} = \frac{\text{Passed Stress Scenarios}}{\text{Total Stress Scenarios}}",
        formula_variables=[
            {"symbol": "Passed Scenarios", "definition": "Failure-injection tests satisfying all safety invariants", "unit": "count", "interpretation": "Max = 3 in current stress suite"},
            {"symbol": "Total Scenarios", "definition": "Total stress fixtures executed (3)", "unit": "count", "interpretation": "Targeted adversarial coverage"},
        ],
        calculation_methodology="Computed by McpAndRobustnessEvaluator.run_robustness_stress_suite().",
        interpretation_guidelines=[
            "Higher values are preferred (1.0 = all tested stress scenarios passed).",
            "Do NOT interpret 100% pass rate on 3 targeted stress scenarios as proof of universal immunity to all possible production failures.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "All 3 fail-closed scenarios satisfy safety assertions.",
            "steps": ["3 / 3 = 1.00 (100%)"],
            "result": "1.00 (100%)",
        },
        research_question_ids=["RQ6", "RQ8"],
        limitations=["Covers 3 targeted adversarial stress conditions rather than exhaustive fuzz testing."],
        related_metric_ids=["mcp_overhead", "citation_precision"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="McpAndRobustnessEvaluator.run_robustness_stress_suite",
        availability_conditions=["Available when comparative/robustness experiment runs or MCP & Stress Audit executes."],
    ),
    _m(
        id="cohens_kappa",
        slug="cohens-kappa-inter-rater-agreement",
        aliases=[],
        display_name="Cohen's Kappa (Inter-Rater Agreement)",
        short_name="Cohen's κ",
        abbreviation="κ (Cohen)",
        category="Robustness & Human Evaluation",
        summary="Chance-corrected inter-annotator agreement between 2 independent blinded human reviewers on the 1–5 rubric.",
        detailed_description=(
            "Measures how strongly two blinded human reviewers agree across shared 10-dimension rubric items beyond what "
            "chance agreement (`p_e`) would produce."
        ),
        purpose="Validates reliability of blinded expert human quality judgments without fabricating synthetic submissions.",
        formula="kappa = (p_o - p_e) / (1 - p_e)",
        formula_latex=r"\kappa = \frac{p_o - p_e}{1 - p_e}",
        formula_variables=[
            {"symbol": "p_o", "definition": "Observed exact agreement fraction across paired reviewer scores", "unit": "rate", "interpretation": "Raw agreement"},
            {"symbol": "p_e", "definition": "Expected chance agreement from marginal score frequencies", "unit": "rate", "interpretation": "Chance baseline"},
        ],
        calculation_methodology="Computed by MetricsService.cohens_kappa via ExperimentRunner.compute_human_evaluation_summary when >= 2 reviewers score shared `(configuration, dimension)` keys.",
        interpretation_guidelines=[
            "Higher values up to 1.0 indicate stronger chance-corrected agreement (0 = chance level).",
            "Remains unavailable (`Awaiting Human Evaluation`) until at least 2 independent reviewers submit blinded scores.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "Two reviewers agree on 85% of items (p_o = 0.85) where chance agreement is p_e = 0.40.",
            "steps": ["kappa = (0.85 - 0.40) / (1 - 0.40) = 0.45 / 0.60 = 0.75"],
            "result": "0.7500",
        },
        research_question_ids=["RQ8"],
        limitations=["Remains uncomputed (`null`) when human evaluation submissions are pending; only captures 2 raters at a time."],
        related_metric_ids=["fleiss_kappa", "human_rubric_score"],
        unit="kappa",
        value_type="decimal",
        valid_range={"min": -1.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="MetricsService.cohens_kappa",
        availability_conditions=["Requires >= 2 independent human reviewers scoring overlapping blinded items."],
    ),
    _m(
        id="fleiss_kappa",
        slug="fleiss-kappa-multi-rater-agreement",
        aliases=[],
        display_name="Fleiss' Kappa (Multi-Rater Agreement)",
        short_name="Fleiss' κ",
        abbreviation="κ (Fleiss)",
        category="Robustness & Human Evaluation",
        summary="Chance-corrected categorical agreement extended across 2 or more independent human reviewers.",
        detailed_description="Generalizes inter-rater agreement over N rubric items x K rating bins (1–5 scale) across all reviewers covering common items.",
        purpose="Measures group-level reliability when multiple faculty or domain researchers evaluate blinded outputs.",
        formula="kappa = (P_bar - P_e_bar) / (1 - P_e_bar)",
        formula_latex=r"\kappa_{\text{Fleiss}} = \frac{\bar{P} - \bar{P}_e}{1 - \bar{P}_e}",
        formula_variables=[
            {"symbol": "P_bar", "definition": "Mean observed pairwise agreement across items", "unit": "rate", "interpretation": "Empirical consensus"},
            {"symbol": "P_e_bar", "definition": "Sum of squared category assignment proportions across items", "unit": "rate", "interpretation": "Expected chance consensus"},
        ],
        calculation_methodology="Implemented in MetricsService.fleiss_kappa over 1..5 score vote matrices.",
        interpretation_guidelines=[
            "Higher values toward 1.0 denote stronger multi-reviewer reliability.",
            "Remains unavailable until >= 2 reviewers score identical blinded `(configuration, dimension)` items.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "3 reviewers assign identical ratings on 3 items (`P_bar = 1.0, P_e = 0.33`).",
            "steps": ["(1.0 - 0.33) / (1 - 0.33) = 1.00"],
            "result": "1.0000",
        },
        research_question_ids=["RQ8"],
        limitations=["Requires overlapping ratings across all included reviewers; returns None when submissions are pending."],
        related_metric_ids=["cohens_kappa", "human_rubric_score"],
        unit="kappa",
        value_type="decimal",
        valid_range={"min": -1.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="MetricsService.fleiss_kappa",
        availability_conditions=["Requires >= 2 reviewers scoring identical blinded rubric items."],
    ),
    _m(
        id="human_rubric_score",
        slug="human-evaluation-rubric-score",
        aliases=[],
        display_name="Blinded Human Evaluation Score",
        short_name="Human Rubric Mean",
        abbreviation="HumScore",
        category="Robustness & Human Evaluation",
        summary="Mean blinded human reviewer rating (1–5 Likert scale) across 10 academic quality dimensions.",
        detailed_description=(
            "Aggregates `overall_mean` scores submitted by blinded reviewers across 10 dimensions: literature relevance, "
            "thematic synthesis, study comparison, evidence interpretation, counterevidence handling, claim verification, "
            "gap defensibility, future recommendations, citation correctness, and overall usefulness."
        ),
        purpose="Measures researcher-perceived scientific quality independently of automated heuristics.",
        formula="Mean Score = (1 / (N_sub * 10)) * sum_{s} sum_{d=1..10} score_{s,d}",
        formula_latex=r"\text{Mean Score} = \frac{1}{N_{\text{sub}}} \sum_{s=1}^{N_{\text{sub}}} \left(\frac{1}{10} \sum_{d=1}^{10} r_{s,d}\right)",
        formula_variables=[
            {"symbol": "r_{s,d}", "definition": "Integer rating (1=Very Poor .. 5=Excellent) given by submission s on dimension d", "unit": "Likert (1–5)", "interpretation": "Unfabricated blinded judgment"},
            {"symbol": "N_sub", "definition": "Total genuine reviewer submissions persisted", "unit": "count", "interpretation": "Zero until reviewers submit scores"},
        ],
        calculation_methodology="Computed by ExperimentRunner.compute_human_evaluation_summary from `human_evaluation_records`.",
        interpretation_guidelines=[
            "Higher scores (toward 5.0) represent stronger researcher quality approval.",
            "Always kept at `Awaiting Human Evaluation` (`null`) until real human reviewers submit ratings.",
        ],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "A reviewer submits ratings averaging 4.3 out of 5.0 across all 10 blinded dimensions.",
            "steps": ["sum(10 ratings) / 10 = 43 / 10 = 4.30 / 5.0"],
            "result": "4.30 / 5.0",
        },
        research_question_ids=["RQ8"],
        limitations=["Remains pending until genuine blinded human annotation sessions are completed."],
        related_metric_ids=["cohens_kappa", "fleiss_kappa", "evidence_grounding_rate"],
        unit="score (1-5)",
        value_type="decimal",
        valid_range={"min": 1.0, "max": 5.0},
        preferred_direction="higher",
        backend_source="ExperimentRunner.compute_human_evaluation_summary",
        availability_conditions=["Requires >= 1 submitted HumanEvaluationRecord."],
    ),
    _m(
        id="valid_response_rate",
        slug="valid-response-rate",
        aliases=[],
        display_name="Valid Response Rate",
        short_name="Valid Responses",
        abbreviation="VRR",
        category="Robustness & Human Evaluation",
        summary="Proportion of planned benchmark cases that completed with schema-valid structured outputs.",
        detailed_description=(
            "Tracks how reliably a configuration returned parseable, Pydantic-validated verdicts over all planned "
            "benchmark cases without HTTP timeouts, rate-limit aborts, or JSON schema errors."
        ),
        purpose="Detects reliability drops in hosted LLM APIs vs. deterministic local execution (RQ8).",
        formula="Valid Response Rate = Valid_Completed_Cases / Total_Planned_Cases",
        formula_latex=r"\text{VRR} = \frac{\text{Valid Completed Cases}}{N_{\text{planned}}}",
        formula_variables=[
            {"symbol": "Valid Completed Cases", "definition": "Cases completing with valid 6-class verdict and schema compliance", "unit": "count", "interpretation": "Excludes timeouts/malformed JSON"},
            {"symbol": "N_planned", "definition": "Total planned gaps across evaluated datasets", "unit": "count", "interpretation": "Planned denominator"},
        ],
        calculation_methodology="Computed in LiveLLMBaselineService (`len(y_true_valid) / planned_total`); defaults to 1.0 in deterministic runs.",
        interpretation_guidelines=["Higher values are preferred (1.0 = 100% schema-valid execution).", "Always compare against Overall Planned-Case Accuracy."],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "7 out of 8 planned LLM calls succeed with valid JSON and 1 times out.",
            "steps": ["7 / 8 = 0.875 (87.5%)"],
            "result": "0.875 (87.5%)",
        },
        research_question_ids=["RQ4", "RQ8"],
        limitations=["Structural validity only; check Classification Accuracy & FGR for reasoning quality."],
        related_metric_ids=["completion_rate", "overall_planned_accuracy", "gap_accuracy"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="LiveLLMBaselineService / BaselineAndAblationRunner",
        availability_conditions=["Evaluated across all completed/partial runs."],
    ),
    _m(
        id="completion_rate",
        slug="task-completion-rate",
        aliases=[],
        display_name="Task Completion Rate",
        short_name="Completion Rate",
        abbreviation="CompRate",
        category="Robustness & Human Evaluation",
        summary="Fraction of scheduled evaluation cases finished before quota exhaustion, errors, or user cancellation.",
        detailed_description=(
            "Measures operational completion progress over planned benchmark instances. Identical to Valid Response Rate "
            "when all completed API responses satisfy Pydantic schema validation."
        ),
        purpose="Audits partial completion or quota-paused runs during Live LLM experiments.",
        formula="Completion Rate = Completed_Cases / Total_Planned_Cases",
        formula_latex=r"\text{Completion Rate} = \frac{\text{Completed Cases}}{N_{\text{planned}}}",
        formula_variables=[
            {"symbol": "Completed Cases", "definition": "Cases that executed to completion", "unit": "count", "interpretation": "Supports safe resume when paused"},
            {"symbol": "N_planned", "definition": "Total planned cases in configuration run", "unit": "count", "interpretation": "Target workload"},
        ],
        calculation_methodology="Computed per dataset run cleanly from planned vs. completed counters.",
        interpretation_guidelines=["Higher values are preferred; values < 1.0 indicate quota pauses, rate-limit aborts, or cancellations."],
        calculation_example={
            "label": "Illustrative Example",
            "scenario": "A quota cap pauses a 12-case run after 9 cases complete.",
            "steps": ["9 / 12 = 0.75 (75%)"],
            "result": "0.75 (75%)",
        },
        research_question_ids=["RQ8"],
        limitations=["Operational execution measure rather than scientific correctness."],
        related_metric_ids=["valid_response_rate", "overall_planned_accuracy"],
        unit="rate",
        value_type="percentage",
        valid_range={"min": 0.0, "max": 1.0},
        preferred_direction="higher",
        backend_source="LiveLLMBaselineService / BaselineAndAblationRunner",
        availability_conditions=["Recorded on all configuration runs."],
    ),
]

METRIC_REGISTRY_MAP: Dict[str, Dict[str, Any]] = {m["id"]: m for m in METRIC_DEFINITIONS}

METRIC_SLUG_MAP: Dict[str, str] = {}
METRIC_ALIAS_MAP: Dict[str, str] = {}
for _defn in METRIC_DEFINITIONS:
    METRIC_SLUG_MAP[_defn["slug"]] = _defn["id"]
    METRIC_ALIAS_MAP[_defn["id"]] = _defn["id"]
    for _al in _defn.get("aliases", []):
        METRIC_ALIAS_MAP[_al] = _defn["id"]


def resolve_metric_definition(identifier_or_slug: str) -> Optional[Dict[str, Any]]:
    """Resolves a canonical metric ID, historical alias, or URL slug to its definition."""
    key = (identifier_or_slug or "").strip()
    if not key:
        return None
    if key in METRIC_REGISTRY_MAP:
        return METRIC_REGISTRY_MAP[key]
    low = key.lower()
    if low in METRIC_ALIAS_MAP:
        return METRIC_REGISTRY_MAP[METRIC_ALIAS_MAP[low]]
    if low in METRIC_SLUG_MAP:
        return METRIC_REGISTRY_MAP[METRIC_SLUG_MAP[low]]
    return None


def get_config_display_name(config_id: str) -> str:
    meta = CONFIGURATION_METADATA.get(config_id)
    if meta:
        return meta["display_name"]
    return format_fallback_metric_name(config_id)
