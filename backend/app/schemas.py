"""Pydantic request and response validation schemas for log ingestion."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

LogStatus = Literal["success", "failure"]


class LogCreate(BaseModel):
    """Incoming payload accepted by POST /logs."""

    agent_name: str = Field(..., min_length=1, max_length=100)
    event_type: str = Field(..., min_length=1, max_length=100)
    duration_ms: float = Field(..., ge=0)
    status: LogStatus
    detail: str = Field(..., max_length=2000)
    timestamp: datetime | None = None
    cost_estimate: float | None = Field(default=None, ge=0)
    trace_id: str | None = Field(default=None, max_length=128)
    metadata: dict[str, Any] | None = None

    @field_validator("agent_name", "event_type")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        """Trim surrounding whitespace and reject blank strings."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned


class LogResponse(BaseModel):
    """Persisted log record returned by the API."""

    id: int
    timestamp: str
    agent_name: str
    event_type: str
    duration_ms: float
    status: LogStatus
    detail: str
    cost_estimate: float | None = None
    trace_id: str | None = None
    metadata: dict[str, Any] | None = None


class StatsSummaryResponse(BaseModel):
    """Aggregate observability metrics returned by GET /stats/summary."""

    total_events: int
    success_count: int
    failure_count: int
    error_rate: float
    avg_duration_ms: float
    total_cost: float
    breakdown_by_event_type: dict[str, int]
