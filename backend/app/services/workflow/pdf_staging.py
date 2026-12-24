"""Secure Workflow-Scoped PDF Upload Staging & Consumption (Phase 11R-A / 11R-C)."""

import hashlib
import json
import os
import re
from datetime import datetime, timedelta, timezone
from itertools import islice
from pathlib import Path
from typing import Any, Dict, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.base import generate_uuid
from backend.app.models.document import FulltextDocument
from backend.app.models.paper import Paper
from backend.app.models.workflow import HumanIntervention
from backend.app.core.logging import logger
from backend.app.services.document.downloader import DocumentDownloader, MAX_PDF_BYTES
from backend.app.services.document.pdf_processor import ScientificPdfProcessor
from backend.app.services.persistence.document_repository import DocumentRepository
from backend.app.services.persistence.workflow_repository import WorkflowRepository


DEFAULT_STAGING_ROOT = Path(os.environ.get("RESEARCHMIND_STAGING_DIR", "storage/workflow_staging")).resolve()
STAGING_TTL_HOURS = 24


class PdfStagingError(ValueError):
    """Raised when uploaded PDF fails validation, size limits, path containment, or ownership."""


def _sanitize_filename(filename: Optional[str]) -> str:
    raw = os.path.basename(filename or "uploaded_paper.pdf")
    clean = re.sub(r"[^A-Za-z0-9._-]", "_", raw)
    if not clean.lower().endswith(".pdf"):
        clean += ".pdf"
    return clean[:120]


