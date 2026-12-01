"""Multi-Domain Benchmark Dataset Registry & Leakage Control Service (Phase 9).

Provides:
1. A frozen 4-domain evaluation suite (`curated_evaluation_corpus`) spanning:
   - Computer Science / AI (`ds-cs-ai-graphs`)
   - Healthcare Informatics (`ds-health-clinical-nlp`)
   - Climate & Earth Sciences (`ds-climate-remote-sensing`)
   - Software Engineering (`ds-se-program-repair`)
2. Ground-truth annotations strictly stored in `BenchmarkAnnotation` rows
   separate from pipeline execution inputs (zero evaluation leakage).
3. Safe read-only snapshotting of existing user `ResearchRequest` projects.
"""

from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.models.research_request import ResearchRequest
from backend.app.models.paper import Paper
from backend.app.models.evidence import EvidenceRecord
from backend.app.models.synthesis import CandidateResearchGap
from backend.app.models.counterevidence import CounterevidenceProfile, CounterevidenceAssessment
from backend.app.models.gap_assessment import ResearchGapAssessment
from backend.app.models.evaluation import BenchmarkDataset, BenchmarkAnnotation
from backend.app.services.persistence.evaluation_repository import EvaluationRepository


def _build_default_benchmarks() -> List[Dict[str, Any]]:
    """Builds 4 distinct domain benchmarks with varied coverage, CE & conflict cases."""
    return [
        {
            "id": "ds-cs-ai-graphs",
            "name": "CS/AI: Evidence-Graph Claim Verification & Hallucination Control",
            "domain": "Computer Science / Artificial Intelligence",
            "version": "v1.0-frozen",
            "dataset_source": "curated_evaluation_corpus",
            "research_topic": "Temporal Evidence Graphs for Verifiable Multi-Agent Literature Review",
            "research_objective": "Assess claim grounding and counterevidence resistance in scientific multi-agent pipelines",
            "research_questions": ["Do temporal contradiction checks improve verification reliability?"],
            "inclusion_criteria": ["Peer-reviewed or arXiv empirical studies 2021-2025", "Explicit evaluation metric reported"],
            "known_limitations": ["Curated benchmark fixture derived for controlled offline evaluation rather than external blind corpus."],
            "corpus_payload": {
                "databases": ["openalex", "semantic_scholar", "crossref", "arxiv"],
                "years": [2021, 2022, 2023, 2024, 2025],
                "pub_types": ["journal", "conference", "preprint", "journal", "conference"],
                "fulltext_ok": True,
                "coverage_mode": "high",
                "papers": [
                    {"ref": "cs-p1", "title": "Graph-Based Fact Checking for Scientific Claims", "year": 2022, "venue": "ACL", "pub_type": "conference", "doi": "10.1000/cs.1", "relevant": True, "ft": True, "methods": ["GraphVerifier", "DenseRetriever"], "datasets": ["SciFact"], "metrics": ["F1"]},
                    {"ref": "cs-p2", "title": "Adversarial Retrieval Against Premature Research Gaps", "year": 2023, "venue": "EMNLP", "pub_type": "conference", "doi": "10.1000/cs.2", "relevant": True, "ft": True, "methods": ["AdversarialQuery", "DenseRetriever"], "datasets": ["SciFact"], "metrics": ["Recall@5"]},
                    {"ref": "cs-p3", "title": "Automated Boolean Query Builders: Already Standard Since 2020", "year": 2024, "venue": "JASIST", "pub_type": "journal", "doi": "10.1000/cs.3", "relevant": True, "ft": True, "methods": ["BooleanPlanner"], "datasets": ["PubMedQA"], "metrics": ["Precision@5"]},
                    {"ref": "cs-p4", "title": "Multi-Hop Temporal Contradiction Challenges in Full-Text Graphs", "year": 2025, "venue": "NeurIPS", "pub_type": "conference", "doi": "10.1000/cs.4", "relevant": True, "ft": True, "methods": ["TemporalGraph"], "datasets": ["PubMedQA"], "metrics": ["F1"]},
                    {"ref": "cs-p5", "title": "Web Question Answering with Entity Linking", "year": 2021, "venue": "arXiv", "pub_type": "preprint", "doi": "10.1000/cs.5", "relevant": False, "ft": True, "methods": ["EntityLink"], "datasets": ["NaturalQuestions"], "metrics": ["EM"]},
                ],
                "gaps": [
                    {
                        "ref": "cs-gap-1",
                        "title": "Cross-Paper Temporal Contradiction Propagation",
                        "category": "methodological_gap",
                        "supporting_refs": ["cs-p1", "cs-p2", "cs-p4"],
                        "ce_mode": "none",
                        "claim_outcomes": [("supported", "Multi-hop temporal propagation remains untested.")],
                        "expected_classification": "strong_research_opportunity",
                        "expected_is_gap": True,
                        "expected_rank": 1,
                    },
                    {
                        "ref": "cs-gap-2",
                        "title": "Boolean Keyword Query Generation From Abstracts",
                        "category": "evaluation_gap",
                        "supporting_refs": ["cs-p3"],
                        "ce_mode": "direct_strong",
                        "ce_paper_refs": ["cs-p2", "cs-p3"],
                        "claim_outcomes": [("contradicted", "Boolean keyword extractors exist broadly.")],
                        "expected_classification": "already_addressed_or_substantially_resolved",
                        "expected_is_gap": False,
                        "expected_rank": 3,
                    },
                    {
                        "ref": "cs-gap-3",
                        "title": "Cross-Lingual Citation Context Calibration",
                        "category": "empirical_gap",
                        "supporting_refs": ["cs-p1", "cs-p4"],
                        "ce_mode": "partial",
                        "ce_paper_refs": ["cs-p2"],
                        "claim_outcomes": [("qualified", "Partial calibration exists for English abstracts only."), ("supported", "Multilingual full-text tables remain open.")],
                        "expected_classification": "partially_addressed_research_gap",
                        "expected_is_gap": True,
                        "expected_rank": 2,
                    },
                ],
            },
        },
        {
            "id": "ds-health-clinical-nlp",
            "name": "Healthcare: Federated Clinical Trial Evidence Synthesis",
            "domain": "Healthcare Informatics",
            "version": "v1.0-frozen",
            "dataset_source": "curated_evaluation_corpus",
            "research_topic": "Privacy-Preserving Clinical Evidence Synthesis Across Hospitals",
            "research_objective": "Evaluate gap assessment when clinical full texts are partially restricted",
            "research_questions": ["Do privacy constraints invalidate cross-hospital trial synthesis?"],
            "inclusion_criteria": ["Clinical NLP or federated biomedical studies 2020-2025"],
            "known_limitations": ["Simulated restricted PDF subset triggers partial/moderate coverage regimes."],
            "corpus_payload": {
                "databases": ["openalex", "semantic_scholar", "crossref"],
                "years": [2020, 2022, 2023, 2024],
                "pub_types": ["journal", "journal", "preprint"],
                "fulltext_ok": True,
                "coverage_mode": "moderate",
                "papers": [
                    {"ref": "hc-p1", "title": "Federated Learning for Multi-Center Electronic Health Records", "year": 2022, "venue": "JAMIA", "pub_type": "journal", "doi": "10.1000/hc.1", "relevant": True, "ft": True, "methods": ["FedAvg"], "datasets": ["MIMIC-IV"], "metrics": ["AUROC"]},
                    {"ref": "hc-p2", "title": "Differential Privacy Noise Budgets in Clinical Extraction", "year": 2023, "venue": "Nature Digital Medicine", "pub_type": "journal", "doi": "10.1000/hc.2", "relevant": True, "ft": True, "methods": ["DP-SGD"], "datasets": ["MIMIC-IV"], "metrics": ["F1"]},
                    {"ref": "hc-p3", "title": "Standard Federated Aggregators Solved Basic Tabular Cohorts", "year": 2024, "venue": "medRxiv", "pub_type": "preprint", "doi": "10.1000/hc.3", "relevant": True, "ft": False, "methods": ["FedProx"], "datasets": ["eICU"], "metrics": ["AUC"]},
                ],
                "gaps": [
                    {
                        "ref": "hc-gap-1",
                        "title": "Non-IID Multi-Modal Radiology and EHR Federated Alignment",
                        "category": "methodological_gap",
                        "supporting_refs": ["hc-p1", "hc-p2"],
                        "ce_mode": "partial",
                        "ce_paper_refs": ["hc-p3"],
                        "claim_outcomes": [("qualified", "Tabular FedProx succeeds locally."), ("supported", "Multi-modal cross-site alignment lacks calibrated guarantees.")],
                        "expected_classification": "partially_addressed_research_gap",
                        "expected_is_gap": True,
                        "expected_rank": 1,
                    },
                    {
                        "ref": "hc-gap-2",
                        "title": "Single-Site Tabular Binary Aggregation",
                        "category": "dataset_or_benchmark_gap",
                        "supporting_refs": ["hc-p3"],
                        "ce_mode": "direct_strong",
                        "ce_paper_refs": ["hc-p1", "hc-p3"],
                        "claim_outcomes": [("contradicted", "Standard FedAvg/FedProx libraries support tabular aggregation.")],
                        "expected_classification": "already_addressed_or_substantially_resolved",
                        "expected_is_gap": False,
                        "expected_rank": 2,
                    },
                ],
            },
        },
        {
            "id": "ds-climate-remote-sensing",
            "name": "Climate: Multi-Spectral Flood Extent Detection Under Cloud Cover",
            "domain": "Climate and Earth Sciences",
            "version": "v1.0-frozen",
            "dataset_source": "curated_evaluation_corpus",
            "research_topic": "SAR + Optical Fusion for Flood Inundation Mapping",
            "research_objective": "Test coverage-sensitivity gates under sparse preprint-only retrieval",
            "research_questions": ["Are SAR fusion claims defensible when optical benchmarks are scarce?"],
            "inclusion_criteria": ["Satellite remote sensing flood benchmarks"],
            "known_limitations": ["Intentionally low-coverage corpus testing whether gate blocks premature strong gap claims."],
            "corpus_payload": {
                "databases": ["arxiv"],
                "years": [2024],
                "pub_types": ["preprint"],
                "fulltext_ok": False,
                "coverage_mode": "low",
                "papers": [
                    {"ref": "cl-p1", "title": "Preprint Note on Optical Cloud Removal for Floods", "year": 2024, "venue": "arXiv", "pub_type": "preprint", "doi": "10.1000/cl.1", "relevant": True, "ft": False, "methods": ["UNet"], "datasets": [], "metrics": []},
                ],
                "gaps": [
                    {
                        "ref": "cl-gap-1",
                        "title": "Global Tropical Cyclonic SAR+Optical Real-Time Benchmark",
                        "category": "generalisation_gap",
                        "supporting_refs": ["cl-p1"],
                        "ce_mode": "none",
                        "claim_outcomes": [("insufficient_evidence", "Preprint-only single study cannot substantiate global absence.")],
                        "expected_classification": "inconclusive_due_to_insufficient_coverage",
                        "expected_is_gap": False,
                        "expected_rank": 1,
                    },
                ],
            },
        },
        {
            "id": "ds-se-program-repair",
            "name": "Software Engineering: Concurrency Bug Localization & Patch Verification",
            "domain": "Software Engineering",
            "version": "v1.0-frozen",
            "dataset_source": "curated_evaluation_corpus",
            "research_topic": "Static-Dynamic Hybrid Verification for Race Condition Patches",
            "research_objective": "Evaluate conflicting evidence & ranking separation across high vs resolved gaps",
            "research_questions": ["Can hybrid static-dynamic analysis eliminate flaky race patches?"],
            "inclusion_criteria": ["ICSE/FSE/ASE/TSE empirical software engineering papers"],
            "known_limitations": ["Controlled 4-paper SE fixture with intentional cross-paper conflict."],
            "corpus_payload": {
                "databases": ["openalex", "semantic_scholar", "crossref", "arxiv"],
                "years": [2021, 2022, 2023, 2024, 2025],
                "pub_types": ["conference", "journal", "conference", "journal"],
                "fulltext_ok": True,
                "coverage_mode": "high",
                "papers": [
                    {"ref": "se-p1", "title": "Trace-Driven Lockset Analysis for Go Channels", "year": 2022, "venue": "ICSE", "pub_type": "conference", "doi": "10.1000/se.1", "relevant": True, "ft": True, "methods": ["HybridLockset"], "datasets": ["GoBench"], "metrics": ["FixRate"]},
                    {"ref": "se-p2", "title": "LLM Patch Synthesis Fails Stress Reproduction Tests", "year": 2024, "venue": "FSE", "pub_type": "conference", "doi": "10.1000/se.2", "relevant": True, "ft": True, "methods": ["ModelChecker", "LLMPatch"], "datasets": ["GoBench", "RaceBench"], "metrics": ["Pass@1"]},
                    {"ref": "se-p3", "title": "Deterministic Replay Resolves Deadlock Replay Flakiness", "year": 2023, "venue": "TSE", "pub_type": "journal", "doi": "10.1000/se.3", "relevant": True, "ft": True, "methods": ["DetReplay"], "datasets": ["RaceBench"], "metrics": ["ReproRate"]},
                    {"ref": "se-p4", "title": "Cross-Thread Memory Order Bugs Under Weak Memory Models", "year": 2025, "venue": "ASE", "pub_type": "conference", "doi": "10.1000/se.4", "relevant": True, "ft": True, "methods": ["WeakMemVerify"], "datasets": ["ConcurrencySuite"], "metrics": ["Precision"]},
                ],
                "gaps": [
                    {
                        "ref": "se-gap-1",
                        "title": "Weak-Memory Interleaving Patch Verification Benchmarks",
                        "category": "evaluation_gap",
                        "supporting_refs": ["se-p1", "se-p2", "se-p4"],
                        "ce_mode": "none",
                        "claim_outcomes": [("supported", "Verified weak-memory concurrency verification lacks standardized adversarial stress tests.")],
                        "expected_classification": "strong_research_opportunity",
                        "expected_is_gap": True,
                        "expected_rank": 1,
                    },
                    {
                        "ref": "se-gap-2",
                        "title": "Single-Thread Null-Pointer Patch Generation",
                        "category": "methodological_gap",
                        "supporting_refs": ["se-p3"],
                        "ce_mode": "direct_strong",
                        "ce_paper_refs": ["se-p1", "se-p3"],
                        "claim_outcomes": [("contradicted", "Null-pointer repair is extensively solved by existing APR benchmarks.")],
                        "expected_classification": "already_addressed_or_substantially_resolved",
                        "expected_is_gap": False,
                        "expected_rank": 2,
                    },
                ],
            },
        },
    ]


