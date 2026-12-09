"""Explicit SQLite table and index schema definitions for the observability store."""

LOGS_TABLE_NAME = "logs"

LOGS_TABLE_COLUMNS = (
    "id",
    "timestamp",
    "agent_name",
    "event_type",
    "duration_ms",
    "status",
    "detail",
    "cost_estimate",
    "trace_id",
    "metadata",
)

CREATE_LOGS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    agent_name TEXT NOT NULL,
    event_type TEXT NOT NULL,
    duration_ms REAL NOT NULL,
    status TEXT NOT NULL,
    detail TEXT NOT NULL,
    cost_estimate REAL,
    trace_id TEXT,
    metadata TEXT
);
"""

CREATE_LOGS_INDEXES_SQL = (
    "CREATE INDEX IF NOT EXISTS idx_logs_agent_name ON logs (agent_name);",
    "CREATE INDEX IF NOT EXISTS idx_logs_timestamp ON logs (timestamp);",
)
