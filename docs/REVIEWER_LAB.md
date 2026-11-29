# Engineering Lab — from zero to incident investigation

## The story

You operate a small food-ordering platform. Customers submit orders and a
separate inventory service reserves items. Some requests are slow, others
fail. Your job as an SRE is to detect the issue, identify the cause, and
demonstrate recovery using evidence rather than assumptions.

No AWS account, production data, paid subscription or Kubernetes is needed.
The workload is intentionally small and synthetic; the HTTP traffic, telemetry
and alert states are real. CI verifies the exact code on a Linux runner.

## 1. Install prerequisites

Choose your system: [Linux](linux.md), [Windows](windows.md),
[macOS](macos.md). You need Git, a trusted local Docker daemon with Compose v2,
Python 3.11+ and a browser. Docker access is privileged. Use a dedicated machine
or trusted local lab environment. Do not use a remote Docker context, public
port forwarding or sensitive data. Allow enough disk space and memory for
nine Linux containers and image builds; exact resource needs vary.

Clone once into a new directory:

```bash
git clone https://github.com/Mishkaaass/observability-platform.git
cd observability-platform
docker context show
docker compose version
docker compose config --quiet
```

If the context is not your trusted local engine, stop here. If the directory
already exists, use your existing clean clone instead of overwriting it.
If another process occupies a required port, stop only your own known lab
or use a separate machine. Never kill unrelated processes.

## 2. Start and inspect

```bash
docker compose up -d --build
docker compose ps
python3 scripts/integration-observability.py healthy
```

In Windows PowerShell use `py -3` instead of `python3` in all examples.
If Linux reports Docker socket permission denied, see [Linux setup](linux.md)
before running any traffic generators; failed startup is not a telemetry bug.
Wait for the verifier to print PASS; it polls real local APIs with bounded
deadlines. A started container is not the same thing as a ready application.

Open **http://127.0.0.1:18003/hub** in your local browser. Start with Overview and use the persistent navigation for metrics, alerts,
request logs, request traces, guided lab, knowledge check and tool reference.
Use Refresh to fetch current data. Control Center charts show a five-minute window;
the teaching SLO uses five minutes. An idle lab can legitimately show No data.
The latest one-minute rate and the five-minute SLO answer different
questions. Historical graph samples can remain when current data is absent.
A below-target SLO can coexist with zero firing alerts: alert rules have their
own thresholds and time windows. The overview translates a negative budget
into an exceeded state; the Metrics & SLO screen retains the raw values.
Generate fresh requests before running a live evidence check. The following screens are optional
native or focused views for deeper investigation:

| Screen | Address | What it answers |
| --- | --- | --- |
| Control Center | http://127.0.0.1:18003/hub | All signals and learning in one workspace |
| Engineering Lab | http://127.0.0.1:18003/learn | What should I learn or try next? |
| Live overview | http://127.0.0.1:18003/overview | Is the workload reachable? What is the budget and alert state? |
| Grafana RED | http://127.0.0.1:13000/d/observability-overview | How much traffic, how many errors, how slow? |
| Grafana SLO | http://127.0.0.1:13000/d/observability-slo | Is reliability meeting the target? |
| Prometheus | http://127.0.0.1:19090/targets | Is scraping working? |
| Loki log viewer | http://127.0.0.1:18003/ | Which requests failed or ran slowly? |
| Alertmanager | http://127.0.0.1:19093/ | Which alerts are active? |

Loki, Tempo, Alloy and inventory have no published host ports.
The Studio reads the real log/trace APIs. Grafana displays Prometheus
metrics using a scanned curated image. Anonymous local viewers are not
production authentication.

## 3. Seven missions (run in order)

Use Guided lab in the Control Center. One exercise is shown at a time. Each mission shows its command, what to observe
and a **Check real evidence** link. A check can be PASS, PENDING or UNKNOWN.
PASS means current telemetry meets that condition, not that a user personally
performed the task. Logs may come from the last 15 minutes. The recovery
check confirms current state; the full integration drill tests the transition.

1. Verify the scrape and RED dashboard. Generate healthy requests with
   `python3 scripts/generate_traffic.py healthy --count 12`.
2. Generate 503 responses. Find the matching route and timestamp in Loki.
3. Generate slow responses. Identify the measured latency, not merely the
   synthetic delay configured in source.
4. Run `python3 scripts/verify-traces.py`. Refresh the Control Center, open the trace link and identify
   the four parent/child spans across orders and inventory. Which operation
   caused the slow request?
5. Run the budget exercise. In Grafana compare availability, burn rate and
   remaining budget. Explain why there is no SLI when no requests arrive.
6. Stop only the starter service in your dedicated lab. Verify failed scrape
   and firing WorkloadDown. Do not leave the service stopped.
7. Restore starter and verify recovery. The rolling error budget can remain
   exhausted after the scrape recovers.

For a combined console check, generate fresh healthy, slow and failing traffic,
run `python3 scripts/integration-observability.py slo-burn`, then
`python3 scripts/verify-traces.py` and `python3 scripts/verify-hub.py`.
The latter requires fresh error metrics, a slow order trace and a firing burn
alert. It is not an idle health check.

Detailed commands are shown in the Lab and [learning path](LEARNING_PATH.md).
Use the [SLO design](SLO_DESIGN.md) and [tracing design](TRACING_DESIGN.md)
for deeper explanations.

## 4. Knowledge check and interviewer discussion

Complete the ten interactive questions. Then explain in your own words:

- Why does up=1 not guarantee successful customer requests?
- Why are trace IDs fields rather than indexed labels?
- What is the difference between an SLI, an SLO and an SLA?
- How do we know Grafana queried real Prometheus data?
- What would you change for production: authentication, TLS, durable telemetry,
  disk quotas, external alert delivery, sampling and longer SLO windows?

There is no stored score or certification. The purpose is understanding and
independent verification. Review the GitHub Actions evidence and source code,
not only screenshots.

## 5. Shut down safely

```bash
docker compose stop
```

This stops only the selected Compose project and preserves named volumes.
To restart, use `docker compose start`. Never run the CI-only cleanup script
on a reviewer's computer; it is guarded for disposable GitHub-hosted runners.

If something fails, inspect `docker compose ps` and
`docker compose logs --tail=50 starter prometheus grafana loki alloy studio`.
Use the component-specific logs; do not disable security checks or delete
volumes to force a passing result.

## Continuous local traffic and tool-specific exploration

Start Normal, Mixed or Incident directly in the Traffic session controls.
Use the counters to confirm actual responses; the Prometheus graphs follow after
scraping. Live refresh follows workspace navigation and updates the current telemetry
view without reloading the page. It does not refresh lessons or quiz questions. Stop before changing profiles or starting the outage drill.
The terminal generator remains an alternative, not a concurrent session.
On authorized rootful Linux append `--linux-sudo` to both incident helper
commands if required. A failed Docker command must not be followed by an
evidence check. The helper enforces this.