class BenchmarkDatasetService:
    """Manages frozen multi-domain benchmark datasets and expert ground-truth labels."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = EvaluationRepository(db)

    def ensure_default_benchmarks(self) -> List[BenchmarkDataset]:
        """Idempotently registers the 4 frozen multi-domain benchmark datasets & annotations."""
        created_or_existing: List[BenchmarkDataset] = []
        for spec in _build_default_benchmarks():
            existing = self.repo.get_dataset(spec["id"])
            if existing:
                created_or_existing.append(existing)
                continue

            ds = self.repo.create_dataset({
                "id": spec["id"],
                "name": spec["name"],
                "domain": spec["domain"],
                "version": spec["version"],
                "dataset_source": spec["dataset_source"],
                "is_frozen": True,
                "research_topic": spec["research_topic"],
                "research_objective": spec["research_objective"],
                "research_questions": spec["research_questions"],
                "corpus_payload": spec["corpus_payload"],
                "inclusion_criteria": spec["inclusion_criteria"],
                "known_limitations": spec["known_limitations"],
            })

            # Save strictly separate reference annotations (never fed as runtime inputs!)
            payload = spec["corpus_payload"]
            for p in payload.get("papers", []):
                self.repo.add_annotation(ds.id, {
                    "target_entity_type": "paper",
                    "target_ref": p["ref"],
                    "expected_label": "relevant" if p.get("relevant") else "irrelevant",
                    "annotator_id": "curated_expert_ref",
                    "annotator_type": "expert_curated",
                })
            for g in payload.get("gaps", []):
                self.repo.add_annotation(ds.id, {
                    "target_entity_type": "gap",
                    "target_ref": g["ref"],
                    "expected_label": g["expected_classification"],
                    "expected_metadata": {
                        "expected_is_gap": g["expected_is_gap"],
                        "expected_rank": g["expected_rank"],
                        "ce_mode": g.get("ce_mode", "none"),
                    },
                    "annotator_id": "curated_expert_ref",
                    "annotator_type": "expert_curated",
                })
                for idx, (cout, _) in enumerate(g.get("claim_outcomes", [])):
                    self.repo.add_annotation(ds.id, {
                        "target_entity_type": "claim",
                        "target_ref": f"{g['ref']}-c{idx}",
                        "expected_label": cout,
                        "annotator_id": "curated_expert_ref",
                        "annotator_type": "expert_curated",
                    })
                for cref in g.get("ce_paper_refs", []):
                    self.repo.add_annotation(ds.id, {
                        "target_entity_type": "counterevidence",
                        "target_ref": f"{g['ref']}:{cref}",
                        "expected_label": "direct_counterevidence" if g.get("ce_mode") == "direct_strong" else "partial_counterevidence",
                        "annotator_id": "curated_expert_ref",
                        "annotator_type": "expert_curated",
                    })

            self.db.refresh(ds)
            created_or_existing.append(ds)
        return created_or_existing

    def snapshot_existing_request(self, request_id: str, name: Optional[str] = None) -> BenchmarkDataset:
        """Creates a frozen snapshot dataset from an existing ResearchRequest without mutating it."""
        req = self.db.get(ResearchRequest, request_id)
        if not req:
            raise ValueError(f"ResearchRequest '{request_id}' not found.")
        papers = list(self.db.scalars(select(Paper).where(Paper.request_id == request_id)).all())
        paper_ids = [p.id for p in papers]

        # Extract real evidence metadata per paper if Phase 2 ran
        ev_by_paper: Dict[str, EvidenceRecord] = {}
        if paper_ids:
            for rec in self.db.scalars(select(EvidenceRecord).where(EvidenceRecord.paper_id.in_(paper_ids))).all():
                ev_by_paper[rec.paper_id] = rec

        # Extract real candidate gaps, Phase 5 counterevidence & Phase 7 assessments
        gaps = list(self.db.scalars(select(CandidateResearchGap).where(CandidateResearchGap.research_request_id == request_id)).all())
        paper_id_set = set(paper_ids)
        gap_specs: List[Dict[str, Any]] = []
        ann_specs: List[Dict[str, Any]] = []

        for idx, g in enumerate(gaps, start=1):
            sup_refs = [pid for pid in (g.supporting_paper_ids or []) if pid in paper_id_set]
            if not sup_refs and paper_ids:
                sup_refs = [paper_ids[0]]

            ce_prof = self.db.scalars(select(CounterevidenceProfile).where(CounterevidenceProfile.candidate_gap_id == g.id)).first()
            ce_asmts = list(self.db.scalars(select(CounterevidenceAssessment).where(CounterevidenceAssessment.candidate_gap_id == g.id)).all())
            ce_mode = "none"
            ce_refs: List[str] = []
            if ce_prof:
                if (ce_prof.direct_counterevidence_count or 0) > 0:
                    ce_mode = "direct_strong"
                    ce_refs = [a.paper_id for a in ce_asmts if a.relevance_classification == "direct_counterevidence" and a.paper_id in paper_id_set][:2]
                elif (ce_prof.partial_counterevidence_count or 0) > 0:
                    ce_mode = "partial"
                    ce_refs = [a.paper_id for a in ce_asmts if a.relevance_classification == "partial_counterevidence" and a.paper_id in paper_id_set][:2]

            p7_ass = self.db.scalars(
                select(ResearchGapAssessment).where(
                    ResearchGapAssessment.candidate_gap_id == g.id,
                    ResearchGapAssessment.is_current == True,
                )
            ).first()
            exp_cls = p7_ass.final_classification if p7_ass else "promising_requires_further_investigation"
            exp_is_gap = exp_cls in ("strong_research_opportunity", "partially_addressed_research_gap", "promising_requires_further_investigation")

            gap_specs.append({
                "ref": g.id,
                "title": g.title,
                "category": g.category or "methodological_gap",
                "supporting_refs": sup_refs,
                "ce_mode": ce_mode,
                "ce_paper_refs": ce_refs,
                "claim_outcomes": [("qualified" if ce_mode != "none" else "supported", g.rationale or g.title)],
                "expected_classification": exp_cls,
                "expected_is_gap": exp_is_gap,
                "expected_rank": idx,
            })
            ann_specs.append({
                "target_entity_type": "gap",
                "target_ref": g.id,
                "expected_label": exp_cls,
                "expected_metadata": {"expected_is_gap": exp_is_gap, "expected_rank": idx},
                "annotator_id": "live_project_phase7" if p7_ass else "live_project_default",
                "annotator_type": "live_project_baseline",
                "notes": "Captured from live project candidate gap and Phase 7 classification.",
            })

        def _names(items: Any, key: str) -> List[str]:
            if not isinstance(items, list):
                return []
            out = []
            for it in items:
                if isinstance(it, dict) and it.get(key):
                    out.append(str(it[key]))
                elif isinstance(it, str):
                    out.append(it)
            return out

        snap_payload = {
            "source_request_id": req.id,
            "years": sorted({p.publication_year for p in papers if p.publication_year}) or [req.start_year, req.end_year],
            "databases": req.preferred_databases or ["openalex"],
            "papers": [
                {
                    "ref": p.id,
                    "title": p.title,
                    "year": p.publication_year,
                    "venue": p.venue,
                    "pub_type": p.publication_type or "journal",
                    "doi": p.doi,
                    "relevant": True,
                    "ft": p.has_pdf,
                    "methods": _names((ev_by_paper.get(p.id).methodology or {}).get("items", []), "method_name") if p.id in ev_by_paper else [],
                    "datasets": _names(ev_by_paper.get(p.id).datasets, "dataset_name") if p.id in ev_by_paper else [],
                    "metrics": _names(ev_by_paper.get(p.id).evaluation_metrics, "metric_name") if p.id in ev_by_paper else [],
                }
                for p in papers
            ],
            "gaps": gap_specs,
        }
        ds = self.repo.create_dataset({
            "name": name or f"Project Snapshot: {req.topic[:120]}",
            "domain": req.domain,
            "version": "v1.0-snapshot",
            "dataset_source": "project_snapshot",
            "is_frozen": True,
            "research_topic": req.topic,
            "research_objective": req.objective,
            "research_questions": [q.question_text for q in (req.questions or [])],
            "corpus_payload": snap_payload,
            "inclusion_criteria": req.inclusion_criteria or [],
            "known_limitations": [
                f"Snapshot from live request '{req.id}' ({len(papers)} papers, {len(gap_specs)} candidate gaps); reference labels reflect live Phase 7 state unless manually reviewed."
            ],
            "source_request_id": req.id,
        })
        for ann in ann_specs:
            self.repo.add_annotation(ds.id, ann)
        return ds

    def validate_dataset(self, dataset_id: str) -> Dict[str, Any]:
        ds = self.repo.get_dataset(dataset_id)
        if not ds:
            raise ValueError(f"BenchmarkDataset '{dataset_id}' not found.")
        papers = (ds.corpus_payload or {}).get("papers", [])
        gaps = (ds.corpus_payload or {}).get("gaps", [])
        anns = self.repo.list_annotations(ds.id)
        issues: List[str] = []
        if not papers:
            issues.append("Dataset contains 0 papers.")
        if not gaps:
            issues.append("Dataset contains 0 annotated gap targets (unsuitable for Phase 7 classification eval).")
        if not anns:
            issues.append("Dataset lacks BenchmarkAnnotation reference labels.")
        return {
            "dataset_id": ds.id,
            "is_valid": len(issues) == 0,
            "is_frozen": ds.is_frozen,
            "dataset_source": ds.dataset_source,
            "papers_count": len(papers),
            "gaps_count": len(gaps),
            "annotations_count": len(anns),
            "issues": issues,
        }
