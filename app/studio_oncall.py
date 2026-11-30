"""Bounded local canary exercise with real telemetry and a gated repair."""

import http.client
import json
import math
import secrets
import threading
import time
from datetime import datetime
from urllib.parse import parse_qs, urlencode

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool

from app import studio_overview as overview
from app import studio_traces as traces

router = APIRouter()
TOKEN = secrets.token_urlsafe(32)
ALERT = "CanaryLatencyWarning"
ACTIVE = {"baseline", "observing", "investigate", "diagnosed", "recovering"}
LIMIT = 300
THRESHOLD = 250
ACTIONS = {
    "start",
    "collect",
    "inventory",
    "orders",
    "errors",
    "rollback",
    "silence",
    "grafana",
    "verify",
    "stop",
}
SIGNALS = {
    "obs_canary_last_duration_seconds": "seconds",
    "obs_canary_last_status_code": "status",
    "obs_canary_last_completed_timestamp_seconds": "stamp",
    "up": "up",
}
QUERY = '{job="workload",__name__=~"' + "|".join(SIGNALS) + '"}'
QUERY += f' or ALERTS{{alertname="{ALERT}",alertstate="firing"}}'
ERRORS = overview.BACKEND_ERRORS + (RuntimeError, HTTPException)


def read_json(host, port, path):
    connection = http.client.HTTPConnection(host, port, timeout=3)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        body = response.read(256_001)
        if response.status != 200 or len(body) > 256_000:
            raise ValueError("Backend unavailable")
        return json.loads(body)
    finally:
        connection.close()


def probe(mode):
    if mode not in {"healthy", "slow"}:
        raise ValueError("Invalid probe mode")
    started = time.monotonic()
    data = read_json("starter", 8000, "/lab/canary/" + mode)
    trace_id = data["trace_id"]
    if not traces.TRACE_ID.fullmatch(trace_id) or trace_id == "0" * 32:
        raise ValueError("Invalid trace identity")
    if data["status"] != "ok":
        raise ValueError("Probe unsuccessful")
    return {
        "trace_id": trace_id,
        "ms": round((time.monotonic() - started) * 1000, 2),
        "stamp": time.time(),
    }


def signal():
    """Missing, stale, or conflicting telemetry never proves health."""
    try:
        payload = read_json(
            "prometheus", 9090, "/api/v1/query?" + urlencode({"query": QUERY})
        )
        if payload["status"] != "success":
            return None
        if payload["data"]["resultType"] != "vector":
            return None
        values = {}
        firing = False
        for sample in payload["data"]["result"]:
            metric = sample["metric"]["__name__"]
            value = float(sample["value"][1])
            if metric == "ALERTS":
                firing = value == 1
                continue
            name = SIGNALS[metric]
            if name in values or not math.isfinite(value):
                return None
            values[name] = value
        if set(values) != set(SIGNALS.values()):
            return None
        if (
            values["up"] != 1
            or values["status"] != 200
            or not 0 <= values["seconds"] <= 10
            or not 0 <= time.time() - values["stamp"] < 15
        ):
            return None
        alerts = overview.read_backend("alerts")
        alerts = [
            a
            for a in alerts
            if datetime.fromisoformat(a["endsAt"]).timestamp() > time.time()
        ]
        present = any(a["labels"].get("alertname") == ALERT for a in alerts)
        active = ALERT in overview.parse_alerts(alerts)
        if firing != present or firing != active:
            return None
        return {
            "stamp": values["stamp"],
            "ms": round(values["seconds"] * 1000, 2),
            "alert": firing,
        }
    except ERRORS:
        return None


