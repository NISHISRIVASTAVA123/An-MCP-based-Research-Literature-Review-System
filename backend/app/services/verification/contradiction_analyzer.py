"""Agent 4: Cross-Paper Consistency & Contradiction Analysis Engine (Phase 6).

Compares supporting, contradicting, and divergent findings across publications
while consulting the Phase 3 Evidence Graph for methodological, dataset, and
evaluation differences so context-dependent discrepancies are never mislabeled as
direct empirical contradictions.
"""

from typing import List, Dict, Any, Set, Tuple
from sqlalchemy.orm import Session

from backend.app.models.paper import Paper
from backend.app.models.claim_verification import (
    ResearchClaim,
    ClaimEvidenceRelationship,
    EvidenceContradiction,
)
from backend.app.services.persistence.graph_repository import GraphRepository
from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository


class ContradictionAnalysisAgent:
    """Identifies cross-paper consistency, methodological divergences, and contradictions."""

    def __init__(self, db: Session):
        self.db = db
        self.graph_repo = GraphRepository(db)
        self.cv_repo = ClaimVerificationRepository(db)

    def analyze_claim_contradictions(
        self,
        claim: ResearchClaim,
        relationships: List[ClaimEvidenceRelationship],
        verification_run_id: str,
    ) -> List[EvidenceContradiction]:
        """Detects pairwise contradictions among active (non-rejected) relationships for a claim."""
        active_rels = [r for r in relationships if not r.is_rejected_by_reviewer]
        supporting = [
            r for r in active_rels
            if r.evidence_classification in ("supporting", "partially_supporting")
        ]
        contradicting = [
            r for r in active_rels
            if r.evidence_classification in ("contradicting", "partially_contradicting")
        ]
        qualifying = [
            r for r in active_rels
            if r.evidence_classification == "qualifying"
        ]

        saved_contradictions: List[EvidenceContradiction] = []

        # Compare opposing pairs (Supporting vs Contradicting)
        seen_pairs: Set[Tuple[str, str]] = set()
        for rel_a in supporting:
            for rel_b in contradicting:
                if rel_a.paper_id == rel_b.paper_id:
                    continue
                pair_key = (min(rel_a.paper_id, rel_b.paper_id), max(rel_a.paper_id, rel_b.paper_id))
                if pair_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)

                contradiction = self._evaluate_pair(
                    claim=claim,
                    rel_a=rel_a,
                    rel_b=rel_b,
                    verification_run_id=verification_run_id,
                )
                saved_contradictions.append(self.cv_repo.save_contradiction(contradiction))

        # Also check pairs where contradicting evidence clashes with qualifying scope evidence
        if not supporting and contradicting and qualifying:
            for rel_a in qualifying:
                for rel_b in contradicting:
                    if rel_a.paper_id == rel_b.paper_id:
                        continue
                    pair_key = (min(rel_a.paper_id, rel_b.paper_id), max(rel_a.paper_id, rel_b.paper_id))
                    if pair_key in seen_pairs:
                        continue
                    seen_pairs.add(pair_key)

                    contradiction = self._evaluate_pair(
                        claim=claim,
                        rel_a=rel_a,
                        rel_b=rel_b,
                        verification_run_id=verification_run_id,
                    )
                    saved_contradictions.append(self.cv_repo.save_contradiction(contradiction))

        return saved_contradictions

    def _evaluate_pair(
        self,
        claim: ResearchClaim,
        rel_a: ClaimEvidenceRelationship,
        rel_b: ClaimEvidenceRelationship,
        verification_run_id: str,
    ) -> Dict[str, Any]:
        """Inspects Phase 3 graph attributes of Pub A and Pub B to classify contradiction type accurately."""
        paper_a = self.db.get(Paper, rel_a.paper_id)
        paper_b = self.db.get(Paper, rel_b.paper_id)

        meta_a = self._get_paper_graph_context(claim.research_request_id, rel_a.paper_id)
        meta_b = self._get_paper_graph_context(claim.research_request_id, rel_b.paper_id)

        method_diffs = self._diff_sets(meta_a["methods"] | meta_a["models"], meta_b["methods"] | meta_b["models"], "Pub A", "Pub B")
        dataset_diffs = self._diff_sets(meta_a["datasets"], meta_b["datasets"], "Pub A", "Pub B")
        metric_diffs = self._diff_sets(meta_a["metrics"], meta_b["metrics"], "Pub A", "Pub B")

        same_datasets = bool(meta_a["datasets"] and meta_b["datasets"] and (meta_a["datasets"] & meta_b["datasets"]))
        same_methods = bool(
            (meta_a["methods"] | meta_a["models"])
            and (meta_b["methods"] | meta_b["models"])
            and ((meta_a["methods"] | meta_a["models"]) & (meta_b["methods"] | meta_b["models"]))
        )

        # Classify strictly preserving experimental context rules
        if rel_a.evidence_classification == "qualifying" or rel_b.evidence_classification == "qualifying":
            c_type = "different_research_scopes"
            v_status = "context_resolved"
            potential_exp = (
                "Disagreement narrows applicability to distinct research scopes or experimental constraints."
            )
        elif dataset_diffs or metric_diffs:
            c_type = "context_dependent_disagreement"
            v_status = "context_resolved"
            potential_exp = (
                "Publications evaluate on differing datasets or metrics, indicating context-dependent variation rather than direct refutation."
            )
        elif method_diffs and not same_methods:
            c_type = "direct_methodological_contradiction"
            v_status = "confirmed_contradiction"
            potential_exp = (
                "Divergent conclusions emerge under distinct methodological architectures addressing the same research claim."
            )
        elif (
            rel_a.evidence_level == "level_1_fulltext_verified"
            and rel_b.evidence_level == "level_1_fulltext_verified"
            and (same_datasets or not (meta_a["datasets"] or meta_b["datasets"]))
        ):
            c_type = "contradictory_empirical_findings"
            v_status = "confirmed_contradiction"
            potential_exp = (
                "Both publications provide full-text verified passages with opposing claims under comparable scope."
            )
        elif rel_a.evidence_level == "level_3_abstract_supported" or rel_b.evidence_level == "level_3_abstract_supported":
            c_type = "apparent_contradiction_requiring_review"
            v_status = "unresolved"
            potential_exp = (
                "Unresolved: at least one side relies on abstract-level text; full-text experimental inspection is required."
            )
        else:
            c_type = "conflicting_interpretations"
            v_status = "unresolved"
            potential_exp = (
                "Unresolved: differing conclusions cannot be attributed solely to known dataset or metric variations."
            )

        title_a = paper_a.title if paper_a else rel_a.paper_id
        title_b = paper_b.title if paper_b else rel_b.paper_id
        nature = (
            f"'{title_a}' ({rel_a.evidence_classification}) vs '{title_b}' ({rel_b.evidence_classification}) "
            f"regarding claim: {claim.atomic_claim_description}"
        )

        explanation = (
            f"Classified as {c_type.replace('_', ' ')}: {potential_exp} "
            f"Method diffs: {len(method_diffs)}; Dataset diffs: {len(dataset_diffs)}; Metric diffs: {len(metric_diffs)}."
        )

        return {
            "claim_id": claim.id,
            "verification_run_id": verification_run_id,
            "publication_a_id": rel_a.paper_id,
            "publication_b_id": rel_b.paper_id,
            "evidence_a_id": rel_a.id,
            "evidence_b_id": rel_b.id,
            "passage_a": rel_a.source_quotation or rel_a.evidence_summary,
            "passage_b": rel_b.source_quotation or rel_b.evidence_summary,
            "contradiction_type": c_type,
            "nature_of_disagreement": nature,
            "methodological_differences": method_diffs,
            "dataset_differences": dataset_diffs,
            "evaluation_differences": metric_diffs,
            "potential_explanation": potential_exp,
            "explanation": explanation,
            "verification_status": v_status,
        }

    def compare_cross_paper_findings(self, claim: ResearchClaim) -> Dict[str, Any]:
        """Produces a structured cross-paper comparison matrix for an atomic claim."""
        rels = self.cv_repo.get_relationships_by_claim(claim.id, include_rejected=False)
        contradictions = self.cv_repo.get_contradictions_by_claim(claim.id)
        rows = []
        for r in rels:
            paper = self.db.get(Paper, r.paper_id)
            ctx = self._get_paper_graph_context(claim.research_request_id, r.paper_id)
            rows.append(
                {
                    "paper_id": r.paper_id,
                    "paper_title": paper.title if paper else r.paper_id,
                    "year": paper.publication_year if paper else None,
                    "classification": r.evidence_classification,
                    "evidence_strength": r.evidence_strength,
                    "evidence_level": r.evidence_level,
                    "methods": sorted(ctx["methods"] | ctx["models"]),
                    "datasets": sorted(ctx["datasets"]),
                    "metrics": sorted(ctx["metrics"]),
                    "source_quotation": r.source_quotation,
                    "page_number": r.page_number,
                    "section_heading": r.section_heading,
                }
            )
        return {
            "claim_id": claim.id,
            "claim_text": claim.claim_text,
            "papers_compared": len(rows),
            "comparisons": rows,
            "contradictions_count": len(contradictions),
        }

    def _get_paper_graph_context(self, request_id: str, paper_id: str) -> Dict[str, Set[str]]:
        ctx: Dict[str, Set[str]] = {
            "methods": set(),
            "models": set(),
            "datasets": set(),
            "metrics": set(),
        }
        p_node = self.graph_repo.get_node_by_entity_key(request_id, f"PAPER:{paper_id}")
        if not p_node:
            return ctx
        for edge in p_node.outgoing_edges:
            tgt = edge.target_node
            if not tgt:
                continue
            if edge.relationship_type == "USES_METHOD" or tgt.node_type == "METHOD":
                ctx["methods"].add(tgt.label)
            elif edge.relationship_type == "USES_MODEL" or tgt.node_type == "MODEL":
                ctx["models"].add(tgt.label)
            elif edge.relationship_type == "USES_DATASET" or tgt.node_type == "DATASET":
                ctx["datasets"].add(tgt.label)
            elif edge.relationship_type == "EVALUATED_USING" or tgt.node_type == "METRIC":
                ctx["metrics"].add(tgt.label)
        return ctx

    def _diff_sets(self, set_a: Set[str], set_b: Set[str], label_a: str, label_b: str) -> List[str]:
        diffs: List[str] = []
        only_a = sorted(set_a - set_b)
        only_b = sorted(set_b - set_a)
        if only_a:
            diffs.append(f"{label_a} only: {', '.join(only_a)}")
        if only_b:
            diffs.append(f"{label_b} only: {', '.join(only_b)}")
        return diffs
