"""Local SRE viewer: fixed queries, sanitized events and bounded exercises."""

import html
import http.client
import json
import math
import re
import time
from datetime import datetime
from typing import Literal
from urllib.parse import urlencode

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.studio_hub import router as hub_router
from app.studio_learning import router as learning_router
from app.studio_overview import router as overview_router
from app.studio_traces import router as trace_router

View = Literal["all", "errors", "slow"]
QUERIES = {
    "all": '{service="workload"} | json',
    "errors": '{service="workload"} | json | status = 503',
    "slow": '{service="workload"} | json | duration_ms > 300',
}
ROUTES = frozenset(
    {
        "/api/status",
        "/api/validate",
        "/lab/slow",
        "/lab/fail",
        "/lab/order",
        "/lab/canary",
    }
)
MAX_BYTES = 2_000_000
TRACE_ID = re.compile(r"[a-f0-9]{32}")
STORE_ERRORS = (
    OSError,
    RuntimeError,
    ValueError,
    KeyError,
    TypeError,
    http.client.HTTPException,
)
app = FastAPI(title="SRE Studio", docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(trace_router)
app.include_router(overview_router)
app.include_router(learning_router)
app.include_router(hub_router)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    hub_policy = request.url.path == "/hub"
    form_policy = "'self'" if hub_policy else "'none'"
    live_policy = "; script-src 'self'; connect-src 'self'" if hub_policy else ""
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; style-src 'self'; frame-ancestors 'none'; "
        f"base-uri 'none'; form-action {form_policy}{live_policy}"
    )
    response.headers["Cache-Control"] = "no-store"
    return response


def sanitize(raw):
    if not isinstance(raw, dict) or raw.get("event") != "workload_request":
        return None
    route = raw.get("route")
    status = raw.get("status")
    duration = raw.get("duration_ms")
    stamp = raw.get("timestamp")
    if (
        not isinstance(route, str)
        or route not in ROUTES
        or type(status) is not int
        or not 100 <= status <= 599
        or type(duration) not in (int, float)
        or not 0 <= duration <= 3_600_000
        or not math.isfinite(duration)
        or not isinstance(stamp, str)
        or len(stamp) > 40
    ):
        return None
    try:
        if datetime.fromisoformat(stamp).utcoffset() is None:
            return None
    except ValueError:
        return None
    event = {
        "timestamp": stamp,
        "event": "workload_request",
        "route": route,
        "status": status,
        "duration_ms": duration,
    }
    trace_id = raw.get("trace_id")
    if isinstance(trace_id, str) and TRACE_ID.fullmatch(trace_id):
        event["trace_id"] = trace_id
    return event


def query_loki(view: View):
    end = time.time_ns()
    params = urlencode(
        {
            "query": QUERIES[view],
            "start": end - 900_000_000_000,
            "end": end,
            "limit": 200,
            "direction": "backward",
        }
    )
    connection = http.client.HTTPConnection("loki", 3100, timeout=4)
    try:
        connection.request("GET", "/loki/api/v1/query_range?" + params)
        response = connection.getresponse()
        body = response.read(MAX_BYTES + 1)
        if response.status != 200 or len(body) > MAX_BYTES:
            raise RuntimeError("Loki query unavailable")
        data = json.loads(body)
        if data.get("status") != "success" or data["data"]["resultType"] != "streams":
            raise RuntimeError("Loki query failed")
        events = []
        for stream in data["data"]["result"]:
            for entry in stream["values"]:
                # Native OTLP results can include optional structured metadata.
                if not isinstance(entry, list) or len(entry) not in (2, 3):
                    raise ValueError("Invalid Loki log entry")
                event = sanitize(json.loads(entry[1]))
                if event is not None:
                    events.append(event)
        events.sort(
            key=lambda event: datetime.fromisoformat(event["timestamp"]), reverse=True
        )
        return events[:200]
    finally:
        connection.close()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/logs")
def logs(view: View = "all"):
    try:
        return {"view": view, "events": query_loki(view)}
    except STORE_ERRORS:
        return JSONResponse({"detail": "log store unavailable"}, status_code=503)


