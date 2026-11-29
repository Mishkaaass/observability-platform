"""One bounded local traffic session, independent of the browser tab.

No shell, configurable destination, arbitrary request body, or Docker access.
The existing CLI generator is an alternative, not managed by this controller.
"""

import http.client
import secrets
import threading
import time
from datetime import UTC, datetime

PROFILES = {
    "healthy": ("healthy",),
    "mixed": (
        "healthy",
        "healthy",
        "slow",
        "healthy",
        "failure",
        "healthy",
        "healthy",
        "slow",
        "healthy",
        "healthy",
    ),
    "incident": ("failure", "healthy", "failure", "slow"),
}
EXPECTED = {"healthy": 200, "slow": 200, "failure": 503}
DURATIONS = (60, 300, 600, 1800)
DELAY = 0.5
TOKEN = secrets.token_urlsafe(32)


def order(kind):
    """Send one real order to the fixed internal workload endpoint."""
    connection = http.client.HTTPConnection("starter", 8000, timeout=4)
    try:
        connection.request("GET", "/lab/order/" + kind)
        response = connection.getresponse()
        response.read(4096)
        return response.status
    finally:
        connection.close()


class TrafficSession:
    def __init__(self):
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.deadline = 0
        self.data = self.initial()

    @staticmethod
    def initial():
        return {
            "state": "idle",
            "profile": None,
            "started_at": None,
            "responses": 0,
            "success": 0,
            "server_errors": 0,
            "other": 0,
            "transport_errors": 0,
            "last_status": None,
            "last_response_at": None,
            "last_duration_ms": None,
            "error": None,
        }

    def snapshot(self):
        with self.lock:
            data = self.data.copy()
            active = data["state"] in {"running", "stopping"}
            data["remaining_seconds"] = (
                max(0, int(self.deadline - time.monotonic())) if active else 0
            )
            return data

    def start(self, profile, seconds):
        if profile not in PROFILES or seconds not in DURATIONS:
            raise ValueError("invalid traffic scenario")
        with self.lock:
            if self.data["state"] in {"running", "stopping"}:
                return False
            self.stop_event.clear()
            self.deadline = time.monotonic() + seconds
            self.data = self.initial()
            self.data.update(
                state="running",
                profile=profile,
                started_at=datetime.now(UTC).isoformat(),
            )
            try:
                threading.Thread(
                    target=self.run,
                    args=(profile,),
                    name="local-traffic",
                    daemon=True,
                ).start()
            except RuntimeError:
                self.data.update(
                    state="failed", error="Unable to start traffic worker."
                )
                return False
            return True

    def stop(self):
        with self.lock:
            if self.data["state"] == "running":
                self.data["state"] = "stopping"
                self.stop_event.set()

    def run(self, profile):
        pattern = PROFILES[profile]
        index = 0
        problem = None
        try:
            while not self.stop_event.is_set() and time.monotonic() < self.deadline:
                kind = pattern[index % len(pattern)]
                started = time.monotonic()
                try:
                    code = order(kind)
                except (OSError, http.client.HTTPException):
                    with self.lock:
                        self.data["transport_errors"] += 1
                    problem = "Orders API did not respond. Check service availability."
                    break
                elapsed = (time.monotonic() - started) * 1000
                with self.lock:
                    self.data["responses"] += 1
                    self.data["last_status"] = code
                    self.data["last_duration_ms"] = round(elapsed, 1)
                    self.data["last_response_at"] = datetime.now(UTC).isoformat()
                    if 200 <= code < 300:
                        self.data["success"] += 1
                    elif 500 <= code < 600:
                        self.data["server_errors"] += 1
                    else:
                        self.data["other"] += 1
                if code != EXPECTED[kind]:
                    problem = "Unexpected HTTP response. Traffic stopped; inspect logs."
                    break
                index += 1
                remaining = max(0, self.deadline - time.monotonic())
                self.stop_event.wait(min(DELAY, remaining))
        except Exception:
            problem = "Traffic worker stopped unexpectedly."
        finally:
            with self.lock:
                if problem:
                    state = "failed"
                elif self.stop_event.is_set():
                    state = "stopped"
                else:
                    state = "finished"
                self.data.update(state=state, error=problem)


session = TrafficSession()
