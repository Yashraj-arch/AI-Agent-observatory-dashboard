"""Tests for the non-blocking agent SDK helper in sdk/logger.py."""

from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
import socket
import sqlite3
import sys
import threading

from fastapi.testclient import TestClient
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
for path_entry in (str(ROOT_DIR), str(BACKEND_DIR)):
    if path_entry not in sys.path:
        sys.path.insert(0, path_entry)

from app.database import get_connection, get_db, init_db
from app.main import app
from sdk import logger as sdk_logger


@pytest.fixture()
def isolated_app_client(tmp_path: Path) -> Iterator[TestClient]:
    """Provide a FastAPI TestClient backed by an isolated temporary SQLite file."""
    db_file = tmp_path / "sdk_e2e.db"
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
            yield client
    finally:
        app.dependency_overrides.clear()


def test_log_event_sends_real_http_post_in_background(
    isolated_app_client: TestClient,
) -> None:
    """Verify sdk.log_event() posts asynchronously over HTTP into FastAPI + SQLite."""

    class _BridgeHandler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length)
            payload = json.loads(raw_body.decode("utf-8"))
            res = isolated_app_client.post(self.path, json=payload)
            self.send_response(res.status_code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(res.content)

        def log_message(self, format: str, *args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), _BridgeHandler)
    port = server.server_address[1]
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    try:
        sdk_logger.configure(
            agent_name="whatsapp-bot",
            endpoint_url=f"http://127.0.0.1:{port}/logs",
            timeout=2.0,
        )
        worker = sdk_logger.log_event(
            "llm_call",
            450.5,
            "success",
            "280 tokens",
            cost_estimate=0.0018,
            trace_id="turn-99",
            metadata={"model": "gpt-4o-mini"},
        )
        assert worker is not None
        worker.join(timeout=5.0)
        assert not worker.is_alive()
    finally:
        server.shutdown()
        server.server_close()

    logs = isolated_app_client.get("/logs").json()
    assert len(logs) == 1
    assert logs[0]["agent_name"] == "whatsapp-bot"
    assert logs[0]["event_type"] == "llm_call"
    assert logs[0]["duration_ms"] == 450.5
    assert logs[0]["cost_estimate"] == 0.0018
    assert logs[0]["trace_id"] == "turn-99"
    assert logs[0]["metadata"] == {"model": "gpt-4o-mini"}


def test_log_event_never_raises_when_server_unreachable(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify failed HTTP delivery logs a warning and never crashes the host agent."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        unused_port = sock.getsockname()[1]

    with caplog.at_level(logging.WARNING, logger="observability.sdk"):
        sdk_logger.log_event(
            "tool_call",
            120.0,
            "failure",
            "calendar API timeout",
            endpoint_url=f"http://127.0.0.1:{unused_port}/logs",
            timeout=0.5,
            blocking=True,
        )

    assert any("Failed to send observability log" in rec.message for rec in caplog.records)
