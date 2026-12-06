# Engineering learning path — observe, diagnose, recover

Start with the [reviewer walkthrough](REVIEWER_LAB.md). Terraform AWS Lab
designs infrastructure; OpsBoard demonstrates software delivery;
Observability Platform measures behavior after deployment. The repositories
are independent educational labs, not one deployed cloud system.

## 1. Instrumentation

Orders and Inventory are real FastAPI services. Requests traverse both.
Normal returns HTTP 200; Mixed includes slow and failing orders; Incident
repeats a 50% failure pattern. Slow adds a bounded simulated delay.
The actual measured duration includes more than that delay.

A counter records cumulative completed events. A rate measures its change
per second. A histogram approximates p95, the duration within which about
95% of requests complete. Metric labels are bounded route and status values,
not request IDs or personal information.

## 2. Prometheus — collect measurements

Prometheus scrapes every five seconds and evaluates rules. Use the
Prometheus workspace and native query UI:

| PromQL | Meaning |
| --- | --- |
| `up{job="workload"}` | 1 = successful scrape; 0 = failed scrape. |
| `sum(obs_http_requests_total{route="/lab/order"})` | Cumulative completed orders. |
| `sum(rate(obs_http_requests_total[1m]))` | Requests per second. |
| `sum(rate(obs_http_requests_total{status="5xx"}[1m]))` | Failed requests per second. |
| `histogram_quantile(0.95, sum by (le) (rate(obs_http_request_duration_seconds_bucket[1m])))` | Estimated p95 seconds; multiply by 1000 for ms. |

Up does not prove successful orders. Zero rate does not prove success.

## 3. Grafana — visualize measurements

Grafana queries Prometheus. The native RED (rate, errors, duration) and SLO
dashboards are provisioned from version-controlled JSON. The Grafana catalog
checks their actual metadata; Metrics & SLO is a separate bounded measurement
view. Open native Grafana, change time range and inspect a panel's query or
data where available. Anonymous Viewer cannot edit dashboards.

Only the official Prometheus plugin is included in the curated scanned
image. Native Loki and Tempo plugins were excluded after blocking scan
findings. Use their dedicated Control Center views. See [image sources](IMAGE_SOURCES.md).

## 4. OTel Collector and Loki — inspect an individual event

The workload writes structured JSON to a dedicated rotating file. OTel Collector
reads and forwards it to internal Loki, not arbitrary host logs.
Loki indexes bounded stream labels, not all JSON fields. Fixed filters:

| LogQL | Meaning |
| --- | --- |
| `{service="workload"} \| json` | Parse workload events. |
| `{service="workload"} \| json \| status = 503` | Find failed requests. |
| `{service="workload"} \| json \| duration_ms > 300` | Find slow requests. |

Start Mixed or Incident and inspect an individual log's timestamp,
status, duration and trace ID. Compare it with the measured error rate.

## 5. OpenTelemetry and Tempo — locate a slow operation

OpenTelemetry propagates trace context across Orders and Inventory.
OTel Collector forwards spans to Tempo. Open a trace from the matching log or
choose a traced order. Inspect orders.request, inventory.request,
inventory.reserve and inventory.check. Parent spans include child work;
do not sum their overlapping durations. See [tracing design](TRACING_DESIGN.md).

## 6. Reliability and alerting

SLI measures eligible request success; SLO sets a goal (99.9% over five
minutes in this teaching lab). A burn rate of 10 means ten times the
allowed error rate. A negative remaining budget means the allowed error
fraction is exceeded. No eligible requests produce no SLI, not 100%.
This short window is not a production monthly SLA.

Prometheus evaluates WorkloadDown, HighErrorRate and SLOFastBurn.
Alertmanager receives and groups alerts locally; there is no external
on-call delivery. Compare Incident with Normal and let historical errors
age out. The guarded terminal outage verifies failed scrapes and recovery.
See [SLO design](SLO_DESIGN.md).

## 7. DevSecOps and safety

Seven gates test code, dependencies, secrets, containers, browser/API
behavior and real monitoring integration. ZAP scans the sample API on
an isolated disposable network. Trivy blocks CRITICAL and fixable HIGH,
reports unfixed HIGH and rejects scanner errors. Green CI proves its
stated checks, not universal safety.

The isolated venv launcher validates local engine and project scope.
Browser traffic is bounded; no Docker/socket/shell access. Review exact
evidence and remaining supply-chain risks in [release readiness](RELEASE_READINESS.md).

## Proactive incident investigation

Complete the [on-call incident lab](ONCALL_LAB.md): observe a synthetic
candidate regression, correlate a real warning, logs and spans, diagnose,
select a bounded repair, and verify fresh recovery evidence before PASS.
