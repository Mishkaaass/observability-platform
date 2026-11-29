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
        self.wake = threading.Event()
        self.pending = None
        self.deadline = 0
        self.data = self.initial()

    @staticmethod
    def initial():
        return {
            "state": "idle",
            "profile": None,
            "pending_profile": None,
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

    def begin(self, profile, seconds):
        # Called with the lock held, only between requests.
        self.deadline = time.monotonic() + seconds
        self.data = self.initial()
        self.data.update(
            state="running",
            profile=profile,
            started_at=datetime.now(UTC).isoformat(),
        )
        self.pending = None

    def finish(self, state, problem=None):
        self.pending = None
        self.data.update(state=state, pending_profile=None, error=problem)

    def start(self, profile, seconds):
        if profile not in PROFILES or seconds not in DURATIONS:
            raise ValueError("invalid traffic scenario")
        with self.lock:
            state = self.data["state"]
            if state == "stopping":
                return False
            if state == "running":
                if self.pending is not None or self.data["profile"] == profile:
                    return False
                self.pending = (profile, seconds)
                self.data["pending_profile"] = profile
                self.wake.set()
                return True
            self.wake.clear()
            self.begin(profile, seconds)
            try:
                threading.Thread(
                    target=self.run,
                    name="local-traffic",
                    daemon=True,
                ).start()
            except RuntimeError:
                self.finish("failed", "Unable to start traffic worker.")
                return False
            return True

    def stop(self):
        with self.lock:
            if self.data["state"] == "running":
                self.pending = None
                self.data.update(state="stopping", pending_profile=None)
                self.wake.set()

    def run(self):
        index = 0
        try:
            while True:
                with self.lock:
                    if self.data["state"] == "stopping":
                        self.finish("stopped")
                        return
                    if self.pending is not None:
                        self.begin(*self.pending)
                        index = 0
                    if time.monotonic() >= self.deadline:
                        self.finish("finished")
                        return
                    pattern = PROFILES[self.data["profile"]]
                    kind = pattern[index % len(pattern)]
                    self.wake.clear()
                started = time.monotonic()
                try:
                    code = order(kind)
                except (OSError, http.client.HTTPException):
                    with self.lock:
                        self.data["transport_errors"] += 1
                        self.finish(
                            "failed",
                            "Orders API did not respond. Check service availability.",
                        )
                    return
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
                        self.finish("failed", "Unexpected HTTP response. Inspect logs.")
                        return
                    index += 1
                    remaining = max(0, self.deadline - time.monotonic())
                self.wake.wait(min(DELAY, remaining))
        except Exception:
            with self.lock:
                self.finish("failed", "Traffic worker stopped unexpectedly.")


session = TrafficSession()
