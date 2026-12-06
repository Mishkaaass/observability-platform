# Linux — native Ubuntu / Debian

Install Git, Python 3.11+ and venv support (on Ubuntu/Debian, python3-venv)
and Docker Engine + Compose v2 from https://docs.docker.com/engine/install/.
Use a trusted dedicated local engine. Do not run Python as root.

```bash
git clone https://github.com/Mishkaaass/observability-platform.git
cd observability-platform
python3 -m venv .venv
source .venv/bin/activate
python scripts/lab.py doctor
python scripts/lab.py start
```

Run one command at a time. Review resource warnings and stop on errors.
The reviewer path needs no pip installs.

## Authorized rootful Docker — permission denied

If authorized to administer the standard local rootful engine, first run:

```bash
sudo -v
```

Enter the Linux password manually, not a pasted command. Then:

```bash
python scripts/lab.py doctor --linux-sudo
python scripts/lab.py start --linux-sudo
```

Use the same option for check, verify, update, stop and the incident helper.
Do not switch a working rootless/Desktop engine. Never chmod the socket.

Open http://127.0.0.1:18003/ and start Normal from Overview. Stop traffic
before an update or outage. To shut down, use `python scripts/lab.py stop`
with the same Docker option. Data volumes are preserved.

[Requirements and troubleshooting](REQUIREMENTS.md) · [Reviewer walkthrough](REVIEWER_LAB.md)

## Proactive on-call drill

Open http://127.0.0.1:18003/hub?tab=oncall and follow the
[on-call runbook](ONCALL_LAB.md). For an existing lab, stop it, pull the new
main with `git pull --ff-only`, and run the same launcher `start` command above.
Do not use Studio-only `update`: Orders and monitoring rules also changed.

## Collector maintenance update

Use the full stop/pull/start upgrade in [collector maintenance](COLLECTOR_MAINTENANCE.md). The legacy Compose service name `alloy` now runs the official OpenTelemetry Collector Contrib release. No additional host ports or volume deletion are required.
