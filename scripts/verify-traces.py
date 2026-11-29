#!/usr/bin/env python3
"""Verify real two-service traces and corresponding logs through local Grafana."""

import base64
import http.client
import json
import re
import time
from urllib.parse import urlencode

TRACE_ID = re.compile(r"[a-f0-9]{32}")
NAMES = ("orders.request", "inventory.request", "inventory.reserve", "inventory.check")


def request(port, path):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request("GET", path, headers={"Accept": "application/json"})
        response = connection.getresponse()
        return response.status, json.loads(response.read(2_000_000))
    finally:
        connection.close()


def identifier(value, size):
    if re.fullmatch(rf"[a-fA-F0-9]{{{size * 2}}}", value or ""):
        return value.lower()
    raw = base64.b64decode(value, validate=True)
    if len(raw) != size:
        raise ValueError("wrong span or trace identifier size")
    return raw.hex()


def attributes(values):
    return {value["key"]: value["value"] for value in values}


def verify_trace(body, trace_id, mode):
    trace = body.get("trace", body)
    groups = trace.get("resourceSpans", trace.get("batches", []))
    spans = {}
    for group in groups:
        service = attributes(group["resource"]["attributes"])["service.name"][
            "stringValue"
        ]
        for scope in group.get(
            "scopeSpans", group.get("instrumentationLibrarySpans", [])
        ):
            for span in scope["spans"]:
                spans[span["name"]] = (service, span)
    if set(spans) != set(NAMES):
        return False
    for name, (service, span) in spans.items():
        expected_service = "orders" if name in NAMES[:2] else "inventory"
        if service != expected_service or identifier(span["traceId"], 16) != trace_id:
            return False
        code = attributes(span["attributes"])["http.response.status_code"]["intValue"]
        if int(code) != (503 if mode == "failure" else 200):
            return False
        if mode == "failure" and span.get("status", {}).get("code") not in (
            2,
            "STATUS_CODE_ERROR",
        ):
            return False
    for parent_name, child_name in zip(NAMES, NAMES[1:], strict=False):
        parent = spans[parent_name][1]
        child = spans[child_name][1]
        if identifier(parent["spanId"], 8) != identifier(child["parentSpanId"], 8):
            return False
    if mode == "slow":
        check = spans["inventory.check"][1]
        duration = int(check["endTimeUnixNano"]) - int(check["startTimeUnixNano"])
        if duration < 300_000_000:
            return False
    return True


def wait(label, predicate, timeout=120):
    deadline = time.monotonic() + timeout
    last = "condition not met"
    while time.monotonic() < deadline:
        try:
            if predicate():
                print(f"[PASS] {label}", flush=True)
                return
        except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException) as exc:
            last = type(exc).__name__
        time.sleep(2)
    raise SystemExit(f"[FAIL] {label}: {last}")


def main():
    for mode, expected in (("healthy", 200), ("slow", 200), ("failure", 503)):
        start = time.time_ns() - 5_000_000_000
        status, body = request(18000, "/lab/order/" + mode)
        trace_id = body.get("trace_id", "")
        if status != expected or not TRACE_ID.fullmatch(trace_id):
            raise SystemExit(f"[FAIL] order request: {mode}, HTTP {status}")
        if trace_id == "0" * 32:
            raise SystemExit("[FAIL] invalid no-op trace ID")
        print(f"[PASS] real order request: {mode}, HTTP {status}", flush=True)

        def trace_found():
            status, result = request(
                13000, "/api/datasources/proxy/uid/workload-tempo/api/traces/" + trace_id
            )
            return status == 200 and verify_trace(result, trace_id, mode)

        def log_found():
            params = urlencode(
                {
                    "query": '{service="workload"} |= "' + trace_id + '"',
                    "start": start,
                    "end": time.time_ns(),
                    "limit": 50,
                }
            )
            status, result = request(
                13000,
                "/api/datasources/proxy/uid/workload-loki/loki/api/v1/query_range?"
                + params,
            )
            if status != 200 or result.get("status") != "success":
                return False
            return any(
                event.get("trace_id") == trace_id
                and event.get("route") == "/lab/order"
                and event.get("status") == expected
                for stream in result["data"]["result"]
                for _, line in stream["values"]
                if (event := json.loads(line))
            )

        wait(f"{mode}: four linked spans in Tempo via Grafana", trace_found)
        wait(f"{mode}: same trace ID in real Loki event", log_found)


if __name__ == "__main__":
    main()
