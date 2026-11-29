"""Internal-only inventory service for the two-process tracing exercise."""

import os
import time
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.trace_flow import inventory_trace
from app.trace_runtime import make_provider

Mode = Literal["healthy", "slow", "failure"]


@asynccontextmanager
async def lifespan(service: FastAPI):
    provider = None
    service.state.lab_tracer = None
    if os.getenv("LAB_TRACING") == "1":
        provider = make_provider("inventory")
        service.state.lab_tracer = provider.get_tracer("inventory-lab")
    try:
        yield
    finally:
        if provider is not None:
            provider.shutdown()
        service.state.lab_tracer = None


app = FastAPI(
    title="Internal Inventory",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["inventory", "localhost", "127.0.0.1", "testserver"],
)


def reserve_work(mode: str) -> int:
    if mode == "slow":
        time.sleep(0.35)
    return 503 if mode == "failure" else 200


@app.get("/ready")
def ready():
    return {"status": "ready"}


@app.get("/internal/reserve/{mode}")
def reserve(mode: Mode, request: Request):
    tracer = getattr(request.app.state, "lab_tracer", None)
    if os.getenv("LAB_TRACING") != "1" or tracer is None:
        return JSONResponse({"detail": "not found"}, status_code=404)
    status = inventory_trace(
        tracer,
        mode,
        {"traceparent": request.headers.get("traceparent", "")},
        reserve_work,
    )
    return JSONResponse(
        {"status": "ok" if status == 200 else "failed"}, status_code=status
    )
