# Observability Platform — SRE & Reliability Engineering

**A hands-on platform for monitoring distributed services, diagnosing failures and verifying recovery with real telemetry.**

Imagine a food delivery service: orders are coming in, some are slow, and some fail. How do you know what broke, where it broke, and whether it is fixed?

Observability Platform combines **Prometheus, Grafana, Loki, OpenTelemetry Collector, Alertmanager, Tempo and FastAPI** in a reproducible local lab. Start real synthetic orders from the **Control Center**, inspect measurements and individual events, follow requests across services, and learn how engineers handle reliability incidents.

No AWS account, Kubernetes cluster or paid service is required.

*Developed by Moshe Bogo*

[![CI](https://github.com/Mishkaaass/observability-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Mishkaaass/observability-platform/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/github/license/Mishkaaass/observability-platform)](LICENSE)

<sub><strong>Technology stack</strong></sub>

[![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white)](app/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi&logoColor=white)](app/main.py)
[![Prometheus](https://img.shields.io/badge/Prometheus-E6522C?style=flat&logo=prometheus&logoColor=white)](monitoring/prometheus/)
[![Grafana](https://img.shields.io/badge/Grafana-F46800?style=flat&logo=grafana&logoColor=white)](monitoring/grafana/)
[![Loki](https://img.shields.io/badge/Loki-F5A623?style=flat)](monitoring/loki/)
[![Tempo](https://img.shields.io/badge/Tempo-6741A5?style=flat)](monitoring/tempo/)
[![OpenTelemetry](https://img.shields.io/badge/OpenTelemetry-425CC7?style=flat&logo=opentelemetry&logoColor=white)](monitoring/collector/)
[![Alertmanager](https://img.shields.io/badge/Alertmanager-E6522C?style=flat)](monitoring/alertmanager/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat&logo=docker&logoColor=white)](compose.yaml)
[![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-2088FF?style=flat&logo=githubactions&logoColor=white)](.github/workflows/)
[![Trivy](https://img.shields.io/badge/Trivy-1904DA?style=flat)](scripts/scan-image.sh)
[![Gitleaks](https://img.shields.io/badge/Gitleaks-D64B4B?style=flat)](.github/workflows/ci.yml)


![Observability Control Center](docs/assets/control-center-light.jpg)

*Actual Control Center rendered in Chromium with illustrative test data. The running lab reads actual telemetry.*


> **Runtime compatibility:** this revision pins a verified Linux/amd64 Grafana source build. On ARM hosts, use a separate Linux/amd64 virtual machine with x86 emulation; native arm64 is not validated. Use fresh lab volumes; do not downgrade an existing Grafana database in place.

## What does it do?

| Engineering question | What you can actually do |
| --- | --- |
| Is the service reachable? | Inspect the real Prometheus scrape target. |
| Are users seeing slow or failed orders? | Generate orders, analyze RED metrics and open real Grafana dashboards. |
| Which request failed, and where? | Find a Loki event and follow its Tempo trace across Orders and Inventory. |
| Are we meeting the reliability target? | Inspect the five-minute SLO, error budget and real burn alerts. |
| Can we recover from an outage? | Stop the dedicated local Orders service, observe WorkloadDown, restore and verify. |

## Run requirements — choose your operating system

Use an isolated project-local **`.venv`**, never global pip. Normal reviewers
install **no host Python packages**: the launcher and verification scripts use
Python's standard library. Docker installs the application's own dependencies
inside the images.

| OS | Setup |
| --- | --- |
| Linux | [Ubuntu / Debian, including authorized Docker sudo](docs/linux.md) |
| Windows | [PowerShell + Docker Desktop or WSL 2](docs/windows.md) |
| macOS | [Docker Desktop + Python, Intel / Apple silicon](docs/macos.md) |

[Full requirements, ports and troubleshooting](docs/REQUIREMENTS.md).

You need Python 3.11+ with venv, Git, a trusted local Docker Engine/Desktop with
Compose v2 and a browser. The first build downloads images. Linux/amd64 is the
CI reference; Windows/macOS instructions are documented, not independently
runtime-certified.

Choose your operating system and expand its instructions.

| Linux | macOS | Windows |
| :---: | :---: | :---: |
| [🐧 **Linux →**](#linux) | [🍎 **macOS →**](#macos) | [🪟 **Windows →**](#windows) |

<a id="linux-or-macos"></a>

### Linux

<details>
<summary><strong>🐧 Ubuntu / Debian — full local Docker experience (recommended)</strong></summary>

Run one command at a time; **stop on any error or resource warning before building**.

```bash
git clone https://github.com/Mishkaaass/observability-platform.git
cd observability-platform
python3 -m venv .venv
source .venv/bin/activate
python scripts/lab.py doctor
python scripts/lab.py start
```

If authorized access to a standard rootful Linux Docker engine requires sudo,
run `sudo -v` separately, type your password manually, then append
`--linux-sudo` to the launcher commands. See [Linux setup](docs/linux.md).
Never run Python as root, change Docker socket permissions or switch a working
Docker engine.

</details>

### macOS

<details>
<summary><strong>🍎 Intel / Apple Silicon — Docker Desktop</strong></summary>

Install [Docker Desktop for Mac](https://docs.docker.com/desktop/setup/install/mac-install/), Git and Python 3.11+ from trusted sources. Start Docker Desktop and use its local engine. Do not use Linux sudo mode on macOS.

Run one command at a time; **stop on any error or resource warning before building**.

```bash
git clone https://github.com/Mishkaaass/observability-platform.git
cd observability-platform
python3 -m venv .venv
source .venv/bin/activate
python scripts/lab.py doctor
python scripts/lab.py start
```

See the [macOS setup guide](docs/macos.md). Linux/amd64 is the validated CI reference; macOS and every CPU combination require independent validation.

</details>

<a id="windows--native-powershell"></a>

### Windows

<details>
<summary><strong>🪟 Windows 10 / 11 — native PowerShell + Docker Desktop or WSL 2</strong></summary>

```powershell
git clone https://github.com/Mishkaaass/observability-platform.git
cd observability-platform
py -3 -m venv .venv
.\.venv\Scripts\python.exe scripts/lab.py doctor
.\.venv\Scripts\python.exe scripts/lab.py start
```

This path does not require changing PowerShell execution policy. For WSL 2,
use the Linux commands inside Ubuntu with Docker Desktop integration enabled.

</details>

After the launcher prints its successful checks, open
**[http://127.0.0.1:18003/](http://127.0.0.1:18003/)** (also `/hub`).
Startup checks the resolved Compose policy, the local engine, existing project
scope, all nine running containers and actual service APIs. It preserves
named volumes. It does not start traffic automatically.

## Collector security maintenance

The official OpenTelemetry Collector Contrib 0.167.0 binary replaces the
blocked Alloy v1.22.0 runtime. Its release archive is pinned by SHA-256 for
Linux amd64. Logs use Loki's native OTLP endpoint and traces still
reach Tempo. The Compose key `alloy` remains solely for upgrade and DNS
compatibility. The new candidate must pass the full security and integration
gates before merging. See [collector maintenance](docs/COLLECTOR_MAINTENANCE.md).

For an existing checkout, stop the lab, pull the new main, and use the full
launcher `start`, not Studio-only `update`. Keep the existing volumes.

## New: proactive on-call incident lab

**Catch a regression before routing customers to it.** In Control Center,
open [On-call incident lab](http://127.0.0.1:18003/hub?tab=oncall).
Start the drill, observe the real early-warning alert, correlate Loki logs and
Tempo spans, choose the root cause and a corrective action, then verify recovery
with fresh successful probes and Alertmanager resolution. The candidate lane
is synthetic and separate from customer RED/SLO metrics; no real customer,
production deployment or cloud resource is involved.

Follow the full [on-call runbook](docs/ONCALL_LAB.md). If upgrading an existing
checkout, stop the lab, pull the new main with `git pull --ff-only`, and run
`python scripts/lab.py start` again with the same Docker option as before
(`--linux-sudo` only for the authorized native Linux setup). This rebuilds
Orders and Studio and reloads the monitoring configuration; a Studio-only
`update` is insufficient. Named volumes remain intact.

## First visit — a guided exploration

1. **Start Normal:** choose five minutes and click Normal in Overview.
   Watch actual HTTP response counters increase.
2. **Understand measurements:** open Prometheus for the real scrape target
   and PromQL results; open Metrics & SLO for measured time series.
3. **Use Grafana:** open the native RED dashboard from the Grafana catalog.
   Change its time range and inspect a panel.
4. **Create a problem:** select Incident. Find a failed order in
   Loki, open its Tempo trace and inspect Alertmanager and the SLO.
5. **Recover:** select Normal again. New orders succeed;
   the rolling SLO may retain earlier errors for five minutes.
6. **Learn:** follow the seven Guided lab exercises and ten Knowledge check
   questions. The optional container outage uses the explicit terminal drill.

Normal sends successful requests. Mixed repeats 70% fast successes,
20% slow successes and 10% failures. Incident repeats a 50% failure pattern.
One sequential worker sends real orders, pauses between requests and stops
scheduling automatically after the chosen duration (at most 30 minutes).
Select a different profile to switch; the current request finishes first.
Do not run the optional terminal stream
concurrently. Live updates follow navigation without full page reloads.

Session counters count actual HTTP responses. Graphs show sampled
measurements, not exact session totals. The RED rate uses one minute, SLO
uses five minutes, and chart history covers five minutes. Missing traffic
does not prove that requests succeed.

## What each screen teaches

| Screen | Purpose |
| --- | --- |
| Overview | Start traffic, inspect reachability, quick graphs and current alerts. |
| Traffic lab | Select a bounded scenario, see exact response counts and stop. |
| Prometheus | Actual scrape target status, PromQL values and native Targets / Query / Rules. |
| Metrics & SLO | Six measured time series: rate, errors, p95, availability, budget and burn. |
| Grafana dashboards | Verify and open the two actual provisioned dashboards. Practice time range and panel inspection, not duplicate charts. |
| Alerts · Alertmanager | Real firing alerts, explanations and suggested investigation steps. |
| Request logs · Loki | Execute fixed LogQL filters, inspect sanitized JSON and open a trace. |
| Request traces · Tempo | Inspect recent traced orders, including failed and slow filters; see linked parent operations and durations. |
| Guided lab / Knowledge check | Seven hands-on exercises, real evidence checks and ten questions. |

[Reviewer walkthrough](docs/REVIEWER_LAB.md) · [Engineering learning path](docs/LEARNING_PATH.md)

## Architecture — follow an order

```mermaid
flowchart LR
  U[Local engineer] --> S[Control Center]
  S -->|bounded order session| A[Orders API]
  A -->|HTTP and trace context| I[Inventory API]
  P[Prometheus] -->|scrape metrics| A
  A -->|JSON log file and spans| C[OTel Collector]
  I -->|spans| C
  C --> L[(Loki)]
  C --> T[(Tempo)]
  P -->|firing alerts| AM[Alertmanager]
  G[Grafana] -->|PromQL| P
  S -->|fixed reads| P
  S --> G
  S --> L
  S --> T
  S --> AM
```

| Component | Why it exists |
| --- | --- |
| Orders / Inventory | Real HTTP workload and service-to-service call. |
| Prometheus | Collect numeric measurements, store time series, evaluate rules. |
| Grafana | Query measurements and render dashboards; not a second metrics store. |
| OpenTelemetry Collector / Loki | Collect and forward structured events; Loki stores and queries them. |
| OpenTelemetry / Tempo | Propagate trace context and store linked operations. |
| Alertmanager | Receive and group alerts from Prometheus; no external delivery configured. |

## Optional real outage and recovery

Stop all traffic first. From the same checkout and activated `.venv`, run
these commands **separately**. Observe WorkloadDown between them and restore
immediately.

```bash
python scripts/incident_drill.py down
python scripts/incident_drill.py recover
```

On authorized rootful Linux append `--linux-sudo` to both. In native
PowerShell use the explicit venv Python executable. The helper verifies the
existing local container, checkout and loopback port, refuses active browser
traffic and attempts restoration if the outage check fails. Recovery of an
already-running service is current-state evidence, not an outage transition.

## Verify, update, develop and stop

| Launcher command (inside the venv) | What it does |
| --- | --- |
| `python scripts/lab.py doctor` | Read-only local engine, configuration, project ownership and resource checks. |
| `python scripts/lab.py start` | Build and start the dedicated stack; serialize Compose operations. |
| `python scripts/lab.py check` | Read-only running containers and real health checks. |
| `python scripts/lab.py verify` | Explicit bounded synthetic incident; verify metrics, logs, traces, alerts and stop. Affects SLO history. |
| `python scripts/lab.py update` | Rebuild only Studio after an interface update. |
| `python scripts/lab.py stop` | Stop the dedicated lab and preserve volumes. |

Use the same authorized Docker option each time. Stop traffic before
mutations. The launcher reports available resources, blocks a build when
Linux reports critically low available memory or checkout disk space,
and never deletes volumes. These are conservative guards, not guarantees
against system-wide resource exhaustion. See [requirements](docs/REQUIREMENTS.md).

Developer-only setup inside the venv:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
python -m ruff check .
```

Browser testing instructions are in [requirements](docs/REQUIREMENTS.md).
Reviewers do not need these packages. Never run CI's disposable cleanup
script on a reviewer machine.

## Security and verification

Seven required CI gates cover code quality, unit tests, dependency audits,
secret scanning, container security with real integration, API/browser
security and isolated ZAP scanning of the sample JSON API. The runtime uses
fixed localhost ports, non-root containers, read-only roots, dropped
capabilities, bounded resources, pinned upstream images and a specific
Compose safety contract. The browser can only start/stop its own bounded
synthetic workload; no shell, Docker socket or arbitrary proxy is available.

**Scope:** local education, not production certification. Native tools are
trusted local viewers, not hardened multi-user services. Three pinned
upstream development snapshots remain a temporary reviewed baseline.
Trivy blocks CRITICAL and fixable HIGH and reports unfixed HIGH.
Application-image delivery was verified on the previous merged revision in
[CI/CD run 46269317798](https://github.com/Mishkaaass/observability-platform/actions/runs/46269317798).
Each new revision needs its own successful checks and delivery. No stable
production release of the complete monitoring stack is claimed.

[Security model](SECURITY.md) · [Image sources](docs/IMAGE_SOURCES.md) · [Acceptance evidence and limitations](docs/RELEASE_READINESS.md)

MIT licensed.

### Live scenarios and historical reliability

The browser polls actual session counts independently at a one-second cadence
when live mode is enabled; monitoring views refresh at a five-second cadence
plus backend response time. Select a different scenario directly. One worker
finishes its current request before starting the new scenario; only session
counters restart. The existing request timeout and sequential rate limit remain.
A successful Normal session can coexist with an exceeded five-minute budget
from earlier failures. No monitoring history is reset, and an empty session
never claims 100% success. `verify` exercises real Incident → Normal → Incident
switches before stopping. No new service, port or external destination.
