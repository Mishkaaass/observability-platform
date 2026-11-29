#!/usr/bin/env python3
"""Verify two actual services, real Tempo spans, and the matching Loki event."""

import http.client
import json
import re
import time

NAMES = ("orders.request", "inventory.request", "inventory.reserve", "inventory.check")


def request(port, path):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        return response.status, json.loads(response.read(2_000_000))
    finally:
        connection.close()


def wait(label, predicate):
    deadline = time.monotonic() + 120
    last = "condition not met"
    while time.monotonic() < deadline:
        try:
            if predicate():
                print(f"[PASS] {label}", flush=True)
                return
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            http.client.HTTPException,
        ) as exc:
            last = type(exc).__name__
        time.sleep(2)
    raise SystemExit(f"[FAIL] {label}: {last}")


def verify_mode(mode, expected):
    status, body = request(18000, "/lab/order/" + mode)
    trace_id = body.get("trace_id", "")
    if (
        status != expected
        or not re.fullmatch(r"[a-f0-9]{32}", trace_id)
        or trace_id == "0" * 32
    ):
        raise SystemExit(f"[FAIL] order request: {mode}, HTTP {status}")

    def trace_found():
        status, result = request(18003, "/api/traces/" + trace_id)
        if status != 200 or result["trace_id"] != trace_id:
            return False
        spans = {span["name"]: span for span in result["spans"]}
        if set(spans) != set(NAMES) or spans[NAMES[0]]["parent_id"] is not None:
            return False
        for index, name in enumerate(NAMES):
            span = spans[name]
            service = "orders" if index < 2 else "inventory"
            if span["service"] != service or span["http_status"] != expected:
                return False
            if expected == 503 and not span["error"]:
                return False
            if index and span["parent_id"] != spans[NAMES[index - 1]]["id"]:
                return False
        return mode != "slow" or spans["inventory.check"]["duration_ms"] >= 300

    def log_found():
        status, result = request(18003, "/api/logs?view=all")
        return status == 200 and any(
            event.get("trace_id") == trace_id
            and event.get("route") == "/lab/order"
            and event.get("status") == expected
            for event in result["events"]
        )

    wait(f"{mode}: four linked spans from Tempo", trace_found)
    wait(f"{mode}: matching real Loki event", log_found)
    print(f"[PASS] trace correlation: {trace_id}", flush=True)


if __name__ == "__main__":
    for mode, expected in (("healthy", 200), ("slow", 200), ("failure", 503)):
        verify_mode(mode, expected)

    wait(
        "Engineering Lab verifies real linked slow trace",
        lambda: (
            request(18003, "/api/learn/check/traces")
            == (200, {"mission": "traces", "state": "pass"})
        ),
    )
