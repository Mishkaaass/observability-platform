# Collector security maintenance

The earlier Alloy runtime is blocked by GHSA-vf52-ppm4-c35w. Repeated source
builds exposed API incompatibilities, so this candidate uses the official
[Collector Contrib 0.166.0 release](https://github.com/open-telemetry/opentelemetry-collector-releases/releases/tag/v0.166.0).
The release API reports the exact archive SHA-256 values recorded in
`monitoring/collector/fetch_release.py`. The vendor's
[OTLP receiver go.mod](https://github.com/open-telemetry/opentelemetry-collector/blob/receiver/otlpreceiver/v0.166.0/receiver/otlpreceiver/go.mod)
requests configgrpc and confighttp v1.72.0. Archive integrity is not signature
verification; the complete resulting image must pass the unchanged Trivy
policy before validation or execution.

The shell-free image reads the dedicated, read-only rotating log file,
preserves its JSON body and timestamp, persists file offsets, and sends logs
to Loki's native OTLP endpoint with bounded index attributes. Python SDK
traces follow the existing internal HTTP endpoint to the Collector and then
Tempo via OTLP/gRPC. The nine-service Compose contract, non-root UID,
network scope, memory/PID bounds and named volumes are retained. No new
published ports, host socket, CVE exception, or disabled scan.

The Compose service key and named volume retain the historical name `alloy`
for safe project ownership and SDK DNS compatibility. The runtime is the
OpenTelemetry Collector, not Grafana Alloy. The first migration may replay
recent records because it uses a new file-offset database. No named volume
is deleted; Loki's existing retention policy remains unchanged.

## Upgrade

Stop any live traffic session, then from the original checkout run:

```sh
python scripts/lab.py stop
git pull --ff-only
python scripts/lab.py start
```

Append `--linux-sudo` to both launcher commands only if previously needed
and authorized. Use the same active venv and original Compose project.
Stop on errors; do not delete volumes or force a checkout.

Open http://127.0.0.1:18003/hub and run the existing logs, traces, and on-call
drills. All seven required gates must pass. AMD64 CI is the target;
ARM64 archive support does not certify ARM64 runtime behavior. A return
to official fixed Alloy requires a separate reviewed and tested migration.

## Grafana maintenance

The same maintenance revision also replaces the newly vulnerable Grafana
runtime with a digest-pinned official development snapshot. Stable v13.3.2
still declares OpenFGA v1.18.3; upstream main includes the fixed v1.23.0.
The exact snapshot and Prometheus plugin must pass security and integration
checks; it is not a production release. Back up existing stopped Grafana
state before upgrading, since a newer Grafana can migrate its SQLite schema.
Do not downgrade that volume without restoring a compatible backup. See
[image sources](IMAGE_SOURCES.md).

## 2026-12-18 refresh candidate

Collector Contrib 0.167.0 replaces the historical 0.166.0 archive. The release API reports the exact Linux archive sizes and digests pinned in the fetcher. The unchanged Trivy and integration gates must pass. Loki 4.0.0-rc.7 is a major-version test candidate: use a fresh disposable lab with separate volumes, not existing Loki data. The earlier upgrade procedure applies only to compatible versions. See [image sources](IMAGE_SOURCES.md).
