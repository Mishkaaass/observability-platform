"""Fixed RED/SLO range queries executed by the real Grafana datasource."""

import http.client
import json
import math
import time
from urllib.parse import urlencode

PANELS = (
    (
        "rate",
        "Request rate",
        "req/s",
        "sum(rate(obs_http_requests_total[1m]))",
        "Requests per second, averaged over one minute.",
    ),
    (
        "errors",
        "HTTP 5xx rate",
        "%",
        '100 * sum(rate(obs_http_requests_total{status="5xx"}[1m]))'
        " / sum(rate(obs_http_requests_total[1m]))",
        "Server errors as a share of observed requests.",
    ),
    (
        "latency",
        "p95 latency",
        "ms",
        "1000 * histogram_quantile(0.95, sum by (le) "
        "(rate(obs_http_request_duration_seconds_bucket[1m])))",
        "Estimated 95th percentile from the request histogram.",
    ),
    (
        "availability",
        "Request availability",
        "%",
        "100 * lab:slo_availability:5m",
        "Success SLI in the five-minute teaching window; target 99.9%.",
    ),
    (
        "budget",
        "Remaining error budget",
        "%",
        "lab:slo_budget_remaining_percent:5m",
        "Negative means the permitted error fraction was exceeded.",
    ),
    (
        "burn",
        "Error budget burn",
        "x",
        "lab:slo_burn_rate:5m",
        "1x is the allowed rate; fast-burn alert uses two windows.",
    ),
)
KEYS = frozenset(panel[0] for panel in PANELS)
STEP = 15
WINDOW = 900
MAX_BYTES = 256_000
QUERY = " or ".join(
    f'label_replace(({expr}), "panel", "{key}", "__name__", ".*")'
    for key, _, _, expr, _ in PANELS
)
ERRORS = (
    OSError,
    ValueError,
    TypeError,
    KeyError,
    AttributeError,
    OverflowError,
    http.client.HTTPException,
)


def parse_range(payload, start, end):
    if payload["status"] != "success" or payload["data"]["resultType"] != "matrix":
        raise ValueError("invalid range response")
    series = {key: [] for key in sorted(KEYS)}
    seen = set()
    for item in payload["data"]["result"]:
        key = item["metric"]["panel"]
        if key not in KEYS or key in seen:
            raise ValueError("unknown or duplicate series")
        seen.add(key)
        if len(item["values"]) > WINDOW // STEP + 1:
            raise ValueError("too many samples")
        previous = start - STEP
        for stamp, raw in item["values"]:
            if (
                type(stamp) not in (float, int)
                or not start <= stamp <= end
                or (stamp - start) % STEP != 0
                or stamp <= previous
            ):
                raise ValueError("invalid sample time")
            previous = stamp
            value = float(raw)
            if math.isfinite(value):
                if abs(value) > 1e12:
                    raise ValueError("sample outside viewer bounds")
                series[key].append([int(stamp), value])
    return {"start": start, "end": end, "series": series}


def read_charts():
    end = int(time.time()) // STEP * STEP
    start = end - WINDOW
    params = urlencode({"query": QUERY, "start": start, "end": end, "step": STEP})
    path = "/api/datasources/proxy/uid/workload-prometheus/api/v1/query_range?"
    connection = http.client.HTTPConnection("grafana", 3000, timeout=4)
    try:
        connection.request("GET", path + params)
        response = connection.getresponse()
        body = response.read(MAX_BYTES + 1)
        if response.status != 200 or len(body) > MAX_BYTES:
            raise ValueError("Grafana range unavailable")
        return parse_range(json.loads(body), start, end)
    finally:
        connection.close()


def chart_svg(points, start, end):
    if not points:
        return "<p>No data in this window.</p>"
    values = [point[1] for point in points]
    lo = min(0, min(values))
    hi = max(0, max(values))
    if lo == hi:
        hi = lo + 1
    marks = []
    previous = None
    for stamp, value in points:
        x = 8 + 284 * (stamp - start) / (end - start)
        y = 88 - 76 * (value - lo) / (hi - lo)
        if previous is not None and stamp - previous[0] == STEP:
            _, px, py = previous
            marks.append(
                f'<line x1="{px:.2f}" y1="{py:.2f}" x2="{x:.2f}" y2="{y:.2f}" />'
            )
        marks.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="1.8" />')
        previous = (stamp, x, y)
    return (
        f'<p class="axis">Range: {lo:.2f} to {hi:.2f}</p>'
        '<svg class="spark" viewBox="0 0 300 100" role="img" '
        'aria-label="Observed time series, last fifteen minutes">'
        + "".join(marks)
        + "</svg>"
    )