def collect(trace_id, fault_at):
    """Match a real Loki event with the corresponding four Tempo spans."""
    from app.studio import query_loki

    try:
        event = next(
            (
                item
                for item in query_loki("slow")
                if item["route"] == "/lab/canary"
                and item.get("trace_id") == trace_id
                and datetime.fromisoformat(item["timestamp"]).timestamp() >= fault_at
            ),
            None,
        )
        if event is None or event["status"] != 200:
            return None
        spans = {span["name"]: span for span in traces.query(trace_id)["spans"]}
        if set(spans) != set(traces.NAMES):
            return None
        if any(span["http_status"] != 200 for span in spans.values()):
            return None
        if spans["inventory.check"]["duration_ms"] < THRESHOLD:
            return None
        return {
            "trace_id": trace_id,
            "log_ms": event["duration_ms"],
            "inventory_ms": round(spans["inventory.check"]["duration_ms"], 2),
            "orders_ms": round(spans["orders.request"]["duration_ms"], 2),
        }
    except ERRORS:
        return None


class Drill:
    def __init__(self):
        self.lock = threading.Lock()
        self.worker = None
        self.deadline = 0.0
        self.data = {"phase": "idle", "message": "Start a synthetic deployment drill."}

    def snapshot(self):
        with self.lock:
            return {
                **self.data,
                "remaining": max(0, int(self.deadline - time.monotonic()))
                if self.data["phase"] in ACTIVE
                else 0,
            }

    def start(self):
        with self.lock:
            if self.worker is not None and self.worker.is_alive():
                return False
            self.deadline = time.monotonic() + LIMIT
            self.data = {
                "phase": "baseline",
                "started": time.time(),
                "healthy": 0,
                "probes": 0,
                "message": "Measuring the known-good synthetic baseline.",
                "evidence": None,
                "signal": None,
                "last": None,
                "recovery_ready": False,
            }
            self.worker = threading.Thread(
                target=self.run, name="synthetic-oncall", daemon=True
            )
            self.worker.start()
            return True

    def update(self, phase, sample, observed):
        """Called under the lock; advance only on fresh measured evidence."""
        data = self.data
        data.update(last=sample, signal=observed, probes=data["probes"] + 1)
        healthy = sample["ms"] < THRESHOLD
        data["healthy"] = data["healthy"] + 1 if healthy else 0
        if phase == "baseline" and data["healthy"] >= 3 and observed:
            if (
                observed["stamp"] >= data["started"]
                and observed["ms"] < THRESHOLD
                and not observed["alert"]
            ):
                data.update(
                    phase="observing",
                    fault_at=time.time(),
                    healthy=0,
                    message="Candidate under synthetic observation. Watch alerts.",
                )
        elif phase == "observing" and observed:
            if (
                observed["stamp"] >= data["fault_at"]
                and observed["ms"] > THRESHOLD
                and observed["alert"]
                and not healthy
            ):
                data.update(
                    phase="investigate",
                    detected_at=time.time(),
                    fault_trace=sample["trace_id"],
                    message="Early warning received. Correlate logs and traces.",
                )
        elif phase == "recovering":
            data["recovery_ready"] = bool(
                data["healthy"] >= 3
                and observed
                and observed["stamp"] >= data["repaired_at"]
                and observed["ms"] < THRESHOLD
                and not observed["alert"]
            )
            data["message"] = (
                "Three new good probes and resolved warning. Verify recovery."
                if data["recovery_ready"]
                else "Waiting for fresh good probes and real alert resolution."
            )

    def run(self):
        try:
            while True:
                with self.lock:
                    phase = self.data["phase"]
                    if phase not in ACTIVE:
                        return
                    if time.monotonic() >= self.deadline:
                        self.data.update(
                            phase="expired", message="Drill expired. Probes stopped."
                        )
                        return
                mode = (
                    "slow"
                    if phase in {"observing", "investigate", "diagnosed"}
                    else "healthy"
                )
                sample = probe(mode)
                observed = signal()
                with self.lock:
                    if phase == self.data["phase"]:
                        self.update(phase, sample, observed)
                time.sleep(2)
        except Exception:
            with self.lock:
                if self.data["phase"] in ACTIVE:
                    self.data.update(
                        phase="failed",
                        message="Probe unavailable. Inspect local services; no PASS.",
                    )

    def act(self, action):
        if action == "start":
            return self.start()
        if action == "collect":
            with self.lock:
                if self.data["phase"] != "investigate":
                    return False
                identity = self.data["fault_trace"]
                fault_at = self.data["fault_at"]
            evidence = collect(identity, fault_at)
            with self.lock:
                if (
                    self.data["phase"] != "investigate"
                    or self.data["fault_trace"] != identity
                ):
                    return False
                self.data["evidence"] = evidence
                self.data["message"] = (
                    "Evidence collected. Choose the likely root cause."
                    if evidence
                    else "Stores not ready or evidence incomplete. Retry collection."
                )
                return True
        with self.lock:
            data = self.data
            phase = data["phase"]
            if action == "stop" and phase in ACTIVE:
                data.update(
                    phase="stopped", message="Stopping probes; no customer changes."
                )
            elif action in {"inventory", "orders", "errors"} and phase == "investigate":
                if not data["evidence"]:
                    return False
                if action == "inventory":
                    data.update(
                        phase="diagnosed",
                        message="Correct: the inventory check accounts for the delay.",
                    )
                else:
                    data["message"] = "Not supported by the correlated evidence. Retry."
            elif action in {"rollback", "silence", "grafana"} and phase == "diagnosed":
                if action == "rollback":
                    data.update(
                        phase="recovering",
                        repaired_at=time.time(),
                        healthy=0,
                        recovery_ready=False,
                        message="Synthetic route restored to the known-good behavior.",
                    )
                else:
                    data["message"] = "That action cannot fix the measured dependency."
            elif action == "verify" and phase == "recovering":
                if (
                    data["recovery_ready"]
                    and time.time() - data["last"]["stamp"] < 10
                    and time.time() - data["signal"]["stamp"] < 15
                ):
                    data.update(
                        phase="resolved",
                        resolved_at=time.time(),
                        message="PASS: fresh probes and Alertmanager confirm recovery.",
                    )
                else:
                    data["message"] = "Recovery is not verified yet. Keep observing."
            else:
                return False
            return True


