"""Database connection and session factory."""

from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.models.base import Base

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
]


def _apply_additive_migrations() -> None:
    """Safely adds additive columns to existing SQLite tables without data loss."""
    if not settings.DATABASE_URL.startswith("sqlite"):
        return
    with engine.begin() as conn:
        table_cache: dict[str, set[str]] = {}
        for table_name, col_name, col_def in _ADDITIVE_COLUMNS:
            if table_name not in table_cache:
                rows = conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
                table_cache[table_name] = {r[1] for r in rows}
            if table_name in table_cache and col_name not in table_cache[table_name]:
                conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}"))
                table_cache[table_name].add(col_name)
                logger.info(f"Applied additive column {table_name}.{col_name}")


def init_db() -> None:
    """Initializes tables and applies safe additive migrations in database."""
    logger.info("Initializing database tables...")
    Base.metadata.create_all(bind=engine)
    _apply_additive_migrations()
    logger.info("Database tables initialized successfully.")


def get_db() -> Generator[Session, None, None]:
    """FastAPI Dependency for database session management."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

