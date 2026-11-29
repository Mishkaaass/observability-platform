"""Trace viewer rejects arbitrary paths before contacting Tempo."""

from fastapi.testclient import TestClient

from app.studio import app
from app.studio_traces import identifier


def test_invalid_trace_id():
    client = TestClient(app)
    assert client.get("/api/traces/not-a-trace").status_code == 400
    assert client.get("/api/traces/" + "0" * 32).status_code == 400


def test_identifier():
    assert identifier("A" * 32, 16) == "a" * 32
    assert identifier("AQEBAQEBAQE=", 8) == "01" * 8
