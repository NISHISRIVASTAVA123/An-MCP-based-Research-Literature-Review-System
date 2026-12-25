"""Unified Publication-Grade Multi-Format Report & Audit Export Service (Phase 8).

Consumes canonical AST `content_blocks` stored per `ReportSection`, programmatic
chart figures, and `CitationService` mappings to render:
- Markdown (`.md`)
- Sanitized HTML (`.html`) with Table of Contents and clickable bibliography anchors
- PDF (`.pdf`) via PyMuPDF with proportional fixed-layout tables (zero column
  overflow), repeated headers, page numbers, and navigable PDF outline bookmarks
- DOCX (`.docx`) OOXML package with proportional column widths matching A4 layout
- Separate Supplementary Evidence Audit bundle (`.json`, `.md`, `.pdf`)

Guarantees failed exports never corrupt or overwrite underlying reports.
"""

import os
import re
import json
import html
import hashlib
import zipfile
from io import BytesIO
from datetime import datetime, timezone
from typing import Dict, Any, List, Tuple, Optional
from xml.sax.saxutils import escape as xml_escape

import pymupdf

from backend.app.models.report import ResearchReport
from backend.app.services.reporting.citation_service import CitationService, SUPPORTED_CITATION_STYLES


EXPORT_ROOT = os.path.abspath(os.environ.get("RESEARCHMIND_EXPORT_DIR", os.path.join("data", "report_exports")))

SUPPORTED_EXPORT_FORMATS = ("markdown", "html", "pdf", "docx", "audit_json", "audit_markdown", "audit_pdf")


def _compute_col_widths_pct(headers: List[str]) -> List[int]:
    """Allocates proportional column widths summing cleanly to 100% so tables never clip."""
    if not headers:
        return []
    weights: List[float] = []
    for h in headers:
        hl = str(h).lower()
        if any(k in hl for k in ("year", "rank", "priority", "score")):
            weights.append(0.9)
        elif any(k in hl for k in ("evidence", "status", "outcome", "strength", "confidence", "impact", "relevance", "eligibility")):
            weights.append(1.4)
        elif any(k in hl for k in ("study", "publication", "claim", "opportunity", "title", "question", "dimension")):
            weights.append(2.2)
        elif any(k in hl for k in ("findings", "rationale", "limitation", "contribution", "observations", "summary", "answer", "value")):
            weights.append(2.5)
        else:
            weights.append(1.6)
    tot = sum(weights) or 1.0
    pcts = [max(7, int(round((w / tot) * 100))) for w in weights]
    diff = 100 - sum(pcts)
    if pcts:
        max_i = pcts.index(max(pcts))
        pcts[max_i] = max(7, pcts[max_i] + diff)
    return pcts


