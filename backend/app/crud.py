"""Database insert and query helpers for the logs table."""

from datetime import datetime, timedelta, timezone
import json
import re
import sqlite3
from typing import Any

from app.schemas import LogCreate, LogStatus

_RELATIVE_SINCE_PATTERN = re.compile(r"^(\d+)([mhd])$", re.IGNORECASE)
_DURATION_UNITS = {
    "m": "minutes",
    "h": "hours",
    "d": "days",
}


def _normalize_timestamp(value: datetime | None) -> str:
    """Convert a datetime to a fixed-width UTC ISO-8601 string, defaulting to now."""
    if value is None:
        dt = datetime.now(timezone.utc)
    elif value.tzinfo is None:
        dt = value.replace(tzinfo=timezone.utc)
    else:
        dt = value.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def resolve_since(
    since: str | None,
    now: datetime | None = None,
) -> str | None:
    """Resolve 'today', '<N>m|h|d', or an ISO-8601 string into a UTC timestamp string."""
    if since is None:
        return None
    cleaned = since.strip()
    if not cleaned:
        return None

    reference = now or datetime.now(timezone.utc)
    if reference.tzinfo is None:
        reference = reference.replace(tzinfo=timezone.utc)
    else:
        reference = reference.astimezone(timezone.utc)

    if cleaned.lower() == "today":
        start_of_day = reference.replace(hour=0, minute=0, second=0, microsecond=0)
        return _normalize_timestamp(start_of_day)

    match = _RELATIVE_SINCE_PATTERN.match(cleaned)
    if match:
        amount = int(match.group(1))
        unit_key = match.group(2).lower()
        delta = timedelta(**{_DURATION_UNITS[unit_key]: amount})
        return _normalize_timestamp(reference - delta)

    try:
        parsed = datetime.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(
            f"Invalid 'since' value {since!r}. Use 'today', '<N>m|h|d', or an ISO-8601 timestamp."
        ) from exc
    return _normalize_timestamp(parsed)


def _build_where_clause(
    agent_name: str | None = None,
    since: str | None = None,
    event_type: str | None = None,
    status: LogStatus | None = None,
) -> tuple[str, list[Any]]:
    """Build a parameterized SQLite WHERE clause and parameter list."""
    conditions: list[str] = []
    params: list[Any] = []

    if agent_name is not None and agent_name.strip():
        conditions.append("agent_name = ?")
        params.append(agent_name.strip())

    since_ts = resolve_since(since)
    if since_ts is not None:
        conditions.append("timestamp >= ?")
        params.append(since_ts)

    if event_type is not None and event_type.strip():
        conditions.append("event_type = ?")
        params.append(event_type.strip())

    if status is not None:
        conditions.append("status = ?")
        params.append(status)

    if not conditions:
        return "", []
    return "WHERE " + " AND ".join(conditions), params


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a SQLite Row into a JSON-serializable log dictionary."""
    raw_metadata = row["metadata"]
    return {
        "id": row["id"],
        "timestamp": row["timestamp"],
        "agent_name": row["agent_name"],
        "event_type": row["event_type"],
        "duration_ms": row["duration_ms"],
        "status": row["status"],
        "detail": row["detail"],
        "cost_estimate": row["cost_estimate"],
        "trace_id": row["trace_id"],
        "metadata": json.loads(raw_metadata) if raw_metadata is not None else None,
    }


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


def get_logs(
    conn: sqlite3.Connection,
    agent_name: str | None = None,
    since: str | None = None,
    event_type: str | None = None,
    status: LogStatus | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """Query logs ordered newest-first with optional filters and limit."""
    where_sql, params = _build_where_clause(
        agent_name=agent_name,
        since=since,
        event_type=event_type,
        status=status,
    )
    rows = conn.execute(
        f"""
        SELECT
            id,
            timestamp,
            agent_name,
            event_type,
            duration_ms,
            status,
            detail,
            cost_estimate,
            trace_id,
            metadata
        FROM logs
        {where_sql}
        ORDER BY timestamp DESC, id DESC
        LIMIT ?
        """,
        [*params, limit],
    ).fetchall()
    return [_row_to_dict(row) for row in rows]


def get_stats_summary(
    conn: sqlite3.Connection,
    agent_name: str | None = None,
    since: str | None = None,
) -> dict[str, Any]:
    """Compute aggregate counts, error rate (%), average latency, and cost."""
    where_sql, params = _build_where_clause(agent_name=agent_name, since=since)

    totals = conn.execute(
        f"""
        SELECT
            COUNT(*) AS total_events,
            COALESCE(SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END), 0) AS success_count,
            COALESCE(SUM(CASE WHEN status = 'failure' THEN 1 ELSE 0 END), 0) AS failure_count,
            COALESCE(AVG(duration_ms), 0.0) AS avg_duration_ms,
            COALESCE(SUM(cost_estimate), 0.0) AS total_cost
        FROM logs
        {where_sql}
        """,
        params,
    ).fetchone()

    breakdown_rows = conn.execute(
        f"""
        SELECT event_type, COUNT(*) AS count
        FROM logs
        {where_sql}
        GROUP BY event_type
        ORDER BY count DESC, event_type ASC
        """,
        params,
    ).fetchall()

    total_events = int(totals["total_events"])
    success_count = int(totals["success_count"])
    failure_count = int(totals["failure_count"])
    error_rate = (
        round((failure_count / total_events) * 100, 2) if total_events > 0 else 0.0
    )

    return {
        "total_events": total_events,
        "success_count": success_count,
        "failure_count": failure_count,
        "error_rate": error_rate,
        "avg_duration_ms": round(float(totals["avg_duration_ms"]), 2),
        "total_cost": round(float(totals["total_cost"]), 6),
        "breakdown_by_event_type": {
            row["event_type"]: int(row["count"]) for row in breakdown_rows
        },
    }
