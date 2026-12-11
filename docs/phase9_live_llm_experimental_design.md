# Phase 9 Live LLM Experimental Design & Methodology

## 1. Research Objective & Fair Controls
Evaluates whether the MCP-based multi-agent verification framework (`full_framework`) reduces False Research-Gap Rate and improves evidence grounding compared with real LLMs under controlled **fixed-corpus evaluation** (`evaluation_mode="fixed_corpus"`).

## 2. Live Baselines
* **Baseline E (`live_llm_single_pass`):** Single-pass academic evaluation over shared corpus JSON returning canonical 6-way classification, confidence, citations, supporting/counterevidence items, and concise justification.
* **Baseline F (`live_llm_structured`):** Single-request structured prompt instructing the model to perform an 8-point audit (supporting evidence, corpus counterevidence, direct vs. partial CE distinction, methodological/contextual differences, addressed vs. unresolved components, coverage limits, overclaim avoidance, final JSON verdict).

## 3. Ground-Truth Isolation & Context Window Fairness
* `BenchmarkInputBuilder` (`backend/app/services/evaluation/benchmark_input_builder.py`) strips all forbidden keys (`expected_classification`, `expected_is_gap`, `expected_rank`, `ce_mode`, `ce_paper_refs`, `claim_outcomes`, `BenchmarkAnnotation`) before prompt construction.
* Corpus passages are deduplicated and deterministically hashed (`input_corpus_hash`). If corpus tokens exceed `LLM_MAX_INPUT_TOKENS_PER_REQUEST`, label-blind trimming preserves supporting papers first, sets `context_limited=True`, and records omitted paper IDs.
* Prompt templates include untrusted-corpus XML isolation (`<UNTRUSTED_CORPUS_JSON>`) and SHA-256 prompt versioning (`prompt_version`, `prompt_hash`).

## 4. Independent Evaluation Metrics & Statistical Safeguards
* **Classification:** Gap Accuracy (valid completed & overall planned accuracy), Macro-F1, **False Research-Gap Rate (FGR)**, **Genuine Gap Recall & Precision**, Abstention Rate, Classification Consistency across repetitions.
* **Evidence Validation (`validate_prediction_evidence`):** Distinguishes (1) **Citation Validity** (paper ID exists in corpus), (2) **Passage Validity** (verbatim normalized match inside attributed `paper_id`, catching wrong-paper attributions and fabricated quotes), and (3) **Semantic Correctness** (`unverified` unless annotated ground-truth relations exist—never evaluated using the framework's Phase 6 verifier alone).
* **Counterevidence:** `counterevidence_recall` and `counterevidence_precision` matched on `gap:paper_id` pairs (never boolean-only).
* **Statistical Rules:** Repeated predictions on identical candidate gaps are **not** treated as independent samples; small-sample limitations ($N=8$ on the pilot benchmark) are explicitly disclosed alongside `low_power_warning`, and `temperature=0.0` is documented as non-deterministic on hosted APIs.
