"""Zero-Dependency Vector-to-PNG Scientific Chart Generator (Phase 8).

Uses PyMuPDF drawing primitives to render crisp high-DPI horizontal bar charts
and screening funnel diagrams from CanonicalReportDataSnapshot figures, returning
base64-encoded PNG payloads that embed identically across HTML, PDF, and DOCX.
"""

from __future__ import annotations

import base64
from typing import Dict, Any, List, Tuple
import pymupdf


_PALETTE = [
    (0.18, 0.27, 0.56),  # Deep Indigo/Navy
    (0.05, 0.51, 0.49),  # Teal
    (0.75, 0.44, 0.08),  # Amber
    (0.45, 0.29, 0.65),  # Purple
    (0.72, 0.18, 0.22),  # Crimson
    (0.28, 0.36, 0.47),  # Slate
]


def render_horizontal_bar_chart_b64(
    title: str,
    subtitle: str,
    bars: List[Tuple[str, float, str]],
    max_value: float = 100.0,
) -> str:
    """Renders a high-contrast horizontal bar chart to base64 PNG using PyMuPDF."""
    if not bars:
        return ""
    width = 640
    top_pad = 58
    row_h = 30
    bot_pad = 24
    height = max(140, top_pad + len(bars) * row_h + bot_pad)

    doc = pymupdf.open()
    page = doc.new_page(width=width, height=height)

    # Light neutral academic card border & header
    page.draw_rect(pymupdf.Rect(1, 1, width - 1, height - 1), color=(0.80, 0.84, 0.90), fill=(0.985, 0.99, 0.998), width=1.0)
    page.insert_text((16, 22), title[:82], fontsize=11.5, fontname="helv", color=(0.08, 0.12, 0.24))
    page.insert_text((16, 38), subtitle[:98], fontsize=8.5, fontname="helv", color=(0.35, 0.42, 0.52))
    page.draw_line(pymupdf.Point(14, 46), pymupdf.Point(width - 14, 46), color=(0.86, 0.89, 0.94), width=0.8)

    label_x = 16
    bar_x0 = 235
    bar_max_w = 305
    safe_max = max(max_value, 1.0)

    for idx, (label, val, val_label) in enumerate(bars):
        y = top_pad + idx * row_h
        # Label
        page.insert_text((label_x, y + 14), str(label)[:34], fontsize=8.8, fontname="helv", color=(0.15, 0.20, 0.30))
        # Track background
        track = pymupdf.Rect(bar_x0, y + 3, bar_x0 + bar_max_w, y + 19)
        page.draw_rect(track, color=(0.88, 0.90, 0.94), fill=(0.93, 0.95, 0.98), width=0.5)
        # Filled bar
        frac = min(1.0, max(0.0, float(val) / safe_max))
        fill_w = max(2.0 if val > 0 else 0.0, frac * bar_max_w)
        if fill_w > 0:
            col = _PALETTE[idx % len(_PALETTE)]
            bar_rect = pymupdf.Rect(bar_x0, y + 3, bar_x0 + fill_w, y + 19)
            page.draw_rect(bar_rect, color=col, fill=col, width=0)
        # Value label right of bar
        page.insert_text((bar_x0 + bar_max_w + 10, y + 14), str(val_label)[:22], fontsize=8.5, fontname="helv", color=(0.12, 0.16, 0.24))

    pix = page.get_pixmap(dpi=160)
    png_bytes = pix.tobytes("png")
    doc.close()
    return base64.b64encode(png_bytes).decode("ascii")


