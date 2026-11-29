"""Explicit span boundaries and W3C propagation for the isolated order lab.

No external destinations, request bodies, user IDs, or caller-selected hosts.
The collector/exporter is configured in a later integration change.
"""

import http.client
from collections.abc import Callable

from opentelemetry import trace
from opentelemetry.context import Context
from opentelemetry.trace import SpanKind, Status, StatusCode, Tracer
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

MODES = frozenset({"healthy", "slow", "failure"})
PROPAGATOR = TraceContextTextMapPropagator()
Transport = Callable[[str, dict[str, str]], int]


def validate_mode(mode: str) -> None:
    if mode not in MODES:
        raise ValueError("unknown lab mode")


def mark_response(span: trace.Span, status: int) -> None:
    span.set_attribute("http.response.status_code", status)
    if status >= 500:
        span.set_status(Status(StatusCode.ERROR))


def inventory_http(mode: str, carrier: dict[str, str]) -> int:
    """Call only the fixed internal inventory service (never a user URL)."""
    validate_mode(mode)
    connection = http.client.HTTPConnection("inventory", 8001, timeout=2)
    try:
        connection.request("GET", "/internal/reserve/" + mode, headers=carrier)
        response = connection.getresponse()
        response.read(4096)
        return response.status
    finally:
        connection.close()


def order_trace(
    tracer: Tracer, mode: str, transport: Transport = inventory_http
) -> tuple[int, str]:
    validate_mode(mode)
    # Create a trusted fresh root at the public-facing lab boundary.
    # Incoming client trace headers are deliberately not accepted here.
    with tracer.start_as_current_span(
        "orders.request",
        context=Context(),
        kind=SpanKind.SERVER,
        record_exception=False,
        set_status_on_exception=False,
    ) as root:
        root.set_attribute("http.route", "/lab/order")
        root.set_attribute("lab.mode", mode)
        with tracer.start_as_current_span(
            "inventory.request",
            kind=SpanKind.CLIENT,
            record_exception=False,
            set_status_on_exception=False,
        ) as outgoing:
            carrier: dict[str, str] = {}
            PROPAGATOR.inject(carrier)
            try:
                status = transport(mode, carrier)
            except (OSError, http.client.HTTPException):
                status = 503
            # Do not propagate arbitrary upstream codes or response content.
            status = 200 if status == 200 else 503
            mark_response(outgoing, status)
        mark_response(root, status)
        return status, trace.format_trace_id(root.get_span_context().trace_id)


def inventory_trace(
    tracer: Tracer, mode: str, carrier: dict[str, str], work: Callable[[str], int]
) -> int:
    validate_mode(mode)
    # The service is internal-only. Do not carry baggage or arbitrary headers.
    parent = PROPAGATOR.extract(
        {"traceparent": carrier.get("traceparent", "")}, context=Context()
    )
    with tracer.start_as_current_span(
        "inventory.reserve",
        context=parent,
        kind=SpanKind.SERVER,
        record_exception=False,
        set_status_on_exception=False,
    ) as span:
        span.set_attribute("http.route", "/internal/reserve/{mode}")
        span.set_attribute("lab.mode", mode)
        with tracer.start_as_current_span(
            "inventory.check",
            record_exception=False,
            set_status_on_exception=False,
        ) as child:
            status = 200 if work(mode) == 200 else 503
            mark_response(child, status)
        mark_response(span, status)
        return status
