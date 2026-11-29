# Evidence-Graph Verification Architecture (Phase 6)

## 1. Reusing & Extending the Phase 3 Evidence Graph

Phase 6 reuses the persistent SQLAlchemy Evidence Graph (`graph_nodes`, `graph_edges`) constructed in Phase 3 instead of creating a parallel graph database.

```
[Phase 4 CandidateResearchGap] ──decomposes──▶ [ResearchClaim (RESEARCH_CLAIM node)]
                                                       ▲
          ┌─────────────────┬──────────────────┬───────┴───────────┬────────────────┐
          │ SUPPORTS        │ CONTRADICTS      │ QUALIFIES         │ RELATED_TO     │
          │                 │                  │                   │                │
[Phase 4 GapEvidenceLink]  [Phase 5 CE]  [Phase 3 Graph]  [Corpus Fallback]
   (EvidencePassage)    (CE Evidence)   (Methods/Datasets) (Abstract/Meta)
```

---

## 2. Bounded Relevance-Filtered Traversal Strategy

`EvidenceGraphTraversalService` implements `bounded_2hop_relevance_filtered` traversal:
- **Graph Projection**: Each atomic `ResearchClaim` is idempotently upserted into `graph_nodes` (`node_type="RESEARCH_CLAIM"`, `entity_key=f"RESEARCH_CLAIM:{claim.id}"`).
- **Priority Hop 1A**: Direct Phase 4 `GapEvidenceLink` passages (`EvidencePassage`) excluding Phase 2 screened-excluded papers.
- **Priority Hop 1B**: Phase 5 `CounterevidenceAssessment` & `CounterevidenceEvidence` records (incorporating `counterevidence_discovered` papers into `graph_nodes`).
- **Priority Hop 1–2**: Seed Phase 3 semantic nodes (`METHOD`, `MODEL`, `DATASET`, `METRIC`, `LIMITATION`, `FINDING`, `CLAIM`) matching claim keywords/methodologies, bounded to `max_depth=2` hops to reach `PAPER` and `EVIDENCE_PASSAGE` nodes.
- **Deduplication**: Deduplicates retrieved evidence candidates by `(paper_id, evidence_passage_id, counterevidence_evidence_id)`.
- **Edge Synchronization**: Each classified `ClaimEvidenceRelationship` is projected as a typed `GraphEdge` (`SUPPORTS`, `CONTRADICTS`, `QUALIFIES`, `PARTIALLY_SUPPORTS`, `PARTIALLY_CONTRADICTS`, `RELATED_TO`, `REPORTS_LIMITATION`) linking the source passage or paper node to the `RESEARCH_CLAIM` node.

---

## 3. Historical Assessment & Non-Destructive Review Flow

- Repeated verification runs (`reassess_claim`, `verify_gap`) insert a new `ClaimVerificationAssessment` (`is_current=True`) while setting prior runs to `is_current=False`.
- Human-in-the-loop reviews (`ClaimVerificationReview`) store confirmations, outcome overrides, evidence rejections, or claim wording edits while strictly preserving `original_automated_outcome`.