drill = Drill()


@router.get("/api/hub/oncall")
def status():
    return drill.snapshot()


@router.post("/hub/oncall")
async def control(request: Request):
    expected = f"{request.url.scheme}://{request.headers.get('host')}"
    origin = request.headers.get("origin")
    site = request.headers.get("sec-fetch-site")
    if site not in (None, "same-origin") or (
        origin != expected and not (origin in (None, "null") and site == "same-origin")
    ):
        raise HTTPException(403, "same-origin control only")
    if (
        request.headers.get("content-type", "").split(";", 1)[0]
        != "application/x-www-form-urlencoded"
    ):
        raise HTTPException(415, "form required")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 512:
            raise HTTPException(413, "form too large")
        body.extend(chunk)
    try:
        fields = parse_qs(body.decode("ascii"), strict_parsing=True, max_num_fields=2)
        if set(fields) != {"token", "action"} or any(
            len(values) != 1 for values in fields.values()
        ):
            raise ValueError("invalid fields")
        token, action = fields["token"][0], fields["action"][0]
        if not token.isascii() or not secrets.compare_digest(token, TOKEN):
            raise HTTPException(403, "invalid control token")
        if action not in ACTIONS:
            raise ValueError("invalid action")
    except ValueError:
        raise HTTPException(400, "invalid form") from None
    if not await run_in_threadpool(drill.act, action):
        raise HTTPException(409, "action not available in this phase")
    return RedirectResponse("/hub?tab=oncall&live=1", status_code=303)


