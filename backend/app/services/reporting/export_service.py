"""Unified Multi-Format Report Export Service (Phase 8).

Consumes the canonical AST `content_blocks` stored per `ReportSection` along
with style-independent `CitationService` mappings to render:
- Markdown (`.md`)
- Sanitized HTML (`.html`) with clickable bibliography anchors
- PDF (`.pdf`) via built-in PyMuPDF (`fitz.Story` / `fitz.Document`) with headers, footers & page numbers
- DOCX (`.docx`) via clean zero-dependency OOXML ZIP package (`word/document.xml`, styles, tables, footer)

Guarantees failed exports never corrupt or overwrite underlying reports.
"""

import os
import re
import html
import hashlib
import zipfile
from io import BytesIO
from datetime import datetime, timezone
from typing import Dict, Any, List, Tuple
from xml.sax.saxutils import escape as xml_escape

import pymupdf

from backend.app.models.report import ResearchReport
from backend.app.services.reporting.citation_service import CitationService, SUPPORTED_CITATION_STYLES


EXPORT_ROOT = os.path.abspath(os.path.join(os.getcwd(), "data", "report_exports"))

SUPPORTED_EXPORT_FORMATS = ("markdown", "html", "pdf", "docx")


class ReportExportService:
    """Renders canonical Report ASTs to PDF, DOCX, Markdown, and HTML cleanly offline."""

    def __init__(self, citation_service: CitationService, export_root: str = EXPORT_ROOT):
        self.citation_svc = citation_service
        self.export_root = export_root

    def export_report(
        self,
        report: ResearchReport,
        export_format: str,
        citation_style: str | None = None,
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
            sections_data = self._prepare_styled_sections(report, style)
            ext_map = {"markdown": "md", "html": "html", "pdf": "pdf", "docx": "docx"}
            mime_map = {
                "markdown": "text/markdown; charset=utf-8",
                "html": "text/html; charset=utf-8",
                "pdf": "application/pdf",
                "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            }
            safe_slug = re.sub(r"[^a-zA-Z0-9_\-]+", "_", (report.title or "report")[:40]).strip("_") or "research_report"
            file_name = f"{safe_slug}_v{report.report_version}_{style}.{ext_map[fmt]}"
            target_dir = os.path.join(self.export_root, report.id)
            os.makedirs(target_dir, exist_ok=True)
            target_path = os.path.join(target_dir, file_name)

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
                prepared.append({"section_key": sec.section_key, "title": sec.title, "blocks": blocks, "markdown": f"## {sec.title}\n\n{bib_md}"})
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
    # Renderers
    # ==========================================

    def _render_markdown(self, report: ResearchReport, sections_data: List[Dict[str, Any]], style: str) -> str:
        header = (
            f"<!-- Report ID: {report.id} | Version: {report.report_version} | Style: {style} | Scope: {report.report_scope} -->\n\n"
        )
        body = "\n\n---\n\n".join(s["markdown"] for s in sections_data if s["markdown"])
        return header + body + "\n"

    def _render_html(self, report: ResearchReport, sections_data: List[Dict[str, Any]], style: str) -> str:
        cit_by_key = {c.citation_key: c for c in report.citations}
        label_to_id = {
            c.in_text_labels.get(style, ""): c.citation_key
            for c in report.citations if c.in_text_labels.get(style)
        }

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

        sec_html: List[str] = []
        for s in sections_data:
            parts: List[str] = []
            for b in s["blocks"]:
                btype = b.get("type")
                if btype == "heading":
                    lvl = min(6, max(1, int(b.get("level", 2))))
                    parts.append(f"<h{lvl}>{_fmt_inline(b.get('text', ''), False)}</h{lvl}>")
                elif btype == "paragraph":
                    for para in str(b.get("text", "")).split("\n\n"):
                        parts.append(f"<p>{_fmt_inline(para)}</p>")
                elif btype == "callout":
                    parts.append(f'<div class="callout"><strong>{html.escape(str(b.get("label", "Note")))}:</strong> {_fmt_inline(b.get("text", ""))}</div>')
                elif btype == "list":
                    tag = "ol" if b.get("ordered") else "ul"
                    lis = []
                    for idx, it in enumerate(b.get("items", [])):
                        id_attr = ""
                        if s["section_key"] == "references" and idx < len(report.citations):
                            cit_sorted = sorted(report.citations, key=lambda x: x.bibliography_number)
                            if idx < len(cit_sorted):
                                id_attr = f' id="ref-{html.escape(cit_sorted[idx].citation_key)}"'
                        lis.append(f"<li{id_attr}>{_fmt_inline(str(it), False)}</li>")
                    parts.append(f"<{tag}>{''.join(lis)}</{tag}>")
                elif btype == "table":
                    headers = b.get("headers", [])
                    rows = b.get("rows", [])
                    ths = "".join(f"<th>{html.escape(str(h))}</th>" for h in headers)
                    trs = "".join(
                        "<tr>" + "".join(f"<td>{_fmt_inline(str(c))}</td>" for c in r) + "</tr>"
                        for r in rows
                    )
                    parts.append(f"<table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table>")
            sec_html.append(f'<section id="sec-{html.escape(s["section_key"])}">' + "\n".join(parts) + "</section>")

        safe_title = html.escape(report.title or "Research Report")
        return f"""<!DOCTYPE html>
<html lang="{html.escape(report.language or 'en')}">
<head>
<meta charset="utf-8"/>
<title>{safe_title}</title>
<style>
  body {{ font-family: Georgia, 'Times New Roman', serif; color: #1e293b; max-width: 900px; margin: 2rem auto; line-height: 1.55; padding: 0 1.25rem; }}
  h1 {{ font-size: 1.85rem; color: #0f172a; border-bottom: 2px solid #312e81; padding-bottom: 0.4rem; }}
  h2 {{ font-size: 1.35rem; color: #1e1b4b; margin-top: 1.8rem; border-bottom: 1px solid #cbd5e1; padding-bottom: 0.25rem; }}
  h3 {{ font-size: 1.1rem; color: #334155; margin-top: 1.2rem; }}
  p {{ margin: 0.65rem 0; }}
  .callout {{ background: #f8fafc; border-left: 4px solid #6366f1; padding: 0.75rem 1rem; margin: 0.9rem 0; font-size: 0.95rem; }}
  table {{ border-collapse: collapse; width: 100%; margin: 1rem 0; font-size: 0.85rem; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 0.45rem 0.55rem; text-align: left; vertical-align: top; }}
  th {{ background: #eef2ff; color: #1e1b4b; font-weight: 700; }}
  .cite-link {{ color: #4338ca; text-decoration: none; font-weight: 600; }}
  code {{ background: #f1f5f9; padding: 0.1rem 0.3rem; border-radius: 3px; font-size: 0.85em; }}
  section {{ margin-bottom: 1.4rem; }}
</style>
</head>
<body>
<div style="font-size:0.75rem;color:#64748b;margin-bottom:1rem;">Report v{report.report_version} | Citation Style: {html.escape(style)} | Scope: {html.escape(report.report_scope)}</div>
{''.join(sec_html)}
</body>
</html>"""

    def _render_pdf(self, report: ResearchReport, sections_data: List[Dict[str, Any]], style: str) -> bytes:
        html_doc = self._render_html(report, sections_data, style)
        mediabox = pymupdf.paper_rect("a4")
        where = mediabox + (42, 48, -42, -52)
        raw_buf = BytesIO()
        writer = pymupdf.DocumentWriter(raw_buf)
        story = pymupdf.Story(html=html_doc)
        story.write(writer, lambda rect_num, filled: (mediabox, where, None))
        writer.close()

        # Stamp running academic headers & page numbers onto rendered PDF
        doc = pymupdf.open(stream=raw_buf.getvalue(), filetype="pdf")
        for idx, page in enumerate(doc, start=1):
            page.insert_text(
                (42, 28),
                f"{(report.title or 'Research Report')[:68]}  |  v{report.report_version} ({style})",
                fontsize=8,
                color=(0.4, 0.45, 0.55),
            )
            page.insert_text(
                (mediabox.width / 2 - 22, mediabox.height - 26),
                f"Page {idx} of {doc.page_count}",
                fontsize=8.5,
                color=(0.35, 0.4, 0.5),
            )
        final_buf = BytesIO()
        doc.save(final_buf)
        doc.close()
        return final_buf.getvalue()

    def _render_docx(self, report: ResearchReport, sections_data: List[Dict[str, Any]], style: str) -> bytes:
        """Pure-Python OOXML (.docx) generator preserving Headings, Paragraphs, Lists & Tables."""
        body_xml: List[str] = []

        def _p(text: str, p_style: str | None = None, bold: bool = False) -> str:
            clean = re.sub(r"\*\*([^*]+)\*\*", r"\1", str(text or "")).replace("`", "")
            style_xml = f'<w:pPr><w:pStyle w:val="{xml_escape(p_style)}"/></w:pPr>' if p_style else ""
            rpr_xml = "<w:rPr><w:b/></w:rPr>" if bold else ""
            return f'<w:p>{style_xml}<w:r>{rpr_xml}<w:t xml:space="preserve">{xml_escape(clean)}</w:t></w:r></w:p>'

        for s_idx, s in enumerate(sections_data):
            if s_idx == 1:
                # Page break cleanly separating Title Page from Abstract/Body
                body_xml.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
            for b in s["blocks"]:
                btype = b.get("type")
                if btype == "heading":
                    lvl = min(3, max(1, int(b.get("level", 2))))
                    body_xml.append(_p(b.get("text", ""), f"Heading{lvl}"))
                elif btype == "paragraph":
                    for para in str(b.get("text", "")).split("\n\n"):
                        body_xml.append(_p(para))
                elif btype == "callout":
                    body_xml.append(_p(f"[{b.get('label', 'Note')}] {b.get('text', '')}", bold=True))
                elif btype == "list":
                    for idx, it in enumerate(b.get("items", []), start=1):
                        prefix = f"{idx}. " if b.get("ordered") else "• "
                        body_xml.append(_p(prefix + str(it)))
                elif btype == "table":
                    headers = b.get("headers", [])
                    rows = b.get("rows", [])
                    all_rows = ([headers] if headers else []) + rows
                    if all_rows:
                        trs = []
                        for r_i, row in enumerate(all_rows):
                            tcs = []
                            for cell in row:
                                tcs.append(f'<w:tc><w:tcPr><w:tcW w:w="2000" w:type="dxa"/></w:tcPr>{_p(str(cell), bold=(r_i == 0 and bool(headers)))}</w:tc>')
                            trs.append("<w:tr>" + "".join(tcs) + "</w:tr>")
                        tbl_pr = '<w:tblPr><w:tblBorders><w:top w:val="single" w:sz="4"/><w:left w:val="single" w:sz="4"/><w:bottom w:val="single" w:sz="4"/><w:right w:val="single" w:sz="4"/><w:insideH w:val="single" w:sz="4"/><w:insideV w:val="single" w:sz="4"/></w:tblBorders></w:tblPr>'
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
            zf.writestr("word/document.xml", document_xml)
            zf.writestr("word/_rels/document.xml.rels", word_rels)
            zf.writestr("word/styles.xml", styles_xml)
        return buf.getvalue()
