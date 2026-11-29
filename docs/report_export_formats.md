# Report Export Formats & Pipeline Guide (Phase 8)

Implemented in [`export_service.py`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/reporting/export_service.py).

## 1. Unified AST-Driven Export Architecture
All four formats consume the exact stored `ReportSection.content_blocks` (`heading`, `paragraph`, `table`, `list`, `callout`) translated dynamically via `CitationService.render_text_with_style()`, preventing drift between formats and preserving all internal `ReportClaim` provenance inside SQLite.

| Format | Flag / Extension | Renderer Engine | Key Features |
|---|---|---|---|
| **PDF** | `pdf` (`.pdf`) | Built-in **PyMuPDF** (`pymupdf.DocumentWriter` + `pymupdf.Story`) | Multi-page A4 HTML/CSS layout, clean tables, bibliography, automatic running top headers, and `Page X of Y` footers. Verified via `pymupdf.open()`. |
| **DOCX** | `docx` (`.docx`) | Zero-dependency Python **OOXML** builder (`zipfile` + XML) | Editable Word document with real `Heading1`–`Heading3` styles, bold/plain runs, bordered tables (`w:tbl`), page breaks separating Title Page, and formatted bibliography. |
| **Markdown** | `markdown` (`.md`) | Canonical AST / Styled Markdown | GitHub-Flavored Markdown tables, callouts, numbered/bulleted references, and report version metadata header comment. |
| **HTML** | `html` (`.html`) | Sanitized HTML5 + Inline CSS | Full `html.escape()` XSS protection, printable serif layout, bordered comparison tables, and clickable `#ref-<paper_id>` citation anchors linking straight to references. |

---

## 2. Environment Dependencies & Storage Paths
- Requires **zero additional third-party packages** beyond existing [`requirements.txt`](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/requirements.txt) (`pymupdf>=1.24.0` already installed in `backend/env`).
- Rendered artifacts are persisted under `data/report_exports/<report_id>/<safe_title>_v<ver>_<style>.<ext>` with recorded `file_size_bytes` and `file_hash_sha256`.
- Server filesystem paths are **never returned** over public REST responses; downloads stream strictly through `/api/report-exports/{export_id}/download`.
- Unsupported formats or rendering exceptions return `status="failed"` cleanly on `ReportExport` without corrupting the report.
