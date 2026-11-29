# Phase 3 — distributed tracing foundation (work in progress)

## What are we building?

A customer request crosses an order-facing API and a separate inventory service.
A trace represents the entire request; spans represent individual operations.
A W3C traceparent header links the outgoing HTTP span with the incoming service
span. The same trace ID can later be added to the sanitized workload log.

```mermaid
flowchart LR
  U[Local request] --> O[Orders API]
  O -->|internal HTTP + traceparent| I[Inventory API]
  O -->|OTLP - planned| C[Alloy]
  I -->|OTLP - planned| C
  C -->|planned| T[Tempo]
  G[Grafana] -->|planned| T
```

## First increment

The OpenTelemetry SDK creates a fresh trusted request root, an outgoing client
span, an incoming inventory span and a child operation span. It models two
separate service resources. Tests use an in-memory exporter and a controlled
transport to verify actual IDs, parent-child relationships, error propagation,
and rejection of unknown modes. No network or external store is required for
these tests. This is an isolated code foundation, not yet a deployed trace stack.

## Remaining integration gates

- Wire explicit opt-in tracing to the workload and a distinct internal-only
  inventory process. Real HTTP calls, bounded timeouts and fixed target.
- Configure the OTLP HTTP exporter and an internal Alloy receiver/exporter.
- Select a digest-pinned, scanned Tempo image. At the initial review on
  2026-11-29, v2.10.10 and v3.1.1 source manifests still specified
  golang.org/x/net v0.60.0; scan candidates before any execution.
- Provision Grafana Tempo datasource and correlate a real workload event
  with the same trace ID. No trace IDs in metric or Loki index labels.
- Verify real healthy, delayed and failed requests across the two processes,
  trace arrival in Tempo, span hierarchy/duration/error status, and log lookup.
- Keep all seven inherited CI gates and the Phase 1/2 integration checks.
  No public ports for inventory, the collector or Tempo. No credentials,
  arbitrary targets, or full request content in telemetry.

References:
- https://opentelemetry.io/docs/languages/python/instrumentation/
- https://opentelemetry.io/docs/languages/python/exporters/
- https://grafana.com/docs/tempo/latest/configuration/
- https://github.com/grafana/tempo/releases

Do not represent this branch as a completed Phase 3 or a release.
