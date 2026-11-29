#!/usr/bin/env python3
"""Verify real Grafana range results and the unified log-to-trace workspace."""

import http.client
import json
import time


def get(path, as_json=True):
    connection = http.client.HTTPConnection("127.0.0.1", 18003, timeout=20)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        body = response.read(2_000_001)
        if response.status != 200 or len(body) > 2_000_000:
            raise RuntimeError("hub response unavailable")
        return json.loads(body) if as_json else body.decode("utf-8")
    finally:
        connection.close()


def verify():
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            data = get("/api/hub/charts")
            series = data["series"]
            if all(series[name] for name in ("rate", "errors", "latency", "burn")):
                if not any(value > 0 for _, value in series["errors"]):
                    raise ValueError("no error evidence")
                logs = get("/api/logs?view=slow")["events"]
                event = next(
                    e for e in logs if e["route"] == "/lab/order" and e.get("trace_id")
                )
                trace_id = event["trace_id"]
                page = get("/hub?trace_id=" + trace_id, as_json=False)
                required = (
                    "Observability Control Center",
                    "Grafana",
                    "SLOFastBurn",
                    "inventory.check",
                    trace_id,
                    "Knowledge check",
                )
                if all(item in page for item in required):
                    print("[PASS] Unified console queries real Grafana range data")
                    print("[PASS] Log-to-trace navigation and learning on one page")
                    return
        except (
            OSError,
            ValueError,
            KeyError,
            RuntimeError,
            StopIteration,
            http.client.HTTPException,
        ):
            pass
        time.sleep(2)
    raise SystemExit("[FAIL] Unified console evidence not available within deadline")


if __name__ == "__main__":
    verify()
