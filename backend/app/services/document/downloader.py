"""Full-Text Document Downloader.

Safely and legally attempts retrieval of permitted Open Access scientific papers
via academic provider URLs, arXiv direct PDF resolvers, and official open repositories.
Never bypasses paywalls or authentication boundaries.
"""

import os
import re
import hashlib
import tempfile
from typing import Optional, Tuple
import httpx
from backend.app.models.paper import Paper
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.services.providers.base_provider import (
    RedirectLimitError,
    RedirectLoopError,
    UnsafeRedirectError,
    execute_accounted_http_get,
    is_safe_remote_http_url,
)
from backend.app.services.workflow.budget_manager import (
    BudgetExceededError,
    record_provider_http_outcome,
)
from backend.app.services.workflow.stage_fence import WorkflowLeaseLost

STORAGE_DIR = os.environ.get(
    "RESEARCHMIND_PDF_DIR",
    os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "storage", "pdfs"),
)
MAX_PDF_BYTES = 35 * 1024 * 1024
_SAFE_ID_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _validate_safe_remote_url(url: str) -> bool:
    """Blocks non-HTTP(S) schemes, localhost, and private/loopback/link-local SSRF targets."""
    return is_safe_remote_http_url(url)


class DocumentDownloader:
    """Legal open-access document retriever."""

    def __init__(self):
        os.makedirs(STORAGE_DIR, exist_ok=True)

    async def retrieve_paper_pdf(self, paper: Paper) -> Tuple[bool, Optional[str], Optional[bytes], str, Optional[str]]:
        """Attempts to obtain open-access PDF bytes from legitimate sources in priority order.

        Returns:
            Tuple of (success, source_type, file_bytes, message, source_url)
        """
        headers = {
            "User-Agent": f"AcademicLiteratureReview/1.0 (mailto:{settings.POLITE_EMAIL})",
            "Accept": "application/pdf,application/octet-stream;q=0.9,*/*;q=0.8",
        }

        # Priority 1: Direct Open Access PDF URL recorded in metadata
        if paper.pdf_url and paper.pdf_url.lower().endswith(".pdf"):
            logger.info(f"Attempting Priority 1 Open Access PDF retrieval for {paper.id}: {paper.pdf_url}")
            success, content = await self._fetch_pdf(paper.pdf_url, headers)
            if success:
                return True, "open_access_url", content, "Successfully retrieved from provider open-access URL", paper.pdf_url

        # Priority 2: arXiv Direct PDF Resolver
        arxiv_id = None
        for src in paper.sources:
            if src.source_database == "arxiv" and src.external_source_id:
                arxiv_id = src.external_source_id
                break

        if not arxiv_id and paper.url and "arxiv.org" in paper.url:
            match = re.search(r"arxiv\.org/(?:abs|pdf)/([0-9]+\.[0-9]+(?:v[0-9]+)?)", paper.url)
            if match:
                arxiv_id = match.group(1)

        if arxiv_id:
            arxiv_pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
            logger.info(f"Attempting Priority 2 arXiv PDF retrieval for {paper.id}: {arxiv_pdf_url}")
            success, content = await self._fetch_pdf(arxiv_pdf_url, headers)
            if success:
                return True, "arxiv_direct", content, "Successfully retrieved from arXiv open repository", arxiv_pdf_url

        # Priority 3: Fallback check on paper.pdf_url even without .pdf extension
        if paper.pdf_url and not paper.pdf_url.lower().endswith(".pdf"):
            logger.info(f"Attempting Priority 3 generic PDF URL for {paper.id}: {paper.pdf_url}")
            success, content = await self._fetch_pdf(paper.pdf_url, headers)
            if success:
                return True, "open_access_url", content, "Successfully retrieved from publisher open-access link", paper.pdf_url

        return False, "no_access", None, "No permitted open-access PDF found. Please upload a PDF manually if you have legitimate access.", None

    async def _fetch_pdf(self, url: str, headers: dict) -> Tuple[bool, Optional[bytes]]:
        if not _validate_safe_remote_url(url):
            logger.warning(f"Blocked unsafe remote PDF URL (SSRF/scheme policy): {url}")
            return False, None
        try:
            resp = await execute_accounted_http_get(
                "pdf_downloader",
                "pdf_download",
                url,
                headers=headers,
                timeout_seconds=20.0,
                max_redirects=5,
                async_client_cls=httpx.AsyncClient,
                validate_fn=_validate_safe_remote_url,
            )
            if resp.status_code == 200:
                content = resp.content
                if len(content) > MAX_PDF_BYTES:
                    logger.warning(f"Remote PDF from {url} exceeds {MAX_PDF_BYTES} bytes limit.")
                    return False, None
                # Validate PDF magic header
                if content.startswith(b"%PDF-"):
                    await record_provider_http_outcome("pdf_downloader", "pdf_success")
                    return True, content
                logger.warning(f"URL {url} returned HTTP 200 but content is not a PDF (got {len(content)} bytes).")
            elif resp.status_code in (401, 403):
                await record_provider_http_outcome("pdf_downloader", "pdf_blocked")
                logger.info(f"URL {url} is restricted/paywalled (HTTP {resp.status_code}). Respecting access boundaries.")
            else:
                logger.debug(f"URL {url} returned HTTP {resp.status_code}")
        except (BudgetExceededError, WorkflowLeaseLost):
            raise
        except (UnsafeRedirectError, RedirectLoopError, RedirectLimitError) as sec_exc:
            logger.warning(f"Blocked/aborted PDF redirect for {url}: {sec_exc}")
        except Exception as e:
            logger.warning(f"Failed to fetch PDF from {url}: {e}")
        return False, None

    def _resolve_safe_path(self, paper_id: str, file_hash: Optional[str] = None) -> str:
        """Resolves destination path inside STORAGE_DIR while rejecting path traversal."""
        if not paper_id or "/" in paper_id or "\\" in paper_id or ".." in paper_id:
            raise ValueError("Invalid paper identifier for PDF storage path.")
        sanitized = _SAFE_ID_RE.sub("_", paper_id).strip(".")
        if not sanitized:
            raise ValueError("Invalid paper identifier for PDF storage path.")
        os.makedirs(STORAGE_DIR, exist_ok=True)
        root_real = os.path.realpath(STORAGE_DIR)
        filename = f"{sanitized}-{file_hash}.pdf" if file_hash else f"{sanitized}.pdf"
        target_path = os.path.realpath(os.path.join(root_real, filename))
        if os.path.commonpath([root_real, target_path]) != root_real:
            raise ValueError("Resolved PDF path escapes storage directory.")
        return target_path

    def save_pdf(self, paper_id: str, file_bytes: bytes) -> Tuple[str, int, str]:
        """Validates magic header & size, then atomically writes PDF bytes inside STORAGE_DIR."""
        if not file_bytes or len(file_bytes) > MAX_PDF_BYTES:
            raise ValueError("PDF payload is empty or exceeds 35 MB limit.")
        if not file_bytes.startswith(b"%PDF-"):
            raise ValueError("PDF payload missing valid %PDF- magic header.")

        file_hash = hashlib.sha256(file_bytes).hexdigest()
        file_path = self._resolve_safe_path(paper_id, file_hash)
        tmp_path: Optional[str] = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=os.path.dirname(file_path),
                prefix=f".{os.path.basename(file_path)}.",
                suffix=".tmp",
                delete=False,
            ) as tmp:
                tmp.write(file_bytes)
                tmp.flush()
                os.fsync(tmp.fileno())
                tmp_path = tmp.name
            os.replace(tmp_path, file_path)
            tmp_path = None
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

        file_size = len(file_bytes)
        return file_path, file_size, file_hash

