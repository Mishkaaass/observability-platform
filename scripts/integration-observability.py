#!/usr/bin/env python3
"""Verify real metrics, log ingestion, dashboard and local alert delivery."""

import argparse
import http.client
import json
import time
from datetime import datetime
from urllib.parse import urlencode


def get(port, path):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status} on lab port {port}")
        return json.loads(response.read(2_000_000))
    finally:
        connection.close()


def poll(label, predicate, timeout=120):
    deadline = time.monotonic() + timeout
    last = "condition not met"
    while time.monotonic() < deadline:
        try:
            if predicate():
                print(f"[PASS] {label}", flush=True)
                return
        except RuntimeError as exc:
            # Only our fixed-path status messages, never response bodies.
            last = str(exc)
        except (OSError, ValueError, KeyError, http.client.HTTPException) as exc:
            last = type(exc).__name__
        time.sleep(2)
    raise SystemExit(f"[FAIL] {label}: deadline reached ({last})")


def prom(expr):
    data = get(19090, "/api/v1/query?" + urlencode({"query": expr}))
    if data.get("status") != "success":
        raise RuntimeError("Prometheus query failed")
    return data["data"]["result"]


def scalar(expr):
    results = prom(expr)
    return float(results[0]["value"][1]) if len(results) == 1 else None


def learning_pass(mission):
    data = get(18003, "/api/learn/check/" + mission)
    return data == {"mission": mission, "state": "pass"}


def studio_snapshot():
    return get(18003, "/api/overview")


def slo_alert():
    return any(
        alert["labels"].get("alertname") == "SLOFastBurn"
        and alert["status"]["state"] == "active"
        for alert in get(19093, "/api/v2/alerts")
    )


def slo_dashboard():
    dashboard = get(13000, "/api/dashboards/uid/observability-slo")["dashboard"]
    return dashboard["uid"] == "observability-slo"


def grafana_slo():
    data = get(
        13000,
        "/api/datasources/proxy/uid/workload-prometheus/api/v1/query?"
        + urlencode({"query": "lab:slo_availability:5m"}),
    )
    if data.get("status") != "success":
        return False
    values = data["data"]["result"]
    return len(values) == 1 and 0 <= float(values[0]["value"][1]) < 1


def workload_alert():
    return any(
        alert["labels"].get("alertname") == "WorkloadDown"
        and alert["status"]["state"] == "active"
        for alert in get(19093, "/api/v2/alerts")
    )


def grafana_prometheus():
    data = get(
        13000,
        "/api/datasources/proxy/uid/workload-prometheus/api/v1/query?"
        + urlencode({"query": 'up{job="workload"}'}),
    )
    return (
        data.get("status") == "success"
        and len(data["data"]["result"]) == 1
        and float(data["data"]["result"][0]["value"][1]) == 1
    )