def stage_pdf_for_workflow_paper(
    db: Session,
    *,
    workflow_run_id: str,
    paper_id: str,
    filename: Optional[str],
    file_bytes: bytes,
    staging_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Validates and stages a local browser PDF upload strictly scoped to a single workflow run & paper."""
    run = WorkflowRepository(db).get_run(workflow_run_id)
    if not run:
        raise PdfStagingError(f"Workflow run '{workflow_run_id}' not found.")

    paper = db.get(Paper, paper_id)
    if not paper or paper.request_id != run.research_request_id:
        raise PdfStagingError(
            f"Cross-project upload forbidden: paper '{paper_id}' does not belong to workflow '{workflow_run_id}'."
        )

    if not file_bytes or len(file_bytes) == 0:
        raise PdfStagingError("Uploaded PDF file is empty.")
    if len(file_bytes) > MAX_PDF_BYTES:
        raise PdfStagingError(f"Uploaded PDF exceeds maximum allowed size ({MAX_PDF_BYTES // (1024 * 1024)} MB).")
    if not file_bytes.lstrip().startswith(b"%PDF-"):
        raise PdfStagingError("Invalid file format: uploaded content does not have a valid %PDF- header.")

    parsed = ScientificPdfProcessor().process_pdf(file_bytes)
    if parsed["status"] == "corrupt_unreadable":
        raise PdfStagingError("The uploaded PDF is structurally invalid or unreadable.")

    root = (staging_root or DEFAULT_STAGING_ROOT).resolve()
    staged_id = generate_uuid()
    safe_name = _sanitize_filename(filename)
    target_dir = (root / workflow_run_id / staged_id).resolve()
    if not target_dir.is_relative_to(root):
        raise PdfStagingError("Path containment check failed for staging directory.")

    target_dir.mkdir(parents=True, exist_ok=True)
    _cleanup_expired(db, target_dir.parent, workflow_run_id)
    pdf_path = (target_dir / safe_name).resolve()
    if not pdf_path.is_relative_to(target_dir):
        raise PdfStagingError("Path containment check failed for uploaded filename.")

    sha256_hex = hashlib.sha256(file_bytes).hexdigest()
    pdf_path.write_bytes(file_bytes)

    now = datetime.now(timezone.utc)
    manifest = {
        "staged_upload_id": staged_id,
        "workflow_run_id": workflow_run_id,
        "research_request_id": run.research_request_id,
        "paper_id": paper_id,
        "filename": safe_name,
        "pdf_path": str(pdf_path),
        "file_size_bytes": len(file_bytes),
        "sha256": sha256_hex,
        "created_at": now.isoformat(),
        "expires_at": (now + timedelta(hours=STAGING_TTL_HOURS)).isoformat(),
    }
    (target_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return {
        "staged_upload_id": staged_id,
        "workflow_run_id": workflow_run_id,
        "paper_id": paper_id,
        "filename": safe_name,
        "file_size_bytes": len(file_bytes),
        "sha256": sha256_hex,
        "expires_at": manifest["expires_at"],
        "extraction_status": parsed["status"],
    }


def _cleanup_expired(db: Session, workflow_dir: Path, workflow_run_id: str) -> None:
    """Only remove owned, expired staging entries with no document reference."""
    for entry in islice(workflow_dir.iterdir(), 64):
        if entry.is_symlink() or not entry.is_dir():
            continue
        manifest_file = entry / "manifest.json"
        try:
            if manifest_file.is_symlink():
                continue
            manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
            if (
                manifest["workflow_run_id"] != workflow_run_id
                or manifest["staged_upload_id"] != entry.name
                or datetime.fromisoformat(manifest["expires_at"]) >= datetime.now(timezone.utc)
            ):
                continue
            candidate = Path(manifest["pdf_path"])
            if candidate.is_symlink() or candidate.resolve().parent != entry:
                continue
            if db.scalar(select(FulltextDocument.id).where(FulltextDocument.file_path == str(candidate)).limit(1)):
                continue
            if set(entry.iterdir()) != {manifest_file, candidate}:
                continue
            candidate.unlink()
            manifest_file.unlink()
            entry.rmdir()
        except (OSError, ValueError, KeyError, TypeError):
            logger.debug("Skipped an unavailable or unrecognized workflow staging entry.")


def consume_staged_pdf_for_paper(
    db: Session,
    *,
    workflow_run_id: str,
    paper_id: str,
    staged_upload_id: str,
    staging_root: Optional[Path] = None,
) -> bool:
    """Ingests a verified staged PDF into FulltextDocument while preserving historical evidence records."""
    run = WorkflowRepository(db).get_run(workflow_run_id)
    if not run:
        raise PdfStagingError(f"Workflow run '{workflow_run_id}' not found.")
    paper = db.get(Paper, paper_id)
    if not paper or paper.request_id != run.research_request_id:
        raise PdfStagingError("Staged upload paper ownership mismatch.")
    if db.scalar(
        select(HumanIntervention.id).where(
            HumanIntervention.workflow_run_id == workflow_run_id,
            HumanIntervention.intervention_type == "upload_paper_pdf",
            HumanIntervention.status == "applied",
            HumanIntervention.structured_payload["staged_upload_id"].as_string() == staged_upload_id,
        ).limit(1)
    ):
        raise PdfStagingError("This staged PDF upload has already been consumed.")

    root = (staging_root or DEFAULT_STAGING_ROOT).resolve()
    target_dir = (root / workflow_run_id / staged_upload_id).resolve()
    manifest_file = (target_dir / "manifest.json").resolve()
    if not target_dir.is_relative_to(root) or not manifest_file.exists():
        raise PdfStagingError(f"Staged PDF upload '{staged_upload_id}' not found or expired.")

    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    if (
        manifest.get("workflow_run_id") != workflow_run_id
        or manifest.get("staged_upload_id") != staged_upload_id
        or manifest.get("paper_id") != paper_id
        or manifest.get("research_request_id") != run.research_request_id
    ):
        raise PdfStagingError("Staged upload does not match target workflow run or paper.")

    expires_at = datetime.fromisoformat(manifest["expires_at"])
    if datetime.now(timezone.utc) > expires_at:
        raise PdfStagingError(f"Staged upload '{staged_upload_id}' has expired.")

    pdf_path = Path(manifest["pdf_path"]).resolve()
    if not pdf_path.is_relative_to(target_dir) or not pdf_path.exists():
        raise PdfStagingError("Staged PDF file missing or failed path containment.")

    file_bytes = pdf_path.read_bytes()
    actual_sha = hashlib.sha256(file_bytes).hexdigest()
    if actual_sha != manifest.get("sha256") or len(file_bytes) != manifest.get("file_size_bytes"):
        raise PdfStagingError("Staged PDF checksum verification failed.")

    downloader = DocumentDownloader()
    processor = ScientificPdfProcessor()
    doc_repo = DocumentRepository(db)

    parsed = processor.process_pdf(file_bytes)
    if parsed["status"] == "corrupt_unreadable":
        raise PdfStagingError("The staged PDF is structurally invalid or unreadable.")
    saved_path, file_size, file_hash = downloader.save_pdf(paper.id, file_bytes)
    doc = doc_repo.create_document(
        paper_id=paper.id,
        source_type="user_upload",
        file_path=saved_path,
        file_size_bytes=file_size,
        file_hash_sha256=file_hash,
        extraction_status=parsed["status"],
        page_count=parsed["page_count"],
        extracted_sections=parsed["sections"],
        raw_text=parsed["raw_text"],
        error_details=parsed.get("error"),
    )
    paper.has_pdf = True
    db.commit()

    # Keep the staging copy until expiry. A rollback leaves the same upload
    # available for retry; the applied intervention audit prevents re-consumption.
    WorkflowRepository(db).append_event(
        workflow_run_id,
        "document_uploaded",
        f"Consumed staged PDF for paper '{paper.id}' ({doc.page_count} pages, status={doc.extraction_status}).",
        payload={
            "paper_id": paper.id, "document_id": doc.id, "file_hash_sha256": file_hash,
            "extraction_status": doc.extraction_status, "page_count": doc.page_count,
        },
    )
    return True
