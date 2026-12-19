from datetime import datetime, timezone

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.core.config import settings
from app.core.errors import ConflictError


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLite engine with foreign key enforcement on EVERY connection.

    SQLite disables foreign keys by default, per connection. Without this
    listener, every FOREIGN KEY ... ON DELETE RESTRICT in the schema would be
    silently ignored by the application.
    """
    new_engine = create_engine(database_url, connect_args={"check_same_thread": False})

    @event.listens_for(new_engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.close()

    return new_engine


engine = create_db_engine(settings.database_url)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """FastAPI dependency: one session per request, always closed.

    Any uncommitted work is rolled back if the request fails.
    """
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def utc_now_iso() -> str:
    """Current UTC time in the same text format as the schema defaults.

    Matches strftime('%Y-%m-%dT%H:%M:%fZ', 'now'), e.g. 2026-12-14T10:00:00.123Z
    """
    now = datetime.now(timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"


# Prefixes of SQLite's own constraint errors. Their raw text contains
# table/column names, so we replace them with neutral messages.
_GENERIC_DB_ERRORS = {
    "UNIQUE constraint failed": "This record already exists.",
    "FOREIGN KEY constraint failed": (
        "A referenced record does not exist, or this record is still used by other data."
    ),
    "CHECK constraint failed": "The data was rejected by a database integrity rule.",
    "NOT NULL constraint failed": "A required value is missing.",
}


def integrity_error_message(error: IntegrityError) -> str:
    """Turn a database IntegrityError into a safe message for the API client.

    Messages raised by our own triggers (RAISE(ABORT, '...')) are business
    rules written for humans, so they are returned as-is.
    """
    raw = str(error.orig)
    for prefix, message in _GENERIC_DB_ERRORS.items():
        if raw.startswith(prefix):
            return message
    return raw


def commit_or_conflict(db: Session) -> None:
    """Commit the transaction; on a database integrity error, roll back and
    raise ConflictError (HTTP 409). Nothing is partially saved."""
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise ConflictError(integrity_error_message(error)) from error


def flush_or_conflict(db: Session) -> None:
    """Same as commit_or_conflict but only sends pending SQL (no commit).

    Useful inside a multi-step transaction when the next step needs the
    database to have accepted (and triggers to have checked) the previous one.
    """
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise ConflictError(integrity_error_message(error)) from error
