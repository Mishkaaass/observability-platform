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
                pages = {
                    "overview": get("/hub", as_json=False),
                    "traffic": get("/hub?tab=traffic", as_json=False),
                    "prometheus": get("/hub?tab=prometheus", as_json=False),
                    "grafana": get("/hub?tab=grafana", as_json=False),
                    "live": get("/hub?tab=overview&live=1", as_json=False),
                    "metrics": get("/hub?tab=metrics", as_json=False),
                    "alerts": get("/hub?tab=alerts", as_json=False),
                    "logs": get("/hub?tab=logs&view=slow", as_json=False),
                    "traces": get(
                        "/hub?tab=traces&trace_id=" + trace_id, as_json=False
                    ),
                    "learn": get("/hub?tab=learn&mission=traces", as_json=False),
                    "quiz": get("/hub?tab=quiz&question=1&answer=1", as_json=False),
                }
                expected = {
                    "overview": ("Observability Control Center", "Request performance"),
                    "metrics": ("Grafana", "Reliability and error budget"),
                    "traffic": ("Current traffic session", "Open live overview"),
                    "prometheus": ("Prometheus API", "Explore actual PromQL"),
                    "grafana": (
                        "Open RED dashboard",
                        "Open SLO dashboard",
                        "Provisioned",
                    ),
                    "live": ('src="/hub-live.js"', "Pause live"),
                    "alerts": ("SLOFastBurn",),
                    "logs": (trace_id, "Inspect trace", "Loki query explorer"),
                    "traces": ("inventory.check", trace_id, "Relative timeline"),
                    "learn": ("EXERCISE 4 OF 7", "Evidence: PASS"),
                    "quiz": ("Correct!",),
                }
                if all(
                    item in pages[name]
                    for name, terms in expected.items()
                    for item in terms
                ):
                    print("[PASS] Unified console queries real Grafana range data")
                    print("[PASS] Real alerts, logs, linked trace and guided evidence")
                    print("[PASS] All workspace screens and knowledge feedback")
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
