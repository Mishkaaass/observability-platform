"""Verify no-data semantics, strict response fields, and read-only access."""

import pytest
from fastapi.testclient import TestClient

from app import studio_overview
from app.studio import app


def payload(*samples):
    return {
        "status": "success",
        "data": {
            "resultType": "vector",
            "result": [
                {"metric": {"__name__": name}, "value": [123, value]}
                for name, value in samples
            ],
        },
    }


def test_empty_and_down_are_unknown():
    assert studio_overview.parse_metrics(payload())["availability"] is None
    down = payload(("up", "0"), ("lab:slo_availability:5m", "1"))
    metrics = studio_overview.parse_metrics(down)
    assert metrics["scrape_up"] == 0
    assert metrics["availability"] is None


@pytest.mark.parametrize("value", ["NaN", "Inf", "-1", "2"])
def test_invalid_availability(value):
    data = payload(("up", "1"), ("lab:slo_availability:5m", value))
    with pytest.raises(ValueError):
        studio_overview.parse_metrics(data)


def test_overview_only_returns_fixed_fields(monkeypatch):
    def backend(name):
        if name == "metrics":
            return payload(("up", "1"), ("lab:slo_availability:5m", "0.98"))
        return [
            {
                "labels": {"alertname": "SLOFastBurn", "secret": "private"},
                "status": {"state": "active"},
            },
            {
                "labels": {"alertname": "<script>"},
                "status": {"state": "active"},
            },
        ]

    monkeypatch.setattr(studio_overview, "read_backend", backend)
    client = TestClient(app)
    response = client.get("/api/overview")
    assert response.status_code == 200
    assert response.json()["active_alerts"] == ["SLOFastBurn"]
    assert response.json()["metrics"]["availability"] == 0.98
    assert "private" not in response.text
    page = client.get("/overview")
    assert "98.00%" in page.text
    assert "<script>" not in page.text
    assert "default-src 'none'" in page.headers["Content-Security-Policy"]
    assert client.post("/api/overview").status_code == 405


def test_unavailable_is_not_empty(monkeypatch):
    def unavailable(_backend):
        raise OSError("internal detail")

    monkeypatch.setattr(studio_overview, "read_backend", unavailable)
    client = TestClient(app)
    response = client.get("/api/overview")
    assert response.status_code == 503
    assert response.json() == {
        "status": "partial",
        "metrics": None,
        "active_alerts": None,
    }
    page = client.get("/overview")
    assert page.status_code == 503
    assert "unavailable" in page.text
    assert "internal detail" not in page.text
