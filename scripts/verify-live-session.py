#!/usr/bin/env python3
"""Prove a browser-controlled traffic session reaches the actual stores."""

import http.client
import json
import re
import time
from datetime import datetime
from urllib.parse import urlencode


def request(port, path, fields=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        headers = {}
        method = "GET"
        body = None
        if fields is not None:
            method = "POST"
            body = urlencode(fields)
            headers = {
                "Content-Type": "application/x-www-form-urlencoded",
                "Origin": f"http://127.0.0.1:{port}",
            }
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        data = response.read(2_000_001)
        expected = 303 if fields is not None else 200
        if response.status != expected or len(data) > 2_000_000:
            raise RuntimeError(f"HTTP {response.status} for {path}")
        return data.decode("utf-8")
    finally:
        connection.close()


def get(path):
    return json.loads(request(18003, path))


def poll(label, predicate, seconds=75):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            value = predicate()
            if value:
                print(f"[PASS] {label}", flush=True)
                return value
        except (OSError, ValueError, KeyError, RuntimeError, http.client.HTTPException):
            pass
        time.sleep(2)
    raise RuntimeError(f"Timed out: {label}")


def order_counter():
    query = 'sum(obs_http_requests_total{route="/lab/order"})'
    data = json.loads(request(19090, "/api/v1/query?" + urlencode({"query": query})))
    if data["status"] != "success":
        raise RuntimeError("Prometheus query failed")
    samples = data["data"]["result"]
    return float(samples[0]["value"][1]) if samples else 0.0


def main():
    if get("/api/hub/traffic")["state"] in {"running", "stopping"}:
        raise SystemExit("[STOP] Stop the existing traffic session before verification")
    page = request(18003, "/hub?tab=traffic")
    match = re.search(r'name="token" value="([A-Za-z0-9_-]+)"', page)
    if not match:
        raise RuntimeError("traffic control form unavailable")
    fields = {"token": match[1], "seconds": "60", "mode": "incident"}
    before = order_counter()
    request(18003, "/hub/traffic", fields)
    try:

        def active():
            data = get("/api/hub/traffic")
            if data["responses"] >= 8 and data["server_errors"] >= 2:
                return data
            return None

        data = poll("Browser traffic produces actual 200/503 responses", active)
        started = datetime.fromisoformat(data["started_at"])
        poll(
            "Prometheus order counter increases", lambda: order_counter() >= before + 8
        )

        def new_log():
            events = get("/api/logs?view=errors")["events"]
            return next(
                (
                    event
                    for event in events
                    if event.get("trace_id")
                    and event["route"] == "/lab/order"
                    and datetime.fromisoformat(event["timestamp"]) >= started
                ),
                None,
            )

        event = poll("Loki receives a new failed order from this session", new_log)
        path = "/api/traces/" + event["trace_id"]
        poll(
            "Tempo returns linked spans for the new session log",
            lambda: len(get(path)["spans"]) == 4,
        )
        poll(
            "Alertmanager sees the real burn alert",
            lambda: "SLOFastBurn" in (get("/api/overview")["active_alerts"] or []),
        )
        old_started = data["started_at"]
        request(18003, "/hub/traffic", {**fields, "mode": "healthy"})

        def recovered_session():
            current = get("/api/hub/traffic")
            return (
                current["profile"] == "healthy"
                and current["started_at"] != old_started
                and current["responses"] >= 4
                and current["success"] == current["responses"]
                and current["server_errors"] == 0
                and current["transport_errors"] == 0
            )

        poll(
            "Direct switch to Normal produces new successful orders",
            recovered_session,
            seconds=12,
        )
        poll(
            "Historical five-minute SLO still records earlier failures",
            lambda: (
                (
                    (get("/api/overview")["metrics"] or {}).get(
                        "budget_remaining_percent"
                    )
                    or 0
                )
                < 0
            ),
            seconds=12,
        )
        request(18003, "/hub/traffic", {**fields, "mode": "incident"})
        poll(
            "Direct switch back to Incident produces new HTTP 503",
            lambda: (
                (current := get("/api/hub/traffic"))["profile"] == "incident"
                and current["server_errors"] >= 1
            ),
            seconds=12,
        )
    finally:
        request(18003, "/hub/traffic", {**fields, "mode": "stop"})
        poll(
            "Traffic session stops",
            lambda: get("/api/hub/traffic")["state"] in {"stopped", "finished"},
            seconds=12,
        )
    total = get("/api/hub/traffic")["responses"]
    time.sleep(2)
    assert get("/api/hub/traffic")["responses"] == total
    print("[PASS] No further responses after Stop", flush=True)


if __name__ == "__main__":
    main()
