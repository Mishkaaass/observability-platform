"""Read-only engineering exercises and bounded evidence checks."""

import html
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse

from app.studio_learning_content import MISSIONS, QUESTIONS
from app.studio_overview import snapshot
from app.studio_traces import query as query_trace

router = APIRouter()
Mission = Literal["metrics", "errors", "slow", "traces", "budget", "outage", "recovery"]
SPAN_NAMES = (
    "orders.request",
    "inventory.request",
    "inventory.reserve",
    "inventory.check",
)


def recent(events):
    now = datetime.now(UTC)
    result = []
    for event in events:
        age = (now - datetime.fromisoformat(event["timestamp"])).total_seconds()
        if 0 <= age <= 900:
            result.append(event)
    return result


def trace_complete(data):
    spans = {span["name"]: span for span in data["spans"]}
    if set(spans) != set(SPAN_NAMES):
        return False
    if spans[SPAN_NAMES[0]]["parent_id"] is not None:
        return False
    for index, name in enumerate(SPAN_NAMES):
        span = spans[name]
        if span["service"] != ("orders" if index < 2 else "inventory"):
            return False
        if index and span["parent_id"] != spans[SPAN_NAMES[index - 1]]["id"]:
            return False
        if span["http_status"] != 200:
            return False
    return spans["inventory.check"]["duration_ms"] >= 300


def evidence(mission):
    # Import after startup to avoid a circular import with the app router.
    from app.studio import STORE_ERRORS, query_loki

    if mission in {"errors", "slow", "traces"}:
        try:
            view = "errors" if mission == "errors" else "slow"
            events = recent(query_loki(view))
            if mission == "errors":
                return any(event["status"] == 503 for event in events)
            if mission == "slow":
                return any(event["duration_ms"] >= 300 for event in events)
            for event in events[:5]:
                trace_id = event.get("trace_id")
                if not trace_id or event["route"] != "/lab/order":
                    continue
                if event["status"] != 200:
                    continue
                try:
                    if trace_complete(query_trace(trace_id)):
                        return True
                except HTTPException as exc:
                    if exc.status_code != 404:
                        raise
            return False
        except (HTTPException, *STORE_ERRORS):
            return None

    data = snapshot()
    metrics = data["metrics"]
    alerts = data["active_alerts"]
    if metrics is None or metrics["scrape_up"] is None:
        return None
    up = metrics["scrape_up"]
    if mission == "metrics":
        return up == 1
    if alerts is None:
        return None
    if mission == "budget":
        budget = metrics["budget_remaining_percent"]
        return budget is not None and budget < 0 and "SLOFastBurn" in alerts
    if mission == "outage":
        return up == 0 and "WorkloadDown" in alerts
    return up == 1 and "WorkloadDown" not in alerts


def result(mission):
    value = evidence(mission)
    state = "unknown" if value is None else "pass" if value else "pending"
    return {"mission": mission, "state": state}


@router.get("/api/learn/check/{mission}")
def check_data(mission: Mission):
    data = result(mission)
    return JSONResponse(data, status_code=503 if data["state"] == "unknown" else 200)


def page(title, body, status_code=200):
    return HTMLResponse(
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{html.escape(title)}</title>"
        '<link rel="stylesheet" href="/style.css"><main>'
        '<nav><a href="/hub">Control Center</a><a href="/learn">Engineering Lab</a>'
        '<a href="/overview">Live overview</a>'
        '<a href="/">Logs and traces</a></nav>'
        f"<h1>{html.escape(title)}</h1>{body}"
        "<footer><small>Developed by Moshe Bogo</small></footer></main></html>",
        status_code=status_code,
    )


@router.get("/learn", response_class=HTMLResponse)
def learn():
    cards = []
    for key, label, goal, why, command, observe in MISSIONS:
        cards.append(
            f"<section><h2>{label} — {goal}</h2><p>{why}</p>"
            f"<pre>{html.escape(command)}</pre><p>{observe}</p>"
            f'<a href="/learn/check/{key}">Check real evidence</a></section>'
        )
    questions = []
    for number, (question, choices, _, _) in enumerate(QUESTIONS, 1):
        links = "".join(
            f'<a href="/learn/quiz/{number}/{index}">{html.escape(choice)}</a>'
            for index, choice in enumerate(choices, 1)
        )
        questions.append(
            f'<section class="question"><h3>{number}. {question}</h3>{links}</section>'
        )
    return page(
        "Engineering Lab — Learn by doing",
        "<p>Start with a dedicated local Docker Compose project. "
        "Run commands yourself in its terminal, one exercise at a time. "
        "Windows PowerShell: replace python3 with py -3. For incident commands, "
        "append --linux-sudo only on an authorized rootful Linux lab if needed. "
        "No commands are executed by this viewer.</p>"
        "<p>Evidence checks read actual local telemetry, not quiz answers. "
        "Log and trace evidence covers recent events (last 15 minutes), "
        "not proof of who generated them. Recovery checks current state only.</p>"
        + "".join(cards)
        + "<h2>Knowledge check — 10 questions</h2>"
        "<p>Choose an answer to receive an explanation. No scores are stored.</p>"
        + "".join(questions),
    )


@router.get("/learn/check/{mission}", response_class=HTMLResponse)
def check_page(mission: Mission):
    data = result(mission)
    state = data["state"]
    messages = {
        "pass": "PASS: current telemetry supports the exercise condition.",
        "pending": "PENDING: generate traffic or wait for the next scrape.",
        "unknown": "UNKNOWN: evidence source unavailable. Do not infer success.",
    }
    css = "pass" if state == "pass" else "pending"
    return page(
        "Live evidence check",
        f'<section><h2 class="{css}">{messages[state]}</h2>'
        f'<p><a href="/learn/check/{mission}">Recheck evidence</a></p></section>',
        status_code=503 if state == "unknown" else 200,
    )


@router.get("/learn/quiz/{number}/{answer}", response_class=HTMLResponse)
def quiz(number: int, answer: int):
    if not 1 <= number <= len(QUESTIONS) or not 1 <= answer <= 3:
        raise HTTPException(status_code=404, detail="unknown question or answer")
    question, choices, correct, why = QUESTIONS[number - 1]
    passed = answer - 1 == correct
    heading = "Correct!" if passed else "Not quite — try again"
    css = "pass" if passed else "pending"
    return page(
        "Knowledge check",
        f'<section><h2 class="{css}">{heading}</h2>'
        f"<p>{html.escape(question)}</p>"
        f"<p>Your answer: {html.escape(choices[answer - 1])}</p>"
        f"<p>Explanation: {html.escape(why)}</p>"
        '<p><a href="/learn">Return to all questions</a></p></section>',
    )
