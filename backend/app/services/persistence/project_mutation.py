"""Short, serialized transactions for project control-plane mutations."""

from contextlib import contextmanager
import sqlite3

from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from backend.app.models.research_request import ResearchRequest
from backend.app.models.workflow import ResearchWorkflowRun


class ProjectMutationConflict(ValueError):
    """Another database transaction prevented the project mutation."""


@contextmanager
def project_mutation(db: Session, *, request_id=None, run_id=None):
    """Lock before validation and hold the lock across existing repository commits.

    The application session owns the transaction. The joined session flushes on
    repository commit without committing the transaction that owns the lock.
    """
    try:
        conn = db.connection()
        project_id = request_id
        if run_id is not None:
            project_id = (
                select(ResearchWorkflowRun.research_request_id)
                .where(ResearchWorkflowRun.id == run_id)
                .scalar_subquery()
            )
        # UPDATE takes SQLite's reserved write lock or a server database row
        # lock before any mutable state is read. Leave project data unchanged.
        conn.execute(
            update(ResearchRequest)
            .where(ResearchRequest.id == project_id)
            .values(id=ResearchRequest.id, updated_at=ResearchRequest.updated_at)
        )
        with Session(
            bind=conn, join_transaction_mode="rollback_only", autoflush=False, expire_on_commit=False
        ) as unit:
            yield unit
            unit.flush()
        db.commit()
    except BaseException as exc:
        db.rollback()
        if isinstance(exc, OperationalError) and isinstance(exc.orig, sqlite3.OperationalError):
            code = getattr(exc.orig, "sqlite_errorcode", 0) & 0xFF
            if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                raise ProjectMutationConflict("The project is being updated. Refresh and retry.") from exc
        raise
