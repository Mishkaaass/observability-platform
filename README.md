# Observability Platform — Metrics, Logs, Traces and SLOs

**Project 3 · Interactive SRE and DevSecOps lab.** A hands-on SRE and DevSecOps lab built on the
[DevSecOps Starter Template](https://github.com/Mishkaaass/devops-starter-template).
Measure a real FastAPI workload, inspect latency and failures, observe an alert
when the service stops, then confirm recovery. No real cloud, external alert
receiver, Kubernetes cluster or production account is needed.

*Developed by Moshe Bogo*

[![CI/CD](https://github.com/Mishkaaass/observability-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Mishkaaass/observability-platform/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/github/license/Mishkaaass/observability-platform)](LICENSE)

**Status:** Feature-complete local educational lab. The unified Control Center passed all seven CI gates in [PR #11](https://github.com/Mishkaaass/observability-platform/pull/11) and on [merged main `11d1ebe`](https://github.com/Mishkaaass/observability-platform/actions/runs/46258040488). The owner also verified the complete local incident/recovery drill and unified console. Stable-image migration remains open; no production-ready or stable-release claim.

See the [release readiness review](docs/RELEASE_READINESS.md) for verified revisions, remaining security gates and the stable-image blocker.

## Start here — no observability experience needed

Imagine operating a food-ordering service: customers complain that an order
is slow or fails. You need to find the cause instead of guessing. This lab
lets you generate real requests, measure them, detect an incident, follow a
trace across services and verify recovery.

**[Open the complete beginner and reviewer walkthrough](docs/REVIEWER_LAB.md).**
**One entry point: http://127.0.0.1:18003/hub** after startup.
The Control Center provides a focused overview, separate metrics/SLO, alert,
log and trace screens, a seven-step guided lab and ten interactive questions.
Everything is available from the same persistent workspace navigation. The browser never executes commands. Use Refresh to retrieve current telemetry;
no traffic in the rolling window is not evidence of health.
Native Grafana and Prometheus interfaces are optional deeper exploration.

## Learn by doing

Follow the [step-by-step engineering learning path](docs/LEARNING_PATH.md): what each component does, why the design exists, exact commands, expected observations, and how to distinguish real evidence from a simulation. It grows with each phase.

The current Prometheus, Alertmanager and Tempo references are security-scanned pinned upstream development snapshots, not stable releases. See [image source records](docs/IMAGE_SOURCES.md) for the reason, evidence and migration policy.

## What happens in this lab?

```mermaid
flowchart LR
  U[Local reviewer] --> A[FastAPI orders]
  A -->|HTTP + traceparent| I[Inventory service]
  A -->|metrics endpoint| P[Prometheus]
  A -->|structured log file| C[Alloy]
  A -->|OTLP spans| C
  I -->|OTLP spans| C
  C -->|logs| L[Loki]
  C -->|spans| T[Tempo]
  P -->|alert rules| AM[Alertmanager]
  G[Grafana RED and SLO] -->|PromQL| P
  S[Unified Control Center and Engineering Lab] -->|fixed queries| P
  S -->|fixed range queries| G
  S -->|active alerts| AM
  S -->|fixed LogQL| L
  S -->|trace ID| T
  U --> S
```

| Component | Why it exists |
| --- | --- |
| FastAPI | A real small workload to monitor, not fabricated telemetry |
| Prometheus | Scrapes counters and histograms every 5 seconds |
| Grafana | Visualizes the RED signals: rate, errors, duration |
| Alertmanager | Receives and tracks Prometheus alerts locally |
| Alloy | Reads the dedicated rotating workload file without host privileges |
| Loki | Stores and queries real structured events by bounded stream labels |
| OpenTelemetry | Creates spans and propagates trace context between services |
| Tempo | Stores distributed traces so a request can be investigated end to end |
| SRE Studio | Connects live signals and guides hands-on learning |
| SLI / SLO | Measures successful requests against a reliability target |
| Error budget | Allowed error fraction; alerts show rapid consumption |
| DevSecOps | Seven inherited quality/security gates, plus monitoring integration |

## Start locally

Use a trusted **local** Docker engine and Compose v2, Git, a browser, and Python
3.11+ for the stdlib traffic generator. Linux is the CI reference. Windows and
macOS use Docker Desktop Linux containers. Intel and Apple silicon routes are
documented, but not independently certified on every CPU/OS combination.

| OS | Setup |
| --- | --- |
| Linux | [Linux](docs/linux.md) |
| Windows | [Windows / WSL 2](docs/windows.md) |
| macOS | [macOS / Docker Desktop](docs/macos.md) |

After cloning the repository, or extracting the source kit, open a terminal in
its root. Check that the selected Docker context is your own local lab engine.
Stop any previous instance of this same lab occupying its ports; do not kill
unknown processes or change unrelated containers.

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

| Local URL | What to inspect |
| --- | --- |
| http://127.0.0.1:18003/hub | **Start here: unified Control Center** |
| http://127.0.0.1:18000/ | Workload and `/health`, `/ready`, `/metrics` |
| http://127.0.0.1:13000/d/observability-overview | Provisioned Grafana dashboard |
| http://127.0.0.1:13000/d/observability-slo | SLO and error budget dashboard |
| http://127.0.0.1:18003/learn | Engineering Lab: guided exercises and quiz |
| http://127.0.0.1:18003/overview | SRE Studio live metrics, budget and active alerts |
| http://127.0.0.1:18003/ | SRE Studio: real Loki logs and filters |
| http://127.0.0.1:19090/targets | Prometheus workload target |
| http://127.0.0.1:19093/ | Alertmanager firing alerts |

Grafana is intentionally configured as a **local anonymous Viewer** with no
initial admin account and login disabled, not `admin/admin`. Prometheus and
Alertmanager are also local teaching UIs without authentication. Do not expose
these ports to a network or store real production data here. If provisioning
fails, inspect `docker compose logs grafana`; do not enable a default admin
password or change security settings just to make a test pass.

## Drill 1 — learn real measurements

Run one command at a time and refresh the Control Center after each scrape:

```bash
python3 scripts/generate_traffic.py healthy --count 30
python3 scripts/generate_traffic.py slow --count 30
python3 scripts/generate_traffic.py failure --count 60
```

Healthy returns HTTP 200, slow returns HTTP 200 after a fixed 350 ms wait, and
failure returns HTTP 503. These are bounded, stateless local exercises, enabled
only in the lab Compose service (`LAB_INCIDENTS=1`). They are disabled in the
normal published app image. Unknown paths, health probes and scrapes do not
inflate metric cardinality or workload totals. Request payloads and query
strings are not recorded in metrics or the structured workload logs.

Try these PromQL queries in Prometheus:

```promql
sum(rate(obs_http_requests_total[1m]))
100 * sum(rate(obs_http_requests_total{status="5xx"}[1m])) / sum(rate(obs_http_requests_total[1m]))
histogram_quantile(0.95, sum by (le) (rate(obs_http_request_duration_seconds_bucket[1m])))
```

A high error rate can trigger `HighErrorRate` when the threshold and hold time
are met. No traffic means no request availability evidence. `up=1` means the
scrape works, not that every request is successful.

## SLO drill — reliability budget

See [SLO design and live drill](docs/SLO_DESIGN.md) for the 99.9% lab objective,
rolling-window semantics, multiwindow burn alert, and real integration checks.

## Drill 2 — detect and recover from a real service outage

**Only on your dedicated lab checkout**, after confirming `docker compose ps`
shows the intended workload, use these explicit commands:

```bash
python3 scripts/integration-observability.py healthy
docker compose stop starter
python3 scripts/integration-observability.py down
```

The last command verifies `up=0` and an active `WorkloadDown` alert received by
Alertmanager. Then restore the same container:

```bash
docker compose start starter
python3 scripts/integration-observability.py recovered
```

The verifier polls actual local APIs for recovery and alert clearance. The
receiver is deliberately local-only, with no external notification sink. If a
timeout occurs, inspect the logs rather than asserting that the test succeeded.

Safe shutdown: `docker compose stop` preserves the project's containers and
volumes. Do not use `down -v` on a reviewer's machine. The CI-only script creates
and cleans up a separate uniquely named disposable project.

## Drill 3 — find the request behind a metric

Generate fresh local events, then verify that the complete log path works:

```bash
python3 scripts/generate_traffic.py healthy --count 12
python3 scripts/generate_traffic.py failure --count 12
python3 scripts/generate_traffic.py slow --count 6
python3 scripts/integration-observability.py logs
```

Open http://127.0.0.1:18003/hub and compare the request records with the real Grafana datasource charts. Select All requests, HTTP 503 or Slow requests. These fixed LogQL queries execute on the server:

```logql
{service="workload"} | json
{service="workload"} | json | status = 503
{service="workload"} | json | duration_ms > 300
```

The app writes only its own sanitized JSON events to a small rotating file in a dedicated named volume. Alloy reads it read-only and forwards it to Loki; SRE Studio queries Loki through its fixed internal read-only API. Grafana handles Prometheus metrics. Loki and Alloy have no host-published ports. The file has a 256 KiB rotation threshold and three backups; Loki has 24-hour retention configured, not a hard disk quota. Log delivery is best-effort in this local lab, not a production durability promise. See the learning path and security model.

## CI/CD and safety gates

```mermaid
flowchart LR
  PR[Pull request] --> CI[Seven required gates]
  CI --> M[Protected main]
  M --> CI2[CI on main]
  CI2 --> C[Opt-in candidate publication]
  C --> V[Exact digest scan and isolated app checks]
  V --> R[Verified SHA tag and SBOM provenance]
```

The inherited pipeline keeps the exact seven gate names (code quality, Python
unit tests, dependency audit, secret scan, container security, browser/API
security and isolated API attack scan). The container gate additionally scans
all five pinned runtime monitoring images plus the exact built Grafana, workload, inventory and Studio images, validates Loki and Alloy configuration, checks Prometheus rules and Alertmanager
config, starts a disposable stack, proves real scrape and dashboard behavior,
checks metric ingestion and the actual log path through Alloy, Loki and SRE Studio, stops the workload, verifies a delivered alert and
restores the workload. The image-publishing job remains opt-in and requires
protected current main and successful CI. It publishes the workload image,
not a deployment of the monitoring stack. No CI step uses a cloud credential.

To protect a new clean main, use `python3 scripts/github_setup.py --apply`.
After the real application checks pass on reviewed main, use
`python3 scripts/github_setup.py --apply --publish-image` to enable verified
GHCR publishing. GitHub admin access is required. Do not enable publishing
while the project is unprotected or before the real tests pass.

## Engineering milestones

- Metrics and alerting: real counters, histograms, dashboards, outage/recovery.
- Centralized logging: Alloy, Loki and a read-only log viewer.
- Distributed tracing: OpenTelemetry, Tempo and linked request events.
- SLO: recording rules, budget dashboard and multiwindow burn alert.
- Engineering Lab: guided live missions, knowledge checks and reviewer guide.
- Unified console: real range charts, log-to-trace waterfall, alerts, learning and quiz in one workspace.
- Acceptance: [CI and local verification evidence](docs/RELEASE_READINESS.md).
- Stable release: patched upstream stable image migration remains required.

See [security model](SECURITY.md) and [image source records](docs/IMAGE_SOURCES.md).
MIT licensed. No production or zero-vulnerability claim.

### Why curated Grafana?

The full Grafana candidate failed the fixable-HIGH gate on bundled plugins including Loki and Tempo. A two-stage Dockerfile copies only the original Prometheus plugin into a pinned slim image. The final runtime image is scanned and actual datasource queries are tested. Native Grafana Loki/Tempo integration is deferred until fixed plugins are verified. SRE Studio uses real Loki events through fixed queries, with no unsigned-plugin or vulnerability exception. See [image review](docs/IMAGE_SOURCES.md) and [future examples](docs/future/README.md).

## Distributed tracing — follow an order

See [tracing design](docs/TRACING_DESIGN.md). `python3 scripts/verify-traces.py` verifies real two-service traces and matching Loki events. The read-only Control Center opens trace details from the matching log and renders real Grafana datasource charts. Native tool UIs are optional.
