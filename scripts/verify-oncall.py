#!/usr/bin/env python3
"""End-to-end verification against the disposable, real Compose lab."""

import http.client
import json
import re
import time
from urllib.parse import urlencode

HOST = "127.0.0.1"
PORT = 18003
ORIGIN = f"http://{HOST}:{PORT}"


def request(path, fields=None):
    connection = http.client.HTTPConnection(HOST, PORT, timeout=15)
    try:
        headers = {}
        body = None
        if fields is not None:
            body = urlencode(fields)
            headers = {
                "Origin": ORIGIN,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        connection.request("GET" if fields is None else "POST", path, body, headers)
        response = connection.getresponse()
        data = response.read(1_000_001)
        if response.status != (200 if fields is None else 303):
            raise RuntimeError(f"{path}: HTTP {response.status}")
        if len(data) > 1_000_000:
            raise RuntimeError("Oversized response")
        return data.decode()
    finally:
        connection.close()


def state():
    return json.loads(request("/api/hub/oncall"))


def wait(label, predicate, seconds=65):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        current = state()
        if current["phase"] in {"failed", "expired", "stopped"}:
            raise RuntimeError(current["message"])
        if predicate(current):
            print(f"[PASS] {label}", flush=True)
            return current
        time.sleep(2)
    raise RuntimeError(f"Timed out: {label}; phase={state()['phase']}")


def main():
    page = request("/hub?tab=oncall")
    match = re.search(r'name="token" value="([A-Za-z0-9_-]+)"', page)
    if not match:
        raise RuntimeError("On-call form unavailable")
    token = match[1]

    def act(action):
        request("/hub/oncall", {"token": token, "action": action})

    if state()["phase"] != "idle":
        raise RuntimeError("Use a fresh disposable Studio")
    act("start")
    try:
        warned = wait(
            "Real Prometheus and Alertmanager early warning",
            lambda d: (
                d["phase"] == "investigate"
                and bool(d.get("signal"))
                and d["signal"]["alert"]
            ),
        )
        identity = warned["fault_trace"]
        deadline = time.monotonic() + 65
        while time.monotonic() < deadline:
            act("collect")
            evidence = state()["evidence"]
            if evidence:
                assert evidence["trace_id"] == identity
                assert evidence["inventory_ms"] >= 250
                print("[PASS] Correlated real Loki and Tempo evidence", flush=True)
                break
            time.sleep(2)
        else:
            raise RuntimeError("No correlated evidence")
        act("orders")
        assert state()["phase"] == "investigate"
        act("inventory")
        assert state()["phase"] == "diagnosed"
        act("silence")
        assert state()["phase"] == "diagnosed"
        act("rollback")
        assert state()["phase"] == "recovering"
        ready = wait(
            "Fresh healthy probes and cleared alert", lambda d: d["recovery_ready"]
        )
        assert ready["healthy"] >= 3
        assert ready["signal"]["stamp"] >= ready["repaired_at"]
        assert not ready["signal"]["alert"]
        act("verify")
        assert state()["phase"] == "resolved"
        assert "PASS: fresh probes" in request("/hub?tab=oncall")
        print("[PASS] On-call workflow verified end to end", flush=True)
    finally:
        if state()["phase"] in {
            "baseline",
            "observing",
            "investigate",
            "diagnosed",
            "recovering",
        }:
            act("stop")


if __name__ == "__main__":
    main()
