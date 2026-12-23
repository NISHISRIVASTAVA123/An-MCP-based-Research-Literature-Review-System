"""Structured Logging Module.

Provides standard academic and operational logging format across providers and services.
"""

import logging
import os
import sys
from backend.app.core.config import settings


def setup_logging() -> logging.Logger:
    """Configures root application logger. Uses stderr in MCP stdio mode to protect JSON-RPC frames."""
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    stream = sys.stderr if os.environ.get("MCP_STDIO_MODE") == "1" else sys.stdout
    handler = logging.StreamHandler(stream)
    handler.setFormatter(formatter)

    logger = logging.getLogger("academic_lit_review")
    logger.setLevel(log_level)
    logger.handlers.clear()
    logger.addHandler(handler)
    logger.propagate = False

    return logger


def switch_logging_to_stderr() -> None:
    """Redirects active logger handlers to stderr before MCP stdio transport runs."""
    os.environ["MCP_STDIO_MODE"] = "1"
    log = logging.getLogger("academic_lit_review")
    for h in log.handlers:
        if isinstance(h, logging.StreamHandler):
            h.stream = sys.stderr


logger = setup_logging()

