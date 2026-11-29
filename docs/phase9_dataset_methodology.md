# Phase 9 Dataset Methodology & Leakage Control

Implemented in [`dataset_service.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/evaluation/dataset_service.py).

## 1. Curated Multi-Domain Benchmark Suite (`4` Frozen Datasets)
Because live `literature_review.db` contains only narrow `Computer Science` misinformation drafts (`16` requests, `5` PDFs) without reference labels, Phase 9 builds a leakage-protected, explicitly labeled 4-domain evaluation suite (`dataset_source="curated_evaluation_corpus"`):
1. **`ds-cs-ai-graphs`**: Computer Science / AI (`5` papers, `3` gaps: Strong, Already Addressed, Partially Addressed).
2. **`ds-health-clinical-nlp`**: Healthcare Informatics (`3` papers, `2` gaps under partial full-text restriction).
3. **`ds-climate-remote-sensing`**: Climate & Earth Sciences (`1` preprint arXiv paper testing low-coverage inconclusive gates).
4. **`ds-se-program-repair`**: Software Engineering (`4` papers, `2` gaps spanning weak-memory evaluation vs solved null-pointer repair).

## 2. Leakage Prevention & Ground-Truth Isolation
- Reference labels live strictly inside `benchmark_annotations` (`target_entity_type`, `expected_label`, `expected_metadata`) and are **never** passed into pipeline inputs (`_materialize_corpus` seeds only papers, screening/extractions, and candidate gaps).
- Frozen datasets mark `is_frozen=True` with explicit `version="v1.0-frozen"`.
- Live project snapshots (`snapshot_existing_request`) are persisted separately with `dataset_source="project_snapshot"` and explicit disclosures requiring human ground-truth labels.
