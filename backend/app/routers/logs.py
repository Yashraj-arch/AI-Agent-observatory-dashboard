"""Log ingestion and query API endpoints."""

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, status

from app.crud import insert_log
from app.database import get_db
from app.schemas import LogCreate, LogResponse

router = APIRouter(prefix="/logs", tags=["logs"])


@router.post("", response_model=LogResponse, status_code=status.HTTP_201_CREATED)
def create_log(
    payload: LogCreate,
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Ingest a single agent observability event and store it in SQLite."""
    return insert_log(conn, payload)
