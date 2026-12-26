"""Literature Search Orchestration Service.

Concurrently executes searches across independent provider adapters, collects raw metadata,
resiliently tolerates single-provider failures, normalizes schema, deduplicates records,
and persists results to database.
"""

import asyncio
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.logging import logger
from backend.app.models.paper import Paper
from backend.app.models.research_request import ResearchRequest
from backend.app.models.search_strategy import SearchStrategy, StrategyQuery
from backend.app.services.providers.base_provider import BaseAcademicProvider, RawPaperRecord
from backend.app.services.workflow.budget_manager import BudgetExceededError
from backend.app.services.providers.openalex_provider import OpenAlexProvider
from backend.app.services.providers.semantic_scholar_provider import SemanticScholarProvider
from backend.app.services.providers.crossref_provider import CrossrefProvider
from backend.app.services.providers.arxiv_provider import ArxivProvider
from backend.app.services.literature.normalization_service import NormalizationService
from backend.app.services.literature.deduplication_service import DeduplicationService
from backend.app.services.persistence.project_mutation import project_mutation
from backend.app.services.persistence.repositories import (
    PaperRepository,
    SearchExecutionRepository,
)


class LiteratureSearchService:
    """Orchestrates multi-source academic retrieval pipeline."""

    def __init__(self):
        # Register independent provider adapters
        self.providers: Dict[str, BaseAcademicProvider] = {
            "openalex": OpenAlexProvider(),
            "semantic_scholar": SemanticScholarProvider(),
            "crossref": CrossrefProvider(),
            "arxiv": ArxivProvider(),
        }
        self.normalizer = NormalizationService()
        self.deduplicator = DeduplicationService()

    @staticmethod
    def _corpus_selection_sort_key(np: Any) -> Tuple:
        """Deterministic selection priority when pruning deduplicated initial-search candidates to max_papers."""
        in_tf = 1 if getattr(np, "in_timeframe", True) else 0
        has_abs = 1 if getattr(np, "has_abstract", False) else 0
        sources_n = len(getattr(np, "sources", []) or [])
        has_doi = 1 if getattr(np, "doi", None) else 0
        has_pdf = 1 if getattr(np, "pdf_url", None) else 0
        meta_richness = sources_n + has_doi + has_pdf
        citations = int(getattr(np, "citation_count", 0) or 0)
        norm_title = str(getattr(np, "normalized_title", "") or getattr(np, "title", "") or "").lower()
        doi_str = str(getattr(np, "doi", "") or "").lower()
        id_str = str(getattr(np, "id", "") or "")
        return (-in_tf, -has_abs, -meta_richness, -citations, norm_title, doi_str, id_str)

    async def execute_search(
        self,
        db: Session,
        request: ResearchRequest,
        queries_to_run: Optional[List[StrategyQuery]] = None,
        max_papers_per_provider: Optional[int] = None,
        enforce_global_canonical_cap: bool = True,
    ) -> Dict[str, Any]:
        """
        Executes parallel search across configured providers.
        Guarantees that temporary failure of one source does not crash the search workflow.
        """
        req_id = request.id
        req_max_papers = request.max_papers
        req_start_year = request.start_year
        req_end_year = request.end_year

        # Determine queries to execute
        if queries_to_run is None:
            if not request.strategy or not request.strategy.queries:
                raise ValueError("No search strategy or queries configured for this research request.")
            queries_to_run = [q for q in request.strategy.queries if q.is_enabled]

        if not queries_to_run:
            raise ValueError("No active/enabled search queries to execute.")

        limit_per_source = max_papers_per_provider or min(req_max_papers, 30)

        # Prepare coroutines for enabled queries
        tasks = []
        task_metadata = []

        for q in queries_to_run:
            target = q.target_database.lower()
            provider = self.providers.get(target)
            if provider:
                tasks.append(
                    provider.search(
                        query=q.query_text,
                        start_year=req_start_year,
                        end_year=req_end_year,
                        limit=limit_per_source,
                    )
                )
                task_metadata.append((target, q.query_text))
            else:
                logger.warning(f"Unknown target provider: {target}")

        logger.info(f"Executing {len(tasks)} queries across academic providers for request: {req_id}")

        # Execute concurrently with error isolation (but propagate BudgetExceededError cleanly)
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for res in results:
            if isinstance(res, BudgetExceededError):
                raise res

        raw_records: List[RawPaperRecord] = []
        provider_statuses: Dict[str, Dict[str, Any]] = {}
        executed_queries_list: List[str] = []

        for (target, query_str), res in zip(task_metadata, results):
            executed_queries_list.append(f"[{target.upper()}] {query_str}")
            st = provider_statuses.setdefault(
                target,
                {
                    "status": "success",
                    "retrieved_count": 0,
                    "queries_total": 0,
                    "queries_succeeded": 0,
                    "queries_failed": 0,
                    "error": None,
                },
            )
            st["queries_total"] += 1
            if isinstance(res, Exception):
                logger.error(f"Provider '{target}' query failed: {res}")
                st["queries_failed"] += 1
                st["error"] = str(res)
            else:
                count = len(res)
                logger.info(f"Provider '{target}' returned {count} records.")
                raw_records.extend(res)
                st["queries_succeeded"] += 1
                st["retrieved_count"] += count

        for st in provider_statuses.values():
            if st["queries_failed"] > 0 and st["queries_succeeded"] == 0 and st["retrieved_count"] == 0:
                st["status"] = "failed"
            elif st["queries_failed"] > 0:
                st["status"] = "partial_failure"
            else:
                st["status"] = "success"

        total_raw = len(raw_records)

        # Step 1: Normalize all raw records with timeframe & research-article checks
        normalized_papers = self.normalizer.normalize_records(
            raw_records,
            start_year=req_start_year,
            end_year=req_end_year,
            paper_origin="initial_search",
        )
        # Filter non-research paratext front matter while keeping audit count
        research_papers = [p for p in normalized_papers if p.is_research_article]

        # Step 2: Deduplicate within batch and apply explicit global initial canonical corpus control
        unique_papers, duplicates_removed = self.deduplicator.deduplicate(research_papers)
        total_unique_in_batch = len(unique_papers)

        overall_status = "completed"
        statuses = [s.get("status") for s in provider_statuses.values()]
        if statuses and all(st == "failed" for st in statuses):
            overall_status = "failed"
        elif any(st in ("failed", "partial_failure") for st in statuses):
            overall_status = "partial_failure"

        # Drop clean read-only snapshots before write-first lock acquisition (avoids WAL BUSY_SNAPSHOT)
        if db.in_transaction() and not (db.new or db.dirty or db.deleted):
            db.rollback()

        with project_mutation(db, request_id=req_id) as unit:
            fresh_req = unit.get(ResearchRequest, req_id)
            effective_max_papers = fresh_req.max_papers if fresh_req is not None else req_max_papers
            existing_papers = list(
                unit.scalars(select(Paper).where(Paper.request_id == req_id)).all()
            )
            existing_initial_count = sum(
                1 for p in existing_papers if getattr(p, "paper_origin", "initial_search") == "initial_search"
            )
            existing_by_id = {p.id: p for p in existing_papers}
            existing_by_doi = {p.doi.strip().lower(): p for p in existing_papers if p.doi}
            existing_by_title = {
                p.normalized_title.strip().lower(): p
                for p in existing_papers
                if p.normalized_title
            }

            matched_existing = []
            genuinely_new = []
            for np in unique_papers:
                scoped_id = f"{np.id}_{req_id[:8]}"
                norm_doi = str(np.doi).strip().lower() if getattr(np, "doi", None) else ""
                norm_title = str(np.normalized_title).strip().lower() if getattr(np, "normalized_title", None) else ""
                existing_match = (
                    existing_by_id.get(np.id)
                    or existing_by_id.get(scoped_id)
                    or (existing_by_doi.get(norm_doi) if norm_doi else None)
                    or (existing_by_title.get(norm_title) if norm_title and len(norm_title) > 8 else None)
                )
                if existing_match is not None:
                    # Re-align np.id to existing DB ID so save_normalized_papers merges cleanly without duplicating
                    np.id = existing_match.id
                    matched_existing.append(np)
                else:
                    genuinely_new.append(np)

            genuinely_new.sort(key=self._corpus_selection_sort_key)

            capped_by_corpus_limit = 0
            cap_enabled = bool(enforce_global_canonical_cap)
            if not cap_enabled:
                logger.warning(
                    f"Global canonical initial corpus cap explicitly DISABLED for request={req_id} "
                    f"(declared max_papers={effective_max_papers})."
                )
            global_cap = int(effective_max_papers) if cap_enabled and effective_max_papers else None
            if global_cap is not None and global_cap > 0:
                remaining_slots = max(0, global_cap - existing_initial_count)
                if len(genuinely_new) > remaining_slots:
                    capped_by_corpus_limit = len(genuinely_new) - remaining_slots
                    genuinely_new = genuinely_new[:remaining_slots]

            selected_papers = matched_existing + genuinely_new
            total_unique = len(selected_papers)

            logger.info(
                f"Retrieval summary: Raw={total_raw}, NonResearchFiltered={len(normalized_papers)-len(research_papers)}, "
                f"UniqueInBatch={total_unique_in_batch}, Selected={total_unique}, Capped={capped_by_corpus_limit}, "
                f"CapEnabled={cap_enabled}, Duplicates={duplicates_removed}"
            )

            # Step 3: Persist to Database atomically under the project write lock
            paper_repo = PaperRepository(unit)
            execution_repo = SearchExecutionRepository(unit)
            new_saved, updated = paper_repo.save_normalized_papers(req_id, selected_papers)
            canonical_initial_after = int(
                unit.scalar(
                    select(func.count(Paper.id)).where(
                        Paper.request_id == req_id,
                        Paper.paper_origin == "initial_search",
                    )
                )
                or 0
            )

            # Step 4: Record Execution History
            execution = execution_repo.create(
                request_id=req_id,
                status=overall_status,
                total_raw=total_raw,
                total_unique=total_unique,
                total_duplicates=duplicates_removed,
                provider_statuses=provider_statuses,
                queries_executed=executed_queries_list,
                enforce_global_canonical_cap=cap_enabled,
            )
            execution_id = execution.id

        return {
            "execution_id": execution_id,
            "status": overall_status,
            "total_raw_retrieved": total_raw,
            "total_unique_in_batch": total_unique_in_batch,
            "total_unique_papers": total_unique,
            "total_duplicates_removed": duplicates_removed,
            "capped_by_corpus_limit": capped_by_corpus_limit,
            "global_initial_corpus_cap": global_cap,
            "enforce_global_canonical_cap": cap_enabled,
            "canonical_initial_papers_count": canonical_initial_after,
            "new_papers_saved": new_saved,
            "papers_updated": updated,
            "provider_statuses": provider_statuses,
            "queries_executed": executed_queries_list,
        }

