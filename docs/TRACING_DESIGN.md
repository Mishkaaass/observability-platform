# Phase 3 — distributed traces

Orders and Inventory are separate services. OpenTelemetry propagates W3C
trace context over the fixed internal HTTP call, and exports spans to OTel Collector.
OTel Collector forwards them to Tempo. Studio displays the four known operations,
their parent IDs, actual timings, and HTTP status. The same generated trace
ID is stored in a sanitized Loki log field, not an indexed label.

The curated Grafana runtime keeps only the official Prometheus plugin.
Native Loki/Tempo plugins are deferred after fixable-HIGH findings. Studio
reads both stores over fixed, bounded APIs. No arbitrary TraceQL or LogQL,
runtime plugin downloads, signature exceptions, or published backend ports.

Tempo candidate:
`grafana/tempo:main-a027d18-2496-1@sha256:0e358febb9558012fa28dc88c79cf97fbce6dc405aa6bb1cf6c8197ce6f9f6c6`.
This is a pinned upstream development snapshot; its reviewed source uses
golang.org/x/net v0.63.0. The exact image passed CI in [run 46252313899](https://github.com/Mishkaaass/observability-platform/actions/runs/46252313899). Stable patched
images remain a final-release review requirement.

On a dedicated local lab, start the dedicated local stack and run
`python3 scripts/verify-traces.py`. The verifier requires healthy, slow,
and failed real orders, four correctly linked spans across two processes,
and a matching event from actual Loki. Open http://127.0.0.1:18003/ and follow
the trace link from the matching log. No synthetic telemetry is used for
integration evidence. The SDK and viewer unit tests use isolated fixtures.
