"""SQLite connection helper, WAL mode configuration, and schema initialization."""

from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
import sqlite3

from app.config import settings
from app.models import CREATE_LOGS_INDEXES_SQL, CREATE_LOGS_TABLE_SQL


def _prepare_db_path(db_path: Path | str | None) -> Path | str:
    """Resolve target path and ensure its parent directory exists for file-backed DBs."""
    if db_path is None:
        resolved = settings.database_path
    elif str(db_path) == ":memory:":
        return ":memory:"
    else:
        resolved = Path(db_path)

    resolved.parent.mkdir(parents=True, exist_ok=True)
    return resolved


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with Row mapping, WAL mode, and a busy timeout."""
    target = _prepare_db_path(db_path)
    conn = sqlite3.connect(target, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency yielding a request-scoped SQLite connection."""
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()


def init_db(db_path: Path | str | None = None) -> Path | str:
    """Create the SQLite database file, logs table, and indexes if they do not exist."""
    target = _prepare_db_path(db_path)
    with closing(get_connection(target)) as conn:
        with conn:
            conn.execute(CREATE_LOGS_TABLE_SQL)
            for index_sql in CREATE_LOGS_INDEXES_SQL:
                conn.execute(index_sql)
    return target
