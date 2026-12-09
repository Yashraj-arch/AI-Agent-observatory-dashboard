"""Drop-in, non-blocking observability helper for AI agents (stdlib only)."""

from datetime import datetime, timezone
import json
import logging
import os
import threading
from typing import Any
from urllib import error as urllib_error
from urllib import request as urllib_request

logger = logging.getLogger("observability.sdk")

_DEFAULT_ENDPOINT_URL = os.getenv("OBSERVABILITY_URL", "http://127.0.0.1:8000/logs")
_DEFAULT_AGENT_NAME = os.getenv("OBSERVABILITY_AGENT_NAME", "whatsapp-bot")
_DEFAULT_TIMEOUT_SECONDS = 2.0

_config: dict[str, Any] = {
    "endpoint_url": _DEFAULT_ENDPOINT_URL,
    "agent_name": _DEFAULT_AGENT_NAME,
    "timeout": _DEFAULT_TIMEOUT_SECONDS,
}


def configure(
    *,
    agent_name: str | None = None,
    endpoint_url: str | None = None,
    timeout: float | None = None,
) -> None:
    """Override default SDK settings once at agent startup."""
    if agent_name is not None:
        _config["agent_name"] = agent_name
    if endpoint_url is not None:
        _config["endpoint_url"] = endpoint_url
    if timeout is not None:
        _config["timeout"] = timeout


def _build_payload(
    *,
    timestamp: str,
    agent_name: str,
    event_type: str,
    duration_ms: float,
    status: str,
    detail: str,
    cost_estimate: float | None,
    trace_id: str | None,
    metadata: dict[str, Any] | None,
) -> dict[str, Any]:
    """Assemble the JSON payload matching POST /logs."""
    payload: dict[str, Any] = {
        "timestamp": timestamp,
        "agent_name": agent_name,
        "event_type": event_type,
        "duration_ms": duration_ms,
        "status": status,
        "detail": detail,
    }
    if cost_estimate is not None:
        payload["cost_estimate"] = cost_estimate
    if trace_id is not None:
        payload["trace_id"] = trace_id
    if metadata is not None:
        payload["metadata"] = metadata
    return payload


def _post_payload(endpoint_url: str, payload: dict[str, Any], timeout: float) -> None:
    """Send one log entry over HTTP without ever raising into the host agent."""
    try:
        body = json.dumps(payload).encode("utf-8")
        req = urllib_request.Request(
            url=endpoint_url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib_request.urlopen(req, timeout=timeout) as resp:
            if resp.status >= 400:
                logger.warning(
                    "Observability server returned HTTP %s for %s",
                    resp.status,
                    payload.get("event_type"),
                )
    except (urllib_error.URLError, TimeoutError, OSError, TypeError, ValueError) as exc:
        logger.warning("Failed to send observability log (%s): %s", type(exc).__name__, exc)


def log_event(
    event_type: str,
    duration_ms: float,
    status: str,
    detail: str,
    *,
    agent_name: str | None = None,
    cost_estimate: float | None = None,
    trace_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    endpoint_url: str | None = None,
    timeout: float | None = None,
    blocking: bool = False,
) -> threading.Thread | None:
    """Record one agent step passively without blocking or crashing the caller.

    By default sends the HTTP POST on a daemon background thread and returns
    that Thread immediately (or None when blocking=True).
    """
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    payload = _build_payload(
        timestamp=timestamp,
        agent_name=agent_name or _config["agent_name"],
        event_type=event_type,
        duration_ms=duration_ms,
        status=status,
        detail=detail,
        cost_estimate=cost_estimate,
        trace_id=trace_id,
        metadata=metadata,
    )
    target_url = endpoint_url or _config["endpoint_url"]
    request_timeout = _config["timeout"] if timeout is None else timeout

    if blocking:
        _post_payload(target_url, payload, request_timeout)
        return None

    worker = threading.Thread(
        target=_post_payload,
        args=(target_url, payload, request_timeout),
        daemon=True,
    )
    worker.start()
    return worker
