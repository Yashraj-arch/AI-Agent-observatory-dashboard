"""Log ingestion and query API endpoints."""

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.crud import get_logs, insert_log, resolve_since
from app.database import get_db
from app.schemas import LogCreate, LogResponse, LogStatus

router = APIRouter(prefix="/logs", tags=["logs"])


def validate_since_param(
    since: str | None = Query(
        default=None,
        description="Filter from 'today', '<N>m|h|d' (e.g. '24h'), or an ISO-8601 timestamp.",
    ),
) -> str | None:
    """Validate the optional 'since' query parameter at the HTTP boundary."""
    try:
        resolve_since(since)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
    return since


@router.post("", response_model=LogResponse, status_code=status.HTTP_201_CREATED)
def create_log(
    payload: LogCreate,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Ingest a single agent observability event and store it in SQLite."""
    return insert_log(conn, payload)


@router.get("", response_model=list[LogResponse])
def list_logs(
    agent_name: str | None = Query(default=None),
    since: str | None = Depends(validate_since_param),
    event_type: str | None = Query(default=None),
    status_filter: LogStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=1000),
    conn: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, Any]]:
    """Fetch stored logs ordered newest-first with optional filters."""
    return get_logs(
        conn,
        agent_name=agent_name,
        since=since,
        event_type=event_type,
        status=status_filter,
        limit=limit,
    )
