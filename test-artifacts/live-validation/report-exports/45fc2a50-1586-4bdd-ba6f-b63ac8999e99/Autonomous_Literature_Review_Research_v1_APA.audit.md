# Supplementary Evidence Audit & Reproducibility Manifest — Report v1

## 1. Reproducibility Manifest
```json
{
  "report_id": "45fc2a50-1586-4bdd-ba6f-b63ac8999e99",
  "report_version": 1,
  "research_request_id": "d2deeefa-417d-47c7-895f-ec5079683dbf",
  "snapshot_hash": "5e440a034c491d31d398b0441b16447e1ab7d1f7d847109aa167c2aaae945960",
  "generated_at_utc": "2026-12-25T18:38:55.927544+00:00",
  "upstream_versions": {
    "search_execution_ids": [
      "afd4e85c-8c95-43cb-a255-c04711f3c082"
    ],
    "latest_screening_run_id": "0e49ae15-099d-4091-a80a-5426c3d0c68b",
    "latest_graph_build_run_id": "9ee501aa-5a1d-4659-b716-a5bd20fd7a62",
    "latest_synthesis_run_id": "71c3964a-0651-4f94-94da-fc398bd29544",
    "synthesis_run_ids": [
      "71c3964a-0651-4f94-94da-fc398bd29544"
    ],
    "counterevidence_run_ids": [
      "477f2b9f-1bc3-40a0-822f-f531f0b5db16",
      "b8486819-b5c6-4598-bab7-2e93c89de2f2",
      "9f969854-27bf-4d59-a1d4-2c4e09f98fe6"
    ],
    "latest_coverage_assessment_id": "c08874c1-272f-46be-96b3-ae00362a832c",
    "canonical_gap_ids": [
      "4f630501-e1fa-4a44-8b52-8c46e27ae9e9",
      "7b5a5d1c-5133-435d-8704-c5b4b26ce0ed",
      "303d70c2-7997-4650-bac3-17f0d859599a"
    ]
  }
}
```

## 2. Canonical Population & Provider Logs
```json
{
  "initial_raw_retrieved": 14,
  "initial_duplicates_removed": 1,
  "initial_unique_papers": 13,
  "counterevidence_only_papers": 20,
  "total_db_paper_rows": 33,
  "screened_initial_papers": 13,
  "included_papers": 4,
  "excluded_papers": 3,
  "needs_review_papers": 6,
  "unscreened_initial_papers": 0,
  "in_timeframe_initial_papers": 13,
  "out_of_timeframe_initial_papers": 0,
  "in_timeframe_included_papers": 4,
  "initial_evidence": {
    "total": 13,
    "fulltext_parsed": 2,
    "fulltext_failed": 0,
    "abstract_only": 9,
    "metadata_only": 2,
    "structured_extracted": 10
  },
  "included_evidence": {
    "total": 4,
    "fulltext_parsed": 0,
    "fulltext_failed": 0,
    "abstract_only": 4,
    "metadata_only": 0,
    "structured_extracted": 4
  },
  "unique_evidence_passages": 63,
  "graph_nodes": 202,
  "graph_edges": 627,
  "total_gap_rows_in_db": 3,
  "canonical_gaps_count": 3,
  "duplicate_gaps_superseded": 0,
  "malformed_canonical_gaps_count": 0,
  "assessed_canonical_gaps": 3,
  "gap_classification_distribution": {
    "strong_research_opportunity": 0,
    "promising_requires_further_investigation": 3,
    "partially_addressed_research_gap": 0,
    "already_addressed_or_substantially_resolved": 0,
    "insufficiently_supported_research_gap": 0,
    "inconclusive_due_to_insufficient_coverage": 0
  },
  "claims_assessed_total": 12,
  "claims_total": 12,
  "claim_outcomes": {
    "supported": 0,
    "partially_supported": 12,
    "qualified": 0,
    "contradicted": 0,
    "conflicting_evidence": 0,
    "insufficient_evidence": 0
  },
  "ce_queries_total": 27,
  "ce_queries_success": 4,
  "ce_queries_failed": 20,
  "ce_queries_pending": 0,
  "ce_relevance_counts": {
    "direct_counterevidence": 0,
    "partial_counterevidence": 0,
    "related_evidence": 1,
    "not_relevant": 19,
    "insufficient_information": 0
  }
}
```

