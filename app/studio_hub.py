"""One read-only workspace for real telemetry and guided learning."""

import html
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse

from app import studio_hub_metrics as charts
from app import studio_learning as learning
from app import studio_overview as overview
from app import studio_traces as traces
from app.studio_learning_content import MISSIONS, QUESTIONS

router = APIRouter()
View = Literal["all", "errors", "slow"]


def link(section, **params):
    query = "?" + urlencode(params) if params else ""
    return html.escape("/hub" + query + "#" + section, quote=True)


def safe_charts():
    try:
        return charts.read_charts()
    except charts.ERRORS:
        return None


@router.get("/api/hub/charts")
def chart_data():
    data = safe_charts()
    if data is None:
        return JSONResponse({"detail": "Grafana range unavailable"}, status_code=503)
    return data


def section(title, key, body):
    return f'<section id="{key}"><h2>{title}</h2>{body}</section>'


def metric_card(label, value, detail):
    return (
        f'<article class="tile"><h3>{label}</h3>'
        f'<strong class="value">{value}</strong><p>{detail}</p></article>'
    )


def status_cards(data):
    metrics = data["metrics"]
    if metrics is None:
        return "<p>Prometheus unavailable. Reliability is unknown.</p>"
    scrape = {0: "Down", 1: "Up", None: "Unknown"}[metrics["scrape_up"]]
    fields = (
        ("Scrape status", scrape, "Can Prometheus reach the workload?"),
        (
            "Availability",
            overview.display_number(metrics["availability"], "%", 100),
            "99.9% lab SLO, rolling five-minute window.",
        ),
        (
            "Error budget",
            overview.display_number(metrics["budget_remaining_percent"], "%"),
            "Below zero means the budget is exceeded.",
        ),
        (
            "Burn rate",
            overview.display_number(metrics["burn_rate"], "x"),
            "Speed of budget consumption.",
        ),
    )
    cards = "".join(metric_card(*field) for field in fields)
    return f'<div class="tiles">{cards}</div>'


def render_charts(data):
    if data is None:
        return "<p>Grafana datasource unavailable. No chart data is assumed.</p>"
    start, end = data["start"], data["end"]
    tiles = []
    for key, label, unit, _, detail in charts.PANELS:
        points = data["series"][key]
        latest = points[-1][1] if points and points[-1][0] == end else None
        value = overview.display_number(latest, " " + unit)
        tiles.append(
            '<article class="tile">'
            f"<h3>{label}</h3>"
            f'<strong class="value">{value}</strong><p>{detail}</p>'
            + charts.chart_svg(points, start, end)
            + "</article>"
        )
    times = [datetime.fromtimestamp(t, UTC).strftime("%H:%M:%S") for t in (start, end)]
    cards = "".join(tiles)
    return (
        f"<p>Grafana → Prometheus · {times[0]}–{times[1]} UTC · 15-second steps. "
        "Missing samples are gaps, not zero. Refresh to fetch a new window.</p>"
        f'<div class="tiles charts">{cards}</div>'
    )


def render_alerts(active):
    if active is None:
        return "<p>Alertmanager unavailable. Alert state is unknown.</p>"
    if not active:
        return "<p>No active lab alerts. This does not guarantee customer success.</p>"
    explanations = {
        "WorkloadDown": "The workload cannot be scraped.",
        "HighErrorRate": "The recent server error fraction is elevated.",
        "SLOFastBurn": "Error budget consumption exceeds both lab thresholds.",
    }
    return "".join(
        f'<p class="pending"><strong>{html.escape(name)}</strong> — '
        f"{explanations[name]}</p>"
        for name in active
    )


