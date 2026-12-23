"""Deterministic Rule-Based Scientific Evidence Extractor.

Extracts structured research dimensions, named algorithms/models, datasets with
validated modalities, table-aware numerical metrics, findings, author-reported
limitations, and future work from scientific text with exact passage attribution.
Provides 100% offline, reproducible functionality without requiring paid LLM keys.
"""

import re
from typing import List, Dict, Any, Optional, Tuple
from backend.app.services.extraction.base_extractor import BaseEvidenceExtractor
from backend.app.schemas.evidence import (
    StructuredEvidenceExtraction,
    ResearchObjectiveItem,
    MethodologyItem,
    DatasetItem,
    EvaluationMetricItem,
    FindingItem,
    LimitationItem,
    FutureWorkItem,
)

METRIC_PATTERNS = [
    (r"(?:accuracy|acc)\s*(?:of|is|reached|achieves?|=|:)?\s*([0-9]+(?:\.[0-9]+)?\s*%)", "Accuracy"),
    (r"(?:f1|f-score|f1-score)\s*(?:of|is|reached|achieves?|=|:)?\s*([0-9]+(?:\.[0-9]+)?\s*%?)", "F1-Score"),
    (r"(?:precision)\s*(?:of|is|reached|achieves?|=|:)?\s*([0-9]+(?:\.[0-9]+)?\s*%?)", "Precision"),
    (r"(?:recall|sensitivity)\s*(?:of|is|reached|achieves?|=|:)?\s*([0-9]+(?:\.[0-9]+)?\s*%?)", "Recall / Sensitivity"),
    (r"(?:specificity)\s*(?:of|is|reached|achieves?|=|:)?\s*([0-9]+(?:\.[0-9]+)?\s*%?)", "Specificity"),
    (r"(?:auc-?roc|roc-?auc|auroc)\s*(?:of|is|reached|achieves?|score|=|:)?\s*([0-9]+(?:\.[0-9]+)?\s*%?)", "AUC-ROC"),
    (r"(?:dice(?:\s*score)?)\s*(?:of|is|reached|achieves?|=|:)?\s*([0-9]+(?:\.[0-9]+)?)", "Dice Score"),
    (r"(?:bleu)\s*(?:of|is|reached|achieves?|=|:)?\s*([0-9]+(?:\.[0-9]+)?)", "BLEU"),
]

KNOWN_METHODS = [
    "FedAvg", "FedProx", "FedNova", "SCAFFOLD", "DP-FL", "HE-FL",
    "Federated Learning", "Differential Privacy", "Homomorphic Encryption", "Secure Aggregation",
    "ResNet", "DenseNet", "U-Net", "Vision Transformer", "ViT", "EfficientNet",
    "Transformer", "BERT", "RoBERTa", "LLaMA", "GPT", "SHAP", "LIME",
    "Attention Mechanism", "Graph Neural Network", "GNN", "CNN", "LSTM",
    "BiLSTM", "Support Vector Machine", "SVM", "Random Forest", "XGBoost",
    "Explainable AI", "XAI", "Prompt Engineering", "Fine-tuning", "Contrastive Learning",
    "Adversarial Training", "Cross-Entropy", "Reinforcement Learning", "Domain Adaptation",
]

KNOWN_DATASETS: List[Tuple[str, str]] = [
    ("MIMIC-III", "ehr_tabular"),
    ("MIMIC-IV", "ehr_tabular"),
    ("ChestX-ray14", "medical_imaging"),
    ("CheXpert", "medical_imaging"),
    ("PhysioNet ECG", "physiological_signal"),
    ("PhysioNet", "physiological_signal"),
    ("BraTS", "medical_imaging"),
    ("ISIC", "medical_imaging"),
    ("ADNI", "medical_imaging"),
    ("TCGA", "biomedical_multimodal"),
    ("UK Biobank", "biomedical_multimodal"),
    ("LIAR", "text"),
    ("FakeNewsNet", "text"),
    ("PolitiFact", "text"),
    ("GossipCop", "text"),
    ("FEVER", "text"),
    ("CoAID", "text"),
    ("SST-2", "text"),
    ("GLUE", "text"),
    ("SuperGLUE", "text"),
    ("SQuAD", "text"),
    ("ImageNet", "vision"),
    ("CIFAR-10", "vision"),
    ("CIFAR-100", "vision"),
    ("PubMed", "text"),
    ("Common Crawl", "text"),
]