## 3. Screening Decisions Log (13 Initial Corpus Papers)
- **[included]** (2026) Artificial intelligence and research integrity in reproductive medicine: reproducibility, transparency, accountability, and responsible translation — Satisfies topic relevance (50% concept overlap), aligns with research objective and timeframe.
- **[included]** (2026) Artificial Intelligence in Finance: A Systematic Review of Applications, Challenges, and Future Research Directions (2010–2025) — Satisfies topic relevance (50% concept overlap), aligns with research objective and timeframe.
- **[needs_human_review]** (2025) Interpretable Machine Learning in Physics: A Review — Partial concept overlap detected. Abstract requires human review to confirm thematic alignment.
- **[excluded]** (2025) Imputation Uncertainty in Interpretable Machine Learning Methods — Insufficient thematic relevance: paper content exhibits less than 20% vocabulary overlap with research topic.
- **[included]** (2025) Explainable AI for Pancreatic Cancer Prediction and Survival Prognosis: An Interpretable Deep Learning and Machine Learning Approach — Satisfies topic relevance (75% concept overlap), aligns with research objective and timeframe.
- **[included]** (2025) Explainable AI in Healthcare: Enhancing Trust through Interpretable Machine Learning Models — Satisfies topic relevance (50% concept overlap), aligns with research objective and timeframe.
- **[needs_human_review]** (2024) Comprehensible Artificial Intelligence on Knowledge Graphs: A survey — Partial concept overlap detected. Abstract requires human review to confirm thematic alignment.
- **[needs_human_review]** (2024) Cracking the Chronic Pain code: A scoping review of Artificial Intelligence in Chronic Pain research — Partial concept overlap detected. Abstract requires human review to confirm thematic alignment.
- **[excluded]** (2023) Federated Learning and Explainable AI in Healthcare — Publication type 'book-chapter' does not match requested publication types: journal, conference, review, preprint.
- **[excluded]** (2023) Interpretable Machine Learning in Athletics for Injury Risk Prediction — Publication type 'book-chapter' does not match requested publication types: journal, conference, review, preprint.
- **[needs_human_review]** (2021) Levels of explainable artificial intelligence for human-aligned conversational explanations — Partial concept overlap detected. Abstract requires human review to confirm thematic alignment.
- **[needs_human_review]** (2021) Explainability Is in the Mind of the Beholder: Establishing the Foundations of Explainable Artificial Intelligence — Partial concept overlap detected. Abstract requires human review to confirm thematic alignment.
- **[needs_human_review]** (2020) Causality Learning: A New Perspective for Interpretable Machine Learning — Partial concept overlap detected. Abstract requires human review to confirm thematic alignment.

## 4. Counterevidence Audit Log (20 Assessed Records)
- **[not_relevant]** Assaying Out-Of-Distribution Generalization in Transfer Learning (`doi_14c37c4206eedcbaf79dff50`) — Publication 'Assaying Out-Of-Distribution Generalization in Transfer Learning' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** Towards Out-Of-Distribution Generalization: A Survey (`doi_080cea13f2166d2c0804c79b`) — Publication 'Towards Out-Of-Distribution Generalization: A Survey' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** Domain Generalization: A Survey (`doi_3e62180f52f5834a6c29554f`) — Publication 'Domain Generalization: A Survey' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** Uncertainty Modeling for Out-of-Distribution Generalization (`doi_6ffa869b9e142712d14b6015`) — Publication 'Uncertainty Modeling for Out-of-Distribution Generalization' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** Generalizing to Unseen Domains: A Survey on Domain Generalization (`doi_8cb70e3dc81602ac1293be0b`) — Publication 'Generalizing to Unseen Domains: A Survey on Domain Generalization' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** Quantitative measures used in empirical evaluations of mental health policy implementation: A systematic review (`doi_9e08441681fdf36a655edcd8`) — Publication 'Quantitative measures used in empirical evaluations of mental health policy implementation: A systematic review' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** Implementation of Machine Learning Applications in Health Care Organizations: Systematic Review of Empirical Studies (`doi_5b3385e0f5cd5d82c8bb00e9`) — Publication 'Implementation of Machine Learning Applications in Health Care Organizations: Systematic Review of Empirical Studies' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** Empirical Study of Robotic Process Automation: Implementation and Evaluation (`doi_69b77dd026a022829ff9da35`) — Publication 'Empirical Study of Robotic Process Automation: Implementation and Evaluation' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** Can Large Language Models Provide Useful Feedback on Research Papers? A Large-Scale Empirical Analysis (`doi_d82756cdb33c62dc9be5489d`) — Publication 'Can Large Language Models Provide Useful Feedback on Research Papers? A Large-Scale Empirical Analysis' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** Four Papers in Empirical Economics (`doi_cf6ff1de6dc18d8acb98e5e9`) — Publication 'Four Papers in Empirical Economics' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[related_evidence]** Adaptive Meta-Domain Transfer Learning (AMDTL): A Novel Approach for Knowledge Transfer in AI (`doi_a574105b4fd72534657b66d7`) — Publication 'Adaptive Meta-Domain Transfer Learning (AMDTL): A Novel Approach for Knowledge Transfer in AI' shares domain vocabulary with 'Out-of-Distribution Generalization & Domain Transfer Gap', but does not directly resolve the claimed gap within the target scope.
- **[not_relevant]** On the Importance of Attention and Augmentations for Hypothesis Transfer in Domain Adaptation and Generalization (`doi_a871205d7f78596ded9d3f30`) — Publication 'On the Importance of Attention and Augmentations for Hypothesis Transfer in Domain Adaptation and Generalization' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** Reinforced Multi-Source Transformer-LSTM Domain Alignment Framework for Cross-Session EEG Emotion Generalization (`doi_07ab6e1d766b2ec4577aaab8`) — Publication 'Reinforced Multi-Source Transformer-LSTM Domain Alignment Framework for Cross-Session EEG Emotion Generalization' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** Learning to Select Source Domains: Proxy-Rewarded Policy Optimization for Molecular OOD Generalization (`paper_eb570c531ee9c8d7c7b3923d`) — Publication 'Learning to Select Source Domains: Proxy-Rewarded Policy Optimization for Molecular OOD Generalization' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** On the Mechanisms of Adversarial Data Augmentation for Robust and Adaptive Transfer Learning (`doi_bd05fdc9d377f3785848f7c7`) — Publication 'On the Mechanisms of Adversarial Data Augmentation for Robust and Adaptive Transfer Learning' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** Deep Transfer Learning in Diagnosing Leukemia in Blood Cells (`doi_82dfda0ad6e8ed873a6efe5a`) — Publication 'Deep Transfer Learning in Diagnosing Leukemia in Blood Cells' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** Transfer Learning in Breast Cancer Diagnoses via Ultrasound Imaging (`doi_026f54fd51061910201f9531`) — Publication 'Transfer Learning in Breast Cancer Diagnoses via Ultrasound Imaging' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** An accurate and transferable machine learning potential for carbon (`doi_a27fea7c95608d7a5d43f7e3`) — Publication 'An accurate and transferable machine learning potential for carbon' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** An Intelligent Attention-Based Transfer Learning Model for Accurate Differentiation of Bone Marrow Stains to Diagnose Hematological Disorder (`doi_cbb5619a6da8eecbfa708c87`) — Publication 'An Intelligent Attention-Based Transfer Learning Model for Accurate Differentiation of Bone Marrow Stains to Diagnose Hematological Disorder' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.
- **[not_relevant]** Employing deep learning and transfer learning for accurate brain tumor detection (`doi_e2c62e6b1db3fd7ab6a2f975`) — Publication 'Employing deep learning and transfer learning for accurate brain tumor detection' does not meaningfully intersect with the scientific domain or problem in 'Out-of-Distribution Generalization & Domain Transfer Gap'.

