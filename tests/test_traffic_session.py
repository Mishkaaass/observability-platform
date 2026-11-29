"""Test one bounded controller, including actual counts and safe failure."""

import time

from app import studio_traffic as traffic


def until(predicate):
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError("session did not reach expected state")


def test_session_counts_and_stops(monkeypatch):
    monkeypatch.setattr(traffic, "DELAY", 0.01)
    monkeypatch.setattr(traffic, "order", lambda mode: traffic.EXPECTED[mode])
    session = traffic.TrafficSession()
    assert session.start("incident", 60)
    assert not session.start("healthy", 60)
    try:
        until(lambda: session.snapshot()["responses"] >= 4)
        data = session.snapshot()
        assert data["success"] > 0
        assert data["server_errors"] > 0
        assert data["responses"] == data["success"] + data["server_errors"]
        assert data["last_response_at"]
    finally:
        session.stop()
        until(lambda: session.snapshot()["state"] == "stopped")
    assert session.snapshot()["remaining_seconds"] == 0
    total = session.snapshot()["responses"]
    time.sleep(0.03)
    assert session.snapshot()["responses"] == total


def test_session_transport_error_is_visible(monkeypatch):
    def unavailable(mode):
        raise OSError("backend detail")

    monkeypatch.setattr(traffic, "order", unavailable)
    session = traffic.TrafficSession()
    assert session.start("healthy", 60)
    until(lambda: session.snapshot()["state"] == "failed")
    data = session.snapshot()
    assert data["responses"] == 0
    assert data["transport_errors"] == 1
    assert "Orders API did not respond" in data["error"]


def test_unexpected_status_is_not_success(monkeypatch):
    monkeypatch.setattr(traffic, "order", lambda mode: 404)
    session = traffic.TrafficSession()
    assert session.start("healthy", 60)
    until(lambda: session.snapshot()["state"] == "failed")
    assert session.snapshot()["other"] == 1
    assert session.snapshot()["success"] == 0
