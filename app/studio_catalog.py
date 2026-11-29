"""Read actual tool metadata from fixed internal APIs; no generic proxy."""

import http.client
import json

DASHBOARDS = {
    "observability-overview": (
        "Observability Lab - RED and SLI",
        (
            "Service reachability",
            "Requests per second",
            "5xx error percentage",
            "p95 latency",
            "Request success SLI",
            "Firing alerts",
        ),
    ),
    "observability-slo": (
        "Observability Lab - SLO and Error Budget",
        (
            "Request availability (%)",
            "Error budget remaining (%)",
            "Burn rate - 5m",
            "Burn rate - 1m",
            "Eligible completed requests (5m)",
            "Workload scrape status",
        ),
    ),
}
ERRORS = (
    OSError,
    ValueError,
    TypeError,
    KeyError,
    AttributeError,
    http.client.HTTPException,
)


def read_json(host, port, path):
    connection = http.client.HTTPConnection(host, port, timeout=3)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        raw = response.read(256_001)
        if response.status != 200 or len(raw) > 256_000:
            raise ValueError("tool metadata unavailable")
        return json.loads(raw)
    finally:
        connection.close()


def dashboard_matches(payload, uid):
    title, names = DASHBOARDS[uid]
    dashboard = payload["dashboard"]
    panels = dashboard["panels"]
    return (
        dashboard["uid"] == uid
        and dashboard["title"] == title
        and [p["title"] for p in panels] == list(names)
        and all(p["targets"] for p in panels)
    )


def dashboard_catalog():
    result = {}
    for uid in DASHBOARDS:
        try:
            payload = read_json("grafana", 3000, "/api/dashboards/uid/" + uid)
            result[uid] = "ready" if dashboard_matches(payload, uid) else "changed"
        except ERRORS:
            result[uid] = "unknown"
    return result


def workload_target():
    try:
        data = read_json("prometheus", 9090, "/api/v1/targets?state=active")
        if data["status"] != "success":
            return None
        targets = [
            target
            for target in data["data"]["activeTargets"]
            if target["labels"].get("job") == "workload"
        ]
        if len(targets) != 1:
            return None
        health = targets[0]["health"]
        return health if health in {"up", "down", "unknown"} else None
    except ERRORS:
        return None
