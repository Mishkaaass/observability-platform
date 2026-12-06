"""Bounded local OpenTelemetry export, enabled only by the lab configuration."""

import requests
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

# The service retains its legacy DNS identity during the migration.
OTLP_ENDPOINT = "http://alloy:4318/v1/traces"


def make_provider(service: str) -> TracerProvider:
    if service not in {"orders", "inventory"}:
        raise ValueError("unexpected service")
    session = requests.Session()
    session.trust_env = False
    exporter = OTLPSpanExporter(endpoint=OTLP_ENDPOINT, timeout=3, session=session)
    provider = TracerProvider(
        resource=Resource({"service.name": service}),
        shutdown_on_exit=False,
    )
    provider.add_span_processor(
        BatchSpanProcessor(
            exporter,
            max_queue_size=512,
            max_export_batch_size=64,
            schedule_delay_millis=500,
            export_timeout_millis=3000,
        )
    )
    return provider
