"""Small escaped HTML components for the local Control Center."""

import html
import json
from contextvars import ContextVar
from datetime import UTC, datetime
from urllib.parse import urlencode

from app import studio_catalog as catalog
from app import studio_hub_metrics as charts
from app import studio_traffic as traffic
from app.studio_learning_content import MISSIONS, QUESTIONS

LIVE = ContextVar("hub_live", default=False)

NAV = (
    ("overview", "Overview", "grid"),
    ("traffic", "Traffic lab", "pulse"),
    ("oncall", "On-call incident lab", "bell"),
    ("prometheus", "Prometheus", "gauge"),
    ("metrics", "Metrics & SLO", "chart"),
    ("grafana", "Grafana dashboards", "dashboard"),
    ("alerts", "Alerts · Alertmanager", "bell"),
    ("logs", "Request logs · Loki", "list"),
    ("traces", "Request traces · Tempo", "trace"),
    ("learn", "Guided lab", "book"),
    ("quiz", "Knowledge check", "check"),
    ("tools", "Tool reference", "tool"),
)
ICONS = {
    "grid": '<rect x="3" y="3" width="7" height="7" rx="1"/>'
    '<rect x="14" y="3" width="7" height="7" rx="1"/>'
    '<rect x="3" y="14" width="7" height="7" rx="1"/>'
    '<rect x="14" y="14" width="7" height="7" rx="1"/>',
    "chart": '<path d="M3 3v18h18M6 15l5-5 4 3 6-8"/>',
    "pulse": '<path d="M2 12h5l3-8 4 16 3-8h5"/>',
    "gauge": '<path d="M4 18a9 9 0 1 1 16 0M12 12l4-4M5 18h14"/>'
    '<circle cx="12" cy="12" r="1"/>',
    "dashboard": '<rect x="3" y="4" width="18" height="16" rx="2"/>'
    '<path d="M3 9h18M10 9v11M13 16l2-3 2 2 2-3"/>',
    "bell": '<path d="M5 17h14l-2-4V9a5 5 0 0 0-10 0v4zM10 21h4"/>',
    "list": '<path d="M5 5h14M5 10h14M5 15h14M5 20h10"/>',
    "trace": '<circle cx="5" cy="5" r="2"/><circle cx="19" cy="19" r="2"/>'
    '<path d="M7 5h6v14h4M13 12H5v6"/>',
    "book": '<path d="M3 5h7l2 2 2-2h7v15h-7l-2 2-2-2H3zM12 7v15"/>',
    "check": '<rect x="4" y="3" width="16" height="18" rx="2"/>'
    '<path d="m8 12 3 3 5-6"/>',
    "tool": '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l3 3"/>',
    "refresh": '<path d="M20 7v5h-5M20 12a8 8 0 1 0-2 5"/>',
    "arrow": '<path d="M5 12h14m-5-5 5 5-5 5"/>',
}
PANEL_COPY = {
    "rate": ("Traffic", "How many requests per second reach the API?"),
    "errors": ("Server errors", "What share of requests fail on the server?"),
    "latency": (
        "Response time (p95)",
        "About 95% of requests finish within this time.",
    ),
    "availability": (
        "Successful requests",
        "Are eligible requests meeting the 99.9% goal?",
    ),
    "budget": ("Error budget left", "How much of the allowed failure rate remains?"),
    "burn": ("Budget consumption", "How fast is the allowed failure rate being used?"),
}
ALERT_COPY = {
    "CanaryLatencyWarning": (
        "Early warning: synthetic latency",
        "A fresh synthetic deployment probe exceeds its latency threshold.",
        "Investigate the on-call exercise before promoting the candidate.",
        "oncall",
    ),
    "WorkloadDown": (
        "Service unreachable",
        "Prometheus could not collect metrics from the Orders API.",
        "Inspect the Orders container; restore it if this is your outage exercise.",
        "overview",
    ),
    "HighErrorRate": (
        "Too many server errors",
        "A high fraction of recent requests returned server errors.",
        "Open failed requests and look for the route that is returning HTTP 503.",
        "logs",
    ),
    "SLOFastBurn": (
        "Reliability target at risk",
        "The permitted error rate is being consumed too quickly in both windows.",
        "Inspect the SLO charts, then correlate failed requests with their traces.",
        "metrics",
    ),
}


def esc(value):
    return html.escape(str(value), quote=True)


def icon(name):
    return (
        '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true" '
        'fill="none" stroke="currentColor" stroke-width="1.7" '
        'stroke-linecap="round" stroke-linejoin="round">' + ICONS[name] + "</svg>"
    )


def url(**params):
    if LIVE.get():
        params.setdefault("live", "1")
    return esc("/hub?" + urlencode(params)) if params else "/hub"


def action(label, tab, style="secondary", **params):
    href = url(tab=tab, **params)
    return f'<a class="button {style}" href="{href}">{esc(label)}</a>'


def pill(label, tone="neutral"):
    return f'<span class="pill {tone}">{esc(label)}</span>'


