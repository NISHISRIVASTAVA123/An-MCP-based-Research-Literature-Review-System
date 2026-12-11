"""Citation and Reference Management Service (Phase 8).

Maintains style-independent canonical [CITE:<paper_id>] markers in stored
report prose and dynamically formats in-text labels and bibliography entries across
APA 7th, IEEE, Harvard, and Vancouver without fabricating missing metadata.
Detects unresolved citations, missing bibliography entries, unused references,
and incomplete bibliographic fields.
"""

import re
from typing import Dict, Any, List, Tuple, Set
from sqlalchemy.orm import Session

from backend.app.models.paper import Paper
from backend.app.models.report import ResearchReport, ReportSection


SUPPORTED_CITATION_STYLES = ("APA", "IEEE", "Harvard", "Vancouver")
CITE_PATTERN = re.compile(r"\[CITE:([A-Za-z0-9_.\-:]+)\]")


def _format_authors_apa(authors: List[str]) -> str:
    if not authors:
        return "Unknown Author"
    if len(authors) == 1:
        return authors[0]
    if len(authors) == 2:
        return f"{authors[0]} & {authors[1]}"
    if len(authors) <= 20:
        return ", ".join(authors[:-1]) + f", & {authors[-1]}"
    return ", ".join(authors[:19]) + ", ... " + authors[-1]


def _format_authors_short(authors: List[str]) -> str:
    if not authors:
        return "Unknown Author"

    def _surname(raw_author: str) -> str:
        clean = (raw_author or "").strip()
        if not clean:
            return "Unknown"
        if "," in clean:
            # "Surname, First Initial."
            return clean.split(",", 1)[0].strip() or "Unknown"
        parts = [p for p in clean.split() if p.lower().rstrip(".") not in {"jr", "sr", "ii", "iii", "iv", "phd", "md"}]
        return parts[-1] if parts else clean.split()[-1]

    first = _surname(authors[0])
    if len(authors) == 1:
        return first
    if len(authors) == 2:
        second = _surname(authors[1])
        return f"{first} & {second}"
    return f"{first} et al."


def _format_authors_ieee(authors: List[str]) -> str:
    if not authors:
        return "Unknown Author"
    if len(authors) <= 3:
        return ", ".join(authors)
    return f"{authors[0]} et al."


