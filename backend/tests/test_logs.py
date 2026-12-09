"""Tests for SQLite schema initialization, WAL mode, row mapping, and POST /logs."""

from collections.abc import Iterator
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys

from fastapi.testclient import TestClient
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import get_connection, get_db, init_db
from app.main import app
from app.models import LOGS_TABLE_COLUMNS


@pytest.fixture()
def test_client(tmp_path: Path) -> Iterator[tuple[TestClient, Path]]:
    """Provide a FastAPI TestClient wired to an isolated temporary SQLite file."""
    db_file = tmp_path / "api_test.db"
    init_db(db_file)

    def override_get_db() -> Iterator[sqlite3.Connection]:
        conn = get_connection(db_file)
        try:
            yield conn
        finally:
            conn.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client, db_file
    finally:
        app.dependency_overrides.clear()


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


def test_health_endpoint(test_client: tuple[TestClient, Path]) -> None:
    client, _ = test_client
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_post_log_defaults_timestamp_and_nullable_fields(
    test_client: tuple[TestClient, Path],
) -> None:
    client, db_file = test_client

    response = client.post(
        "/logs",
        json={
            "agent_name": "  whatsapp-bot  ",
            "event_type": "message_received",
            "duration_ms": 14.5,
            "status": "success",
            "detail": "received voice note",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["agent_name"] == "whatsapp-bot"
    assert body["timestamp"].endswith("Z")
    assert body["cost_estimate"] is None
    assert body["trace_id"] is None
    assert body["metadata"] is None

    with closing(get_connection(db_file)) as conn:
        row = conn.execute("SELECT * FROM logs WHERE id = 1;").fetchone()
        assert row is not None
        assert row["agent_name"] == "whatsapp-bot"
        assert row["duration_ms"] == 14.5


def test_post_log_persists_cost_trace_metadata_and_normalizes_utc_timestamp(
    test_client: tuple[TestClient, Path],
) -> None:
    client, db_file = test_client
    meta = {"model": "gpt-4o-mini", "tokens": 512}

    response = client.post(
        "/logs",
        json={
            "timestamp": "2026-12-09T18:00:00+05:30",
            "agent_name": "whatsapp-bot",
            "event_type": "llm_call",
            "duration_ms": 2300,
            "status": "success",
            "detail": "512 tokens",
            "cost_estimate": 0.004,
            "trace_id": "turn-001",
            "metadata": meta,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["timestamp"] == "2026-12-09T12:30:00.000000Z"
    assert body["cost_estimate"] == 0.004
    assert body["trace_id"] == "turn-001"
    assert body["metadata"] == meta

    with closing(get_connection(db_file)) as conn:
        row = conn.execute("SELECT * FROM logs WHERE id = 1;").fetchone()
        assert row is not None
        assert json.loads(row["metadata"]) == meta


@pytest.mark.parametrize(
    "bad_payload",
    [
        {
            "agent_name": "   ",
            "event_type": "llm_call",
            "duration_ms": 100,
            "status": "success",
            "detail": "blank agent",
        },
        {
            "agent_name": "whatsapp-bot",
            "event_type": "llm_call",
            "duration_ms": -1,
            "status": "success",
            "detail": "negative duration",
        },
        {
            "agent_name": "whatsapp-bot",
            "event_type": "llm_call",
            "duration_ms": 100,
            "status": "ok",
            "detail": "invalid status literal",
        },
        {
            "agent_name": "whatsapp-bot",
            "event_type": "llm_call",
            "duration_ms": 100,
            "status": "failure",
            "detail": "negative cost",
            "cost_estimate": -0.01,
        },
    ],
)
def test_post_log_rejects_invalid_payloads(
    test_client: tuple[TestClient, Path],
    bad_payload: dict,
) -> None:
    client, _ = test_client
    response = client.post("/logs", json=bad_payload)
    assert response.status_code == 422
