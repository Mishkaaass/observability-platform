# Release readiness — security and reproducible evidence

The target is a portfolio-grade **local training lab**, not production
certification. Do not call this a stable release before the remaining gates
have been independently verified. No vulnerability exception was introduced.

## Verified engineering phases

| Phase | CI evidence |
| --- | --- |
| Metrics and alerting | [PR 5](https://github.com/Mishkaaass/observability-platform/pull/5) |
| Centralized logging | [Run 46251451379](https://github.com/Mishkaaass/observability-platform/actions/runs/46251451379) |
| Distributed tracing | [Run 46252313899](https://github.com/Mishkaaass/observability-platform/actions/runs/46252313899) |
| SLO and budget | [Run 46252501808](https://github.com/Mishkaaass/observability-platform/actions/runs/46252501808) |
| Engineering Lab integration | [Run 46252964350](https://github.com/Mishkaaass/observability-platform/actions/runs/46252964350) — integration passed; formatting failed |

Each link refers to a particular revision, not proof of every later commit.
The candidate must pass all seven gates on its own revision. A real browser
test of quiz navigation is added separately from live telemetry integration.

## Deployment boundary

The Compose policy checker reads the actual resolved Compose configuration
before CI starts a container. It requires the known nine services,
loopback-only public interfaces, the exact mount allowlist, non-root users,
read-only roots, dropped capabilities, memory/PID limits, pinned upstream
images, trace-network isolation and bounded Docker logs. The checker
is deliberately repository-specific, not a general Compose security scanner.
Regression tests exercise unsafe ports and mounts. Trivy and actual runtime
integration remain separate requirements.

To inspect your own lab without starting containers:

```bash
docker compose config --format json | python3 scripts/verify-compose-policy.py
```

This command is a local configuration check, not proof of a trusted engine.
On Windows use a compatible Python invocation, or run the command in WSL.

## Supply-chain review, 2026-11-29

Upstream release source review:

| Component | Stable tag reviewed | x/net source dependency |
| --- | --- | --- |
| Prometheus | [v3.16.0](https://github.com/prometheus/prometheus/blob/v3.16.0/go.mod) | v0.61.0 |
| Alertmanager | [v0.35.1](https://github.com/prometheus/alertmanager/blob/v0.35.1/go.mod) | v0.61.0 |
| Tempo | [v3.1.1](https://github.com/grafana/tempo/blob/v3.1.1/go.mod) | v0.60.0 |

The earlier image review identified the fix threshold v0.62.0 for
CVE-2026-78661. These reviewed stable tags do not demonstrate that fix at
source level. This is not a fresh image vulnerability scan and does not rule
out all future stable tags. Keep the existing pinned, scanned development
snapshots for the educational candidate; do not replace them blindly.
Recheck upstream releases and resolve exact registry digests, then run the
same Trivy policy and the complete integration suite before any replacement.

Native Grafana Loki/Tempo plugins remain excluded after blocking findings.
Loki and Tempo themselves are real running stores, accessed via Studio.
Do not add a vulnerability waiver or disable any test to restore a plugin.

## Remaining release gates

- All seven CI checks on the final exact commit, with real live evidence.
- Review the resolved image references and any reported unfixed HIGH findings.
- Replace the temporary development snapshots with verified stable images
  before declaring the planned stable baseline.
- Independently verify repository protection and current-main CI.
- Review open Dependabot updates; merge only tested compatible changes.
- Walk through the reviewer guide on a clean local checkout and stop safely.
  Linux/amd64 is the CI reference; Windows and macOS guides do not certify
  those platforms.
- Explicitly decide on optional GHCR publication; never publish a stable
  release automatically from a learning or diagnostic run.

Residual risks include trusted local viewers without production auth,
best-effort telemetry, single-node storage, retention not being a hard disk
quota, and no external alert delivery. See [SECURITY.md](../SECURITY.md).

## Dependabot consolidation

PRs #1–#4 each passed the seven-gate CI on their earlier branch heads. Their
patches were reviewed and applied together on the hardening candidate: pinned
Buildx action 4.4.1, build-push action 7.4.0, pytest 9.2.0 and Uvicorn 0.54.0.
The newer build-push action includes a workflow-command injection mitigation.
The old successful CI does not prove the combined updates or optional CD.
The combined candidate must pass its own seven gates; the old PRs must not be
merged blindly or closed as superseded until this candidate is merged.
