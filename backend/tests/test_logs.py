"""Tests for SQLite schema initialization, WAL mode, indexes, and row mapping."""

from contextlib import closing
import json
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import get_connection, init_db
from app.models import LOGS_TABLE_COLUMNS


def test_init_db_creates_schema_indexes_and_wal_mode(tmp_path: Path) -> None:
    db_file = tmp_path / "nested" / "test_observability.db"

    created_path = init_db(db_file)
    assert created_path == db_file
    assert db_file.is_file()

    with closing(get_connection(db_file)) as conn:
        journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert journal_mode.lower() == "wal"

        columns_info = conn.execute("PRAGMA table_info(logs);").fetchall()
        column_names = tuple(row["name"] for row in columns_info)
        assert column_names == LOGS_TABLE_COLUMNS

        notnull_by_col = {row["name"]: row["notnull"] for row in columns_info}
        for required_col in (
            "timestamp",
            "agent_name",
            "event_type",
            "duration_ms",
            "status",
            "detail",
        ):
            assert notnull_by_col[required_col] == 1

        for nullable_col in ("cost_estimate", "trace_id", "metadata"):
            assert notnull_by_col[nullable_col] == 0

        indexes = {
            row["name"] for row in conn.execute("PRAGMA index_list(logs);").fetchall()
        }
        assert indexes == {"idx_logs_agent_name", "idx_logs_timestamp"}


def test_insert_and_read_nullable_and_metadata_fields(tmp_path: Path) -> None:
    db_file = tmp_path / "test_rows.db"
    init_db(db_file)

    sample_meta = {"model": "gpt-4o-mini", "tokens": 312}

    with closing(get_connection(db_file)) as conn:
        with conn:
            conn.execute(
                """
                INSERT INTO logs (
                    timestamp, agent_name, event_type, duration_ms, status, detail
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    "2026-12-09T10:30:00Z",
                    "whatsapp-bot",
                    "message_received",
                    18.5,
                    "success",
                    "incoming user message",
                ),
            )
            conn.execute(
                """
                INSERT INTO logs (
                    timestamp, agent_name, event_type, duration_ms, status,
                    detail, cost_estimate, trace_id, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "2026-12-09T10:30:02Z",
                    "whatsapp-bot",
                    "llm_call",
                    1420.0,
                    "success",
                    "312 tokens",
                    0.0021,
                    "trace-abc-123",
                    json.dumps(sample_meta),
                ),
            )

        rows = conn.execute("SELECT * FROM logs ORDER BY id ASC;").fetchall()
        assert len(rows) == 2

        assert rows[0]["agent_name"] == "whatsapp-bot"
        assert rows[0]["cost_estimate"] is None
        assert rows[0]["trace_id"] is None
        assert rows[0]["metadata"] is None

        assert rows[1]["cost_estimate"] == 0.0021
        assert rows[1]["trace_id"] == "trace-abc-123"
        assert json.loads(rows[1]["metadata"]) == sample_meta