def render_logs(events, view):
    filters = "".join(
        f'<a href="{link("logs", view=key)}">{label}</a>'
        for key, label in (
            ("all", "All requests"),
            ("errors", "HTTP 503"),
            ("slow", "Slow requests"),
        )
    )
    body = f'<nav class="filters">{filters}</nav>'
    if events is None:
        return body + "<p>Loki unavailable. Log evidence is unknown.</p>"
    rows = []
    for event in events:
        trace_id = event.get("trace_id")
        trace_link = "-"
        if trace_id and traces.TRACE_ID.fullmatch(trace_id):
            href = link("traces", view=view, trace_id=trace_id)
            trace_link = f'<a href="{href}">{html.escape(trace_id)}</a>'
        cells = (
            html.escape(event["timestamp"]),
            html.escape(event["route"]),
            str(event["status"]),
            f"{event['duration_ms']:.2f}",
            trace_link,
        )
        rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
    return (
        body
        + f"<p>{len(events)} real events in the last 15 minutes (max 200).</p>"
        "<table><thead><tr><th>UTC time</th><th>Route</th><th>HTTP</th>"
        "<th>Duration (ms)</th><th>Trace ID</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )


def render_trace(data, trace_id, notice):
    if data is None:
        return f"<p>{notice}</p>"
    spans = data["spans"]
    if not spans:
        return "<p>No spans received for this trace yet.</p>"
    origin = min(span["start_ns"] for span in spans)
    total = max(
        (span["start_ns"] - origin) / 1e6 + span["duration_ms"] for span in spans
    )
    scale = max(total, 0.001)
    rows = []
    for span in spans:
        offset = (span["start_ns"] - origin) / 1e6
        x = 300 * offset / scale
        width = max(0.5, 300 * span["duration_ms"] / scale)
        cls = "trace-error" if span["error"] else "trace-ok"
        bar = (
            '<svg class="tracebar" viewBox="0 0 301 14" aria-hidden="true">'
            f'<rect class="{cls}" x="{x:.3f}" y="1" width="{width:.3f}" '
            'height="12" rx="3"/></svg>'
        )
        cells = (
            html.escape(span["service"]),
            html.escape(span["name"]),
            f"{span['duration_ms']:.2f}",
            str(span["http_status"]),
            html.escape(span["parent_id"] or "root"),
            bar,
        )
        rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
    return (
        f"<p>Trace ID: <code>{html.escape(trace_id)}</code> · "
        f"{len(spans)} of four expected spans · {total:.2f} ms observed extent.</p>"
        "<table><thead><tr><th>Service</th><th>Operation</th><th>ms</th>"
        "<th>HTTP</th><th>Parent ID</th><th>Timeline</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )


def render_learning(mission, state, question, answer):
    lessons = []
    for key, label, goal, why, command, observe in MISSIONS:
        selected = mission == key
        opened = " open" if selected else ""
        feedback = ""
        if selected:
            css = "pass" if state == "pass" else "pending"
            feedback = (
                f'<p class="{css}">Evidence: {state.upper()}. '
                "This reflects current local telemetry, not a stored score.</p>"
            )
        lessons.append(
            f"<details{opened}><summary>{label} — {goal}</summary>"
            f"<p>{why}</p><pre>{html.escape(command)}</pre><p>{observe}</p>"
            f'<p><a href="{link("learn", mission=key)}">Check real evidence</a></p>'
            f"{feedback}</details>"
        )
    quizzes = []
    for number, (prompt, choices, correct, why) in enumerate(QUESTIONS, 1):
        selected = number == question
        opened = " open" if selected else ""
        answers = "".join(
            f'<li><a href="{link("quiz", question=number, answer=i)}">'
            f"{html.escape(choice)}</a></li>"
            for i, choice in enumerate(choices, 1)
        )
        feedback = ""
        if selected:
            right = answer - 1 == correct
            cls = "pass" if right else "pending"
            label = "Correct!" if right else "Not quite — try again"
            feedback = f'<p class="{cls}">{label} {html.escape(why)}</p>'
        quizzes.append(
            f"<details{opened}><summary>{number}. {html.escape(prompt)}</summary>"
            f"<ol>{answers}</ol>{feedback}</details>"
        )
    return (
        "<p>Seven guided missions. Run commands in the dedicated lab terminal, "
        "never in production. Windows PowerShell: use py -3 instead of python3. "
        "The browser cannot execute commands.</p>"
        + "".join(lessons)
        + '<h2 id="quiz">Knowledge check — 10 questions</h2>'
        "<p>Choose an answer for immediate feedback. No stored score or identity.</p>"
        + "".join(quizzes)
    )


NATIVE = (
    "<p>Use these optional native tools for deeper investigation. "
    "Grafana's native UI remains separate; its real datasource feeds our charts. "
    "No iframe, generic reverse proxy or security-header exception.</p>"
    '<nav class="filters">'
    '<a href="http://127.0.0.1:13000/d/observability-overview">Grafana RED</a>'
    '<a href="http://127.0.0.1:13000/d/observability-slo">Grafana SLO</a>'
    '<a href="http://127.0.0.1:19090/targets">Prometheus</a>'
    '<a href="http://127.0.0.1:19093/">Alertmanager</a></nav>'
)


@router.get("/hub", response_class=HTMLResponse)
def hub(
    view: View = "all",
    trace_id: str | None = None,
    mission: learning.Mission | None = None,
    question: int | None = None,
    answer: int | None = None,
):
    # Validate the bounded choices before making any backend request.
    if trace_id is not None and (
        not traces.TRACE_ID.fullmatch(trace_id) or trace_id == "0" * 32
    ):
        raise HTTPException(status_code=400, detail="invalid trace ID")
    if (question is None) != (answer is None):
        raise HTTPException(status_code=400, detail="incomplete quiz choice")
    if question is not None and not (
        1 <= question <= len(QUESTIONS) and 1 <= answer <= 3
    ):
        raise HTTPException(status_code=400, detail="invalid quiz choice")

    from app.studio import STORE_ERRORS, query_loki

    snapshot = overview.snapshot()
    chart = safe_charts()
    try:
        events = query_loki(view)
    except STORE_ERRORS:
        events = None
    trace = None
    notice = "Select a Trace ID from the log table to inspect it here."
    partial = snapshot["status"] != "ok" or chart is None or events is None
    if trace_id is not None:
        try:
            trace = traces.query(trace_id)
        except HTTPException as exc:
            if exc.status_code == 404:
                notice = "Trace not found yet or outside retention."
            else:
                notice = "Tempo unavailable. Trace evidence is unknown."
                partial = True
    state = learning.result(mission)["state"] if mission else None
    partial = partial or state == "unknown"
    nav = (
        '<nav class="hub-nav" aria-label="Workspace sections">'
        '<a href="#overview">Overview</a><a href="#metrics">Metrics &amp; SLO</a>'
        '<a href="#alerts">Alerts</a><a href="#logs">Logs</a>'
        '<a href="#traces">Traces</a><a href="#learn">Engineering Lab</a>'
        '<a href="#quiz">Quiz</a><a href="#native">Native tools</a></nav>'
    )
    label = (
        "Partial evidence — inspect unavailable sources" if partial else "Snapshot loaded"
    )
    page = (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>Observability Control Center</title>'
        '<link rel="stylesheet" href="/style.css"><main class="hub">'
        '<header class="hero"><p>PROJECT 03 / SRE ENGINEERING</p>'
        "<h1>Observability Control Center</h1>"
        "<p>One workspace to detect, investigate, learn and verify recovery.</p>"
        f'<p><strong>{label}</strong> · <a href="{link("overview", view=view)}">'
        "Refresh snapshot</a></p></header>"
        + nav
        + section("Service overview", "overview", status_cards(snapshot))
        + section("Live metrics &amp; SLO charts", "metrics", render_charts(chart))
        + section("Active alerts", "alerts", render_alerts(snapshot["active_alerts"]))
        + section("Centralized logs · Loki / Alloy", "logs", render_logs(events, view))
        + section(
            "Distributed traces · Tempo", "traces", render_trace(trace, trace_id, notice)
        )
        + section(
            "Engineering Lab", "learn", render_learning(mission, state, question, answer)
        )
        + section("Native tools", "native", NATIVE)
        + "</main></html>"
    )
    return HTMLResponse(page, status_code=503 if partial else 200)
