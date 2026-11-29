"""The local viewer has bounded, fixed read-only views."""

from fastapi.testclient import TestClient

from app import studio

client = TestClient(studio.app)


def test_sanitized_event():
    event = {
        "timestamp": "2026-11-29T00:00:00+00:00",
        "event": "workload_request",
        "route": "/lab/fail",
        "status": 503,
        "duration_ms": 12.5,
        "secret": "never-return",
    }
    cleaned = studio.sanitize(event)
    assert cleaned["status"] == 503
    assert "secret" not in cleaned
    assert studio.sanitize({**event, "route": "<script>"}) is None
    assert studio.sanitize({**event, "duration_ms": float("nan")}) is None


def test_fixed_view_and_unavailable_store(monkeypatch):
    def unavailable(_view):
        raise RuntimeError("internal detail")

    monkeypatch.setattr(studio, "query_loki", unavailable)
    assert client.get("/api/logs?view=arbitrary").status_code == 422
    result = client.get("/api/logs?view=errors")
    assert result.status_code == 503
    assert result.json() == {"detail": "log store unavailable"}
    assert client.post("/api/logs").status_code == 405
    assert client.get("/", headers={"Host": "untrusted.invalid"}).status_code == 400
    page = client.get("/legacy/logs")
    assert page.status_code == 503
    assert "Loki is unavailable" in page.text
    assert "default-src 'none'" in page.headers["Content-Security-Policy"]


def test_real_view_contract(monkeypatch):
    monkeypatch.setattr(studio, "query_loki", lambda view: [])
    assert client.get("/api/logs?view=slow").json() == {"view": "slow", "events": []}
    assert "0 real events" in client.get("/legacy/logs").text


def test_root_opens_control_center():
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/hub"
