"""Read-only SRE snapshot with fixed destinations, queries and output fields."""

import http.client
import json
import math
from urllib.parse import urlencode

from fastapi import APIRouter
from fastapi.responses import HTMLResponse, JSONResponse

router = APIRouter()
METRICS = {
    "up": "scrape_up",
    "lab:slo_availability:5m": "availability",
    "lab:slo_budget_remaining_percent:5m": "budget_remaining_percent",
    "lab:slo_burn_rate:5m": "burn_rate",
    "lab:slo_eligible_requests:5m": "eligible_requests",
}
PROMQL = (
    '{__name__=~"lab:slo_availability:5m|lab:slo_budget_remaining_percent:5m'
    '|lab:slo_burn_rate:5m|lab:slo_eligible_requests:5m"} or up{job="workload"}'
)
ALERTS = {"WorkloadDown", "HighErrorRate", "SLOFastBurn", "CanaryLatencyWarning"}
MAX_BYTES = 256_000
BACKEND_ERRORS = (
    OSError,
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
    OverflowError,
    http.client.HTTPException,
)


def read_backend(backend):
    # No request-controlled path, host, port, expression or forwarding headers.
    if backend == "metrics":
        host, port = "prometheus", 9090
        path = "/api/v1/query?" + urlencode({"query": PROMQL})
    elif backend == "alerts":
        host, port = "alertmanager", 9093
        path = "/api/v2/alerts"
    else:
        raise ValueError("unknown backend")
    connection = http.client.HTTPConnection(host, port, timeout=3)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        body = response.read(MAX_BYTES + 1)
        if response.status != 200 or len(body) > MAX_BYTES:
            raise ValueError("backend unavailable")
        return json.loads(body)
    finally:
        connection.close()


def parse_metrics(payload):
    if payload["status"] != "success" or payload["data"]["resultType"] != "vector":
        raise ValueError("invalid result")
    values = dict.fromkeys(METRICS.values())
    seen = set()
    for sample in payload["data"]["result"]:
        name = METRICS[sample["metric"]["__name__"]]
        value = float(sample["value"][1])
        if name in seen or not math.isfinite(value):
            raise ValueError("invalid metric")
        seen.add(name)
        if name == "scrape_up" and value not in (0, 1):
            raise ValueError("invalid scrape state")
        if name == "availability" and not 0 <= value <= 1:
            raise ValueError("invalid availability")
        if name in {"burn_rate", "eligible_requests"} and value < 0:
            raise ValueError("invalid count")
        if name == "budget_remaining_percent" and value > 100:
            raise ValueError("invalid budget")
        values[name] = value
    # Suppress potentially stale availability samples during a failed scrape.
    if values["scrape_up"] != 1:
        for name in ("availability", "budget_remaining_percent", "burn_rate"):
            values[name] = None
    return values


def parse_alerts(payload):
    if not isinstance(payload, list):
        raise ValueError("invalid alert list")
    active = set()
    for alert in payload:
        name = alert["labels"].get("alertname")
        if name in ALERTS and alert["status"]["state"] == "active":
            active.add(name)
    return sorted(active)


def snapshot():
    metrics = None
    alerts = None
    try:
        metrics = parse_metrics(read_backend("metrics"))
    except BACKEND_ERRORS:
        pass
    try:
        alerts = parse_alerts(read_backend("alerts"))
    except BACKEND_ERRORS:
        pass
    return {
        "status": "ok" if metrics is not None and alerts is not None else "partial",
        "metrics": metrics,
        "active_alerts": alerts,
    }


@router.get("/api/overview")
def overview_data():
    data = snapshot()
    return JSONResponse(data, status_code=200 if data["status"] == "ok" else 503)


def display_number(value, suffix="", scale=1):
    return "No data" if value is None else f"{value * scale:.2f}{suffix}"


@router.get("/overview", response_class=HTMLResponse)
def overview_page():
    data = snapshot()
    metrics = data["metrics"]
    alerts = data["active_alerts"]
    rows = []
    if metrics is None:
        rows.append("<p>Prometheus unavailable. Metrics are unknown.</p>")
    else:
        scrape = {0: "Down", 1: "Up", None: "Unknown"}[metrics["scrape_up"]]
        fields = (
            ("Scrape status", scrape),
            (
                "Request availability (5m)",
                display_number(metrics["availability"], "%", 100),
            ),
            (
                "Remaining error budget",
                display_number(metrics["budget_remaining_percent"], "%"),
            ),
            ("Burn rate (5m)", display_number(metrics["burn_rate"], "x")),
            ("Eligible requests (5m)", display_number(metrics["eligible_requests"])),
        )
        rows.extend(
            f"<p><strong>{name}</strong> &middot; {value}</p>" for name, value in fields
        )
    if alerts is None:
        alert_text = "Alertmanager unavailable. Alert state is unknown."
    else:
        alert_text = ", ".join(alerts) if alerts else "No active lab alerts."
    return HTMLResponse(
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>SRE Studio overview</title><link rel="stylesheet" href="/style.css">'
        "<main><h1>SRE Studio — Live overview</h1>"
        "<p>Real local APIs. No data is not evidence of health. "
        "Teaching SLO: 99.9% over five minutes.</p>"
        '<nav><a href="/hub">Control Center</a><a href="/learn">Engineering Lab</a>'
        '<a href="/overview">Refresh</a>'
        '<a href="/hub?tab=logs">Logs and traces</a>'
        '<a href="http://127.0.0.1:13000/d/observability-overview">RED dashboard</a>'
        '<a href="http://127.0.0.1:13000/d/observability-slo">SLO dashboard</a>'
        '<a href="http://127.0.0.1:19090/targets">Scrape targets</a>'
        '<a href="http://127.0.0.1:19093/">Alertmanager</a></nav>'
        "<section><h2>Metrics and reliability</h2>"
        + "".join(rows)
        + f"</section><section><h2>Active alerts</h2><p>{alert_text}</p>"
        "</section>"
        "<footer><small>Developed by Moshe Bogo</small></footer></main></html>",
        status_code=200 if data["status"] == "ok" else 503,
    )