CSS = """
:root { color-scheme: dark; font-family: system-ui, sans-serif; }
body { margin: 0; background: #0d1725; color: #e8eef7; }
main { max-width: 1060px; margin: auto; padding: 32px 20px; }
h1 { font-size: 28px; } p { color: #aab9ce; line-height: 1.6; }
nav { display: flex; flex-wrap: wrap; gap: 12px; margin: 24px 0; }
a { color: #a5d8ff; }
nav a { border: 1px solid #40546c; border-radius: 8px; padding: 10px 14px; }
section { background: #142335; padding: 16px; border: 1px solid #30445c;
          border-radius: 10px; overflow: auto; }
table { border-collapse: collapse; width: 100%; text-align: left; }
th, td { padding: 12px; border-bottom: 1px solid #30445c; white-space: nowrap; }
th { color: #aab9ce; font-weight: 500; }
section + section { margin-top: 16px; }
code, pre { font-family: ui-monospace, monospace; }
pre { background: #0d1725; padding: 12px; white-space: pre-wrap; }
.question a { display: block; padding: 8px 0; }
.pass { color: #9ce7bd; } .pending { color: #ffd18a; }
.hub { max-width: 1380px; }
.hero { padding: 24px; border: 1px solid #40546c; border-radius: 16px;
        background: linear-gradient(120deg, #142335, #1e304a); }
.hero h1 { font-size: clamp(24px, 4vw, 40px); margin: 8px 0; }
.hero p { margin: 8px 0; }
.hub-nav { position: sticky; top: 0; z-index: 1; padding: 12px 0;
           background: #0d1725; }
.hub-nav a, .filters a { text-decoration: none; }
.hub section, #quiz { scroll-margin-top: 145px; }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
         gap: 12px; }
.charts { grid-template-columns: repeat(auto-fit, minmax(270px, 1fr)); }
.tile { background: #0d1725; border: 1px solid #30445c; padding: 16px;
        border-radius: 10px; min-width: 0; }
.tile h3 { margin-top: 0; font-size: 15px; color: #aab9ce; }
.tile .value { font-size: 27px; }
.tile p { font-size: 13px; margin: 8px 0; }
.spark { display: block; width: 100%; background: #101c2b; border-radius: 6px; }
.spark line { stroke: #71d5bd; stroke-width: 1.5; }
.spark circle { fill: #71d5bd; }
.tracebar { width: 250px; }
.trace-ok { fill: #71d5bd; } .trace-error { fill: #fb8d8d; }
.hub details { border: 1px solid #40546c; border-radius: 8px; padding: 14px;
               margin: 10px 0; }
.hub summary { cursor: pointer; font-weight: 600; }
.hub details li { padding: 6px; }
@media (max-width: 650px) {
  .hub-nav { position: static; }
  .hub section, #quiz { scroll-margin-top: 12px; }
  .tiles, .charts { grid-template-columns: 1fr; }
}
"""


@app.get("/style.css")
def stylesheet():
    return Response(CSS, media_type="text/css")


@app.get("/")
def landing(view: View = "all"):
    return RedirectResponse("/hub" if view == "all" else f"/hub?tab=logs&view={view}")


@app.get("/legacy/logs", response_class=HTMLResponse)
def home(view: View = "all"):
    status_code = 200
    try:
        events = query_loki(view)
        notice = f"{len(events)} real events in the last 15 minutes (max 200)."
    except STORE_ERRORS:
        events = []
        status_code = 503
        notice = "Loki is unavailable. This is not a healthy/empty-data result."
    rows = []
    for event in events:
        trace_id = event.get("trace_id")
        trace_link = "-"
        if trace_id and TRACE_ID.fullmatch(trace_id):
            trace_link = f'<a href="/trace/{trace_id}">{trace_id}</a>'
        cells = [
            html.escape(event["timestamp"]),
            html.escape(event["route"]),
            str(event["status"]),
            f"{event['duration_ms']:.2f}",
            trace_link,
        ]
        rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
    return HTMLResponse(
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>SRE Studio</title><link rel="stylesheet" href="/style.css">'
        "<main><h1>SRE Studio — Centralized Logs</h1>"
        "<p>Real workload events from the OTel Collector and Loki. "
        "Read-only local lab.</p>"
        '<nav><a href="/hub">Control Center</a><a href="/learn">Engineering Lab</a>'
        '<a href="/overview">Live overview</a>'
        '<a href="/legacy/logs?view=all">All requests</a>'
        '<a href="/legacy/logs?view=errors">HTTP 503</a>'
        '<a href="/legacy/logs?view=slow">Slow requests</a>'
        '<a href="http://127.0.0.1:13000/d/observability-overview">RED metrics</a>'
        '<a href="http://127.0.0.1:13000/d/observability-slo">SLO / Budget</a>'
        '<a href="http://127.0.0.1:19093/">Alerts</a></nav>'
        f"<section><p>{html.escape(notice)}</p><table><thead><tr>"
        "<th>UTC time</th><th>Route</th><th>HTTP status</th>"
        "<th>Duration (ms)</th><th>Trace ID</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></section>"
          "<footer><small>Developed by Moshe Bogo</small></footer></main></html>",
        status_code=status_code,
    )
