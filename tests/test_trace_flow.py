"""Prove real SDK span IDs and cross-service context without network or a sink."""

from http.client import HTTPException

import pytest
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from app.trace_flow import inventory_trace, order_trace


@pytest.fixture
def tracing():
    exporter = InMemorySpanExporter()
    orders = TracerProvider(resource=Resource.create({"service.name": "orders"}))
    inventory = TracerProvider(resource=Resource.create({"service.name": "inventory"}))
    orders.add_span_processor(SimpleSpanProcessor(exporter))
    inventory.add_span_processor(SimpleSpanProcessor(exporter))
    try:
        yield orders.get_tracer("lab"), inventory.get_tracer("lab"), exporter
    finally:
        orders.shutdown()
        inventory.shutdown()


@pytest.mark.parametrize(("mode", "expected"), [("healthy", 200), ("failure", 503)])
def test_parent_child_across_service_boundaries(tracing, mode, expected):
    orders, inventory, exporter = tracing

    def transport(received_mode, headers):
        assert set(headers) == {"traceparent"}
        return inventory_trace(inventory, received_mode, headers, lambda _: expected)

    status, trace_id = order_trace(orders, mode, transport)
    assert status == expected
    spans = {span.name: span for span in exporter.get_finished_spans()}
    assert set(spans) == {
        "orders.request",
        "inventory.request",
        "inventory.reserve",
        "inventory.check",
    }
    root = spans["orders.request"]
    client = spans["inventory.request"]
    server = spans["inventory.reserve"]
    child = spans["inventory.check"]
    assert root.parent is None
    assert client.parent.span_id == root.context.span_id
    assert server.parent.span_id == client.context.span_id
    assert child.parent.span_id == server.context.span_id
    assert all(
        span.context.trace_id == root.context.trace_id for span in spans.values()
    )
    assert trace_id == f"{root.context.trace_id:032x}"
    assert root.resource.attributes["service.name"] == "orders"
    assert server.resource.attributes["service.name"] == "inventory"
    assert all(
        span.attributes["http.response.status_code"] == expected
        for span in spans.values()
    )
    if expected == 503:
        assert all(
            span.status.status_code == StatusCode.ERROR for span in spans.values()
        )


def test_reject_unrecognized_mode_before_transport(tracing):
    orders, _, exporter = tracing

    def forbidden(*_):
        pytest.fail("invalid mode must not invoke transport")

    with pytest.raises(ValueError, match="unknown lab mode"):
        order_trace(orders, "https://untrusted.invalid", forbidden)
    assert exporter.get_finished_spans() == ()


def test_transport_failure_is_safe_and_traced(tracing):
    orders, _, exporter = tracing

    def unavailable(*_):
        raise HTTPException("private diagnostic should not enter telemetry")

    status, _ = order_trace(orders, "healthy", unavailable)
    assert status == 503
    spans = exporter.get_finished_spans()
    assert len(spans) == 2
    assert all(span.status.status_code == StatusCode.ERROR for span in spans)
    assert all(not span.events for span in spans)
