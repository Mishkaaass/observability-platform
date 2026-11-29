# Observability Platform — SRE & Reliability Engineering

**A hands-on observability platform for monitoring distributed services, investigating incidents and proving recovery using real telemetry.**

The platform combines **Prometheus, Grafana, Loki, Alloy, Alertmanager, OpenTelemetry, Tempo and FastAPI** in a reproducible local environment. Monitor an order-processing service, discover why requests fail or become slow, follow their traces and measure reliability against an SLO.

The **Observability Control Center** brings the tools together with continuous local traffic, guided exercises and interactive knowledge checks. No AWS account, Kubernetes cluster or paid service is required.

*Developed by Moshe Bogo*

[![CI](https://github.com/Mishkaaass/observability-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Mishkaaass/observability-platform/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/github/license/Mishkaaass/observability-platform)](LICENSE)

![Observability Control Center — overview, traffic session, tool navigation and request charts](docs/assets/control-center.jpg)

*Earlier Control Center preview, rendered in Chromium using illustrative test data. Live lab data is collected from the running services.*

## What does it do?

| Engineering question | What you can do |
| --- | --- |
| Is the service working? | Follow real traffic, request success and latency. |
| Why is an order slow or failing? | Inspect the actual log, then follow its distributed trace. |
| Are we meeting our reliability goal? | Investigate the 99.9% teaching SLO, error budget and burn alerts. |
| Can we detect and recover from an outage? | Stop only the local Orders service, observe the alert and verify restoration. |

## Start locally

Requirements: Git, Python 3.11+, trusted local Docker Engine/Desktop with Compose v2, and a browser. First build downloads Linux images; allow sufficient memory and disk space for nine services.

| OS | Setup |
| --- | --- |
| Linux | [Ubuntu / Debian](docs/linux.md) |
| Windows | [Docker Desktop / WSL 2](docs/windows.md) |
| macOS | [Docker Desktop · Intel / Apple silicon](docs/macos.md) |

```bash
git clone https://github.com/Mishkaaass/observability-platform.git
cd observability-platform
docker context show
docker info
docker compose config --quiet
docker compose up -d --build
python3 scripts/integration-observability.py healthy
```

**Stop on any failure.** Use the [authorized Linux sudo path](docs/linux.md) if Docker access is denied; never change socket permissions. Windows PowerShell uses `py -3` instead of `python3`. Use the same engine and checkout for every operation.

Open **[http://127.0.0.1:18003/hub](http://127.0.0.1:18003/hub)**.

## Experience real traffic

Open Overview or Traffic lab. Choose a duration and start **Normal**, **Mixed** or **Incident**. The session continues while you navigate; a single bounded worker sends real HTTP orders to the internal Orders API. The visible counters record actual responses, separate from Prometheus's rolling estimates.

- Normal: successful orders establish a baseline.
- Mixed: fast and slow successes plus failures.
- Incident: half the requests fail; investigate alerts and linked traces.
- Stop: ends the session after the current request. Stop before switching profiles or practicing an outage.

Live refresh follows your navigation on telemetry screens, updating the view every five seconds without reloading the page. Graphs show the last five minutes. Normal traffic does not erase the previous SLO history; let that window age out. No browser command execution, Docker access or external destination is introduced. Sessions stop scheduling new requests after at most 30 minutes; the last in-flight request may finish.

Optional terminal alternative (do not use concurrently with browser sessions): `python3 scripts/traffic_stream.py mixed --seconds 600`.

## Explore each tool

| Screen | Hands-on experience |
| --- | --- |
| Overview | Current reachability, request success, budget and alerts. |
| Prometheus | Actual range queries; open native targets, PromQL and rules. |
| Grafana | Real RED and SLO charts; open provisioned dashboards and change time range. |
| Metrics & SLO | Rate, errors, p95 duration, availability and burn. |
| Alerts · Alertmanager | Understand firing conditions and investigate next steps. |
| Request logs · Loki | Select actual LogQL filters, inspect a sanitized JSON event and correlate trace ID. |
| Request traces · Tempo | Follow a request through both services and compare span durations. |
| Guided lab | Seven ordered experiments with live evidence checks. |
| Knowledge check | Ten questions with explanations. |

**[Complete reviewer walkthrough](docs/REVIEWER_LAB.md)** · [Engineering learning path](docs/LEARNING_PATH.md)

## Architecture

```mermaid
flowchart LR
  A[Orders API] -->|HTTP + trace context| I[Inventory API]
  A -->|metrics| P[Prometheus]
  A -->|JSON logs and spans| C[Alloy]
  I -->|spans| C
  C --> L[(Loki)]
  C --> T[(Tempo)]
  P -->|rules| AM[Alertmanager]
  G[Grafana] -->|PromQL| P
  S[Control Center] -->|bounded reads| P
  S --> G
  S --> L
  S --> T
  S --> AM
  U[Local engineer] --> S
```

Prometheus stores measurements; Grafana visualizes them. Alloy collects events and spans, Loki stores logs, Tempo stores traces, and Alertmanager receives alerts. FastAPI provides the actual workload. The Control Center connects the signals without executing commands or forwarding arbitrary queries.

## Incident and recovery

After stopping the traffic session, run in your dedicated lab:

```bash
python3 scripts/incident_drill.py down
python3 scripts/incident_drill.py recover
```

Run separately and observe **Alerts** between them; restore immediately. The helper verifies the selected local engine, exact checkout, container identity and port; it stops on Docker access failure and attempts restoration if the outage check fails. On authorized standard rootful Linux, append `--linux-sudo` to both commands. Never use it to switch a working different engine. Recovery of an already-running service verifies current state, not a past outage.

The one-minute request rate, five-minute teaching SLO and five-minute Control Center chart history answer different questions. No data is not proof of health. See [SLO design](docs/SLO_DESIGN.md) and [tracing design](docs/TRACING_DESIGN.md).

## Security and verification

Seven required CI gates protect main, including unit and browser tests, dependency and secret audits, Trivy, isolated API scanning and real nine-service integration. Ports bind only to localhost; containers are non-root with read-only roots, dropped capabilities and bounded resources. Grafana is a local anonymous Viewer; do not expose this stack to a network.

**Scope:** Verified local educational lab, not production certification. Three pinned upstream development snapshots remain a documented temporary baseline. Trivy blocks CRITICAL and fixable HIGH findings and reports unfixed HIGH; no stable release or image publication is claimed. Linux is the verified reference; Windows and macOS paths are documented, not independently certified.

[Security](SECURITY.md) · [Image provenance](docs/IMAGE_SOURCES.md) · [Acceptance evidence and remaining limits](docs/RELEASE_READINESS.md)

## Stop safely

Stop the browser session with **Stop** (or Ctrl+C for the optional terminal stream). Use `docker compose stop` in the selected checkout (or the same authorized Linux sudo command used to start it). Volumes remain intact. Never delete unrelated containers or volumes.

MIT licensed.