def number(value, unit="", scale=1):
    if value is None:
        return "No data"
    return f"{value * scale:,.2f}{unit}"


def panel(title, body, extra=""):
    return (
        f'<section class="panel"><div class="panel-head"><h2>{esc(title)}</h2>'
        f"{extra}</div>{body}</section>"
    )


def empty(title, detail, link=""):
    return f'<div class="empty"><h3>{esc(title)}</h3><p>{esc(detail)}</p>{link}</div>'


def layout(current, content, refresh, now, partial, live_on=False, toggle=""):
    links = []
    for key, label, glyph in NAV:
        if key in {"overview", "prometheus", "learn", "tools"}:
            group = {
                "overview": "WORKSPACE",
                "prometheus": "OBSERVABILITY",
                "learn": "LEARN",
                "tools": "REFERENCE",
            }[key]
            links.append(f'<p class="nav-label">{group}</p>')
        selected = ' aria-current="page"' if key == current else ""
        links.append(
            f'<a href="{url(tab=key)}"{selected}>{icon(glyph)}'
            f"<span>{esc(label)}</span></a>"
        )
    navigation = "".join(links)
    title = {key: label for key, label, _ in NAV}[current]
    status = pill("Partial evidence", "warning") if partial else pill("Local lab")
    live_script = ""
    live_feedback = ""
    live_control = ""
    if toggle:
        label = "Pause live" if live_on else "Enable live"
        live_control = f'<a class="button secondary" href="{toggle}">{label}</a>'
    if live_on:
        live_script = '<script src="/hub-live.js" defer></script>'
        live_feedback = (
            '<span id="live-feedback" role="status">'
            "Live · session 1 s / telemetry 5 s</span>"
        )
    session = traffic.session.snapshot()
    session_state = session["state"].capitalize()
    session_link = (
        f'<a id="traffic-header" class="button secondary" href="{url(tab="traffic")}">'
        f"Traffic: {esc(session_state)}</a>"
    )
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{esc(title)} | Observability Control Center</title>{live_script}"
        '<link rel="stylesheet" href="/hub.css"></head><body>'
        '<a class="skip" href="#main">Skip to content</a><div class="shell">'
        f'<aside class="sidebar"><a href="{url(tab="overview")}" class="brand">'
        f'<span class="brand-mark">{icon("pulse")}</span>'
        "<span><strong>Observability</strong>"
        "<small>SRE Control Center</small></span></a>"
        f'<nav aria-label="Workspace">{navigation}</nav>'
        '<div class="side-foot"><div class="environment-note">'
        '<span class="dot"></span>Local training environment</div>'
        "<small>Read-only telemetry · No cloud account</small>"
        '<div class="author-credit">Developed by Moshe Bogo</div></div></aside>'
        '<div class="workspace"><header class="topbar">'
        f'<div class="crumb">Workspace / <strong>{esc(title)}</strong></div>'
        '<div class="top-actions"><div id="live-header" class="live-header">'
        f"{status}{session_link}<time>{esc(now)}</time></div>"
        f"{live_feedback}{live_control}"
        f'<a class="button secondary" href="{refresh}">{icon("refresh")} Refresh</a>'
        '</div></header><main id="main" tabindex="-1">'
        f'<div class="page-title"><h1>{esc(title)}</h1></div>'
        f'<div id="live-content">{content}</div>'
        "<footer>Local lab · Session 1 s / telemetry 5 s when live · "
        "No data is not proof of health.</footer></main></div></div></body></html>"
    )


def intro(text):
    return f'<p class="intro">{esc(text)}</p>'


def health_banner(snapshot):
    values = snapshot["metrics"]
    active = snapshot["active_alerts"]
    next_action = action("View alerts", "alerts")
    if values is None or values["scrape_up"] is None:
        label, tone = "Service state unknown", "warning"
        detail = "Metrics are unavailable. Refresh or inspect the Prometheus service."
    elif values["scrape_up"] == 0:
        label, tone = "Orders API unreachable", "danger"
        detail = "The latest scrape failed. Check Alerts to investigate the outage."
    elif active is None:
        label, tone = "Orders API reachable; alert state unknown", "warning"
        detail = "Prometheus can reach the API, but Alertmanager is unavailable."
    elif active:
        label, tone = "Orders API reachable; active alerts", "warning"
        detail = "Investigate the active alerts before assuming the service is healthy."
    elif values["availability"] is not None and values["availability"] < 0.999:
        label, tone = "Orders API reachable; success below target", "warning"
        detail = (
            "Recent requests failed. No alert is firing now; alert rules "
            "have separate thresholds and time windows."
        )
        next_action = action("Inspect failed requests", "logs", view="errors")
    elif values["availability"] is None:
        label, tone = "Orders API reachable; no request evidence", "neutral"
        detail = "Run a traffic session to measure real request success."
        next_action = action("Generate test requests", "traffic")
    else:
        label, tone = "Orders API reachable; SLO met", "good"
        detail = "The observed five-minute success ratio meets the teaching target."
        next_action = action("View metrics", "metrics")
    return (
        f'<div class="banner {tone}"><div>'
        f'<strong class="banner-title">{esc(label)}</strong>'
        f"<p>{esc(detail)}</p></div>{next_action}</div>"
    )