_BOILERPLATE_RE = re.compile(
    r"(?:section\s+\d+\s*\(|the\s+remainder\s+of\s+this\s+paper|organized\s+as\s+follows|"
    r"issn\s*:|http://|https://|vol\s+\d+\s+issue|"
    r"by\s+addressing\s+these\s+objectives,\s*this\s+study\s+aims\s+to\s+contribute)",
    re.IGNORECASE,
)


def _clean_text_block(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()


def _looks_like_unparsed_table(s: str) -> bool:
    lines = [ln.strip() for ln in (s or "").splitlines() if ln.strip()]
    if len(lines) >= 6:
        short_lines = sum(1 for ln in lines if len(ln) <= 22)
        if short_lines / len(lines) >= 0.65:
            return True
    if "accuracy" in (s or "").lower() and "auc" in (s or "").lower() and len(lines) >= 4:
        return True
    return False


def _infer_modality(dname: str, default_mod: str, context: str) -> str:
    # Respect curated dataset-specific modalities unless generic/unspecified
    if default_mod and default_mod not in ("unspecified", "biomedical_multimodal"):
        return default_mod
    ctx_l = (context or "").lower()
    if any(k in ctx_l for k in ("chest", "x-ray", "radiology", "mri", "ct scan", "imaging")):
        return "medical_imaging"
    if any(k in ctx_l for k in ("ecg", "eeg", "waveform", "signal", "physionet")):
        return "physiological_signal"
    if any(k in ctx_l for k in ("ehr", "electronic health record", "clinical record", "critical care")):
        return "ehr_tabular"
    return default_mod


def _parse_numeric_table_blocks(text: str, page: int, heading: str) -> Tuple[List[EvaluationMetricItem], List[FindingItem]]:
    """Parses multi-line numeric comparison tables cleanly without emitting column-header dumps."""
    metrics: List[EvaluationMetricItem] = []
    findings: List[FindingItem] = []
    flat = _clean_text_block(text)
    if not _looks_like_unparsed_table(text):
        return metrics, findings

    # Match dataset rows containing structured numbers (e.g., MIMIC-III 86.4 87.8 83.1 82.4 0.91 0.93 ...)
    known_ds_names = [d for d, _ in KNOWN_DATASETS]
    for ds in known_ds_names:
        m = re.search(rf"\b{re.escape(ds)}\b(?:\s+([0-9]+(?:\.[0-9]+)?)){{2,}}", flat, re.IGNORECASE)
        if m:
            seg_end = min(len(flat), m.start() + 120)
            snippet = flat[m.start():seg_end]
            nums = re.findall(r"\b\d+\.\d+\b", snippet)
            if nums:
                acc_vals = [float(n) for n in nums if float(n) > 1.0]
                auc_vals = [float(n) for n in nums if 0.0 < float(n) <= 1.0]
                if acc_vals:
                    best_acc = max(acc_vals)
                    metrics.append(EvaluationMetricItem(
                        metric_name=f"Accuracy ({ds})",
                        reported_value=f"{best_acc:.1f}%",
                        experimental_context=f"Best tabular Accuracy observed on {ds} ({snippet[:100]})",
                        supporting_passage=snippet,
                        page_number=page,
                        section_heading=heading,
                    ))
                if auc_vals:
                    best_auc = max(auc_vals)
                    metrics.append(EvaluationMetricItem(
                        metric_name=f"AUC-ROC ({ds})",
                        reported_value=f"{best_auc:.2f}",
                        experimental_context=f"Best tabular AUC-ROC observed on {ds} ({snippet[:100]})",
                        supporting_passage=snippet,
                        page_number=page,
                        section_heading=heading,
                    ))

    # Capture prose summary sentence inside the same block if present (e.g., "These results indicate...")
    for sent in re.split(r"(?<=[.!?])\s+", flat):
        if any(k in sent.lower() for k in ("indicate that", "outperform", "consistently", "trade-off")) and len(sent) > 35:
            if not _looks_like_unparsed_table(sent):
                findings.append(FindingItem(
                    finding_statement=sent,
                    supporting_passage=sent,
                    page_number=page,
                    section_heading=heading,
                ))
    if not findings and metrics:
        summary_parts = [f"{m.metric_name}: {m.reported_value}" for m in metrics[:6]]
        findings.append(FindingItem(
            finding_statement=f"Tabular evaluation metrics extracted cleanly from Table (page {page}): " + "; ".join(summary_parts) + ".",
            supporting_passage=flat[:280],
            page_number=page,
            section_heading=heading,
        ))
    return metrics, findings


class RuleBasedEvidenceExtractor(BaseEvidenceExtractor):
    """Deterministic, table-aware scientific evidence extractor."""

    async def extract_evidence(
        self,
        paper_id: str,
        title: str,
        abstract: Optional[str],
        fulltext_sections: List[Dict[str, Any]],
        source_scope: str,
    ) -> StructuredEvidenceExtraction:
        sentence_pool: List[Dict[str, Any]] = []
        raw_sections: List[Dict[str, Any]] = []

        if source_scope == "full_text" and fulltext_sections:
            for sec in fulltext_sections:
                p_num = sec.get("page_number", 1)
                heading = sec.get("heading", "Body")
                text = sec.get("text", "") or ""
                raw_sections.append({"page": p_num, "heading": heading, "text": text})
                for raw_s in re.split(r"(?<=[.!?])\s+", text):
                    s = _clean_text_block(raw_s)
                    if len(s) > 25 and not _looks_like_unparsed_table(raw_s):
                        sentence_pool.append({"text": s, "page": p_num, "section": heading})
        elif abstract:
            raw_sections.append({"page": None, "heading": "Abstract", "text": abstract})
            for raw_s in re.split(r"(?<=[.!?])\s+", abstract):
                s = _clean_text_block(raw_s)
                if len(s) > 20:
                    sentence_pool.append({"text": s, "page": None, "section": "Abstract"})

        # 1. Research Objective (skip boilerplate contribution/section-outline blurbs)
        obj_sentence = None
        for item in sentence_pool:
            t_low = item["text"].lower()
            if _BOILERPLATE_RE.search(item["text"]):
                continue
            if any(k in t_low for k in [
                "we propose", "this paper investigates", "this study focuses",
                "goal of this", "we address", "we study", "aims to evaluate",
                "investigates", "presents a", "proposes a",
            ]):
                obj_sentence = item
                break

        has_textual_source = bool(sentence_pool)
        if not obj_sentence:
            non_bp = [it for it in sentence_pool if not _BOILERPLATE_RE.search(it["text"])]
            obj_sentence = non_bp[0] if non_bp else (
                sentence_pool[0] if sentence_pool else {
                    "text": f"Metadata-only bibliographic record for '{title}'.",
                    "page": None,
                    "section": "Metadata Only",
                }
            )

        research_objective = ResearchObjectiveItem(
            problem_statement=obj_sentence["text"][:300],
            motivation=f"Addressed in the context of scientific inquiry into {title}.",
            significance="Reported in paper scope." if has_textual_source else "Metadata-only visibility.",
            supporting_passage=obj_sentence["text"] if has_textual_source else None,
            page_number=obj_sentence.get("page"),
            section_heading=obj_sentence.get("section"),
        )

        # 2. Methodologies (specific named algorithms/models; distinguish study design)
        methodologies: List[MethodologyItem] = []
        full_corpus_clean = " ".join(s["text"] for s in sentence_pool)

        for method in KNOWN_METHODS:
            pattern = re.compile(rf"\b{re.escape(method)}\b", re.IGNORECASE)
            # Search sentence_pool first, then full raw section text cleanly
            matched_item = next((it for it in sentence_pool if pattern.search(it["text"])), None)
            if not matched_item:
                for sec in raw_sections:
                    if pattern.search(sec["text"]):
                        matched_item = {
                            "text": _clean_text_block(sec["text"])[:220],
                            "page": sec["page"],
                            "section": sec["heading"],
                        }
                        break
            if matched_item:
                methodologies.append(MethodologyItem(
                    approach_name=method,
                    approach_type="algorithm_or_model",
                    description=f"Named algorithm/technique evaluated: {matched_item['text'][:150]}",
                    baselines_compared=[],
                    experimental_setup=None,
                    supporting_passage=matched_item["text"],
                    page_number=matched_item.get("page"),
                    section_heading=matched_item.get("section"),
                ))
            if len(methodologies) >= 6:
                break

        if not methodologies:
            methodologies.append(MethodologyItem(
                approach_name="Unspecified Study Design (No specific algorithm extracted)",
                approach_type="study_design_category",
                description="Study design without extracted named algorithm identifier in retrieved text.",
                supporting_passage=obj_sentence["text"] if has_textual_source else None,
                page_number=obj_sentence.get("page"),
                section_heading=obj_sentence.get("section"),
            ))

        # 3. Datasets with modality validation across sentence_pool AND raw_sections
        datasets: List[DatasetItem] = []
        seen_ds = set()
        for dname, def_mod in KNOWN_DATASETS:
            d_pattern = re.compile(rf"\b{re.escape(dname)}\b", re.IGNORECASE)
            matched = next((it for it in sentence_pool if d_pattern.search(it["text"])), None)
            if not matched:
                for sec in raw_sections:
                    m_sec = d_pattern.search(sec["text"])
                    if m_sec:
                        start = max(0, m_sec.start() - 60)
                        end = min(len(sec["text"]), m_sec.end() + 120)
                        matched = {
                            "text": _clean_text_block(sec["text"][start:end]),
                            "page": sec["page"],
                            "section": sec["heading"],
                        }
                        break
            if matched and dname.lower() not in seen_ds:
                seen_ds.add(dname.lower())
                inferred_mod = _infer_modality(dname, def_mod, matched["text"] + " " + title)
                datasets.append(DatasetItem(
                    dataset_name=dname,
                    source_or_origin="Reported in experiment",
                    reported_sample_size=None,
                    train_test_split=None,
                    modality=inferred_mod,
                    supporting_passage=matched["text"],
                    page_number=matched.get("page"),
                    section_heading=matched.get("section"),
                ))
            if len(datasets) >= 6:
                break

        if not datasets:
            for item in sentence_pool:
                if "dataset" in item["text"].lower() or "corpus" in item["text"].lower():
                    datasets.append(DatasetItem(
                        dataset_name="Unspecified Dataset",
                        source_or_origin=item["text"][:120],
                        modality=_infer_modality("", "unspecified", item["text"] + " " + title),
                        supporting_passage=item["text"],
                        page_number=item.get("page"),
                        section_heading=item.get("section"),
                    ))
                    break

        # 4. Table-aware Evaluation Metrics & Tabular Findings
        metrics: List[EvaluationMetricItem] = []
        table_findings: List[FindingItem] = []
        for sec in raw_sections:
            t_mets, t_finds = _parse_numeric_table_blocks(sec["text"], sec["page"], sec["heading"])
            for tm in t_mets:
                if not any(m.metric_name == tm.metric_name for m in metrics):
                    metrics.append(tm)
            table_findings.extend(t_finds)

        for pat, mname in METRIC_PATTERNS:
            if any(m.metric_name == mname for m in metrics):
                continue
            for item in sentence_pool:
                match = re.search(pat, item["text"], re.IGNORECASE)
                if match:
                    val = match.group(1).strip()
                    metrics.append(EvaluationMetricItem(
                        metric_name=mname,
                        reported_value=val,
                        experimental_context=item["text"][:150],
                        supporting_passage=item["text"],
                        page_number=item.get("page"),
                        section_heading=item.get("section"),
                    ))
                    break

        # 5. Findings (clean sentences + table summaries; never dump unparsed headers)
        findings: List[FindingItem] = []
        seen_f = set()
        for item in sentence_pool:
            if _BOILERPLATE_RE.search(item["text"]):
                continue
            t_low = item["text"].lower()
            if any(k in t_low for k in [
                "outperforms", "achieves higher", "results show", "results indicate",
                "demonstrates significant", "improvement of", "superior performance",
                "we observe that", "trade-off",
            ]):
                if item["text"] not in seen_f:
                    seen_f.add(item["text"])
                    findings.append(FindingItem(
                        finding_statement=item["text"],
                        percentage_gain_or_delta=None,
                        is_statistically_tested=None,
                        supporting_passage=item["text"],
                        page_number=item.get("page"),
                        section_heading=item.get("section"),
                    ))
                if len(findings) >= 5:
                    break

        for tf in table_findings:
            if tf.finding_statement not in seen_f and len(findings) < 6:
                seen_f.add(tf.finding_statement)
                findings.append(tf)

        if not findings and sentence_pool:
            clean_candidates = [it for it in sentence_pool if not _BOILERPLATE_RE.search(it["text"])]
            fallback = clean_candidates[-1] if clean_candidates else sentence_pool[-1]
            findings.append(FindingItem(
                finding_statement=fallback["text"],
                supporting_passage=fallback["text"],
                page_number=fallback.get("page"),
                section_heading=fallback.get("section"),
            ))

        # 6. Limitations (strictly substantive author-reported; skip section outlines/footers)
        limitations: List[LimitationItem] = []
        for item in sentence_pool:
            if _BOILERPLATE_RE.search(item["text"]):
                continue
            t_low = item["text"].lower()
            if any(k in t_low for k in [
                "limitation", "restricted to", "however, our", "fails to", "small sample",
                "computational overhead", "not evaluated on", "boundary condition",
                "communication and computational", "bandwidth usage", "heterogeneity",
            ]):
                clean_lim = re.sub(r"^[•\-\*]\s*", "", item["text"]).strip()
                limitations.append(LimitationItem(
                    limitation_text=clean_lim,
                    limitation_type="author_reported",
                    aspect="generalization_or_scope",
                    supporting_passage=item["text"],
                    page_number=item.get("page"),
                    section_heading=item.get("section"),
                ))
                if len(limitations) >= 4:
                    break

        # 7. Future Work (strip bullet prefixes & clean newlines)
        future_work: List[FutureWorkItem] = []
        for item in sentence_pool:
            t_low = item["text"].lower()
            if any(k in t_low for k in [
                "in future work", "future research", "we plan to",
                "we hope to extend", "promising direction", "open question",
            ]):
                clean_fw = re.sub(r"^[•\-\*]\s*", "", item["text"]).strip()
                future_work.append(FutureWorkItem(
                    direction_text=clean_fw,
                    potential_impact="Identified by paper authors.",
                    supporting_passage=item["text"],
                    page_number=item.get("page"),
                    section_heading=item.get("section"),
                ))
                if len(future_work) >= 3:
                    break

        # 8. Contributions (grounded in extracted findings & specific named methods)
        named_methods = [m.approach_name for m in methodologies if m.approach_type == "algorithm_or_model"]
        contributions = []
        if findings:
            contributions.append(findings[0].finding_statement[:220])
        if named_methods:
            contributions.append(f"Evaluated named methods: {', '.join(named_methods[:5])}.")
        if datasets:
            contributions.append(f"Benchmarked on dataset(s): {', '.join(d.dataset_name for d in datasets[:4])}.")
        if not contributions:
            contributions.append(f"Examined problem scope: {research_objective.problem_statement[:180]}")

        return StructuredEvidenceExtraction(
            paper_id=paper_id,
            source_scope=source_scope,
            research_objective=research_objective,
            methodologies=methodologies,
            datasets=datasets,
            evaluation_metrics=metrics,
            findings=findings,
            limitations=limitations,
            future_work=future_work,
            contributions=contributions,
            uncertainties=[],
            extraction_confidence=0.82 if source_scope == "full_text" else 0.65,
        )
