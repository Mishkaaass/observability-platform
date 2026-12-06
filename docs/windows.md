# Windows — Docker Desktop (Linux containers)

Install Git, Python 3.11+ and Docker Desktop with its WSL 2 backend.
Start Docker Desktop with Linux containers. Do not install another Docker
daemon in WSL. See https://learn.microsoft.com/en-us/windows/wsl/install.

## Native PowerShell

```powershell
git clone https://github.com/Mishkaaass/observability-platform.git
cd observability-platform
py -3 -m venv .venv
.\.venv\Scripts\python.exe scripts/lab.py doctor
.\.venv\Scripts\python.exe scripts/lab.py start
```

Run one command at a time, review resource warnings, stop on errors.
Use the explicit interpreter; no execution-policy change or Linux sudo.
For other examples replace `python` with `.\.venv\Scripts\python.exe`.

Open http://127.0.0.1:18003/ and start Normal. Stop traffic before the
outage or updating Studio. Shut down with
`.\.venv\Scripts\python.exe scripts/lab.py stop`. Volumes are preserved.

## WSL 2 alternative

Enable Docker Desktop's Ubuntu integration and use the [Linux instructions](linux.md)
inside Ubuntu, keeping the clone in the Linux filesystem and using the
normal Desktop context.

Windows runtime is documented, not independently certified.
[Requirements](REQUIREMENTS.md) · [Reviewer walkthrough](REVIEWER_LAB.md)

## Proactive on-call drill

Open http://127.0.0.1:18003/hub?tab=oncall and follow the
[on-call runbook](ONCALL_LAB.md). For an existing lab, stop it, pull the new
main with `git pull --ff-only`, and run the same launcher `start` command above.
Do not use Studio-only `update`: Orders and monitoring rules also changed.

## Collector maintenance update

Use the full stop/pull/start upgrade in [collector maintenance](COLLECTOR_MAINTENANCE.md). The legacy Compose service name `alloy` now runs the official OpenTelemetry Collector Contrib release. No additional host ports or volume deletion are required.