def stat(label, value, caption, tone="neutral"):
    return (
        f'<article class="stat"><h3>{esc(label)}</h3>'
        f'<strong class="stat-value {tone}">{esc(value)}</strong>'
        f"<p>{esc(caption)}</p></article>"
    )


def summary_cards(snapshot):
    m = snapshot["metrics"] or {}
    active = snapshot["active_alerts"]
    up = m.get("scrape_up")
    availability = m.get("availability")
    budget = m.get("budget_remaining_percent")
    count = "Unknown" if active is None else str(len(active))
    state = {0: "Down", 1: "Reachable", None: "Unknown"}[up]
    reach_tone = {0: "danger", 1: "good", None: "neutral"}[up]
    success_tone = "neutral"
    if availability is not None and availability < 0.999:
        success_tone = "warning"
    budget_tone = "danger" if budget is not None and budget < 0 else "neutral"
    budget_value = number(budget, "%")
    budget_caption = "Rolling 5 min · not this session"
    if budget is not None and budget < 0:
        budget_value = "Exceeded"
        multiple = 1 - budget / 100
        budget_caption = f"5 min · {multiple:,.1f}× allowed error rate"
    cards = [
        stat("Orders API", state, "Latest Prometheus scrape", reach_tone),
        stat(
            "Request success",
            number(availability, "%", 100),
            "Last 5 min · goal 99.9%",
            success_tone,
        ),
        stat(
            "5-minute error budget",
            budget_value,
            budget_caption,
            budget_tone,
        ),
        stat(
            "Active alerts",
            count,
            "Received by Alertmanager",
            "warning" if active else "neutral",
        ),
    ]
    return '<div class="stats">' + "".join(cards) + "</div>"


def chart_cards(data, keys, source="Grafana / Prometheus"):
    if data is None:
        label = "Grafana datasource" if source == "Grafana / Prometheus" else source
        return empty(f"{label} unavailable", "No chart data is assumed.")
    start, end = data["start"], data["end"]
    cards = []
    for key, _, unit, expr, _ in charts.PANELS:
        if key not in keys:
            continue
        title, description = PANEL_COPY[key]
        points = data["series"][key]
        latest = points[-1][1] if points and points[-1][0] == end else None
        value = number(latest, " " + unit)
        sample_note = "Latest sample"
        if latest is None and points:
            stamp, previous = points[-1]
            observed = datetime.fromtimestamp(stamp, UTC).strftime("%H:%M:%S")
            value = "No data now"
            sample_note = (
                f"Last sample: {number(previous, ' ' + unit)} at {observed} UTC"
            )
        elif not points:
            sample_note = "No samples in this window"
        graph = charts.chart_svg(points, start, end, unit=unit)
        cards.append(
            f'<article class="chart-card {key}"><div class="chart-head">'
            f"<h3>{esc(title)}</h3>"
            f'<strong class="chart-value">{esc(value)}</strong></div>'
            f'<div class="muted">{esc(sample_note)}</div>'
            f"<p>{esc(description)}</p>{graph}"
            '<details class="query"><summary>How is this measured?</summary>'
            f"<pre>{esc(expr)}</pre></details></article>"
        )
    start_time = datetime.fromtimestamp(start, UTC).strftime("%H:%M")
    end_time = datetime.fromtimestamp(end, UTC).strftime("%H:%M")
    return (
        f'<div class="range">{esc(source)} · {start_time}–{end_time} UTC · '
        '5-second samples</div><div class="chart-grid">' + "".join(cards) + "</div>"
    )


def dashboard(snapshot, data):
    lead = intro(
        "Start a traffic session, see what changes, then investigate one request."
    )
    journey = (
        '<div class="journey"><span><b>1</b> Start traffic</span>'
        "<span><b>2</b> Watch measurements</span>"
        "<span><b>3</b> Investigate a request</span>"
        "<span><b>4</b> Verify recovery</span></div>"
    )
    state = (
        '<section class="panel overview-state"><div class="panel-head">'
        "<h2>Measured health · last 5 min</h2></div>"
        + health_banner(snapshot)
        + summary_cards(snapshot)
        + '<p class="history-note">Changing scenario does not erase failures. '
        "The rolling budget recovers as earlier errors leave its window. "
        "Use the current session success rate to see immediate recovery.</p>"
        + "</section>"
    )
    deck = '<div class="overview-deck">' + traffic_controls() + state + "</div>"
    metrics = chart_cards(data, {"rate", "errors", "latency"})
    alerts = alert_cards(snapshot["active_alerts"])
    return (
        lead
        + journey
        + deck
        + panel("Request performance", metrics, action("All metrics", "metrics"))
        + panel("Active alerts", alerts, action("Investigate", "alerts"))
    )


