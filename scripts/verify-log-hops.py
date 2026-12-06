#!/usr/bin/env python3
"""CI-only: verify the local application log and Loki's internal API.

Execute inside the disposable workload container. No host mount, arbitrary
destination, synthetic push or response/log contents in the output.
"""

import http.client
import json
import time
from pathlib import Path
from urllib.parse import urlencode

LOG_FILE = Path("/var/log/observability/workload.jsonl")


def request(path):
    connection = http.client.HTTPConnection("loki", 3100, timeout=4)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        return response.status, response.read(2_000_000)
    finally:
        connection.close()


def wait(label, predicate):
    deadline = time.monotonic() + 100
    last = "condition not met"
    while time.monotonic() < deadline:
        try:
            if predicate():
                print(f"[PASS] {label}", flush=True)
                return
        except RuntimeError as exc:
            last = str(exc)
        except (OSError, ValueError, KeyError, http.client.HTTPException) as exc:
            last = type(exc).__name__
        time.sleep(2)
    raise SystemExit(f"[FAIL] {label}: {last}")


def received_events():
    end = time.time_ns()
    params = urlencode(
        {
            "query": '{service="workload"}',
            "start": end - 300_000_000_000,
            "end": end,
            "limit": 100,
        }
    )
    status, raw = request("/loki/api/v1/query_range?" + params)
    if status != 200:
        raise RuntimeError(f"Loki HTTP {status}")
    data = json.loads(raw)
    if data["status"] != "success":
        raise RuntimeError("Loki query failed")
    events = [
        json.loads(entry[1])
        for stream in data["data"]["result"]
        for entry in stream["values"]
    ]
    return any(e.get("route") == "/lab/fail" and e.get("status") == 503 for e in events)


if __name__ == "__main__":
    wait("Loki internal readiness", lambda: request("/ready")[0] == 200)
    with LOG_FILE.open(encoding="utf-8") as handle:
        entries = [json.loads(line) for line in handle]
    if not any(
        e.get("route") == "/lab/fail" and e.get("status") == 503 for e in entries
    ):
        raise SystemExit("[FAIL] Workload file contains no real failure event")
    print(f"[PASS] Application wrote {len(entries)} JSON events", flush=True)
    wait("Collector forwarded actual HTTP 503 to Loki's internal API", received_events)
