"""Database insert and query helpers for the logs table."""

from datetime import datetime, timezone
import json
import sqlite3
from typing import Any

from app.schemas import LogCreate


def _normalize_timestamp(value: datetime | None) -> str:
    """Convert a datetime to a fixed-width UTC ISO-8601 string, defaulting to now."""
    if value is None:
        dt = datetime.now(timezone.utc)
    elif value.tzinfo is None:
        dt = value.replace(tzinfo=timezone.utc)
    else:
        dt = value.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def insert_log(conn: sqlite3.Connection, payload: LogCreate) -> dict[str, Any]:
    """Insert a validated log event into SQLite and return the saved record."""
    timestamp_str = _normalize_timestamp(payload.timestamp)
    metadata_json = (
        json.dumps(payload.metadata) if payload.metadata is not None else None
    )

    with conn:
        cursor = conn.execute(
            """
            INSERT INTO logs (
                timestamp,
                agent_name,
                event_type,
                duration_ms,
                status,
                detail,
                cost_estimate,
                trace_id,
                metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                timestamp_str,
                payload.agent_name,
                payload.event_type,
                payload.duration_ms,
                payload.status,
                payload.detail,
                payload.cost_estimate,
                payload.trace_id,
                metadata_json,
            ),
        )
        log_id = cursor.lastrowid

    return {
        "id": log_id,
        "timestamp": timestamp_str,
        "agent_name": payload.agent_name,
        "event_type": payload.event_type,
        "duration_ms": payload.duration_ms,
        "status": payload.status,
        "detail": payload.detail,
        "cost_estimate": payload.cost_estimate,
        "trace_id": payload.trace_id,
        "metadata": payload.metadata,
    }
