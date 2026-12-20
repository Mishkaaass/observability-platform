# macOS — Docker Desktop (Intel / Apple silicon)

Install Git, Python 3.11+ and Docker Desktop appropriate for your machine:
https://docs.docker.com/desktop/setup/install/mac-install/. The containers
run in its Linux VM. Start Docker Desktop.

```bash
git clone https://github.com/Mishkaaass/observability-platform.git
cd observability-platform
python3 -m venv .venv
source .venv/bin/activate
python scripts/lab.py doctor
python scripts/lab.py start
```

Run one command at a time, review resource warnings and stop on errors.
No host Python package download is needed. Use the same trusted context;
Linux sudo is not a Docker Desktop setup instruction.

Open http://127.0.0.1:18003/ and start Normal. Stop traffic before an
outage or update. Shut down with `python scripts/lab.py stop` to preserve
volumes.

If a pinned image cannot run on your architecture, use a dedicated Linux
amd64 lab rather than changing digests or weakening checks. macOS and
ARM64 runtime are documented, not independently certified.

[Requirements](REQUIREMENTS.md) · [Reviewer walkthrough](REVIEWER_LAB.md)

## Proactive on-call drill

Open http://127.0.0.1:18003/hub?tab=oncall and follow the
[on-call runbook](ONCALL_LAB.md). For an existing lab, stop it, pull the new
main with `git pull --ff-only`, and run the same launcher `start` command above.
Do not use Studio-only `update`: Orders and monitoring rules also changed.

## Collector maintenance update

Use the full stop/pull/start upgrade in [collector maintenance](COLLECTOR_MAINTENANCE.md). The legacy Compose service name `alloy` now runs the official OpenTelemetry Collector Contrib release. No additional host ports or volume deletion are required.

> **Runtime compatibility:** this revision pins a verified Linux/amd64 Grafana source build. On ARM hosts, use a separate Linux/amd64 virtual machine with x86 emulation; native arm64 is not validated. Use fresh lab volumes; do not downgrade an existing Grafana database in place.
