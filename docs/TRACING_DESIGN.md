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


## Integration candidate

The next implementation adds a separate inventory container, opt-in explicit SDK
export over OTLP HTTP to Alloy, Alloy batch forwarding over OTLP gRPC to Tempo,
and a Grafana Tempo datasource. The same locally generated trace ID is written
to the sanitized order log field, never used as a metric or stream label.

The trace receiver, Tempo and inventory have no published host ports. The
inventory and Tempo are on a dedicated internal Docker network. The workload
image still disables the exercise by default. Export queues and request
timeouts are bounded. Export is best effort; no external production data.

Tempo candidate: `grafana/tempo:main-a027d18-2496-1@sha256:0e358febb9558012fa28dc88c79cf97fbce6dc405aa6bb1cf6c8197ce6f9f6c6`.
This is an upstream development snapshot, not a stable release. Its source
commit is a027d18b06b0674a2e115692062471ed23972a9b (Go x/net v0.63.0);
see the [registry index](https://hub.docker.com/layers/grafana/tempo/main-a027d18-2496-1/images/sha256-8cd397aa96fe89d0774ca69c920321d4059c51a03f7019c5ebabde8cb81e3b4b).
Do not run it on the host until the actual six-image scan and integration pass.

The verifier makes three real requests, expects two different service resources
and all four linked spans, checks HTTP 200/503 and slow operation duration,
and looks up the exact same generated trace ID in Loki via Grafana. Unit tests
do not replace this integration test.

Once the phase is verified, from an isolated clone running the lab:

```bash
curl --noproxy '*' -fsS http://127.0.0.1:18000/lab/order/slow
python3 scripts/verify-traces.py
```

Copy the returned trace_id into Grafana Explore using the Tempo datasource.
The longest child operation identifies the simulated inventory bottleneck.
Then search the same trace ID in Loki. Trace duration is measured, not assigned
a fabricated value. The controlled slow operation waits approximately 350ms.

No stable release claim until this entire integration passes.
