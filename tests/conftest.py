"""Shared test fixtures. Available in every test file without importing."""
import json
import sys
import threading
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import pytest

# Make the kit packages and `mock_api` importable when running `pytest` from the kit root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mock_api"))

from server import make_server  # noqa: E402
from telemetry import capture_spans  # noqa: E402


@dataclass
class TicketAPI:
    url: str
    token: str

    def comments(self, ticket_id):
        """The comments on a ticket right now, read back from the mock API."""
        req = urllib.request.Request(f"{self.url}/tickets/{ticket_id}")
        req.add_header("Authorization", f"Bearer {self.token}")
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())["comments"]


@pytest.fixture()
def ticket_api():
    """A fresh mock ticket API on a free port, with a test token. State resets per test."""
    token = "test-token-0d6e2b9c41f8a375"
    srv = make_server(token, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield TicketAPI(url=f"http://127.0.0.1:{srv.server_address[1]}", token=token)
    srv.shutdown()


@pytest.fixture()
def spans():
    """Spans finished during the test, kept in memory. Use spans.get_finished_spans()."""
    with capture_spans() as exporter:
        yield exporter
