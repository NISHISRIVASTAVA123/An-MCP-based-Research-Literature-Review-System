# Security & Scientific Safety Guards

## 1. Document & SSRF Protections ([downloader.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/services/document/downloader.py), [document_routes.py](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/backend/app/api/routes/document_routes.py))
* **Streamed Upload Size Limit:** Enforces 35 MB cap iteratively across 1 MB upload chunks before full memory allocation.
* **Magic Header Check Before Commit:** Validates `%PDF-` signature before writing files to disk; uses atomic `tempfile.NamedTemporaryFile` + `os.replace` cleanup on failure.
* **Path Traversal Prevention:** Rejects `..`, `/`, `\` in `paper_id` and verifies `os.path.commonpath` stays inside `STORAGE_DIR`.
* **SSRF Filtering:** `_validate_safe_remote_url` blocks non-HTTP(S) schemes, `localhost`, `.local`/`.internal`, loopback, private, link-local, multicast, and reserved IP ranges (verified pre-request and post-redirect).

## 2. Diagnostic & Secret Hygiene
* `compute_arguments_digest()` recursively redacts `api_key`, `token`, `secret`, `password`, and `authorization` fields before hashing MCP arguments.
* External LLM usage remains opt-in (`authorize_llm=False` default), preventing accidental paid quota usage from environment keys.

## 3. Scientific Non-Bypass Guarantees
* Zero-paper / zero-inclusion runs trigger **insufficiency branching** across Phases 2–8, generating an honest Preliminary / Insufficient Evidence report rather than fabricating gaps or claims.
* `final_approval_gate` requires explicit human final approval; unsafe NLP instructions attempting to skip counterevidence, verification, or validation gates are rejected cleanly.