class CitationService:
    """Validates and formats report citations dynamically without mutating evidence."""

    def __init__(self, db: Session):
        self.db = db

    def scan_and_build_citations(
        self,
        report: ResearchReport,
        corpus_papers: List[Paper],
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Scans all sections for [CITE:paper_id] tokens, resolves corpus records, and validates consistency."""
        paper_map: Dict[str, Paper] = {p.id: p for p in corpus_papers}

        # Ordered encounter across report sections
        ordered_keys: List[str] = []
        key_sections: Dict[str, List[str]] = {}
        key_counts: Dict[str, int] = {}

        for sec in sorted(report.sections, key=lambda s: s.order_index):
            if sec.section_key == "references":
                continue
            matches = CITE_PATTERN.findall(sec.content_markdown or "")
            for ck in matches:
                if ck not in key_counts:
                    ordered_keys.append(ck)
                    key_counts[ck] = 0
                    key_sections[ck] = []
                key_counts[ck] += 1
                if sec.section_key not in key_sections[ck]:
                    key_sections[ck].append(sec.section_key)

        citation_rows: List[Dict[str, Any]] = []
        unresolved_keys: List[str] = []
        incomplete_metadata_items: List[str] = []

        for idx, ck in enumerate(ordered_keys, start=1):
            paper = paper_map.get(ck) or self.db.get(Paper, ck)
            if not paper:
                unresolved_keys.append(ck)
                citation_rows.append({
                    "paper_id": None,
                    "citation_key": ck,
                    "bibliography_number": idx,
                    "section_keys": key_sections.get(ck, []),
                    "in_text_count": key_counts.get(ck, 0),
                    "is_resolved": False,
                    "is_cited_in_text": True,
                    "is_in_bibliography": False,
                    "has_incomplete_metadata": True,
                    "missing_metadata_fields": ["paper_record_missing"],
                    "in_text_labels": {st: f"[UNRESOLVED:{ck}]" for st in SUPPORTED_CITATION_STYLES},
                    "formatted_entries": {st: f"[UNRESOLVED REFERENCE: {ck}]" for st in SUPPORTED_CITATION_STYLES},
                })
                continue

            missing_fields: List[str] = []
            authors = paper.authors if isinstance(paper.authors, list) and paper.authors else []
            if not authors:
                missing_fields.append("authors")
            if not paper.publication_year:
                missing_fields.append("publication_year")
            if not paper.venue:
                missing_fields.append("venue")
            if not paper.doi:
                missing_fields.append("doi")

            if missing_fields:
                incomplete_metadata_items.append(
                    f"Paper '{paper.title[:60]}' ({paper.id}) missing: {', '.join(missing_fields)}"
                )

            year_str = str(paper.publication_year) if paper.publication_year else "n.d."
            short_auth = _format_authors_short(authors)
            venue_str = paper.venue or "Venue not reported"
            doi_suffix = f" https://doi.org/{paper.doi}" if paper.doi else (f" {paper.url}" if paper.url else " [DOI unavailable]")
            inc_tag = f" [Incomplete metadata: {', '.join(missing_fields)}]" if missing_fields else ""

            in_text = {
                "APA": f"({short_auth}, {year_str})",
                "Harvard": f"({short_auth} {year_str})",
                "IEEE": f"[{idx}]",
                "Vancouver": f"({idx})",
            }
            formatted = {
                "APA": f"{_format_authors_apa(authors)} ({year_str}). {paper.title}. *{venue_str}*.{doi_suffix}{inc_tag}",
                "Harvard": f"{_format_authors_apa(authors)} {year_str}, '{paper.title}', *{venue_str}*.{doi_suffix}{inc_tag}",
                "IEEE": f"[{idx}] {_format_authors_ieee(authors)}, \"{paper.title},\" *{venue_str}*, {year_str}.{(' doi: ' + paper.doi) if paper.doi else ' [DOI unavailable]'}{inc_tag}",
                "Vancouver": f"{idx}. {_format_authors_ieee(authors)}. {paper.title}. {venue_str}. {year_str}.{(' doi:' + paper.doi) if paper.doi else ''}{inc_tag}",
            }

            citation_rows.append({
                "paper_id": paper.id,
                "citation_key": ck,
                "bibliography_number": idx,
                "section_keys": key_sections.get(ck, []),
                "in_text_count": key_counts.get(ck, 0),
                "is_resolved": True,
                "is_cited_in_text": True,
                "is_in_bibliography": True,
                "has_incomplete_metadata": bool(missing_fields),
                "missing_metadata_fields": missing_fields,
                "in_text_labels": in_text,
                "formatted_entries": formatted,
            })

        # Detect any corpus papers that were never cited in-text (informational warning)
        cited_ids: Set[str] = {r["paper_id"] for r in citation_rows if r["paper_id"]}
        uncited_corpus_papers = [
            {"paper_id": p.id, "title": p.title}
            for p in corpus_papers
            if p.id not in cited_ids
        ]

        summary = {
            "total_in_text_citations": sum(key_counts.values()),
            "unique_cited_papers": len(ordered_keys),
            "unresolved_citations": unresolved_keys,
            "incomplete_metadata_warnings": incomplete_metadata_items,
            "uncited_corpus_papers_count": len(uncited_corpus_papers),
            "uncited_corpus_papers": uncited_corpus_papers[:15],
            "passed": len(unresolved_keys) == 0,
        }
        return citation_rows, summary

    def render_text_with_style(
        self,
        markdown_text: str,
        citations: List[Any],
        style: str = "APA",
    ) -> str:
        """Replaces canonical [CITE:<key>] tags with styled in-text citations dynamically."""
        chosen = style if style in SUPPORTED_CITATION_STYLES else "APA"
        cit_map = {c.citation_key: c for c in citations}

        def _repl(match: re.Match) -> str:
            key = match.group(1)
            cit = cit_map.get(key)
            if not cit:
                return f"[UNRESOLVED:{key}]"
            return cit.in_text_labels.get(chosen) or f"[{cit.bibliography_number}]"

        return CITE_PATTERN.sub(_repl, markdown_text or "")

    def build_bibliography_markdown(self, citations: List[Any], style: str = "APA") -> Tuple[str, List[Dict[str, Any]]]:
        """Builds clean formatted bibliography markdown and AST list items."""
        chosen = style if style in SUPPORTED_CITATION_STYLES else "APA"
        cited_only = [
            c for c in citations
            if (c.is_in_bibliography or not c.is_resolved)
        ]
        if chosen == "APA":
            resolved_or_all = sorted(
                cited_only,
                key=lambda c: ((c.formatted_entries or {}).get("APA", "").lower(), c.bibliography_number),
            )
        else:
            resolved_or_all = sorted(cited_only, key=lambda c: c.bibliography_number)
        if not resolved_or_all:
            msg = "No publications were cited in this report scope."
            return msg, [{"type": "paragraph", "text": msg}]

        lines: List[str] = []
        items: List[str] = []
        for cit in resolved_or_all:
            if not cit.is_in_bibliography and cit.is_resolved:
                continue
            entry = cit.formatted_entries.get(chosen) or cit.formatted_entries.get("APA") or cit.citation_key
            lines.append(f"- {entry}")
            items.append(entry)

        return "\n".join(lines), [{"type": "list", "ordered": chosen in ("IEEE", "Vancouver"), "items": items}]