def metric_screen(data):
    red = chart_cards(data, {"rate", "errors", "latency"})
    slo = chart_cards(data, {"availability", "budget", "burn"})
    help_text = (
        '<div class="hint"><strong>How to read this page</strong>'
        "<p>Rate tells you how busy the service is. Errors tell you if requests "
        "fail. Duration tells you how long customers wait. The SLO measures "
        "successful eligible requests (2xx and 5xx) over five minutes. "
        "A missing value means there is no evidence, not zero. A historical "
        "graph can contain samples even when the latest sample is missing. "
        "A negative remaining budget means the permitted error rate has "
        "already been exceeded; the raw percentage stays visible here.</p></div>"
    )
    return (
        intro("Measure traffic, failures, response time and reliability.")
        + help_text
        + panel("Traffic, errors and duration", red)
        + panel("Reliability and error budget", slo)
        + action("Start or stop traffic", "traffic")
        + action("Open native dashboards", "grafana")
    )


def alert_cards(active):
    if active is None:
        return empty(
            "Alertmanager unavailable", "Alert state is unknown. Refresh to retry."
        )
    if not active:
        return empty(
            "No active lab alerts", "This does not prove every request succeeds."
        )
    cards = []
    for name in active:
        title, detail, next_step, tab = ALERT_COPY[name]
        params = {"view": "errors"} if tab == "logs" else {}
        cards.append(
            '<article class="alert-card"><div>'
            f"{pill('Firing', 'warning')} <code>{esc(name)}</code>"
            f"<h3>{esc(title)}</h3><p>{esc(detail)}</p>"
            f"<p><strong>Next:</strong> {esc(next_step)}</p></div>"
            f"{action('Investigate', tab, **params)}</article>"
        )
    return "".join(cards)


def alert_screen(active):
    return (
        intro("Alerts are signals to investigate, not proof of a root cause.")
        + panel(
            "Current alerts from Alertmanager",
            alert_cards(active),
            native("Open Alertmanager", "http://127.0.0.1:19093/"),
        )
        + '<div class="hint"><strong>Want to see a real outage?</strong>'
        "<p>Run Incident traffic to trigger the burn alert. For a failed scrape, "
        "stop traffic and follow the controlled outage exercise.</p>"
        + action("Open traffic lab", "traffic")
        + action("Outage exercise", "learn", lesson="outage")
        + "</div>"
    )


def event_table(events, limit=200):
    if events is None:
        return empty("Loki unavailable", "Log evidence is unknown. Refresh to retry.")
    if not events:
        return empty(
            "No matching requests in the last 15 minutes",
            "Start a traffic session, then allow time for collection.",
            action("Start traffic", "traffic"),
        )
    rows = []
    for event in events[:limit]:
        status = event["status"]
        duration = event["duration_ms"]
        tone = "danger" if status >= 500 else "warning" if duration > 300 else "good"
        route = esc(event["route"])
        stamp = datetime.fromisoformat(event["timestamp"]).astimezone(UTC)
        time = esc(stamp.strftime("%H:%M:%S"))
        trace_id = event.get("trace_id")
        trace_link = "—"
        if trace_id:
            trace_link = (
                f'<a title="{esc(trace_id)}" '
                f'href="{url(tab="traces", trace_id=trace_id)}">'
                f"Inspect trace {icon('arrow')}</a>"
            )
        rows.append(
            f"<tr><td>{time}</td><td><code>{route}</code></td>"
            f"<td>{pill(status, tone)}</td><td>{duration:,.1f} ms</td>"
            f"<td>{trace_link}</td></tr>"
        )
    return (
        f'<p class="muted">{min(limit, len(events))} of {len(events)} '
        "matching events · last 15 min</p>"
        '<div class="table-scroll"><table><thead><tr><th>Time (UTC)</th>'
        "<th>Endpoint</th><th>Status</th><th>Duration</th><th>Investigation</th>"
        "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"
    )


def log_screen(events, view):
    filters = []
    for key, label in (
        ("all", "All requests"),
        ("errors", "Failed (503)"),
        ("slow", "Slow (>300 ms)"),
    ):
        selected = ' aria-current="page"' if key == view else ""
        href = url(tab="logs", view=key)
        filters.append(f'<a href="{href}"{selected}>{esc(label)}</a>')
    links = "".join(filters)
    controls = f'<nav class="tabs" aria-label="Log filters">{links}</nav>'
    from app.studio import QUERIES

    query = f"<pre>{esc(QUERIES[view])}</pre>"
    sample = ""
    if events:
        sample = (
            "<details><summary>Inspect a sanitized JSON event</summary>"
            f"<pre>{esc(json.dumps(events[0], indent=2))}</pre></details>"
        )
    return (
        intro(
            "Inspect individual requests recorded by OTel Collector and Loki. "
            "Open a trace to see where time was spent."
        )
        + panel("Loki query explorer", controls + query + sample + event_table(events))
        + '<div class="hint"><strong>HTTP status</strong><p>200 means the request '
        "succeeded. 503 means the server could not complete it. A successful "
        "request can still be slow.</p></div>"
    )


