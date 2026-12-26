"""Agent 2: Evidence Graph Retrieval & Bounded Traversal Service (Phase 6).

Reuses the existing Phase 3 Evidence Graph (GraphNode, GraphEdge) together with
Phase 2 EvidencePassage / FulltextDocument, Phase 4 GapEvidenceLink, and Phase 5
CounterevidenceAssessment / CounterevidenceEvidence records to retrieve relevant
evidence candidates with full provenance and source verification hierarchy.
"""

import re
from typing import List, Dict, Any, Optional, Set, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.models.paper import Paper
from backend.app.models.document import FulltextDocument
from backend.app.models.evidence import ExtractionRun, EvidenceRecord, EvidencePassage
from backend.app.models.screening import ScreeningRun, ScreeningDecision
from backend.app.models.graph import GraphNode, GraphEdge
from backend.app.models.synthesis import CandidateResearchGap, GapEvidenceLink
from backend.app.models.counterevidence import (
    CounterevidencePublication,
    CounterevidenceAssessment,
    CounterevidenceEvidence,
)
from backend.app.models.claim_verification import ResearchClaim, ClaimEvidenceRelationship
from backend.app.services.persistence.graph_repository import GraphRepository
from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository


class EvidenceGraphTraversalService:
    """Bounded, relevance-filtered traversal over the Phase 3 Evidence Graph for claim verification."""

    def __init__(self, db: Session):
        self.db = db
        self.graph_repo = GraphRepository(db)
        self.cv_repo = ClaimVerificationRepository(db)

    def retrieve_evidence_for_claim(
        self,
        claim: ResearchClaim,
        max_depth: int = 2,
        max_items: int = 30,
    ) -> Dict[str, Any]:
        """Traverses graph & relational stores cleanly for an atomic ResearchClaim.

        Returns candidate evidence dictionaries with full provenance, source hierarchy level,
        and traversal strategy telemetry, while ensuring RESEARCH_CLAIM node exists in Phase 3 graph.
        """
        request_id = claim.research_request_id
        gap = self.db.get(CandidateResearchGap, claim.candidate_gap_id)

        # 1. Project atomic ResearchClaim into the existing Phase 3 Graph idempotently
        claim_node, _ = self.graph_repo.upsert_node(
            request_id=request_id,
            node_type="RESEARCH_CLAIM",
            label=claim.claim_text[:490],
            normalized_label=claim.normalized_claim[:490],
            entity_key=f"RESEARCH_CLAIM:{claim.id}",
            properties={
                "claim_id": claim.id,
                "candidate_gap_id": claim.candidate_gap_id,
                "claim_type": claim.claim_type,
                "research_domain": claim.research_domain,
            },
        )
        if claim.graph_node_id != claim_node.id:
            claim.graph_node_id = claim_node.id
            self.db.flush()

        # Check excluded papers in latest screening run (respecting Phase 2 gatekeeping for corpus papers)
        excluded_ids = self._get_excluded_paper_ids(request_id)

        # Candidate container deduplicated by (paper_id, evidence_passage_id, counterevidence_evidence_id)
        candidates: Dict[Tuple[str, Optional[str], Optional[str]], Dict[str, Any]] = {}
        nodes_visited: Set[str] = {claim_node.id}
        edges_traversed: List[str] = []

        def _add_candidate(item: Dict[str, Any]) -> None:
            pid = item["paper_id"]
            key = (pid, item.get("evidence_passage_id"), item.get("counterevidence_evidence_id"))
            if key in candidates:
                # Prefer lower traversal hop or higher evidence level
                if item.get("traversal_hop", 2) < candidates[key].get("traversal_hop", 2):
                    candidates[key] = item
                return
            candidates[key] = item

        # ------------------------------------------------------------------
        # HOP 1A: Direct Supporting Evidence from Phase 4 GapEvidenceLink
        # ------------------------------------------------------------------
        gap_links = list(
            self.db.scalars(
                select(GapEvidenceLink).where(GapEvidenceLink.candidate_gap_id == claim.candidate_gap_id)
            ).all()
        )
        for gl in gap_links:
            if gl.paper_id in excluded_ids:
                continue
            paper = self.db.get(Paper, gl.paper_id)
            if not paper:
                continue
            passage = self.db.get(EvidencePassage, gl.evidence_id) if gl.evidence_id else None
            if passage is not None:
                ev_record, _ev_run, ft_doc, is_active_valid = self._resolve_passage_provenance(passage)
                if not is_active_valid:
                    continue
            else:
                ev_record = None
                ft_doc = self._get_fulltext_doc(paper.id)
            paper_node = self.graph_repo.get_node_by_entity_key(request_id, f"PAPER:{paper.id}")
            if paper_node:
                nodes_visited.add(paper_node.id)

            level, v_status = self._determine_evidence_level(paper, passage=passage, ft_doc=ft_doc)
            _add_candidate(
                {
                    "paper_id": paper.id,
                    "paper": paper,
                    "evidence_passage_id": passage.id if passage else None,
                    "counterevidence_evidence_id": None,
                    "evidence_record_id": ev_record.id if ev_record else None,
                    "source_document_id": ft_doc.id if ft_doc else None,
                    "graph_node_id": paper_node.id if paper_node else None,
                    "source_quotation": passage.verbatim_passage if passage else None,
                    "evidence_summary": gl.contribution_explanation or (passage.statement if passage else paper.abstract or paper.title),
                    "page_number": passage.page_number if passage else None,
                    "section_heading": passage.section_heading if passage else None,
                    "evidence_category": passage.category if passage else (gl.relationship_type or "supporting_link"),
                    "source_database": self._get_paper_source_db(paper),
                    "extraction_method": "phase4_gap_evidence_link",
                    "evidence_level": level,
                    "verification_status": v_status,
                    "origin_hint": "phase4_supporting",
                    "graph_relationship_hint": "REPORTS_LIMITATION" if passage and passage.category == "limitation" else "SUPPORTS",
                    "traversal_hop": 1,
                    "has_fulltext_doc": ft_doc is not None,
                    "has_abstract": bool(paper.abstract and paper.abstract.strip()),
                    "phase5_relevance": None,
                    "phase5_contribution": None,
                }
            )

        # ------------------------------------------------------------------
        # HOP 1B: Phase 5 Counterevidence Assessments & Evidence Passages
        # ------------------------------------------------------------------
        ce_assessments = list(
            self.db.scalars(
                select(CounterevidenceAssessment).where(
                    CounterevidenceAssessment.candidate_gap_id == claim.candidate_gap_id
                )
            ).all()
        )
        for ass in ce_assessments:
            paper = self.db.get(Paper, ass.paper_id)
            if not paper:
                continue
            ft_doc = self._get_fulltext_doc(paper.id)
            ce_items = list(
                self.db.scalars(
                    select(CounterevidenceEvidence).where(
                        CounterevidenceEvidence.assessment_id == ass.id
                    )
                ).all()
            )
            # Ensure newly discovered Phase 5 papers can also be represented in graph when relevant
            paper_node = self.graph_repo.get_node_by_entity_key(request_id, f"PAPER:{paper.id}")
            if not paper_node and ass.relevance_classification in ("direct_counterevidence", "partial_counterevidence", "related_evidence"):
                paper_node, _ = self.graph_repo.upsert_node(
                    request_id=request_id,
                    node_type="PAPER",
                    label=paper.title[:490],
                    normalized_label=(paper.normalized_title or paper.title.lower())[:490],
                    entity_key=f"PAPER:{paper.id}",
                    source_paper_id=paper.id,
                    properties={
                        "year": paper.publication_year,
                        "doi": paper.doi,
                        "discovery_tag": "counterevidence_discovered",
                    },
                )
            if paper_node:
                nodes_visited.add(paper_node.id)

            if ce_items:
                for ce_it in ce_items:
                    pass_obj = (
                        self.db.get(EvidencePassage, ce_it.evidence_passage_id)
                        if ce_it.evidence_passage_id
                        else None
                    )
                    ce_ft_doc = ft_doc
                    ce_rec_id = pass_obj.evidence_record_id if pass_obj else None
                    if pass_obj is not None:
                        _rec, _run, ce_ft_doc, is_active_valid = self._resolve_passage_provenance(pass_obj)
                        if not is_active_valid:
                            continue
                    level, v_status = self._determine_evidence_level(
                        paper,
                        passage=pass_obj,
                        ce_evidence=ce_it,
                        ft_doc=ce_ft_doc,
                    )
                    _add_candidate(
                        {
                            "paper_id": paper.id,
                            "paper": paper,
                            "evidence_passage_id": pass_obj.id if pass_obj else None,
                            "counterevidence_evidence_id": ce_it.id,
                            "evidence_record_id": ce_rec_id,
                            "source_document_id": ce_ft_doc.id if ce_ft_doc else None,
                            "graph_node_id": paper_node.id if paper_node else None,
                            "source_quotation": ce_it.verbatim_passage,
                            "evidence_summary": ce_it.evidence_summary or ass.explanation,
                            "page_number": ce_it.page_number,
                            "section_heading": ce_it.section_heading,
                            "evidence_category": ce_it.evidence_type or "counterevidence",
                            "source_database": self._get_paper_source_db(paper, default="counterevidence_retrieval"),
                            "extraction_method": "phase5_counterevidence_linker",
                            "evidence_level": level,
                            "verification_status": v_status,
                            "origin_hint": "phase5_counterevidence",
                            "graph_relationship_hint": (
                                "CONTRADICTS"
                                if ass.relevance_classification == "direct_counterevidence"
                                else "PARTIALLY_CONTRADICTS"
                                if ass.relevance_classification == "partial_counterevidence"
                                else "RELATED_TO"
                            ),
                            "traversal_hop": 1,
                            "has_fulltext_doc": ce_ft_doc is not None,
                            "has_abstract": bool(paper.abstract and paper.abstract.strip()),
                            "phase5_relevance": ass.relevance_classification,
                            "phase5_contribution": ass.actual_contribution_identified,
                        }
                    )
            else:
                # Paper assessed in Phase 5 without extracted CounterevidenceEvidence item (e.g., metadata-only or insufficient)
                level, v_status = self._determine_evidence_level(
                    paper,
                    ft_doc=ft_doc,
                    ce_assessment=ass,
                )
                _add_candidate(
                    {
                        "paper_id": paper.id,
                        "paper": paper,
                        "evidence_passage_id": None,
                        "counterevidence_evidence_id": None,
                        "evidence_record_id": None,
                        "source_document_id": ft_doc.id if ft_doc else None,
                        "graph_node_id": paper_node.id if paper_node else None,
                        "source_quotation": None,
                        "evidence_summary": ass.explanation,
                        "page_number": None,
                        "section_heading": None,
                        "evidence_category": "counterevidence_assessment",
                        "source_database": self._get_paper_source_db(paper, default="counterevidence_retrieval"),
                        "extraction_method": ass.assessment_method,
                        "evidence_level": level,
                        "verification_status": v_status,
                        "origin_hint": "phase5_assessment_only",
                        "graph_relationship_hint": "RELATED_TO",
                        "traversal_hop": 1,
                        "has_fulltext_doc": ft_doc is not None,
                        "has_abstract": bool(paper.abstract and paper.abstract.strip()),
                        "phase5_relevance": ass.relevance_classification,
                        "phase5_contribution": ass.actual_contribution_identified,
                    }
                )

        # ------------------------------------------------------------------
        # HOP 1-2: Phase 3 Evidence Graph Traversal (Methods, Models, Datasets, Limitations, Findings, Claims)
        # ------------------------------------------------------------------
        claim_keywords = self._extract_claim_keywords(claim)
        all_nodes = self.graph_repo.get_nodes_by_request(request_id)
        all_edges = self.graph_repo.get_edges_by_request(request_id)

        # Index edges for O(1) bounded traversal
        edges_by_source: Dict[str, List[GraphEdge]] = {}
        edges_by_target: Dict[str, List[GraphEdge]] = {}
        node_by_id: Dict[str, GraphNode] = {n.id: n for n in all_nodes}
        for e in all_edges:
            edges_by_source.setdefault(e.source_node_id, []).append(e)
            edges_by_target.setdefault(e.target_node_id, []).append(e)

        # Seed nodes whose labels overlap materially with claim keywords / methods
        seed_nodes: List[GraphNode] = []
        for n in all_nodes:
            if n.node_type in ("METHOD", "MODEL", "DATASET", "METRIC", "LIMITATION", "FINDING", "CLAIM", "FUTURE_DIRECTION"):
                if self._node_matches_claim(n, claim_keywords, claim.related_methodologies or []):
                    seed_nodes.append(n)
                    nodes_visited.add(n.id)

        # Traverse 1-2 hops from matched semantic nodes to papers & passages
        relevant_paper_ids: Dict[str, Tuple[int, str, Optional[str]]] = {}  # paper_id -> (hop, rel_type, node_id)
        for sn in seed_nodes:
            if sn.source_paper_id and sn.source_paper_id not in excluded_ids:
                relevant_paper_ids.setdefault(sn.source_paper_id, (1, f"MATCHED_{sn.node_type}", sn.id))

            # Hop 1 edges (edges coming into sn from PAPER or PASSAGE, or going out)
            for edge in edges_by_target.get(sn.id, []) + edges_by_source.get(sn.id, []):
                edges_traversed.append(edge.id)
                other_id = edge.source_node_id if edge.target_node_id == sn.id else edge.target_node_id
                other = node_by_id.get(other_id)
                if not other:
                    continue
                nodes_visited.add(other.id)
                pid = other.source_paper_id or edge.source_paper_id
                if pid and pid not in excluded_ids:
                    relevant_paper_ids.setdefault(pid, (1 if other.node_type == "PAPER" else 2, edge.relationship_type, sn.id))

                # Hop 2: if max_depth >= 2 and other is a PAPER node, inspect its findings/limitations/passages
                if max_depth >= 2 and other.node_type == "PAPER":
                    for hop2_edge in edges_by_source.get(other.id, []):
                        edges_traversed.append(hop2_edge.id)
                        tgt2 = node_by_id.get(hop2_edge.target_node_id)
                        if tgt2:
                            nodes_visited.add(tgt2.id)
                            if tgt2.source_paper_id and tgt2.source_paper_id not in excluded_ids:
                                relevant_paper_ids.setdefault(tgt2.source_paper_id, (2, hop2_edge.relationship_type, tgt2.id))

        # Retrieve passages & evidence records for graph-connected papers
        for pid, (hop, rel_type, matched_node_id) in relevant_paper_ids.items():
            if len(candidates) >= max_items:
                break
            paper = self.db.get(Paper, pid)
            if not paper:
                continue
            ft_doc = self._get_fulltext_doc(pid)
            passages = list(
                self.db.scalars(
                    select(EvidencePassage)
                    .join(EvidenceRecord, EvidenceRecord.id == EvidencePassage.evidence_record_id)
                    .where(
                        EvidencePassage.paper_id == pid,
                        EvidenceRecord.is_current == True,
                        EvidencePassage.verification_status != "flagged_incorrect",
                    )
                ).all()
            )
            if passages:
                for p_obj in passages:
                    if len(candidates) >= max_items:
                        break
                    # Relevance filter for passages so we don't flood with unrelated paragraphs
                    p_text = (p_obj.verbatim_passage or p_obj.statement or "").lower()
                    if any(kw in p_text for kw in claim_keywords) or p_obj.category in ("limitation", "finding", "methodology", "claim"):
                        _rec, _run, p_ft_doc, is_active_valid = self._resolve_passage_provenance(p_obj)
                        if not is_active_valid:
                            continue
                        level, v_status = self._determine_evidence_level(paper, passage=p_obj, ft_doc=p_ft_doc)
                        _add_candidate(
                            {
                                "paper_id": paper.id,
                                "paper": paper,
                                "evidence_passage_id": p_obj.id,
                                "counterevidence_evidence_id": None,
                                "evidence_record_id": p_obj.evidence_record_id,
                                "source_document_id": p_ft_doc.id if p_ft_doc else None,
                                "graph_node_id": matched_node_id,
                                "source_quotation": p_obj.verbatim_passage,
                                "evidence_summary": p_obj.statement,
                                "page_number": p_obj.page_number,
                                "section_heading": p_obj.section_heading,
                                "evidence_category": p_obj.category,
                                "source_database": self._get_paper_source_db(paper),
                                "extraction_method": "phase3_graph_traversal",
                                "evidence_level": level,
                                "verification_status": v_status,
                                "origin_hint": "phase3_graph",
                                "graph_relationship_hint": rel_type,
                                "traversal_hop": hop,
                                "has_fulltext_doc": p_ft_doc is not None,
                                "has_abstract": bool(paper.abstract and paper.abstract.strip()),
                                "phase5_relevance": None,
                                "phase5_contribution": None,
                            }
                        )
            else:
                # Paper connected in graph without EvidencePassage rows (abstract or metadata-only)
                level, v_status = self._determine_evidence_level(paper, ft_doc=ft_doc)
                _add_candidate(
                    {
                        "paper_id": paper.id,
                        "paper": paper,
                        "evidence_passage_id": None,
                        "counterevidence_evidence_id": None,
                        "evidence_record_id": None,
                        "source_document_id": ft_doc.id if ft_doc else None,
                        "graph_node_id": matched_node_id,
                        "source_quotation": None,
                        "evidence_summary": paper.abstract[:400] if paper.abstract else f"Metadata match via {rel_type}",
                        "page_number": None,
                        "section_heading": None,
                        "evidence_category": "paper_abstract" if paper.abstract else "metadata_only",
                        "source_database": self._get_paper_source_db(paper),
                        "extraction_method": "phase3_graph_traversal",
                        "evidence_level": level,
                        "verification_status": v_status,
                        "origin_hint": "phase3_graph_no_passage",
                        "graph_relationship_hint": rel_type,
                        "traversal_hop": hop,
                        "has_fulltext_doc": ft_doc is not None,
                        "has_abstract": bool(paper.abstract and paper.abstract.strip()),
                        "phase5_relevance": None,
                        "phase5_contribution": None,
                    }
                )

        # Also inspect any remaining corpus papers with abstract/fulltext directly matching claim terms
        # (handles cases where full evidence graph wasn't rebuilt after newly added Phase 5 papers)
        if len(candidates) < max_items:
            corpus_papers = list(
                self.db.scalars(select(Paper).where(Paper.request_id == request_id)).all()
            )
            seen_pids = {k[0] for k in candidates.keys()}
            for paper in corpus_papers:
                if len(candidates) >= max_items:
                    break
                if paper.id in excluded_ids or paper.id in seen_pids:
                    continue
                if self._paper_text_matches_claim(paper, claim_keywords):
                    ft_doc = self._get_fulltext_doc(paper.id)
                    level, v_status = self._determine_evidence_level(paper, ft_doc=ft_doc)
                    _add_candidate(
                        {
                            "paper_id": paper.id,
                            "paper": paper,
                            "evidence_passage_id": None,
                            "counterevidence_evidence_id": None,
                            "evidence_record_id": None,
                            "source_document_id": ft_doc.id if ft_doc else None,
                            "graph_node_id": None,
                            "source_quotation": None,
                            "evidence_summary": paper.abstract[:400] if paper.abstract else f"Title/metadata keyword overlap for '{paper.title}'",
                            "page_number": None,
                            "section_heading": "Abstract" if paper.abstract else None,
                            "evidence_category": "abstract" if paper.abstract else "metadata_only",
                            "source_database": self._get_paper_source_db(paper),
                            "extraction_method": "corpus_relevance_fallback",
                            "evidence_level": level,
                            "verification_status": v_status,
                            "origin_hint": "corpus_fallback",
                            "graph_relationship_hint": "RELATED_TO",
                            "traversal_hop": 2,
                            "has_fulltext_doc": ft_doc is not None,
                            "has_abstract": bool(paper.abstract and paper.abstract.strip()),
                            "phase5_relevance": None,
                            "phase5_contribution": None,
                        }
                    )

        self.db.flush()
        sorted_candidates = sorted(
            candidates.values(),
            key=lambda c: (c["traversal_hop"], 0 if c["evidence_level"].startswith("level_1") else 1),
        )[:max_items]

        return {
            "claim_node_id": claim_node.id,
            "candidates": sorted_candidates,
            "traversal_strategy": f"bounded_{max_depth}hop_relevance_filtered",
            "traversal_summary": {
                "max_depth": max_depth,
                "seed_nodes_matched": len(seed_nodes),
                "nodes_visited_count": len(nodes_visited),
                "edges_traversed_count": len(set(edges_traversed)),
                "deduplicated_evidence_candidates": len(sorted_candidates),
                "excluded_papers_filtered": len(excluded_ids),
            },
        }

    def sync_relationship_to_graph(
        self,
        claim: ResearchClaim,
        rel: ClaimEvidenceRelationship,
    ) -> Optional[str]:
        """Projects verified ClaimEvidenceRelationship onto the existing Phase 3 Evidence Graph."""
        request_id = claim.research_request_id
        claim_node = self.graph_repo.get_node_by_entity_key(request_id, f"RESEARCH_CLAIM:{claim.id}")
        if not claim_node:
            return None

        paper = self.db.get(Paper, rel.paper_id)
        paper_node = self.graph_repo.get_node_by_entity_key(request_id, f"PAPER:{rel.paper_id}")
        if not paper_node and paper:
            paper_node, _ = self.graph_repo.upsert_node(
                request_id=request_id,
                node_type="PAPER",
                label=paper.title[:490],
                normalized_label=(paper.normalized_title or paper.title.lower())[:490],
                entity_key=f"PAPER:{paper.id}",
                source_paper_id=paper.id,
                properties={"year": paper.publication_year, "doi": paper.doi},
            )

        if not paper_node:
            return None

        source_node_id = paper_node.id
        if rel.evidence_passage_id:
            pass_node = self.graph_repo.get_node_by_entity_key(request_id, f"PASSAGE:{rel.evidence_passage_id}")
            if pass_node:
                source_node_id = pass_node.id

        edge_type = rel.graph_relationship_type or "RELATED_TO"
        edge_key = f"{source_node_id}:{edge_type}:{claim_node.id}"
        edge, _ = self.graph_repo.upsert_edge(
            request_id=request_id,
            source_node_id=source_node_id,
            target_node_id=claim_node.id,
            relationship_type=edge_type,
            edge_key=edge_key,
            source_paper_id=rel.paper_id,
            evidence_passage_id=rel.evidence_passage_id,
            properties={
                "evidence_classification": rel.evidence_classification,
                "evidence_strength": rel.evidence_strength,
                "evidence_level": rel.evidence_level,
                "verification_status": rel.verification_status,
            },
        )
        rel.graph_edge_id = edge.id
        self.db.flush()
        return edge.id

    def get_claim_subgraph(self, claim_id: str) -> Dict[str, Any]:
        """Builds a claim-centric evidence subgraph reusing Phase 3 graph nodes/edges and verified relationships."""
        claim = self.db.get(ResearchClaim, claim_id)
        if not claim:
            raise ValueError(f"ResearchClaim '{claim_id}' not found.")

        rels = self.cv_repo.get_relationships_by_claim(claim_id, include_rejected=True)
        nodes: Dict[str, Dict[str, Any]] = {}
        edges: List[Dict[str, Any]] = []

        claim_node_id = claim.graph_node_id or f"claim:{claim.id}"
        nodes[claim_node_id] = {
            "id": claim_node_id,
            "node_type": "RESEARCH_CLAIM",
            "label": claim.claim_text,
            "claim_type": claim.claim_type,
        }

        for r in rels:
            paper = self.db.get(Paper, r.paper_id)
            p_node_id = f"paper:{r.paper_id}"
            if p_node_id not in nodes:
                nodes[p_node_id] = {
                    "id": p_node_id,
                    "node_type": "PAPER",
                    "label": paper.title if paper else r.paper_id,
                    "paper_id": r.paper_id,
                    "year": paper.publication_year if paper else None,
                    "doi": paper.doi if paper else None,
                }

            src_for_claim = p_node_id
            if r.evidence_passage_id or r.counterevidence_evidence_id:
                ev_nid = f"ev:{r.id}"
                nodes[ev_nid] = {
                    "id": ev_nid,
                    "node_type": "EVIDENCE_PASSAGE",
                    "label": (r.source_quotation or r.evidence_summary)[:160],
                    "evidence_level": r.evidence_level,
                    "page_number": r.page_number,
                    "section_heading": r.section_heading,
                }
                edges.append(
                    {
                        "id": f"e-pe-{r.id}",
                        "source_node_id": p_node_id,
                        "target_node_id": ev_nid,
                        "relationship_type": "HAS_EVIDENCE",
                        "evidence_classification": r.evidence_classification,
                    }
                )
                src_for_claim = ev_nid

            edges.append(
                {
                    "id": r.graph_edge_id or f"e-ec-{r.id}",
                    "source_node_id": src_for_claim,
                    "target_node_id": claim_node_id,
                    "relationship_type": r.graph_relationship_type,
                    "evidence_classification": r.evidence_classification,
                    "evidence_strength": r.evidence_strength,
                    "evidence_level": r.evidence_level,
                    "is_rejected": r.is_rejected_by_reviewer,
                }
            )

            # Also pull methodological/dataset connections from Phase 3 graph for this paper
            graph_p_node = self.graph_repo.get_node_by_entity_key(claim.research_request_id, f"PAPER:{r.paper_id}")
            if graph_p_node:
                for ge in graph_p_node.outgoing_edges:
                    if ge.relationship_type in ("USES_METHOD", "USES_MODEL", "USES_DATASET", "EVALUATED_USING"):
                        tgt = ge.target_node
                        if tgt:
                            m_nid = f"graph:{tgt.id}"
                            if m_nid not in nodes:
                                nodes[m_nid] = {
                                    "id": m_nid,
                                    "node_type": tgt.node_type,
                                    "label": tgt.label,
                                }
                            edges.append(
                                {
                                    "id": f"ge-{ge.id}-{r.paper_id}",
                                    "source_node_id": p_node_id,
                                    "target_node_id": m_nid,
                                    "relationship_type": ge.relationship_type,
                                }
                            )

        return {
            "claim_id": claim.id,
            "nodes": list(nodes.values()),
            "edges": edges,
            "traversal_strategy": "bounded_2hop_relevance_filtered",
        }

    def _resolve_passage_provenance(
        self, passage: EvidencePassage
    ) -> Tuple[Optional[EvidenceRecord], Optional[ExtractionRun], Optional[FulltextDocument], bool]:
        """Bind a passage strictly to its originating ExtractionRun and document version."""
        ev_record = self.db.get(EvidenceRecord, passage.evidence_record_id)
        ev_run = self.db.get(ExtractionRun, ev_record.extraction_run_id) if ev_record else None
        is_active_valid = bool(
            ev_record is not None
            and ev_record.is_current
            and passage.verification_status != "flagged_incorrect"
        )
        passage_ft_doc: Optional[FulltextDocument] = None
        if ev_run is not None and ev_run.source_scope == "full_text":
            if ev_run.document_id:
                doc = self.db.get(FulltextDocument, ev_run.document_id)
                if doc is not None and doc.extraction_status in ("success", "partial"):
                    passage_ft_doc = doc
            else:
                passage_ft_doc = self._get_fulltext_doc(passage.paper_id)
        return ev_record, ev_run, passage_ft_doc, is_active_valid

    def _determine_evidence_level(
        self,
        paper: Paper,
        passage: Optional[EvidencePassage] = None,
        ce_evidence: Optional[CounterevidenceEvidence] = None,
        ft_doc: Optional[FulltextDocument] = None,
        ce_assessment: Optional[CounterevidenceAssessment] = None,
    ) -> Tuple[str, str]:
        """Implements the exact 5-level Source Verification Hierarchy."""
        has_ft = bool(
            ft_doc and ft_doc.extraction_status in ("success", "partial")
        )
        has_abstract = bool(paper.abstract and paper.abstract.strip())

        if ce_evidence:
            if has_ft and ce_evidence.verification_status in ("source_supported", "human_verified"):
                return "level_1_fulltext_verified", "fulltext_verified"
            if has_ft:
                return "level_1_fulltext_verified", "fulltext_verified"
            if has_abstract and (ce_evidence.is_verbatim_quote or ce_evidence.verbatim_passage):
                return "level_3_abstract_supported", "abstract_supported"
            return "level_4_metadata_only", "metadata_only"

        if passage:
            # Never promote an abstract_only/metadata_only passage run just because the paper later received a PDF
            ev_rec = self.db.get(EvidenceRecord, passage.evidence_record_id)
            ev_run = self.db.get(ExtractionRun, ev_rec.extraction_run_id) if ev_rec else None
            if ev_run is not None and ev_run.source_scope != "full_text":
                has_ft = False
            elif ev_run is not None and ev_run.source_scope == "full_text" and ev_run.document_id:
                bound_doc = self.db.get(FulltextDocument, ev_run.document_id)
                has_ft = bool(bound_doc and bound_doc.extraction_status in ("success", "partial"))
            if has_ft and (
                passage.verification_status == "user_verified"
                or (passage.page_number is not None and bool(passage.verbatim_passage))
            ):
                return "level_1_fulltext_verified", "fulltext_verified"
            if has_ft:
                return "level_2_fulltext_unverified", "machine_extracted"
            if has_abstract and (passage.verbatim_passage or (paper.abstract and passage.statement)):
                return "level_3_abstract_supported", "abstract_supported"
            return "level_4_metadata_only", "metadata_only"

        if has_ft:
            return "level_2_fulltext_unverified", "machine_extracted"

        if has_abstract:
            return "level_3_abstract_supported", "abstract_supported"

        if ce_assessment and ce_assessment.evidence_level == "level_4_model_inference":
            return "level_5_model_inference", "needs_verification"

        return "level_4_metadata_only", "metadata_only"

    def _get_fulltext_doc(self, paper_id: str) -> Optional[FulltextDocument]:
        stmt = (
            select(FulltextDocument)
            .where(FulltextDocument.paper_id == paper_id)
            .order_by(FulltextDocument.retrieved_at.desc())
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def _get_paper_source_db(self, paper: Paper, default: str = "corpus") -> str:
        sources = getattr(paper, "sources", None) or []
        names = [s.source_database for s in sources if getattr(s, "source_database", None)]
        return ", ".join(dict.fromkeys(names)) if names else default

    def _get_excluded_paper_ids(self, request_id: str) -> Set[str]:
        run_stmt = (
            select(ScreeningRun)
            .where(ScreeningRun.request_id == request_id)
            .order_by(ScreeningRun.executed_at.desc())
            .limit(1)
        )
        screening_run = self.db.scalar(run_stmt)
        if not screening_run:
            return set()
        decisions = list(
            self.db.scalars(
                select(ScreeningDecision).where(ScreeningDecision.run_id == screening_run.id)
            ).all()
        )
        return {d.paper_id for d in decisions if d.decision == "excluded"}

    def _extract_claim_keywords(self, claim: ResearchClaim) -> List[str]:
        combined = " ".join(
            [claim.claim_text or "", claim.atomic_claim_description or ""]
            + (claim.related_methodologies or [])
            + (claim.related_techniques or [])
        )
        tokens = re.findall(r"\b[a-z0-9_-]{3,}\b", combined.lower())
        stop = {
            "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
            "has", "have", "been", "limited", "existing", "literature", "research",
            "studies", "study", "paper", "papers", "evidence", "claim", "retrieved",
            "remains", "shows", "received", "unaddressed", "insufficiently",
        }
        res: List[str] = []
        seen: Set[str] = set()
        for t in tokens:
            if t not in stop and t not in seen:
                seen.add(t)
                res.append(t)
        return res

    def _node_matches_claim(
        self, node: GraphNode, keywords: List[str], methods: List[str]
    ) -> bool:
        lbl = f"{node.label} {node.normalized_label}".lower()
        for m in methods:
            if m.lower() in lbl:
                return True
        matches = sum(1 for kw in keywords if kw in lbl)
        return matches >= 1 if node.node_type in ("METHOD", "MODEL", "DATASET") else matches >= 2

    def _paper_text_matches_claim(self, paper: Paper, keywords: List[str]) -> bool:
        haystack = f"{paper.title or ''} {paper.abstract or ''}".lower()
        matches = sum(1 for kw in keywords if kw in haystack)
        return matches >= 2
