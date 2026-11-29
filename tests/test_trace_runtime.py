"""Lab trace routes fail closed when the feature is not enabled."""

from fastapi.testclient import TestClient

from app.inventory import app as inventory
from app.main import app


def test_orders_and_inventory_disabled_by_default(monkeypatch):
    monkeypatch.delenv("LAB_TRACING", raising=False)
    monkeypatch.delenv("LAB_INCIDENTS", raising=False)
    with TestClient(app) as client:
        assert client.get("/lab/order/healthy").status_code == 404
        assert "/lab/order/{mode}" not in client.get("/openapi.json").json()["paths"]
    with TestClient(inventory) as client:
        assert client.get("/internal/reserve/healthy").status_code == 404
        assert client.get("/openapi.json").status_code == 404
        assert client.get("/ready").status_code == 200


def test_no_tracer_fails_closed(monkeypatch):
    monkeypatch.setenv("LAB_TRACING", "1")
    monkeypatch.setenv("LAB_INCIDENTS", "1")
    # No lifespan / exporter setup: cannot silently return a fabricated trace.
    assert TestClient(app).get("/lab/order/healthy").status_code == 503
