# Benchmark Dataset Structure & Reference Schema

Implemented via [`BenchmarkDataset`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/models/evaluation.py#L25) and [`BenchmarkAnnotation`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/models/evaluation.py#L58).

## Fields Maintained
- **Dataset Header**: `id`, `name`, `domain`, `version`, `dataset_source`, `is_frozen`, `research_topic`, `research_objective`, `research_questions`, `inclusion_criteria`, `known_limitations`, optional `source_request_id`.
- **Corpus Payload (`corpus_payload`)**: `databases`, `years`, `pub_types`, `fulltext_ok`, `coverage_mode`, normalized `papers[]` (`ref`, `title`, `year`, `venue`, `pub_type`, `doi`, `relevant`, `ft`, `methods`, `datasets`, `metrics`), and `gaps[]` (`ref`, `title`, `category`, `supporting_refs`, `ce_mode`, `ce_paper_refs`, `claim_outcomes`).
- **Separate Ground-Truth Rows (`benchmark_annotations`)**: `target_entity_type` (`paper`, `counterevidence`, `claim`, `gap`, `ranking`), `target_ref`, `expected_label`, `expected_metadata`, `annotator_id`, `annotator_type`, `agreement_group`.