def form(*choices):
    from app.studio_hub_views import esc

    buttons = " ".join(
        f'<button class="button secondary" name="action" value="{key}">'
        f"{esc(label)}</button>"
        for key, label in choices
    )
    return (
        '<form method="post" action="/hub/oncall">'
        f'<input type="hidden" name="token" value="{TOKEN}">{buttons}</form>'
    )


def screen():
    from app.studio_hub_views import action, esc, intro, panel, pill

    data = drill.snapshot()
    phase = data["phase"]
    active = phase in ACTIVE
    observed = data.get("signal")
    last = data.get("last")
    evidence = data.get("evidence")
    detail = f'<p>{pill(phase, "good" if phase == "resolved" else "neutral")}</p>'
    detail += f"<p>{esc(data['message'])}</p>"
    if active:
        detail += f"<p>Time remaining: {data['remaining']} s · HTTP 200 probes only</p>"
    detail += (
        f"<p>Last observed synthetic response: {last['ms']:.2f} ms</p>"
        if last
        else "<p>No probe evidence yet.</p>"
    )
    if observed:
        warning = "FIRING" if observed["alert"] else "not firing"
        detail += (
            f"<p>Last Prometheus evidence: {observed['ms']:.2f} ms · "
            f"threshold 250 ms · Alertmanager: {warning}</p>"
        )
    else:
        detail += "<p>Prometheus / Alertmanager evidence: unknown or not yet fresh.</p>"
    if phase == "investigate":
        trace_id = data["fault_trace"]
        detail += (
            action("Inspect correlated trace", "traces", trace_id=trace_id)
            + action("Inspect slow logs", "logs", view="slow")
            + action("Inspect early warning", "alerts")
            + form(("collect", "Collect actual Loki + Tempo evidence"))
        )
        if evidence:
            detail += (
                f"<p>Loki: HTTP 200 · {evidence['log_ms']:.2f} ms. "
                f"Orders span: {evidence['orders_ms']:.2f} ms. "
                f"Inventory check: {evidence['inventory_ms']:.2f} ms.</p>"
                + form(
                    ("inventory", "Inventory dependency is slow"),
                    ("orders", "Orders API is unreachable"),
                    ("errors", "Customer HTTP 503 burst"),
                )
            )
    elif phase == "diagnosed":
        detail += form(
            ("rollback", "Rollback synthetic candidate route"),
            ("silence", "Silence the warning"),
            ("grafana", "Restart the dashboard"),
        )
    elif phase == "recovering":
        detail += f"<p>Consecutive healthy probes: {data['healthy']}</p>"
        detail += form(("verify", "Verify recovery"))
    elif phase == "resolved":
        detect = data["detected_at"] - data["fault_at"]
        restore = data["resolved_at"] - data["detected_at"]
        detail += (
            f"<p>Detection: {detect:.1f} s · "
            f"Detection-to-verification: {restore:.1f} s.</p>"
            "<p>Customer traffic was not routed to the synthetic candidate. "
            "No claim is made about a real production outage.</p>"
        )
    controls = (
        form(("stop", "Stop exercise")) if active else form(("start", "Start drill"))
    )
    return (
        intro(
            "You are on call. A synthetic canary checks a candidate before customer "
            "traffic is routed to it. Investigate the warning, diagnose, repair, "
            "and prove recovery with fresh telemetry."
        )
        + panel("Incident timeline and live evidence", detail + controls)
        + panel(
            "Your runbook",
            "<ol><li>Establish a baseline; allow the candidate to start.</li>"
            "<li>Wait for the real Alertmanager warning, not a customer complaint.</li>"
            "<li>Follow the trace through Loki and Tempo; find the bottleneck.</li>"
            "<li>Select a repair. Silencing alerts is not a repair.</li>"
            "<li>Verify fresh good probes and alert resolution. Stop if unsure.</li>"
            "</ol>"
            "<p>Enable live refresh or use Refresh. The exercise expires after five "
            "minutes; only bounded local synthetic requests are generated.</p>",
        )
    )