def waterfall(data, trace_id):
    spans = data["spans"]
    if not spans:
        return empty("No spans received", "Try again after telemetry is exported.")
    start = min(span["start_ns"] for span in spans)
    total = max((s["start_ns"] - start) / 1e6 + s["duration_ms"] for s in spans)
    scale = max(total, 0.001)
    rows = []
    operations = {span["id"]: span["name"] for span in spans}
    for span in spans:
        parent = operations.get(span["parent_id"], "Missing parent")
        if span["parent_id"] is None:
            parent = "Root request"
        offset = (span["start_ns"] - start) / 1e6
        x = 500 * offset / scale
        w = max(0.5, 500 * span["duration_ms"] / scale)
        tone = "danger" if span["error"] else "good"
        bar = (
            '<svg viewBox="0 0 501 20" class="waterfall" aria-hidden="true">'
            '<rect class="track" width="501" height="20" rx="4"/>'
            f'<rect class="span-{tone}" x="{x:.2f}" y="3" width="{w:.2f}" '
            'height="14" rx="3"/></svg>'
        )
        rows.append(
            f"<tr><td><strong>{esc(span['name'])}</strong>"
            f"<small>{esc(span['service'])} · Parent: {esc(parent)}</small></td>"
            f"<td>{span['duration_ms']:,.1f} ms</td>"
            f"<td>{pill(span['http_status'], tone)}</td><td>{bar}</td></tr>"
        )
    header = (
        '<div class="trace-meta">'
        f"<div><span>Observed duration</span><strong>{total:,.1f} ms</strong></div>"
        f"<div><span>Spans received</span><strong>{len(spans)} / 4</strong></div>"
        f"<div><span>Trace ID</span><code>{esc(trace_id)}</code></div></div>"
    )
    return (
        header + '<div class="table-scroll"><table><thead><tr><th>Operation</th>'
        "<th>Duration</th><th>HTTP</th><th>Relative timeline</th>"
        "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"
        '<p class="muted">Bars overlap because parent spans include child work. '
        "Do not add all durations together. Inspect inventory.check for the "
        "simulated slow inventory operation.</p>"
    )


def trace_screen(data, trace_id, notice, events, view):
    detail = empty("Select a trace", notice)
    if data is not None:
        detail = waterfall(data, trace_id)
    filters = "".join(
        f'<a href="{url(tab="traces", view=key)}"'
        + (' aria-current="page"' if view == key else "")
        + f">{label}</a>"
        for key, label in (
            ("all", "All orders"),
            ("errors", "Failed orders"),
            ("slow", "Slow orders"),
        )
    )
    return (
        intro("Follow one order across Orders and Inventory using its trace ID.")
        + panel("Request timeline", detail, action("All request logs", "logs"))
        + panel(
            "Recent traced orders",
            f'<nav class="tabs" aria-label="Trace filters">{filters}</nav>'
            + event_table(events, 20),
        )
        + '<div class="hint"><strong>Why traces?</strong><p>Logs show an event. '
        "A trace shows how its operations are related across services.</p></div>"
    )


def step_nav(items, active, tab, param):
    links = []
    for index, (key, label) in enumerate(items, 1):
        current = ' aria-current="step"' if key == active else ""
        href = url(tab=tab, **{param: key})
        links.append(
            f'<a href="{href}"{current}><span class="step-number">{index:02d}</span>'
            f"<span>{esc(label)}</span></a>"
        )
    navigation = "".join(links)
    return f'<nav class="step-nav" aria-label="Lesson navigation">{navigation}</nav>'


