"""Agent 1: Claim Decomposition Agent (Phase 6).

Consumes Phase 1-5 records (ResearchRequest, CandidateResearchGap, GapEvidenceLink,
CounterevidenceClaim, CounterevidenceProfile) and decomposes candidate gaps into
atomic, independently verifiable ResearchClaim entities across 9 claim categories.
"""

import re
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.models.research_request import ResearchRequest
from backend.app.models.synthesis import CandidateResearchGap, GapEvidenceLink
from backend.app.models.counterevidence import CounterevidenceClaim, CounterevidenceProfile
from backend.app.models.claim_verification import ResearchClaim
from backend.app.services.persistence.claim_verification_repository import ClaimVerificationRepository


CLAIM_CATEGORIES = {
    "research_novelty",
    "methodological_limitation",
    "research_coverage",
    "performance_limitation",
    "dataset_limitation",
    "application_domain_limitation",
    "evaluation_limitation",
    "unexplored_combination",
    "research_problem",
}


class ClaimDecompositionAgent:
    """Decomposes candidate research gaps into atomic, independently verifiable research claims."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = ClaimVerificationRepository(db)

    def decompose_gap(self, gap_id: str) -> List[ResearchClaim]:
        """Decomposes a CandidateResearchGap into normalized atomic ResearchClaim rows."""
        gap = self.db.get(CandidateResearchGap, gap_id)
        if not gap:
            raise ValueError(f"CandidateResearchGap '{gap_id}' not found.")

        req = self.db.get(ResearchRequest, gap.research_request_id)
        domain = gap.research_domain or (req.domain if req else "Computer Science")
        timeframe = (
            f"{req.start_year}-{req.end_year}"
            if req and req.start_year and req.end_year
            else None
        )

        # Gather existing Phase 4 evidence links
        ev_links = list(
            self.db.scalars(
                select(GapEvidenceLink).where(GapEvidenceLink.candidate_gap_id == gap_id)
            ).all()
        )
        supporting_paper_ids = list(
            dict.fromkeys(
                (gap.supporting_paper_ids or []) + [lnk.paper_id for lnk in ev_links if lnk.paper_id]
            )
        )
        supporting_evidence_ids = list(
            dict.fromkeys(
                (gap.supporting_evidence_ids or [])
                + [lnk.evidence_id for lnk in ev_links if lnk.evidence_id]
            )
        )

        # Gather existing Phase 5 counterevidence claims & profile if run previously
        ce_claims = list(
            self.db.scalars(
                select(CounterevidenceClaim)
                .where(CounterevidenceClaim.candidate_gap_id == gap_id)
                .order_by(CounterevidenceClaim.order_index.asc())
            ).all()
        )
        ce_profile = self.db.scalars(
            select(CounterevidenceProfile)
            .where(CounterevidenceProfile.candidate_gap_id == gap_id)
            .order_by(CounterevidenceProfile.generated_at.desc())
            .limit(1)
        ).first()
        ce_ids = [ce_profile.id] if ce_profile else []

        methods, techniques = self._extract_methods_and_techniques(
            f"{gap.title} {gap.description} {gap.rationale or ''}"
        )

        atomic_specs: List[Dict[str, Any]] = []

        # 1. Adapt Phase 5 decomposed claims if present, mapping them onto the 9 Phase 6 categories
        if ce_claims:
            for idx, cec in enumerate(ce_claims, start=1):
                mapped_type = self._map_phase5_claim_type(cec.claim_type, cec.claim_text, gap.category)
                atomic_specs.append(
                    {
                        "claim_text": cec.claim_text.strip(),
                        "claim_type": mapped_type,
                        "atomic_claim_description": cec.claim_text.strip(),
                        "order_index": idx,
                    }
                )
        else:
            # Synthesize atomic verifiable assertions directly from the candidate gap structure
            atomic_specs.extend(self._build_atomic_claims_from_gap(gap, methods, techniques))

        # 2. Ensure combination / traceability / domain sub-claims are explicitly represented when relevant
        if len(methods) >= 2 and not any(s["claim_type"] == "unexplored_combination" for s in atomic_specs):
            combo_text = (
                f"The combination of {methods[0]} and {methods[1]} for "
                f"{self._short_subject(gap.title)} has received limited investigation."
            )
            atomic_specs.append(
                {
                    "claim_text": combo_text,
                    "claim_type": "unexplored_combination",
                    "atomic_claim_description": combo_text,
                    "order_index": len(atomic_specs) + 1,
                }
            )

        if gap.assumptions and not any("assumption" in s["claim_text"].lower() for s in atomic_specs):
            first_assump = str(gap.assumptions[0]).strip()
            if first_assump:
                atomic_specs.append(
                    {
                        "claim_text": f"Retrieved evidence does not contradict the underlying assumption: {first_assump}",
                        "claim_type": self._classify_claim_text(first_assump, gap.category),
                        "atomic_claim_description": first_assump,
                        "order_index": len(atomic_specs) + 1,
                    }
                )

        # Persist atomic claims idempotently
        saved_claims: List[ResearchClaim] = []
        for spec in atomic_specs:
            normalized = self.normalize_claim_text(spec["claim_text"])
            claim_payload = {
                "research_request_id": gap.research_request_id,
                "candidate_gap_id": gap.id,
                "claim_text": spec["claim_text"],
                "normalized_claim": normalized,
                "atomic_claim_description": spec["atomic_claim_description"],
                "claim_type": spec["claim_type"],
                "research_domain": domain,
                "related_methodologies": methods,
                "related_techniques": techniques,
                "relevant_timeframe": timeframe,
                "supporting_paper_ids": supporting_paper_ids,
                "supporting_evidence_ids": supporting_evidence_ids,
                "counterevidence_ids": ce_ids,
                "scope": gap.scope or "retrieved_literature",
                "order_index": spec["order_index"],
            }
            saved_claims.append(self.repo.upsert_claim(claim_payload))

        return saved_claims

    def normalize_claim_text(self, text: str) -> str:
        clean = re.sub(r"\s+", " ", (text or "").strip().lower())
        clean = re.sub(r"[^\w\s-]", "", clean)
        return clean[:500]

    def _build_atomic_claims_from_gap(
        self,
        gap: CandidateResearchGap,
        methods: List[str],
        techniques: List[str],
    ) -> List[Dict[str, Any]]:
        title = gap.title.strip()
        desc = (gap.description or "").strip()
        observed = (gap.observed_pattern or "").strip()
        cat = (gap.category or "").lower()

        specs: List[Dict[str, Any]] = []

        # Atomic Claim 1: Primary Problem / Coverage Claim
        primary_type = self._map_gap_category_to_claim_type(cat)
        specs.append(
            {
                "claim_text": f"Existing retrieved literature shows limited coverage or unresolved challenges regarding {title}.",
                "claim_type": primary_type,
                "atomic_claim_description": title,
                "order_index": 1,
            }
        )

        # Atomic Claim 2: Methodological / Technique Claim
        if methods:
            m_str = " and ".join(methods[:2])
            specs.append(
                {
                    "claim_text": f"Existing studies demonstrate methodological or implementation limitations when applying {m_str} to {self._short_subject(title)}.",
                    "claim_type": "methodological_limitation",
                    "atomic_claim_description": f"Methodological limitation of {m_str} for {title}",
                    "order_index": 2,
                }
            )
        elif desc:
            first_sent = desc.split(".")[0].strip()
            if len(first_sent) > 15:
                specs.append(
                    {
                        "claim_text": first_sent + ".",
                        "claim_type": self._classify_claim_text(first_sent, cat),
                        "atomic_claim_description": first_sent,
                        "order_index": 2,
                    }
                )

        # Atomic Claim 3: Specific Empirical / Dataset / Evaluation / Domain Limitation Claim
        if "dataset" in cat or "benchmark" in cat or "data" in cat:
            specs.append(
                {
                    "claim_text": f"Standardized benchmarks and representative datasets for evaluating {self._short_subject(title)} remain limited in the examined studies.",
                    "claim_type": "dataset_limitation",
                    "atomic_claim_description": f"Dataset coverage limitation for {title}",
                    "order_index": 3,
                }
            )
        elif "evaluation" in cat or "reproducibility" in cat:
            specs.append(
                {
                    "claim_text": f"Consistent quantitative evaluation metrics and comparative protocols for {self._short_subject(title)} are lacking across reviewed papers.",
                    "claim_type": "evaluation_limitation",
                    "atomic_claim_description": f"Evaluation limitation for {title}",
                    "order_index": 3,
                }
            )
        elif "generalis" in cat or "deployment" in cat or "application" in cat:
            specs.append(
                {
                    "claim_text": f"Generalization across unseen domains or real-world deployment conditions for {self._short_subject(title)} remains insufficiently established.",
                    "claim_type": "application_domain_limitation",
                    "atomic_claim_description": f"Application/generalization limitation for {title}",
                    "order_index": 3,
                }
            )
        elif observed:
            specs.append(
                {
                    "claim_text": observed if observed.endswith(".") else observed + ".",
                    "claim_type": self._classify_claim_text(observed, cat),
                    "atomic_claim_description": observed[:220],
                    "order_index": 3,
                }
            )

        return specs

    def _map_phase5_claim_type(self, ce_type: str, text: str, gap_category: str) -> str:
        t = (ce_type or "").lower()
        lower_text = (text or "").lower()
        if t == "missing_dataset":
            return "dataset_limitation"
        if t == "missing_evaluation":
            return "evaluation_limitation"
        if t == "missing_methodology":
            if "combin" in lower_text or "integrat" in lower_text:
                return "unexplored_combination"
            return "methodological_limitation"
        if t == "generalizability_constraint":
            return "application_domain_limitation"
        if t == "unexplored_problem":
            if "novel" in lower_text or "unexplored" in lower_text:
                return "research_novelty"
            return self._map_gap_category_to_claim_type(gap_category)
        return self._classify_claim_text(text, gap_category)

    def _map_gap_category_to_claim_type(self, gap_category: str) -> str:
        cat = (gap_category or "").lower()
        if "method" in cat:
            return "methodological_limitation"
        if "dataset" in cat or "data" in cat or "benchmark" in cat:
            return "dataset_limitation"
        if "eval" in cat or "reproduc" in cat:
            return "evaluation_limitation"
        if "generalis" in cat or "deploy" in cat or "application" in cat:
            return "application_domain_limitation"
        if "synthesis" in cat or "interdisc" in cat:
            return "unexplored_combination"
        if "empirical" in cat or "performance" in cat:
            return "performance_limitation"
        if "novel" in cat:
            return "research_novelty"
        if "coverage" in cat:
            return "research_coverage"
        return "research_problem"

    def _classify_claim_text(self, text: str, fallback_gap_cat: str) -> str:
        low = (text or "").lower()
        if any(k in low for k in ("dataset", "corpus", "benchmark", "annotation", "sample")):
            return "dataset_limitation"
        if any(k in low for k in ("metric", "ablation", "evaluat", "protocol", "reproduc")):
            return "evaluation_limitation"
        if any(k in low for k in ("latency", "memory", "runtime", "accuracy", "throughput", "scalab", "complex")):
            return "performance_limitation"
        if any(k in low for k in ("combin", "integrat", "together", "hybrid")):
            return "unexplored_combination"
        if any(k in low for k in ("domain", "out-of-distribution", "unseen", "generaliz", "real-world", "deploy")):
            return "application_domain_limitation"
        if any(k in low for k in ("novel", "no prior", "unexplored", "first")):
            return "research_novelty"
        if any(k in low for k in ("limited research", "few studies", "underexplored", "coverage")):
            return "research_coverage"
        if any(k in low for k in ("method", "algorithm", "architecture", "framework", "model")):
            return "methodological_limitation"
        return self._map_gap_category_to_claim_type(fallback_gap_cat)

    def _extract_methods_and_techniques(self, text: str) -> tuple[List[str], List[str]]:
        known_methods = [
            "Retrieval-Augmented Generation", "RAG", "Multi-Agent", "Graph Neural Network", "GNN",
            "Transformer", "Reinforcement Learning", "Knowledge Graph", "Evidence Graph",
            "Contrastive Learning", "Self-Supervised Learning", "Explainable AI", "XAI",
            "Control Barrier Functions", "Monte Carlo Tree Search", "World Models", "Fine-Tuning",
        ]
        found_methods = []
        for m in known_methods:
            if re.search(rf"\b{re.escape(m)}\b", text, re.IGNORECASE):
                found_methods.append(m)

        # Deduplicate while preserving order
        seen = set()
        unique_methods = []
        for m in found_methods:
            if m.lower() not in seen:
                seen.add(m.lower())
                unique_methods.append(m)

        tokens = re.findall(r"\b[A-Za-z][A-Za-z0-9_-]{3,}\b", text)
        stop = {
            "this", "that", "with", "from", "existing", "literature", "research", "limited",
            "gap", "gaps", "method", "methods", "paper", "papers", "study", "studies",
            "approach", "approaches", "across", "retrieved", "analysis",
        }
        techniques = []
        t_seen = {m.lower() for m in unique_methods}
        for tok in tokens:
            low = tok.lower()
            if low not in stop and low not in t_seen:
                t_seen.add(low)
                techniques.append(tok)
        return unique_methods[:5], techniques[:8]

    def _short_subject(self, title: str) -> str:
        clean = re.sub(r"\b(gap|limitation|bottleneck|discrepancy)\b", "", title, flags=re.IGNORECASE).strip()
        return clean[:120] if clean else title[:120]
