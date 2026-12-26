"""Database connection and session factory."""

import contextvars
import sqlite3
from typing import Generator, Optional
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, Session
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.models.base import Base


@event.listens_for(Engine, "connect")
def _configure_sqlite_pragmas(dbapi_connection, connection_record) -> None:
    """Enforces SQLite WAL mode, NORMAL sync, and busy timeout on every connection."""
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
        except sqlite3.OperationalError:
            pass
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()


# Configure SQLite or PostgreSQL engine
connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args["check_same_thread"] = False

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

_ADDITIVE_COLUMNS = [
    ("papers", "paper_origin", "VARCHAR(40) NOT NULL DEFAULT 'initial_search'"),
    ("papers", "in_timeframe", "BOOLEAN NOT NULL DEFAULT 1"),
    ("papers", "is_research_article", "BOOLEAN NOT NULL DEFAULT 1"),
    ("papers", "publication_scope_note", "VARCHAR(200)"),
    ("search_executions", "enforce_global_canonical_cap", "BOOLEAN NOT NULL DEFAULT 1"),
    ("synthesis_runs", "is_current", "BOOLEAN NOT NULL DEFAULT 1"),
    ("candidate_research_gaps", "canonical_gap_id", "VARCHAR(36)"),
    ("candidate_research_gaps", "merged_aliases", "JSON NOT NULL DEFAULT '[]'"),
    ("candidate_research_gaps", "is_current", "BOOLEAN NOT NULL DEFAULT 1"),
    ("research_direction_recommendations", "is_eligible", "BOOLEAN NOT NULL DEFAULT 1"),
    ("research_direction_recommendations", "eligibility_status", "VARCHAR(60) NOT NULL DEFAULT 'eligible'"),
    ("research_direction_recommendations", "is_current", "BOOLEAN NOT NULL DEFAULT 1"),
    ("research_reports", "readiness_status", "VARCHAR(60) NOT NULL DEFAULT 'ready_with_limitations'"),
    ("research_reports", "evidence_adequacy_status", "VARCHAR(60) NOT NULL DEFAULT 'adequate'"),
    ("research_reports", "snapshot_id", "VARCHAR(36)"),
    ("evidence_records", "is_current", "BOOLEAN NOT NULL DEFAULT 1"),
    ("counterevidence_claims", "search_run_id", "VARCHAR(36)"),
    ("counterevidence_claims", "normalized_claim", "VARCHAR(512)"),
    ("counterevidence_evidence_items", "content_hash", "VARCHAR(64)"),
    ("workflow_stage_executions", "cumulative_duration_ms", "FLOAT NOT NULL DEFAULT 0.0"),
    ("workflow_stage_executions", "last_recorded_runtime_attempt", "INTEGER NOT NULL DEFAULT 0"),
    ("workflow_budget_policies", "committed_active_runtime_seconds", "FLOAT NOT NULL DEFAULT 0.0"),
    ("workflow_budget_policies", "max_provider_http_attempts", "INTEGER"),
    ("workflow_budget_policies", "used_provider_http_attempts", "INTEGER NOT NULL DEFAULT 0"),
    ("workflow_budget_policies", "max_pdf_http_attempts", "INTEGER"),
    ("workflow_budget_policies", "used_pdf_http_attempts", "INTEGER NOT NULL DEFAULT 0"),
    ("workflow_budget_policies", "provider_http_telemetry", "JSON NOT NULL DEFAULT '{}'"),
]


def _apply_additive_migrations(target_engine: Optional[Engine] = None) -> None:
    """Safely adds additive columns to existing SQLite tables without data loss."""
    eng = target_engine or engine
    if eng.dialect.name != "sqlite":
        return
    with eng.begin() as conn:
        table_cache: dict[str, set[str]] = {}
        for table_name, col_name, col_def in _ADDITIVE_COLUMNS:
            if table_name not in table_cache:
                rows = conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
                table_cache[table_name] = {r[1] for r in rows}
            if table_cache[table_name] and col_name not in table_cache[table_name]:
                conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}"))
                table_cache[table_name].add(col_name)
                logger.info(f"Applied additive column {table_name}.{col_name}")


def init_db(target_engine: Optional[Engine] = None) -> None:
    """Initializes tables and applies safe additive migrations in database."""
    eng = target_engine or engine
    logger.info("Initializing database tables...")
    Base.metadata.create_all(bind=eng)
    _apply_additive_migrations(eng)
    logger.info("Database tables initialized successfully.")


def create_isolated_session(
    bind_engine: Optional[Engine] = None,
    enforce_foreign_keys: bool = True,
) -> Session:
    """Creates an isolated SQLAlchemy session for independent execution units.

    Note: Legacy `BenchmarkInputBuilder` (Phase 9) writes synthetic `eval-ds-*` IDs without
    parent `research_requests` rows, so global connections keep SQLite FKs compatibility-safe
    while isolated Phase 10 workflow sessions explicitly enforce `PRAGMA foreign_keys=ON`.
    """
    sess = (
        sessionmaker(autocommit=False, autoflush=False, bind=bind_engine)()
        if bind_engine is not None
        else SessionLocal()
    )
    if enforce_foreign_keys and (bind_engine or engine).dialect.name == "sqlite":
        sess.execute(text("PRAGMA foreign_keys=ON"))
    return sess


active_workflow_db_engine: contextvars.ContextVar[Optional[Engine]] = contextvars.ContextVar(
    "active_workflow_db_engine", default=None
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI Dependency for database session management."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