def lesson_screen(key, state):
    index = next(i for i, m in enumerate(MISSIONS) if m[0] == key)
    _, label, goal, why, command, observe = MISSIONS[index]
    command = command.replace("python3 ", "python ")
    links = step_nav([(m[0], m[2]) for m in MISSIONS], key, "learn", "lesson")
    status = ""
    if state is not None:
        tone = {"pass": "good", "pending": "warning", "unknown": "warning"}[state]
        meaning = {
            "pass": "Current telemetry supports this exercise.",
            "pending": "Not observed yet. Generate traffic or wait for a scrape.",
            "unknown": "An evidence source is unavailable. No success is assumed.",
        }[state]
        badge = pill("Evidence: " + state.upper(), tone)
        status = f'<div class="feedback {tone}">{badge}<p>{esc(meaning)}</p></div>'
    target = {
        "metrics": "overview",
        "errors": "logs",
        "slow": "logs",
        "traces": "traces",
        "budget": "metrics",
        "outage": "alerts",
        "recovery": "overview",
    }[key]
    params = {"view": key} if key in {"errors", "slow"} else {}
    if index < len(MISSIONS) - 1:
        next_link = action(
            "Next exercise", "learn", "primary", lesson=MISSIONS[index + 1][0]
        )
    else:
        next_link = action("Take the knowledge check", "quiz", "primary")
    prev = action("Previous", "learn", lesson=MISSIONS[index - 1][0]) if index else ""
    caution = ""
    browser_steps = {
        "metrics": "Start Normal traffic. Wait for the Prometheus scrape.",
        "errors": "Select Incident and find HTTP 503 in Loki.",
        "slow": "Select Mixed and find a slow HTTP 200.",
        "traces": "In Request traces, select Slow orders and open a trace.",
        "budget": "Select Incident and wait for SLOFastBurn.",
    }
    if key in browser_steps:
        guide = (
            f"<p>{esc(browser_steps[key])}</p>"
            f"{action('Open traffic controls', 'traffic', live='1')}"
            '<details class="query"><summary>Optional terminal verification</summary>'
            "<p>Stop the browser session before sending separate test traffic.</p>"
            f"<pre>{esc(command)}</pre></details>"
        )
    else:
        guide = (
            "<p>Run from the repository root using your activated .venv.</p>"
            f"<pre>{esc(command)}</pre>"
        )
    if key in {"outage", "recovery"}:
        caution = (
            '<div class="hint warning"><strong>Use the same local Docker engine.'
            "</strong><p>Stop traffic first. If Docker needs authorized Linux sudo, "
            "append <code>--linux-sudo</code>. Restore after exercise 6.</p></div>"
        )
    content = (
        f'<p class="eyebrow">EXERCISE {index + 1} OF {len(MISSIONS)} · '
        f"{esc(label.split(' / ')[-1])}</p>"
        f"<h2>{esc(goal)}</h2><h3>1. Understand</h3><p>{esc(why)}</p>"
        f"{caution}<h3>2. Try it</h3>{guide}"
        f"<h3>3. Observe</h3><p>{esc(observe)}</p>"
        f"{action('Open relevant view', target, **params)}"
        "<h3>4. Verify</h3><p>Check actual telemetry, not a simulated score.</p>"
        f"{action('Check real evidence', 'learn', 'primary', mission=key)}{status}"
        f'<div class="lesson-actions">{prev}{next_link}</div>'
    )
    return (
        intro("Seven short exercises for a first-time engineer. Work at your own pace.")
        + '<div class="learn-layout"><aside class="lesson-index"><h2>Learning path</h2>'
        + links
        + '</aside><article class="panel lesson">'
        + content
        + "</article></div>"
        + '<p class="muted">Use the Python executable in your local .venv. '
        "Commands are never executed by the browser. Use authorized Docker access. "
        "Evidence is current state, not saved progress.</p>"
    )


def quiz_screen(question, answer):
    prompt, choices, correct, why = QUESTIONS[question - 1]
    options = []
    for index, choice in enumerate(choices, 1):
        selected = ' aria-current="true"' if answer == index else ""
        href = url(tab="quiz", question=question, answer=index)
        options.append(
            f'<a class="choice" href="{href}"{selected}>'
            f'<span class="step-number">{chr(64 + index)}</span>{esc(choice)}</a>'
        )
    feedback = ""
    if answer is not None:
        right = answer - 1 == correct
        tone = "good" if right else "warning"
        heading = "Correct!" if right else "Not quite — try again"
        feedback = (
            f'<div class="feedback {tone}"><h3>{heading}</h3><p>{esc(why)}</p></div>'
        )
    prev = action("Previous", "quiz", q=question - 1) if question > 1 else ""
    if question < len(QUESTIONS):
        next_link = action("Next question", "quiz", "primary", q=question + 1)
    else:
        next_link = action("Return to overview", "overview", "primary")
    steps = "".join(
        f'<a class="question-number" href="{url(tab="quiz", q=i)}"'
        + (' aria-current="step"' if i == question else "")
        + f">{i}</a>"
        for i in range(1, len(QUESTIONS) + 1)
    )
    return (
        intro("Each answer explains the reason. No score is stored.")
        + '<section class="panel quiz"><p class="eyebrow">'
        + f"QUESTION {question} OF {len(QUESTIONS)}</p>"
        + f'<nav class="question-nav" aria-label="Questions">{steps}</nav>'
        + f'<h2>{esc(prompt)}</h2><div class="choices">'
        + "".join(options)
        + "</div>"
        + feedback
        + f'<div class="lesson-actions">{prev}{next_link}</div></section>'
    )


def tools_screen():
    items = (
        (
            "Prometheus",
            "Collects numeric measurements and evaluates rules.",
            "http://127.0.0.1:19090/targets",
        ),
        (
            "Grafana",
            "Turns measurements into dashboards.",
            "http://127.0.0.1:13000/d/observability-overview",
        ),
        (
            "Alertmanager",
            "Receives and groups active alerts.",
            "http://127.0.0.1:19093/",
        ),
        ("OTel Collector", "Collects logs and spans and forwards them.", ""),
        ("Loki", "Stores individual log events.", ""),
        ("Tempo", "Stores related spans for one request.", ""),
        ("OpenTelemetry", "Creates spans and propagates the trace ID.", ""),
    )
    cards = []
    for name, detail, href in items:
        link = "<span>Internal component</span>"
        if href:
            link = f'<a href="{esc(href)}">Open native tool</a>'
        cards.append(
            f'<article class="panel"><h2>{esc(name)}</h2>'
            f"<p>{esc(detail)}</p>{link}</article>"
        )
    return (
        intro(
            "Understand the components behind the workspace. Native tools are optional."
        )
        + '<div class="tool-grid">'
        + "".join(cards)
        + "</div>"
        + '<p class="muted">Native tools are local-only, not production-authenticated. '
        "No additional published ports or iframe embedding.</p>"
    )