def matching_log(start, route, status, minimum_ms=0):
    view = "errors" if status == 503 else "slow" if minimum_ms else "all"
    data = get(18003, "/api/logs?" + urlencode({"view": view}))
    return any(
        event.get("event") == "workload_request"
        and event.get("route") == route
        and event.get("status") == status
        and event.get("duration_ms", -1) >= minimum_ms
        and datetime.fromisoformat(event["timestamp"]).timestamp() * 1e9 >= start
        for event in data["events"]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "stage",
        choices=[
            "healthy",
            "metrics",
            "logs",
            "down",
            "recovered",
            "slo-empty",
            "slo-healthy",
            "slo-burn",
        ],
    )
    stage = parser.parse_args().stage
    if stage == "healthy":
        poll("Prometheus scrapes workload", lambda: scalar('up{job="workload"}') == 1)
        poll(
            "Grafana provisioned real dashboard",
            lambda: (
                get(13000, "/api/dashboards/uid/observability-overview")["dashboard"][
                    "uid"
                ]
                == "observability-overview"
            ),
        )
        poll("Alertmanager available", lambda: bool(get(19093, "/api/v2/status")))
        poll("Grafana executes a real Prometheus query", grafana_prometheus)
        poll("Engineering Lab verifies live scrape", lambda: learning_pass("metrics"))
    elif stage == "slo-empty":
        poll("Grafana SLO dashboard provisioned", slo_dashboard)
        poll(
            "No SLI evidence before workload traffic",
            lambda: not prom("lab:slo_availability:5m"),
        )
        poll(
            "Studio distinguishes no traffic from healthy traffic",
            lambda: (
                studio_snapshot()["metrics"]["scrape_up"] == 1
                and studio_snapshot()["metrics"]["availability"] is None
            ),
        )
    elif stage == "slo-healthy":
        poll(
            "Healthy traffic has 100% availability and unused budget",
            lambda: (
                scalar("lab:slo_availability:5m") == 1
                and scalar("lab:slo_budget_remaining_percent:5m") == 100
            ),
        )
    elif stage == "slo-burn":
        poll(
            "Real failure traffic exceeds the error budget",
            lambda: (
                (scalar("lab:slo_burn_rate:5m") or 0) > 10
                and (scalar("lab:slo_budget_remaining_percent:5m") or 0) < 0
            ),
        )
        poll("Grafana queries actual SLO recording rule", grafana_slo)
        poll("Alertmanager received firing SLOFastBurn", slo_alert)
        poll("Engineering Lab verifies budget", lambda: learning_pass("budget"))
        poll(
            "Studio correlates exhausted budget and active burn alert",
            lambda: (
                (studio_snapshot()["metrics"]["budget_remaining_percent"] or 0) < 0
                and "SLOFastBurn" in studio_snapshot()["active_alerts"]
            ),
        )
    elif stage == "metrics":
        poll(
            "Prometheus ingested real request counter",
            lambda: (scalar('sum(obs_http_requests_total{status="2xx"})') or 0) >= 5,
        )
        poll(
            "Prometheus ingested 5xx counter",
            lambda: (scalar('sum(obs_http_requests_total{status="5xx"})') or 0) >= 5,
        )
        poll(
            "Prometheus ingested latency histogram",
            lambda: (scalar("sum(obs_http_request_duration_seconds_count)") or 0) >= 10,
        )
    elif stage == "logs":
        # Fix the query start for the entire retry window, rather than letting
        # generated events age out while waiting for asynchronous ingestion.
        start = time.time_ns() - 300_000_000_000
        poll(
            "SRE Studio ready",
            lambda: get(18003, "/health") == {"status": "ok"},
        )
        poll(
            "Real HTTP 200 log reached Loki through OTel Collector and SRE Studio",
            lambda: matching_log(start, "/api/status", 200),
            timeout=180,
        )
        poll(
            "Real HTTP 503 log reached Loki",
            lambda: matching_log(start, "/lab/fail", 503),
        )
        poll(
            "Real slow request log includes measured latency",
            lambda: matching_log(start, "/lab/slow", 200, minimum_ms=300),
        )
        poll("Engineering Lab verifies errors", lambda: learning_pass("errors"))
        poll("Engineering Lab verifies latency", lambda: learning_pass("slow"))
    elif stage == "down":
        poll("Prometheus sees failed scrape", lambda: scalar('up{job="workload"}') == 0)
        poll("Alertmanager received firing WorkloadDown", workload_alert)
        poll("Engineering Lab verifies outage", lambda: learning_pass("outage"))
        poll(
            "Studio identifies the outage without claiming request availability",
            lambda: (
                studio_snapshot()["metrics"]["scrape_up"] == 0
                and studio_snapshot()["metrics"]["availability"] is None
                and "WorkloadDown" in studio_snapshot()["active_alerts"]
            ),
        )
    else:
        poll("Prometheus sees recovery", lambda: scalar('up{job="workload"}') == 1)
        poll("Alertmanager cleared WorkloadDown", lambda: not workload_alert())
        poll("Engineering Lab verifies recovery", lambda: learning_pass("recovery"))
        poll(
            "Studio sees recovered scrape and cleared outage alert",
            lambda: (
                studio_snapshot()["metrics"]["scrape_up"] == 1
                and "WorkloadDown" not in studio_snapshot()["active_alerts"]
            ),
        )


if __name__ == "__main__":
    main()
