# Reviewer walkthrough — operate a real order service

**Goal:** see an order succeed, become slow, fail and recover. Understand
measurements, events, traces, dashboards and alerts. The orders are synthetic;
the HTTP responses, telemetry and alerts are real.

## Step 0 — prepare

Follow [requirements](REQUIREMENTS.md) and the
[Linux](linux.md), [Windows](windows.md) or [macOS](macos.md) guide.
Create the local .venv, run the launcher doctor, then start. Review
resource warnings and stop on failures. Use the same trusted Docker engine
throughout. Open http://127.0.0.1:18003/ only after successful startup checks.

## Step 1 — establish a baseline

In Overview choose five minutes and click Normal. Actual response and
success counts should increase. Server and connection errors should remain
zero for this session. Earlier history may contain errors. If the session
fails, inspect its displayed reason.

Prometheus scrapes every five seconds. RED uses a one-minute rolling rate,
SLO uses five minutes, and chart history covers five minutes. These are not
exact session counts. Wait for fresh evidence; live updates occur while
the page is visible.

## Step 2 — collect, query and visualize

| Screen | Do this | Expected evidence |
| --- | --- | --- |
| Prometheus | Inspect workload Target and copy a rate expression into native Query. | Successful scrape and a nonzero rate. |
| Metrics & SLO | Compare rate, error percentage, p95 and availability. | Real measurements; gaps when evidence is missing. |
| Grafana dashboards | Open native RED, choose Last 5 minutes and inspect a panel. | Actual provisioned dashboard using Prometheus. |

Up means a scrape succeeded, not that orders succeeded.

## Step 3 — investigate a fault

Select Incident directly while Normal is running. Half the
repeating pattern returns HTTP 503. Open Request logs (Loki), select
Failed (503), inspect sanitized JSON and open the matching trace. Follow
the four expected operations and parent relationships. For a slow
successful order, select Mixed, and use Slow orders to
inspect inventory.check. Telemetry can arrive after an HTTP response.

Open Alerts and allow time for rule evaluation/hold times. Prometheus
evaluates rules; Alertmanager receives and groups firing alerts.
No firing alert does not prove every request succeeded. Compare the
Grafana SLO dashboard and Metrics & SLO.

## Step 4 — recover

Select Normal directly. Verify new successful
responses. Earlier errors can remain in the five-minute SLO and alerts
may not clear immediately. No data after traffic stops is not 100%
availability.

## Step 5 — guided learning and optional outage

Follow seven exercises in Guided lab. The first five use browser-first
instructions with optional terminal verifiers. Evidence PASS/PENDING/UNKNOWN
describes current telemetry, not a certificate or proof of who ran a task.

For the final two exercises, stop all browser and CLI traffic. With your
activated .venv and same trusted engine, run these commands **separately**:

```bash
python scripts/incident_drill.py down
python scripts/incident_drill.py recover
```

Observe WorkloadDown between them; restore immediately. Append
`--linux-sudo` only for authorized rootful Linux, or use the explicit
Windows venv Python. The helper refuses active browser traffic and attempts
recovery on a failed outage check. Never follow failed Docker commands with
a claim that the service stopped.

Finish the ten Knowledge check questions. Explain why Up can coexist with
HTTP 503, how a trace links to a log, and the difference between SLI, SLO
and SLA. See [engineering learning path](LEARNING_PATH.md).

## Step 6 — verify and stop

Stop traffic, then use `python scripts/lab.py check` for current health.
Optional `python scripts/lab.py verify` creates a bounded incident, verifies
the real telemetry path and stops. It affects SLO history.

Use `python scripts/lab.py stop` to stop the dedicated lab, preserving
volumes. Use the same Docker option and venv executable on every command.
Do not run the CI-only cleanup script on a reviewer machine.

The native tools are trusted local viewers, not production authentication.
See [security](../SECURITY.md).

## Direct scenario switch

With live mode enabled, session counters refresh independently of charts.
Select Incident, then Normal without pressing Stop. A pending switch finishes
the in-flight request first; the new session reports only its own responses.
The five-minute budget may stay exceeded while the new session shows 100%
success. This is expected: never clear the monitoring history to demonstrate
recovery. Use Stop before shutdown or a container outage. Do not run the
optional terminal stream concurrently.

## Proactive incident investigation

Complete the [on-call incident lab](ONCALL_LAB.md): observe a synthetic
candidate regression, correlate a real warning, logs and spans, diagnose,
select a bounded repair, and verify fresh recovery evidence before PASS.