def native(label, href):
    return f'<a class="button secondary" href="{esc(href)}">{esc(label)} ↗</a>'


def traffic_controls():
    data = traffic.session.snapshot()
    state = data["state"]
    active = state in {"running", "stopping"}
    pending = data.get("pending_profile")
    names = {"healthy": "Normal", "mixed": "Mixed", "incident": "Incident"}
    label = {
        "idle": "Not started",
        "running": "Sending real orders",
        "stopping": "Stopping after the current request",
        "stopped": "Stopped",
        "finished": "Session complete",
        "failed": "Stopped unexpectedly",
    }[state]
    if pending:
        label = "Switching to " + names[pending]
    tone = "neutral"
    if state == "running" and not pending:
        tone = "good"
    elif state == "failed":
        tone = "danger"
    stop_disabled = "" if active else " disabled"
    options = "".join(
        f'<option value="{seconds}"'
        + (" selected" if seconds == 300 else "")
        + f">{seconds // 60} min</option>"
        for seconds in traffic.DURATIONS
    )
    profile = names.get(data["profile"], "None")
    remaining = data["remaining_seconds"]
    seconds_left = f"{remaining // 60}:{remaining % 60:02d}"
    last = "No response yet"
    if data["last_status"] is not None:
        last = (
            f"Last response: HTTP {data['last_status']} · {data['last_duration_ms']} ms"
        )
    problem = esc(data["error"] or "")
    responses = data["responses"]
    success = data["success"]
    ratio = f"{100 * success / responses:.1f}%" if responses else "No data"
    counters = (
        ("Responses", "responses", responses),
        ("Successful", "success", success),
        ("Server errors", "server_errors", data["server_errors"]),
        ("Connection errors", "transport_errors", data["transport_errors"]),
    )
    counts = "".join(
        f'<div><span>{name}</span><strong data-traffic="{key}">{count}</strong></div>'
        for name, key, count in counters
    )
    controls = []
    for mode, name in names.items():
        selected = state == "running" and data["profile"] == mode
        disabled = " disabled" if selected or pending or state == "stopping" else ""
        pressed = "true" if selected else "false"
        controls.append(
            '<button class="button secondary" type="submit" name="mode" '
            f'value="{mode}" aria-pressed="{pressed}"{disabled}>{name}</button>'
        )
    buttons = "".join(controls)
    return (
        '<section class="panel traffic-control"><div id="traffic-readout">'
        '<div class="panel-head"><div><h2>Current traffic session</h2>'
        "<p>Choose a scenario to start or switch. One request at a time.</p></div>"
        f'<span id="traffic-state" class="pill {tone}">{esc(label)}</span></div>'
        '<div class="session-kpi"><div><span>Session request success</span>'
        f'<strong data-traffic="ratio">{ratio}</strong></div>'
        "<p>Actual HTTP responses since this scenario started. "
        "Connection errors are separate; this is not the rolling SLO.</p></div>"
        f'<div class="session-counts">{counts}</div>'
        '<p class="session-status">'
        f'Scenario: <b data-traffic="profile">{esc(profile)}</b>'
        f' · Time left: <span data-traffic="remaining">{seconds_left}</span>'
        f' · <span data-traffic="last">{esc(last)}</span></p>'
        f'<p class="traffic-error" data-traffic="error">{problem}</p></div>'
        '<form method="post" action="/hub/traffic" class="traffic-form">'
        f'<input type="hidden" name="token" value="{esc(traffic.TOKEN)}">'
        f'<label>Duration <select name="seconds">{options}</select></label>'
        f'{buttons}<button class="button stop-button" type="submit" name="mode" '
        f'value="stop"{stop_disabled}>Stop</button></form>'
        '<p id="traffic-feedback" class="muted" role="status"></p>'
        '<p class="muted">Normal = successful orders. Mixed = slow and failed orders. '
        "Incident = 50% failures. Switching finishes the in-flight request, "
        "starts fresh session counters and preserves all telemetry history. "
        "Stop before practicing a container outage.</p>"
        '<div class="start-actions">'
        f"{action('Start guided lab', 'learn')}"
        f"{action('Inspect logs', 'logs', live='1')}"
        f"{action('View metrics', 'metrics', live='1')}</div></section>"
    )