class ReportExportService:
    """Renders canonical Report ASTs to PDF, DOCX, Markdown, HTML, and Audit Bundles cleanly offline."""

    def __init__(self, citation_service: CitationService, export_root: str = EXPORT_ROOT):
        self.citation_svc = citation_service
        self.export_root = export_root

    def export_report(
        self,
        report: ResearchReport,
        export_format: str,
        citation_style: str | None = None,
        ctx: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        fmt = export_format.lower().strip()
        if fmt == "md":
            fmt = "markdown"
        if fmt not in SUPPORTED_EXPORT_FORMATS:
            return {
                "status": "failed",
                "export_format": export_format,
                "citation_style": citation_style or report.citation_style,
                "file_name": f"failed_export_{report.id[:8]}.txt",
                "media_type": "text/plain",
                "file_size_bytes": 0,
                "file_path": None,
                "file_hash_sha256": None,
                "error_message": f"Unsupported export format '{export_format}'. Supported: {SUPPORTED_EXPORT_FORMATS}",
            }

        style = citation_style if citation_style in SUPPORTED_CITATION_STYLES else report.citation_style
        if style not in SUPPORTED_CITATION_STYLES:
            style = "APA"

        try:
            ext_map = {
                "markdown": "md",
                "html": "html",
                "pdf": "pdf",
                "docx": "docx",
                "audit_json": "audit.json",
                "audit_markdown": "audit.md",
                "audit_pdf": "audit.pdf",
            }
            mime_map = {
                "markdown": "text/markdown; charset=utf-8",
                "html": "text/html; charset=utf-8",
                "pdf": "application/pdf",
                "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "audit_json": "application/json; charset=utf-8",
                "audit_markdown": "text/markdown; charset=utf-8",
                "audit_pdf": "application/pdf",
            }
            safe_slug = re.sub(r"[^a-zA-Z0-9_\-]+", "_", (report.title or "report")[:40]).strip("_") or "research_report"
            file_name = f"{safe_slug}_v{report.report_version}_{style}.{ext_map[fmt]}"
            target_dir = os.path.join(self.export_root, report.id)
            os.makedirs(target_dir, exist_ok=True)
            target_path = os.path.join(target_dir, file_name)

            if fmt.startswith("audit_"):
                audit_payload = self._build_supplementary_audit_payload(report, ctx)
                if fmt == "audit_json":
                    raw_bytes = json.dumps(audit_payload, indent=2, default=str).encode("utf-8")
                elif fmt == "audit_markdown":
                    raw_bytes = self._render_audit_markdown(report, audit_payload).encode("utf-8")
                else:
                    audit_md = self._render_audit_markdown(report, audit_payload)
                    audit_html = self._wrap_audit_html(report, audit_payload)
                    raw_bytes = self._html_to_pdf_bytes(
                        audit_html,
                        header_text=f"Supplementary Evidence Audit | v{report.report_version}",
                        toc_titles=["1. Reproducibility Manifest", "2. Screening Audit", "3. Counterevidence Audit", "4. Claim Verification Ledger"],
                    )
            else:
                sections_data = self._prepare_styled_sections(report, style)
                if fmt == "markdown":
                    raw_bytes = self._render_markdown(report, sections_data, style).encode("utf-8")
                elif fmt == "html":
                    raw_bytes = self._render_html(report, sections_data, style).encode("utf-8")
                elif fmt == "pdf":
                    raw_bytes = self._render_pdf(report, sections_data, style)
                else:
                    raw_bytes = self._render_docx(report, sections_data, style)

            with open(target_path, "wb") as f:
                f.write(raw_bytes)

            sha = hashlib.sha256(raw_bytes).hexdigest()
            return {
                "status": "completed",
                "export_format": fmt,
                "citation_style": style,
                "file_path": target_path,
                "file_name": file_name,
                "media_type": mime_map[fmt],
                "file_size_bytes": len(raw_bytes),
                "file_hash_sha256": sha,
                "error_message": None,
            }
        except Exception as e:
            return {
                "status": "failed",
                "export_format": fmt,
                "citation_style": style,
                "file_path": None,
                "file_name": f"failed_{report.id[:8]}.{fmt}",
                "media_type": "application/octet-stream",
                "file_size_bytes": 0,
                "file_hash_sha256": None,
                "error_message": f"Export failed gracefully without altering report: {e}",
            }

    # ==========================================
    # Shared Styled AST Assembly
    # ==========================================

    def _prepare_styled_sections(self, report: ResearchReport, style: str) -> List[Dict[str, Any]]:
        citations = list(report.citations)
        sections = sorted(report.sections, key=lambda s: s.order_index)
        prepared: List[Dict[str, Any]] = []

        for sec in sections:
            if sec.section_key == "references":
                bib_md, bib_blocks = self.citation_svc.build_bibliography_markdown(citations, style)
                blocks = [{"type": "heading", "level": 2, "text": sec.title}, *bib_blocks]
                prepared.append({
                    "section_key": sec.section_key,
                    "title": sec.title,
                    "blocks": blocks,
                    "markdown": f"## {sec.title}\n\n{bib_md}",
                })
                continue

            styled_blocks: List[Dict[str, Any]] = []
            for blk in (sec.content_blocks or []):
                copy_blk = dict(blk)
                btype = copy_blk.get("type")
                if btype in ("paragraph", "callout", "heading"):
                    copy_blk["text"] = self.citation_svc.render_text_with_style(copy_blk.get("text", ""), citations, style)
                elif btype == "list":
                    copy_blk["items"] = [
                        self.citation_svc.render_text_with_style(str(it), citations, style)
                        for it in copy_blk.get("items", [])
                    ]
                elif btype == "table":
                    copy_blk["rows"] = [
                        [self.citation_svc.render_text_with_style(str(cell), citations, style) for cell in row]
                        for row in copy_blk.get("rows", [])
                    ]
                styled_blocks.append(copy_blk)

            styled_md = self.citation_svc.render_text_with_style(sec.content_markdown or "", citations, style)
            if not styled_blocks and styled_md:
                styled_blocks = [{"type": "heading", "level": 2, "text": sec.title}, {"type": "paragraph", "text": styled_md}]
            prepared.append({"section_key": sec.section_key, "title": sec.title, "blocks": styled_blocks, "markdown": styled_md})

        return prepared

    # ==========================================
    # Renderers (Markdown, HTML, PDF, DOCX)
    # ==========================================

    def _render_markdown(self, report: ResearchReport, sections_data: List[Dict[str, Any]], style: str) -> str:
        header = (
            f"<!-- Report ID: {report.id} | Version: {report.report_version} | Style: {style} | Scope: {report.report_scope} -->\n\n"
        )
        body = "\n\n---\n\n".join(s["markdown"] for s in sections_data if s["markdown"])
        return header + body + "\n"

    def _render_html(self, report: ResearchReport, sections_data: List[Dict[str, Any]], style: str) -> str:
        label_to_id = {
            c.in_text_labels.get(style, ""): c.citation_key
            for c in report.citations if c.in_text_labels.get(style)
        }
        cited_only = [c for c in report.citations if (c.is_in_bibliography or not c.is_resolved)]
        if style == "APA":
            cit_sorted = sorted(
                cited_only,
                key=lambda c: ((c.formatted_entries or {}).get("APA", "").lower(), c.bibliography_number),
            )
        else:
            cit_sorted = sorted(cited_only, key=lambda x: x.bibliography_number)

        def _fmt_inline(raw_txt: str, link_cites: bool = True) -> str:
            esc = html.escape(raw_txt or "")
            esc = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", esc)
            esc = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", esc)
            esc = re.sub(r"`([^`]+)`", r"<code>\1</code>", esc)
            if link_cites:
                for lbl, ck in label_to_id.items():
                    if lbl:
                        lbl_esc = html.escape(lbl)
                        esc = esc.replace(lbl_esc, f'<a href="#ref-{html.escape(ck)}" class="cite-link">{lbl_esc}</a>')
            return esc

        # Build concise 2-column Table of Contents table so all entries fit comfortably on Page 1
        toc_links = [
            f'<a href="#sec-{html.escape(s["section_key"])}">{html.escape(s["title"])}</a>'
            for s in sections_data if s["section_key"] != "title_page"
        ]
        toc_rows_html = ""
        if len(toc_links) >= 3:
            half = (len(toc_links) + 1) // 2
            left_col = toc_links[:half]
            right_col = toc_links[half:]
            row_trs = []
            for r_i in range(half):
                l_cell = left_col[r_i] if r_i < len(left_col) else ""
                r_cell = right_col[r_i] if r_i < len(right_col) else ""
                row_trs.append(f'<tr><td style="border:none;padding:2pt 6pt;">{l_cell}</td><td style="border:none;padding:2pt 6pt;">{r_cell}</td></tr>')
            toc_rows_html = "".join(row_trs)
        toc_html = (
            f'<nav class="toc"><h2>Table of Contents</h2><table class="toc-tbl"><tbody>{toc_rows_html}</tbody></table></nav>'
        ) if toc_rows_html else ""

        sec_html: List[str] = []
        for s_idx, s in enumerate(sections_data):
            parts: List[str] = []
            for b in s["blocks"]:
                btype = b.get("type")
                if btype == "heading":
                    lvl = min(6, max(1, int(b.get("level", 2))))
                    parts.append(f"<h{lvl}>{_fmt_inline(b.get('text', ''), False)}</h{lvl}>")
                elif btype == "paragraph":
                    for para in str(b.get("text", "")).split("\n\n"):
                        if para.strip():
                            parts.append(f"<p>{_fmt_inline(para)}</p>")
                elif btype == "callout":
                    parts.append(
                        f'<div class="callout"><strong>{html.escape(str(b.get("label", "Note")))}:</strong> '
                        f'{_fmt_inline(b.get("text", ""))}</div>'
                    )
                elif btype == "figure":
                    b64 = b.get("image_b64") or ""
                    cap = html.escape(str(b.get("caption") or b.get("title") or ""))
                    if b64:
                        parts.append(
                            f'<figure><img src="data:image/png;base64,{b64}" alt="{cap}"/>'
                            f'<figcaption>{cap}</figcaption></figure>'
                        )
                elif btype == "list":
                    tag = "ol" if b.get("ordered") else "ul"
                    lis = []
                    for idx, it in enumerate(b.get("items", [])):
                        id_attr = ""
                        if s["section_key"] == "references" and idx < len(cit_sorted):
                            id_attr = f' id="ref-{html.escape(cit_sorted[idx].citation_key)}"'
                        lis.append(f"<li{id_attr}>{_fmt_inline(str(it), False)}</li>")
                    parts.append(f"<{tag}>{''.join(lis)}</{tag}>")
                elif btype == "table":
                    headers = b.get("headers", [])
                    rows = b.get("rows", [])
                    pcts = _compute_col_widths_pct([str(h) for h in headers])
                    colgroup = "<colgroup>" + "".join(f'<col style="width:{w}%"/>' for w in pcts) + "</colgroup>"
                    ths = "".join(f"<th>{html.escape(str(h))}</th>" for h in headers)
                    trs = "".join(
                        "<tr>" + "".join(f"<td>{_fmt_inline(str(c))}</td>" for c in r) + "</tr>"
                        for r in rows
                    )
                    parts.append(f"<table>{colgroup}<thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table>")
            sec_cls = ' class="title-page"' if s["section_key"] == "title_page" else ""
            sec_html.append(f'<section id="sec-{html.escape(s["section_key"])}"{sec_cls}>' + "\n".join(parts) + "</section>")
            if s_idx == 0 and toc_html:
                sec_html.append(toc_html)

        safe_title = html.escape(report.title or "Research Report")
        return f"""<!DOCTYPE html>
<html lang="{html.escape(report.language or 'en')}">
<head>
<meta charset="utf-8"/>
<title>{safe_title}</title>
<style>
  body {{ font-family: Georgia, 'Times New Roman', 'DejaVu Serif', serif; color: #1e293b; max-width: 900px; margin: 1.5rem auto; line-height: 1.5; font-size: 10.5pt; padding: 0 1rem; }}
  h1 {{ font-size: 17pt; color: #0f172a; border-bottom: 2px solid #1e1b4b; padding-bottom: 6pt; margin-bottom: 10pt; break-after: avoid; }}
  h2 {{ font-size: 13.5pt; color: #1e1b4b; margin-top: 16pt; margin-bottom: 6pt; border-bottom: 1px solid #cbd5e1; padding-bottom: 3pt; break-after: avoid; }}
  h3 {{ font-size: 11.5pt; color: #334155; margin-top: 11pt; margin-bottom: 4pt; break-after: avoid; }}
  p {{ margin: 5pt 0; text-align: left; }}
  ul, ol {{ margin: 4pt 0 8pt 16pt; padding-left: 8pt; }}
  li {{ margin-bottom: 3pt; }}
  .toc {{ background: #f8fafc; border: 1px solid #cbd5e1; padding: 8pt 12pt; margin: 10pt 0; break-inside: avoid; break-after: page; }}
  .toc h2 {{ margin-top: 0; margin-bottom: 4pt; font-size: 11.5pt; border-bottom: none; }}
  .toc-tbl {{ width: 100%; border-spacing: 0; margin: 0; font-size: 9pt; }}
  .toc a {{ color: #1e3a8a; text-decoration: none; }}
  .callout {{ background: #f8fafc; border-left: 3.5pt solid #3730a3; padding: 7pt 10pt; margin: 8pt 0; font-size: 9.8pt; break-inside: avoid; }}
  figure {{ margin: 10pt 0; text-align: center; break-inside: avoid; }}
  figure img {{ width: 100%; max-width: 490pt; height: auto; display: block; margin: 0 auto; }}
  figcaption {{ font-size: 8.8pt; color: #475569; margin-top: 4pt; font-style: italic; }}
  table {{ border-spacing: 0; table-layout: fixed; width: 100%; margin: 8pt 0 12pt 0; font-size: 8.6pt; }}
  thead {{ display: table-header-group; break-after: avoid; }}
  tr {{ break-inside: avoid; }}
  th, td {{ border-bottom: 0.75pt solid #cbd5e1; border-right: 0.5pt solid #e2e8f0; border-left: 0.5pt solid #e2e8f0; padding: 4pt 5pt; text-align: left; vertical-align: top; overflow-wrap: anywhere; word-break: break-word; }}
  th {{ border-top: 1pt solid #1e1b4b; border-bottom: 1.25pt solid #1e1b4b; background: #eef2ff; color: #1e1b4b; font-weight: 700; }}
  .cite-link {{ color: #3730a3; text-decoration: none; font-weight: 600; }}
  code {{ background: #f1f5f9; padding: 1pt 3pt; border-radius: 2pt; font-size: 8.5pt; }}
  section {{ margin-bottom: 12pt; }}
</style>
</head>
<body>
<div style="font-size:8pt;color:#64748b;margin-bottom:8pt;">Report v{report.report_version} | Citation Style: {html.escape(style)} | Scope: {html.escape(report.report_scope)}</div>
{''.join(sec_html)}
</body>
</html>"""

    def _html_to_pdf_bytes(
        self,
        html_doc: str,
        header_text: str,
        toc_titles: Optional[List[str]] = None,
    ) -> bytes:
        mediabox = pymupdf.paper_rect("a4")
        # 20mm margins (~56pt left/right, 52pt top/bottom)
        where = mediabox + (54, 50, -54, -50)
        raw_buf = BytesIO()
        writer = pymupdf.DocumentWriter(raw_buf)
        story = pymupdf.Story(html=html_doc)
        story.write(writer, lambda rect_num, filled: (mediabox, where, None))
        writer.close()

        doc = pymupdf.open(stream=raw_buf.getvalue(), filetype="pdf")
        for idx, page in enumerate(doc, start=1):
            page.insert_text(
                (54, 30),
                header_text[:78],
                fontsize=8,
                color=(0.38, 0.43, 0.52),
            )
            page.insert_text(
                (mediabox.width / 2 - 24, mediabox.height - 26),
                f"Page {idx} of {doc.page_count}",
                fontsize=8.5,
                color=(0.35, 0.4, 0.5),
            )

        # Build navigable PDF bookmarks matching headings discovered on rendered pages
        if toc_titles:
            toc_entries: List[List[Any]] = []
            search_idx = 0
            for t in toc_titles:
                short_t = t.strip()
                if not short_t:
                    continue
                found_pg = None
                for p_i in range(search_idx, doc.page_count):
                    txt = doc[p_i].get_text("text")
                    if short_t in txt or (len(short_t) > 18 and short_t[:18] in txt):
                        found_pg = p_i + 1
                        search_idx = p_i
                        break
                if found_pg is not None:
                    toc_entries.append([1, short_t[:80], found_pg])
            if toc_entries:
                doc.set_toc(toc_entries)

        try:
            doc.subset_fonts()
        except Exception:
            pass
        final_buf = BytesIO()
        doc.save(final_buf, garbage=4, deflate=True, clean=True)
        doc.close()
        return final_buf.getvalue()

    def _render_pdf(self, report: ResearchReport, sections_data: List[Dict[str, Any]], style: str) -> bytes:
        html_doc = self._render_html(report, sections_data, style)
        toc_titles = [s["title"] for s in sections_data if s["section_key"] != "title_page"]
        raw_t = (report.title or "Research Report").strip()
        if len(raw_t) > 58:
            short_t = raw_t[:58].rsplit(" ", 1)[0].rstrip(".,;:-") + "..."
        else:
            short_t = raw_t
        header_txt = f"{short_t}  |  v{report.report_version} ({style})"
        return self._html_to_pdf_bytes(html_doc, header_txt, toc_titles=toc_titles)

    def _render_docx(self, report: ResearchReport, sections_data: List[Dict[str, Any]], style: str) -> bytes:
        """Pure-Python OOXML (.docx) generator preserving Headings, Paragraphs, Lists & proportional Tables."""
        body_xml: List[str] = []

        def _p(text: str, p_style: str | None = None, bold: bool = False) -> str:
            clean = re.sub(r"\*\*([^*]+)\*\*", r"\1", str(text or "")).replace("`", "")
            style_xml = f'<w:pPr><w:pStyle w:val="{xml_escape(p_style)}"/></w:pPr>' if p_style else ""
            rpr_xml = "<w:rPr><w:b/></w:rPr>" if bold else ""
            return f'<w:p>{style_xml}<w:r>{rpr_xml}<w:t xml:space="preserve">{xml_escape(clean)}</w:t></w:r></w:p>'

        for s_idx, s in enumerate(sections_data):
            if s_idx == 1:
                body_xml.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
            for b in s["blocks"]:
                btype = b.get("type")
                if btype == "heading":
                    lvl = min(3, max(1, int(b.get("level", 2))))
                    body_xml.append(_p(b.get("text", ""), f"Heading{lvl}"))
                elif btype == "paragraph":
                    for para in str(b.get("text", "")).split("\n\n"):
                        if para.strip():
                            body_xml.append(_p(para))
                elif btype == "callout":
                    body_xml.append(_p(f"[{b.get('label', 'Note')}] {b.get('text', '')}", bold=True))
                elif btype == "figure":
                    cap = b.get("caption") or b.get("title") or "Figure"
                    body_xml.append(_p(f"[{cap}]", bold=True))
                elif btype == "list":
                    for idx, it in enumerate(b.get("items", []), start=1):
                        prefix = f"{idx}. " if b.get("ordered") else "• "
                        body_xml.append(_p(prefix + str(it)))
                elif btype == "table":
                    headers = b.get("headers", [])
                    rows = b.get("rows", [])
                    all_rows = ([headers] if headers else []) + rows
                    if all_rows:
                        pcts = _compute_col_widths_pct([str(h) for h in headers]) if headers else [int(100 / max(len(all_rows[0]), 1))] * len(all_rows[0])
                        dxa_widths = [max(700, int(round((pct / 100.0) * 9200))) for pct in pcts]
                        trs = []
                        for r_i, row in enumerate(all_rows):
                            tcs = []
                            for c_i, cell in enumerate(row):
                                w_dxa = dxa_widths[c_i] if c_i < len(dxa_widths) else 1500
                                tcs.append(
                                    f'<w:tc><w:tcPr><w:tcW w:w="{w_dxa}" w:type="dxa"/></w:tcPr>'
                                    f'{_p(str(cell), bold=(r_i == 0 and bool(headers)))}</w:tc>'
                                )
                            trs.append("<w:tr>" + "".join(tcs) + "</w:tr>")
                        tbl_pr = (
                            '<w:tblPr><w:tblW w:w="9200" w:type="dxa"/>'
                            '<w:tblLayout w:type="fixed"/>'
                            '<w:tblBorders><w:top w:val="single" w:sz="4"/><w:left w:val="single" w:sz="4"/>'
                            '<w:bottom w:val="single" w:sz="4"/><w:right w:val="single" w:sz="4"/>'
                            '<w:insideH w:val="single" w:sz="4"/><w:insideV w:val="single" w:sz="4"/></w:tblBorders></w:tblPr>'
                        )
                        body_xml.append(f"<w:tbl>{tbl_pr}{''.join(trs)}</w:tbl>")

        document_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f'<w:body>{"".join(body_xml)}<w:sectPr/></w:body></w:document>'
        )
        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
            '</Types>'
        )
        rels_root = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>'
        )
        word_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '</Relationships>'
        )
        styles_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
            '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:style>'
            '<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:rPr><w:b/><w:sz w:val="26"/></w:rPr></w:style>'
            '<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:rPr><w:b/><w:sz w:val="22"/></w:rPr></w:style>'
            '</w:styles>'
        )

        buf = BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types)
            zf.writestr("_rels/.rels", rels_root)
            zf.writestr("word/_rels/document.xml.rels", word_rels)
            zf.writestr("word/document.xml", document_xml)
            zf.writestr("word/styles.xml", styles_xml)
        return buf.getvalue()

    # ==========================================
    # Separate Supplementary Evidence Audit Exports
    # ==========================================

    def _build_supplementary_audit_payload(self, report: ResearchReport, ctx: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        ctx = ctx or {}
        snap = ctx.get("snapshot") or report.source_snapshot or {}
        pop = ctx.get("population_counts") or snap.get("population_counts") or {}
        prov = ctx.get("provider_summary") or snap.get("provider_summary") or {}

        screening_log = []
        dec_map = {d.paper_id: d for d in (ctx.get("screening_decisions") or [])}
        for p in (ctx.get("papers") or []):
            d = dec_map.get(p.id)
            screening_log.append({
                "paper_id": p.id,
                "title": p.title,
                "year": p.publication_year,
                "doi": p.doi,
                "decision": d.decision if d else "unscreened",
                "reason": d.reason if d else "Not screened",
                "is_human_override": bool(d.is_human_override) if d else False,
            })

        audit_ce = []
        for cea in (ctx.get("ce_assessments") or []):
            p = (ctx.get("paper_map") or {}).get(cea.paper_id)
            audit_ce.append({
                "candidate_gap_id": cea.candidate_gap_id,
                "paper_id": cea.paper_id,
                "paper_title": p.title if p else cea.paper_id,
                "relevance": cea.relevance_classification,
                "impact": cea.impact_classification,
                "evidence_level": cea.evidence_level,
                "explanation": cea.explanation,
            })

        claim_ledger = []
        ass_map = ctx.get("claim_ass_map") or {}
        for rc in (ctx.get("claims") or []):
            ca = ass_map.get(rc.id)
            claim_ledger.append({
                "claim_id": rc.id,
                "candidate_gap_id": rc.candidate_gap_id,
                "claim_text": rc.claim_text,
                "outcome": ca.verification_outcome if ca else "unassessed",
                "strength": ca.evidence_strength if ca else "insufficient",
                "explanation": ca.explanation if ca else "",
            })

        return {
            "manifest": {
                "report_id": report.id,
                "report_version": report.report_version,
                "research_request_id": report.research_request_id,
                "snapshot_hash": snap.get("snapshot_hash"),
                "generated_at_utc": datetime.now(timezone.utc).isoformat(),
                "upstream_versions": snap.get("upstream_versions") or {},
            },
            "population_counts": pop,
            "provider_execution_log": prov,
            "gap_lineage_aliases": ctx.get("gap_aliases") or snap.get("gap_aliases") or {},
            "screening_log": screening_log,
            "claim_verification_ledger": claim_ledger,
            "complete_counterevidence_audit": audit_ce,
        }

    def _render_audit_markdown(self, report: ResearchReport, payload: Dict[str, Any]) -> str:
        lines = [
            f"# Supplementary Evidence Audit & Reproducibility Manifest — Report v{report.report_version}",
            "",
            "## 1. Reproducibility Manifest",
            "```json",
            json.dumps(payload["manifest"], indent=2, default=str),
            "```",
            "",
            "## 2. Canonical Population & Provider Logs",
            "```json",
            json.dumps(payload["population_counts"], indent=2, default=str),
            "```",
            "",
            f"## 3. Screening Decisions Log ({len(payload['screening_log'])} Initial Corpus Papers)",
        ]
        for s in payload["screening_log"]:
            lines.append(f"- **[{s['decision']}]** ({s['year'] or 'n.d.'}) {s['title']} — {s['reason']}")
        lines.append("")
        lines.append(f"## 4. Counterevidence Audit Log ({len(payload['complete_counterevidence_audit'])} Assessed Records)")
        for ce in payload["complete_counterevidence_audit"][:200]:
            lines.append(f"- **[{ce['relevance']}]** {ce['paper_title']} (`{ce['paper_id']}`) — {ce['explanation']}")
        lines.append("")
        lines.append(f"## 5. Claim Verification Ledger ({len(payload['claim_verification_ledger'])} Canonical Claims)")
        for cl in payload["claim_verification_ledger"]:
            lines.append(f"- **[{cl['outcome']} | {cl['strength']}]** {cl['claim_text']}")
        return "\n".join(lines) + "\n"

    def _wrap_audit_html(self, report: ResearchReport, payload: Dict[str, Any]) -> str:
        manifest_json = html.escape(json.dumps(payload["manifest"], indent=2, default=str))
        scr_rows = "".join(
            f"<tr><td>{html.escape(str(s['decision']))}</td><td>{html.escape(str(s['year'] or 'n.d.'))}</td>"
            f"<td>{html.escape(s['title'])}</td><td>{html.escape(str(s['reason'])[:160])}</td></tr>"
            for s in payload["screening_log"]
        )
        ce_rows = "".join(
            f"<tr><td>{html.escape(ce['relevance'])}</td><td>{html.escape(ce['paper_title'])}</td>"
            f"<td>{html.escape(ce['explanation'][:160])}</td></tr>"
            for ce in payload["complete_counterevidence_audit"][:120]
        )
        cl_rows = "".join(
            f"<tr><td>{html.escape(cl['outcome'])}</td><td>{html.escape(cl['claim_text'])}</td>"
            f"<td>{html.escape(cl['explanation'][:160])}</td></tr>"
            for cl in payload["claim_verification_ledger"]
        )
        return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/><style>
  body {{ font-family: Georgia, serif; font-size: 9.5pt; color: #1e293b; }}
  h1 {{ font-size: 15pt; color: #0f172a; }}
  h2 {{ font-size: 12pt; color: #1e1b4b; border-bottom: 1px solid #cbd5e1; margin-top: 12pt; }}
  pre {{ background: #f8fafc; padding: 6pt; font-size: 8pt; white-space: pre-wrap; }}
  table {{ width: 100%; border-collapse: collapse; table-layout: fixed; font-size: 8pt; margin: 6pt 0; }}
  th, td {{ border: 0.5pt solid #cbd5e1; padding: 3pt 4pt; vertical-align: top; overflow-wrap: anywhere; word-break: break-word; }}
  th {{ background: #eef2ff; }}
</style></head><body>
<h1>Supplementary Evidence Audit — Report v{report.report_version}</h1>
<h2>1. Reproducibility Manifest</h2><pre>{manifest_json}</pre>
<h2>2. Screening Audit ({len(payload['screening_log'])} Initial Papers)</h2>
<table><colgroup><col style="width:15%"/><col style="width:8%"/><col style="width:42%"/><col style="width:35%"/></colgroup>
<thead><tr><th>Decision</th><th>Year</th><th>Title</th><th>Reason</th></tr></thead><tbody>{scr_rows}</tbody></table>
<h2>3. Counterevidence Audit ({len(payload['complete_counterevidence_audit'])} Records)</h2>
<table><colgroup><col style="width:20%"/><col style="width:40%"/><col style="width:40%"/></colgroup>
<thead><tr><th>Relevance</th><th>Publication</th><th>Explanation</th></tr></thead><tbody>{ce_rows}</tbody></table>
<h2>4. Claim Verification Ledger ({len(payload['claim_verification_ledger'])} Claims)</h2>
<table><colgroup><col style="width:18%"/><col style="width:42%"/><col style="width:40%"/></colgroup>
<thead><tr><th>Outcome</th><th>Claim Statement</th><th>Explanation</th></tr></thead><tbody>{cl_rows}</tbody></table>
</body></html>"""
