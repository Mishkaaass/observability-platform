"""Instrumented, stateless service for the local observability lab."""

import asyncio
import json
import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.trace_flow import MODES, order_trace
from app.trace_runtime import make_provider
from app.workload_logs import make_file_handler

# Finite labels: never use user-provided paths, query strings or payloads.
ROUTES = {"/api/status", "/api/validate", "/lab/slow", "/lab/fail", "/lab/order"}
ORDER_PATHS = frozenset(f"/lab/order/{mode}" for mode in MODES)
CANARY_PATHS = frozenset(f"/lab/canary/{mode}" for mode in MODES)
CANARY_DURATION = Gauge("obs_canary_last_duration_seconds", "Last synthetic probe")
CANARY_STATUS = Gauge("obs_canary_last_status_code", "Last synthetic HTTP status")
CANARY_TIMESTAMP = Gauge(
    "obs_canary_last_completed_timestamp_seconds", "Last synthetic probe completion"
)
REQUESTS = Counter(
    "obs_http_requests_total", "Completed workload requests", ["route", "status"]
)
DURATION = Histogram(
    "obs_http_request_duration_seconds",
    "Workload request duration",
    ["route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)
# Preinitialize only known series: healthy zero-error traffic is distinguishable
# from a scrape with no workload traffic, without unbounded label cardinality.
for route in sorted(ROUTES):
    for status in ("2xx", "4xx", "5xx"):
        REQUESTS.labels(route=route, status=status)
    DURATION.labels(route=route)
LOGGER = logging.getLogger("observability.workload")
LOGGER.setLevel(logging.INFO)
LOGGER.propagate = False
if not LOGGER.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    LOGGER.addHandler(handler)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Fixed path in a dedicated volume, never a user-supplied file name.
    file_handler = None
    provider = None
    _app.state.lab_tracer = None
    if os.getenv("LAB_LOG_FILE") == "1":
        file_handler = make_file_handler()
        LOGGER.addHandler(file_handler)
    try:
        if os.getenv("LAB_TRACING") == "1":
            provider = make_provider("orders")
            _app.state.lab_tracer = provider.get_tracer("orders-lab")
        yield
    finally:
        if provider is not None:
            provider.shutdown()
        _app.state.lab_tracer = None
        if file_handler is not None:
            LOGGER.removeHandler(file_handler)
            file_handler.close()


app = FastAPI(
    title="Observability Platform", docs_url=None, redoc_url=None, lifespan=lifespan
)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["localhost", "127.0.0.1", "testserver", "starter"],
)


def record_workload(
    route: str, status: int, started: float, trace_id: str | None = None
) -> None:
    duration = time.perf_counter() - started
    if route == "/lab/canary":
        # Synthetic preflight signals are excluded from customer RED and SLO.
        if not trace_id:
            return
        CANARY_DURATION.set(duration)
        CANARY_STATUS.set(status)
        CANARY_TIMESTAMP.set(time.time())
    else:
        group = f"{status // 100}xx"
        REQUESTS.labels(route=route, status=group).inc()
        DURATION.labels(route=route).observe(duration)
    event = {
        "timestamp": datetime.now(UTC).isoformat(timespec="milliseconds"),
        "event": "workload_request",
        "route": route,
        "status": status,
        "duration_ms": round(duration * 1000, 3),
    }
    if trace_id:
        event["trace_id"] = trace_id
    LOGGER.info(json.dumps(event))


@app.middleware("http")
async def security_headers(request: Request, call_next):
    route = request.url.path
    if route in ORDER_PATHS:
        route = "/lab/order"
    elif route in CANARY_PATHS:
        route = "/lab/canary"
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        if route in ROUTES or route == "/lab/canary":
            record_workload(route, 500, started)
        raise
    if route in ROUTES or route == "/lab/canary":
        record_workload(
            route,
            response.status_code,
            started,
            getattr(request.state, "trace_id", None),
        )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; frame-ancestors 'none'; "
        "base-uri 'none'; form-action 'none'"
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse({"detail": "invalid request"}, status_code=422)


class Message(BaseModel):
    message: str = Field(min_length=1, max_length=128)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def home():
    return (
        "<!doctype html><html lang='en'><title>Observability Platform</title>"
        "<h1>Observability Platform ready</h1>"
        "<footer><small>Developed by Moshe Bogo</small></footer></html>"
    )


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/ready")
async def ready():
    return {"status": "ready"}


@app.get("/version")
async def version():
    return {"git_sha": os.getenv("APP_GIT_SHA", "local")}


@app.get("/api/status")
async def status():
    return {"status": "ok"}


@app.post("/api/validate")
async def validate(payload: Message):
    # JSON only; no persistent mutation, shell invocation or external calls.
    return {"accepted": True, "length": len(payload.message)}


@app.get("/metrics", include_in_schema=False)
async def metrics():
    return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})


@app.get("/lab/slow", include_in_schema=False)
async def slow():
    # No global state, arbitrary target, or unbounded delay.
    if os.getenv("LAB_INCIDENTS") != "1":
        return JSONResponse({"detail": "not found"}, status_code=404)
    await asyncio.sleep(0.35)
    return {"status": "simulated latency"}


@app.get("/lab/fail", include_in_schema=False)
async def fail():
    if os.getenv("LAB_INCIDENTS") != "1":
        return JSONResponse({"detail": "not found"}, status_code=404)
    return JSONResponse({"status": "simulated failure"}, status_code=503)


@app.get("/lab/canary/{mode}", include_in_schema=False)
@app.get("/lab/order/{mode}", include_in_schema=False)
def lab_order(mode: Literal["healthy", "slow", "failure"], request: Request):
    tracer = getattr(request.app.state, "lab_tracer", None)
    if os.getenv("LAB_INCIDENTS") != "1" or os.getenv("LAB_TRACING") != "1":
        return JSONResponse({"detail": "not found"}, status_code=404)
    if tracer is None:
        return JSONResponse({"detail": "tracing unavailable"}, status_code=503)
    status, trace_id = order_trace(tracer, mode)
    request.state.trace_id = trace_id
    return JSONResponse(
        {"status": "ok" if status == 200 else "failed", "trace_id": trace_id},
        status_code=status,
    )
