# Track L10 — Phase 9 Experimental & Comparative Evaluation Readiness Report

**Track ID:** `L10`  
**Status:** `PASSED_READ_ONLY`  
**Source Revision:** `20d3973eec3805172c118f06a98e218d6a7008bd`  
**Evidence Sources:**
- [`dataset_service.py`](../../backend/app/services/evaluation/dataset_service.py)
- [`metrics_service.py`](../../backend/app/services/evaluation/metrics_service.py)

---

## 1. Benchmark Suite & Leakage Isolation Architecture (Read-Only Inspection)

Inspected `_build_default_benchmarks()` and `BenchmarkDatasetService` without running large benchmarks or mutating historical experimental records:
- **4 Frozen Curated Domain Suites (`version="v1.0-frozen"`, `dataset_source="curated_evaluation_corpus"`):**
  1. `ds-cs-ai-graphs` — CS/AI: Evidence-Graph Claim Verification & Hallucination Control (`5` papers)
  2. `ds-health-clinical-nlp` — Healthcare Informatics: Federated Clinical Trial Evidence Synthesis (`3` papers)
  3. `ds-climate-remote-sensing` — Climate: Multi-Spectral Flood Extent Detection Under Cloud Cover (`1` paper)
  4. `ds-se-program-repair` — Software Engineering: Concurrency Bug Localization & Patch Verification (`4` papers)
- **Leakage Boundary:** Expert ground-truth labels (`relevant`/`irrelevant`, gap annotations) reside strictly inside `BenchmarkAnnotation` rows (`annotator_id="curated_expert_ref"`) and are explicitly isolated from runtime pipeline inputs. Each dataset cleanly discloses `known_limitations` (curated fixtures rather than blind external corpora).

---

## 2. Primary Hypothesis Metric Verification (`MetricsService.false_gap_rate`)

Verified the exact implementation in `backend/app/services/evaluation/metrics_service.py`:
- **`positive_labels`:** `{"strong_research_opportunity", "promising_requires_further_investigation"}`
- **Denominator (`non_gaps`):** Cases where expert annotation `expected_is_gap == False` (i.e., already-addressed, insufficiently supported, or inconclusive candidate gaps).
- **Numerator (`false_positives`):** Non-gap cases predicted inside `positive_labels`.
- **Formula:** `round(fps / len(non_gaps), 4)` (or `None` when `non_gaps` is empty — preventing division-by-zero distortion).
- **Connection to Stage C Live Run:** Notice that in Stage C (`LIVE-DEF-01`), because an off-domain Finance paper (`Artificial Intelligence in Finance`) entered as an included study and generated a noisy `promising_requires_further_investigation` gap, tightening Phase 2/4 domain filtering and `"Unspecified Dataset"` suppression directly matters for keeping real-world false research-gap rates low!

---

## 3. Clear Epistemic Boundary

- **Verified:** Evaluation datasets, leakage isolation, metric registry, and `false_gap_rate` math are operationally intact and isolated.
- **Not Yet Established:** Because `0` live Groq benchmark experiments or large comparative studies were authorized in Stage B+C (`Mandatory Instruction #21`), this validation establishes **live operational readiness**, NOT statistical validation of the central research hypothesis.