def build_screening_flow_figure(pop: Dict[str, Any]) -> Dict[str, Any]:
    """Builds a PRISMA-inspired corpus flow figure block from canonical population counts."""
    init_u = pop.get("initial_unique_papers", 0)
    inc = pop.get("included_papers", 0)
    exc = pop.get("excluded_papers", 0)
    nrev = pop.get("needs_review_papers", 0)
    unscr = pop.get("unscreened_initial_papers", 0)
    ft_inc = pop.get("included_evidence", {}).get("fulltext_parsed", 0)
    ext_inc = pop.get("included_evidence", {}).get("structured_extracted", 0)
    ce_p = pop.get("counterevidence_only_papers", 0)

    bars = [
        ("Initial Unique Corpus", float(init_u), f"{init_u} papers (raw: {pop.get('initial_raw_retrieved', init_u)})"),
        ("Included via Screening", float(inc), f"{inc} / {init_u}"),
        ("Excluded via Screening", float(exc), f"{exc} / {init_u}"),
        ("Pending / Needs Review", float(nrev + unscr), f"{nrev + unscr} / {init_u}"),
        ("Included Full-Text Parsed", float(ft_inc), f"{ft_inc} / {max(inc, 1)} included"),
        ("Structured Evidence Extracted", float(ext_inc), f"{ext_inc} / {max(inc, 1)} included"),
        ("Phase 5 Counterevidence Only", float(ce_p), f"{ce_p} audit papers (isolated)"),
    ]
    max_v = max([b[1] for b in bars] + [1.0])
    b64 = render_horizontal_bar_chart_b64(
        title="Figure 1: Screening & Evidence Population Flow (Canonical Snapshot)",
        subtitle=f"Separates Initial Corpus (N={init_u}) from Included Studies (n={inc}) and Phase 5 Counterevidence Discovery (n={ce_p})",
        bars=bars,
        max_value=max_v,
    )
    return {
        "type": "figure",
        "title": "Figure 1: Screening and Evidence Population Flow",
        "caption": f"Population breakdown across Initial Corpus (N={init_u}), Included Studies (n={inc}), and Phase 5 Counterevidence Retrieval (n={ce_p}).",
        "image_b64": b64,
    }


def build_coverage_figure(cov: Any) -> Dict[str, Any]:
    """Builds an 8-dimension coverage bar chart figure block."""
    bars: List[Tuple[str, float, str]] = []
    for d in getattr(cov, "dimensions", []) or []:
        name = str(d.dimension_name).replace("_", " ").title()
        sc = float(d.dimension_score) if d.dimension_score is not None else 0.0
        lbl = f"{sc:.1f}/100" if d.dimension_score is not None else "Not Assessable"
        bars.append((name, sc, lbl))
    b64 = render_horizontal_bar_chart_b64(
        title="Figure 2: Eight-Dimension Literature Coverage Profile (Phase 7)",
        subtitle=f"Overall Completeness: {cov.overall_coverage_score}/100 | Coverage Confidence: {cov.coverage_confidence:.2f} ({cov.coverage_confidence_label})",
        bars=bars,
        max_value=100.0,
    )
    return {
        "type": "figure",
        "title": "Figure 2: Eight-Dimension Literature Coverage Profile",
        "caption": f"Coverage scores across {cov.assessable_dimensions_count}/8 assessable dimensions (overall {cov.overall_coverage_score}/100, confidence {cov.coverage_confidence:.2f}).",
        "image_b64": b64,
    }


def build_gap_distribution_figure(dist: Dict[str, int], total: int) -> Dict[str, Any]:
    """Builds a 6-category final gap classification distribution figure block."""
    labels_map = [
        ("strong_research_opportunity", "Strong Opportunity"),
        ("promising_requires_further_investigation", "Promising (Further Inv.)"),
        ("partially_addressed_research_gap", "Partially Addressed"),
        ("already_addressed_or_substantially_resolved", "Already Addressed"),
        ("insufficiently_supported_research_gap", "Insufficiently Supported"),
        ("inconclusive_due_to_insufficient_coverage", "Inconclusive (Low Cov.)"),
    ]
    bars = [(lbl, float(dist.get(key, 0)), f"{dist.get(key, 0)} / {total}") for key, lbl in labels_map]
    b64 = render_horizontal_bar_chart_b64(
        title="Figure 3: Final Canonical Research-Gap Classification Distribution (Phase 7)",
        subtitle=f"Complete reconciliation across all 6 categories (N={total} unique canonical gaps)",
        bars=bars,
        max_value=float(max(total, 1)),
    )
    return {
        "type": "figure",
        "title": "Figure 3: Canonical Research-Gap Classification Distribution",
        "caption": f"Complete 6-category distribution across N={total} canonical research gap(s).",
        "image_b64": b64,
    }