## 5. Claim Verification Ledger (12 Canonical Claims)
- **[partially_supported | weak]** Within Artificial Intelligence, published evaluations have not resolved 'Out-of-Distribution Generalization & Domain Transfer Gap' under the constraints identified in Subset of 4 analyzed studies.
- **[partially_supported | weak]** Within Artificial Intelligence, published evaluations have not resolved 'Underexplored Evaluation of DenseNet on Unspecified Dataset Benchmark' under the constraints identified in Subset of 4 analyzed studies.
- **[partially_supported | weak]** Within Artificial Intelligence, published evaluations have not resolved 'Future Research Gap: This review examines the evolving role of AI in finance by' under the constraints identified in Subset of 4 analyzed studies.
- **[partially_supported | weak]** Targeted empirical protocols addressing 'Out-of-Distribution Generalization & Domain Transfer Gap' in Artificial Intelligence remain insufficiently benchmarked.
- **[partially_supported | weak]** Targeted empirical protocols addressing 'Underexplored Evaluation of DenseNet on Unspecified Dataset Benchmark' in Artificial Intelligence remain insufficiently benchmarked.
- **[partially_supported | moderate]** Targeted empirical protocols addressing 'Future Research Gap: This review examines the evolving role of AI in finance by' in Artificial Intelligence remain insufficiently benchmarked.
- **[partially_supported | moderate]** Practical implementations and real-world evaluations of Out-of-Distribution Generalization & Domain Transfer Gap remain limited.
- **[partially_supported | weak]** Standardized public benchmark datasets and open evaluations for Underexplored Evaluation of DenseNet on Unspecified Dataset Benchmark are missing or inadequate.
- **[partially_supported | moderate]** Practical implementations and real-world evaluations of Future Research Gap: This review examines the evolving role of AI in finance by remain limited.
- **[partially_supported | weak]** The assumption that 'Authors accurately diagnosed transfer limitations in their experimental evaluations.' holds true across broader scientific literature.
- **[partially_supported | weak]** The assumption that 'Unspecified Dataset is compatible with the input modalities expected by DenseNet.' holds true across broader scientific literature.
- **[partially_supported | weak]** The assumption that 'The proposed future direction has not yet been fully resolved in recent external literature.' holds true across broader scientific literature.