def traffic_screen():
    scenarios = (
        ("Normal service", "All requests succeed. Establish a baseline."),
        ("Mixed traffic", "70% fast successes, 20% slow successes, 10% failures."),
        ("Incident traffic", "50% failures. Watch the SLO burn and alert rules."),
    )
    cards = "".join(
        f'<article class="panel"><h2>{title}</h2><p>{detail}</p></article>'
        for title, detail in scenarios
    )
    return (
        intro("Start, monitor and stop a real local traffic session from this screen.")
        + traffic_controls()
        + '<div class="tool-grid">'
        + cards
        + "</div>"
        + panel(
            "What to watch next",
            "<p>First inspect the rate and latency in Prometheus. Then locate "
            "an HTTP 503 in Loki, open its trace and inspect the alert. "
            "After switching to Normal, errors remain in the five-minute SLO "
            "until that history ages out. Select another scenario to switch.</p>",
            action("Open live overview", "overview", "primary", live="1"),
        )
        + '<details class="panel"><summary>Optional terminal alternative</summary>'
        "<p>Do not run the CLI stream and browser session together.</p>"
        "<pre>python3 scripts/traffic_stream.py mixed --seconds 600</pre></details>"
    )


def prometheus_screen(data, target):
    state = {"up": "Up", "down": "Down", "unknown": "Unknown"}.get(target, "Unknown")
    tone = {"up": "good", "down": "danger"}.get(target, "warning")
    rows = []
    for key, title, unit, expression, _ in charts.PANELS[:3]:
        points = data["series"][key] if data is not None else []
        latest = points[-1][1] if points and points[-1][0] == data["end"] else None
        value = number(latest, " " + unit)
        rows.append(
            f"<tr><td>{esc(title)}</td><td>{esc(value)}</td>"
            f"<td><code>{esc(expression)}</code></td></tr>"
        )
    table = (
        '<div class="table-scroll"><table><thead><tr><th>Measurement</th>'
        "<th>Latest value</th><th>PromQL expression</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )
    target_info = (
        f"<p>Job: <code>workload</code> · Endpoint: <code>starter:8000/metrics</code> "
        f"· {pill(state, tone)}</p>"
        "<p>Scrape interval: 5 seconds. Up means the scrape succeeded, not that "
        "orders succeeded. The state above comes from the actual targets API.</p>"
    )
    return (
        intro("Prometheus collects measurements and evaluates alerting rules.")
        + panel(
            "1. Inspect the scrape target",
            target_info,
            native("Open targets", "http://127.0.0.1:19090/targets"),
        )
        + panel(
            "2. Explore actual PromQL",
            '<p class="muted">Latest values from the Prometheus API. Copy an '
            "expression into the native query UI and compare with Metrics & SLO.</p>"
            + table,
            native("Open query UI", "http://127.0.0.1:19090/query"),
        )
        + panel(
            "3. Inspect alerting rules",
            "<p>Prometheus evaluates WorkloadDown, HighErrorRate and SLOFastBurn. "
            "Alertmanager receives and groups those alerts.</p>",
            native("Open rules", "http://127.0.0.1:19090/rules"),
        )
    )


def grafana_screen(dashboards):
    cards = []
    descriptions = {
        "observability-overview": (
            "RED dashboard",
            "Investigate traffic, errors and response time during a live session.",
            "Open RED dashboard",
        ),
        "observability-slo": (
            "SLO dashboard",
            "Compare success ratio, burn rate and the allowed failure budget.",
            "Open SLO dashboard",
        ),
    }
    for uid, (title, names) in catalog.DASHBOARDS.items():
        heading, detail, link = descriptions[uid]
        status = dashboards.get(uid, "unknown")
        label, tone = {
            "ready": ("Provisioned", "good"),
            "changed": ("Configuration differs", "warning"),
            "unknown": ("Unavailable", "warning"),
        }[status]
        fields = "".join(f"<li>{esc(name)}</li>" for name in names)
        href = f"http://127.0.0.1:13000/d/{uid}?from=now-5m&to=now&refresh=5s"
        cards.append(
            '<article class="panel dashboard-catalog">'
            f'<div class="panel-head"><h2>{esc(heading)}</h2>{pill(label, tone)}</div>'
            f"<p>{esc(detail)}</p><p class='muted'>{esc(title)}</p>"
            f"<h3>Expected panels</h3><ul>{fields}</ul>{native(link, href)}</article>"
        )
    return (
        intro("Grafana is the real dashboard application, not another metrics store.")
        + '<div class="catalog-grid">'
        + "".join(cards)
        + "</div>"
        + panel(
            "Try the real dashboard",
            '<ol class="practice"><li>Start Mixed traffic in the Traffic lab.</li>'
            "<li>Open a native dashboard. Change its time range to Last 5 minutes."
            "</li><li>Watch rate, errors and latency change. Open a panel menu "
            "and use Inspect to see the query or data where available.</li>"
            "<li>Compare its values with Metrics & SLO. Both read Prometheus.</li>"
            "</ol><p>Dashboard status is checked against Grafana's actual API. "
            "Anonymous Viewer access cannot edit the provisioned dashboards. "
            "Loki and Tempo have their own fixed-query views in this lab.</p>",
            action("Start traffic", "traffic"),
        )
        + action("View measured metrics", "metrics")
    )
