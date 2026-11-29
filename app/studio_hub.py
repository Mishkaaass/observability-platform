"""Read-only product workspace. Each screen loads only its own evidence."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, Response

from app import studio_hub_metrics as charts
from app import studio_hub_views as ui
from app import studio_learning as learning
from app import studio_overview as overview
from app import studio_traces as traces
from app.studio_learning_content import QUESTIONS

router = APIRouter()
View = Literal["all", "errors", "slow"]
Tab = Literal[
    "overview",
    "traffic",
    "prometheus",
    "grafana",
    "metrics",
    "alerts",
    "logs",
    "traces",
    "learn",
    "quiz",
    "tools",
]
CSS = Path(__file__).with_name("studio_hub.css").read_text(encoding="utf-8")


@router.get("/hub.css")
def stylesheet():
    return Response(CSS, media_type="text/css")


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


def selected_tab(tab, view, trace_id, lesson, mission, question, q):
    if tab:
        return tab
    if trace_id is not None:
        return "traces"
    if question is not None or q is not None:
        return "quiz"
    if lesson or mission:
        return "learn"
    return "logs" if view != "all" else "overview"


def direct_charts():
    try:
        return charts.read_charts("prometheus")
    except charts.ERRORS:
        return None


def read_logs(view):
    from app.studio import STORE_ERRORS, query_loki

    try:
        return query_loki(view)
    except STORE_ERRORS:
        return None


def read_trace(trace_id):
    if trace_id is None:
        return None, "Choose a request below to follow it across services.", False
    try:
        return traces.query(trace_id), "", False
    except HTTPException as exc:
        if exc.status_code == 404:
            return None, "Trace not found yet or outside retention. Try another.", False
        return None, "Tempo unavailable. Trace evidence is unknown.", True


def screen(tab, view, trace_id, lesson, mission, question, answer, q):
    if tab == "overview":
        snapshot = overview.snapshot()
        data = safe_charts()
        partial = snapshot["status"] != "ok" or data is None
        return ui.dashboard(snapshot, data), partial
    if tab == "traffic":
        return ui.traffic_screen(), False
    if tab == "prometheus":
        data = direct_charts()
        return ui.prometheus_screen(data), data is None
    if tab == "grafana":
        data = safe_charts()
        return ui.grafana_screen(data), data is None
    if tab == "metrics":
        data = safe_charts()
        return ui.metric_screen(data), data is None
    if tab == "alerts":
        snapshot = overview.snapshot()
        active = snapshot["active_alerts"]
        return ui.alert_screen(active), active is None
    if tab == "logs":
        events = read_logs(view)
        return ui.log_screen(events, view), events is None
    if tab == "traces":
        data, notice, partial = read_trace(trace_id)
        events = read_logs("slow")
        content = ui.trace_screen(data, trace_id, notice, events)
        return content, partial or events is None
    if tab == "learn":
        state = learning.result(mission)["state"] if mission else None
        content = ui.lesson_screen(mission or lesson or "metrics", state)
        return content, state == "unknown"
    if tab == "quiz":
        return ui.quiz_screen(question or q or 1, answer), False
    return ui.tools_screen(), False


@router.get("/hub", response_class=HTMLResponse)
def hub(
    tab: Tab | None = None,
    view: View = "all",
    trace_id: str | None = None,
    lesson: learning.Mission | None = None,
    mission: learning.Mission | None = None,
    question: int | None = None,
    answer: int | None = None,
    q: int | None = None,
    live: Literal["0", "1"] = "0",
):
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
    if q is not None and not 1 <= q <= len(QUESTIONS):
        raise HTTPException(status_code=400, detail="invalid question")
    current = selected_tab(tab, view, trace_id, lesson, mission, question, q)
    content, partial = screen(
        current, view, trace_id, lesson, mission, question, answer, q
    )
    params = {"tab": current}
    if current == "logs":
        params["view"] = view
    if current == "traces" and trace_id:
        params["trace_id"] = trace_id
    if current == "learn":
        if mission:
            params["mission"] = mission
        elif lesson:
            params["lesson"] = lesson
    if current == "quiz":
        if question:
            params.update(question=question, answer=answer)
        elif q:
            params["q"] = q
    live_capable = current in {
        "overview",
        "prometheus",
        "grafana",
        "metrics",
        "alerts",
        "logs",
    }
    live_on = live_capable and live == "1"
    toggle = ui.url(**params, live="0" if live_on else "1") if live_capable else ""
    refresh = ui.url(**params, live="1") if live_on else ui.url(**params)
    now = datetime.now(UTC).strftime("%H:%M:%S UTC")
    page = ui.layout(current, content, refresh, now, partial, live_on, toggle)
    return HTMLResponse(page, status_code=503 if partial else 200)
