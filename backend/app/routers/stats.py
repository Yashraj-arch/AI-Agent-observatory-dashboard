"""Observability summary endpoint: GET /stats/summary."""

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, Query

from app.crud import get_stats_summary
from app.database import get_db
from app.routers.logs import validate_since_param
from app.schemas import StatsSummaryResponse

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/summary", response_model=StatsSummaryResponse)
def read_stats_summary(
    agent_name: str | None = Query(default=None),
    since: str | None = Depends(validate_since_param),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    """Return aggregate event counts, error rate, average latency, and cost."""
    return get_stats_summary(conn, agent_name=agent_name, since=since)
