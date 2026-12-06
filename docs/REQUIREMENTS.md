# Run requirements and safe operation

The Control Center reads the actual nine-service stack. There is no fake
offline dashboard mode. No cloud account, API key or Kubernetes is required.

| Requirement | Why |
| --- | --- |
| Git | Clone and update reviewed source. |
| Python 3.11+ with venv | Host lifecycle and verification; standard library only. |
| Docker Engine/Desktop + Compose v2 | Build and run nine Linux services. |
| Internet for first build | Download reviewed images and container dependencies. |
| Browser | Open the local Control Center and optional native tools. |

The nine container memory limits total 4736 MiB (about 4.6 GiB), excluding
engine/build overhead. As an initial planning recommendation, allow 8 GB
of RAM available to Docker and adequate disk space for images and data.
This is not a measured minimum. Retention is not an absolute disk quota.

Choose [Linux](linux.md), [Windows](windows.md) or [macOS](macos.md).
Linux/amd64 is verified by CI; other paths are documented but not certified.

## Python isolation

Create the project-local venv with `python3 -m venv .venv` on Linux/macOS
or `py -3 -m venv .venv` on Windows. Activate it or use the explicit
`.venv/bin/python` / `.venv\Scripts\python.exe` executable. No pip downloads
are needed for a reviewer. Docker is not a Python package. Never use sudo
pip or run the Python launcher as root.

For development, install `requirements-dev.txt` with the venv Python.
For Chromium tests, install `requirements-browser.txt` instead and run
`python -m playwright install chromium`. Install documented Playwright
system dependencies only with explicit authorization. On POSIX, run
`RUN_BROWSER_SECURITY=1 python -m pytest tests/test_studio_browser.py`.
In PowerShell set `$env:RUN_BROWSER_SECURITY = "1"` and use the venv
interpreter. Browser fixture tests are distinct from real Docker integration.

## Local ports

| Port | Purpose |
| --- | --- |
| 18003 | Control Center; /api/overview; /api/hub/traffic |
| 18000 | Orders API |
| 13000 | Native Grafana Viewer |
| 19090 | Native Prometheus |
| 19093 | Native Alertmanager |

All are bound to 127.0.0.1. Inventory, Loki, Tempo and OTel Collector remain internal.
Do not forward ports to other machines.

## Resource checks and troubleshooting

The launcher checks trusted local engine selection, reviewed Compose
configuration, container checkout labels and expected volume/network
ownership. It reports engine total memory and checkout free space; on Linux
it also reads available host memory. A build is refused below 512 MiB
available Linux memory or 2 GiB free checkout filesystem space. These are
last-resort guards, not a performance guarantee. The checkout filesystem
may differ from Docker storage, and a Desktop VM has its own limits.
Use doctor before building, review warnings, and stop if resources are low.
The launcher serializes Compose operations, but a single image build can
still consume significant resources.

| Symptom | Safe next step |
| --- | --- |
| Permission denied | Stop; use the authorized Linux sudo path only if appropriate. Never chmod the socket. |
| Wrong project or remote engine | Select the intended trusted local context or use a dedicated lab. |
| Port already allocated | Identify its owner. Stop only your own known lab, never kill unknown processes. |
| Empty graph / zero rate | Start Normal, watch actual response counts, then allow time for scrapes. |
| Traffic stopped unexpectedly | Read the displayed reason; use launcher check. |
| Grafana unavailable | Check actual APIs; do not install unreviewed plugins. |
| Old UI | Pull reviewed main, stop traffic, use update, then hard-refresh. |
| SLO remains low after Normal | Previous errors remain in the five-minute window. |
| Terminal closed or computer froze | Do not rebuild immediately. Check free memory, disk, Docker state and OOM/crash logs. |

On Linux, read-only initial diagnostics:

```bash
free -h
df -h "$HOME"
journalctl -k -b --no-pager -n 100
```

Inspect for OOM/killed processes, not just the last line. Log access may be
restricted; absence of matching output is not proof no crash occurred.
Use your trusted Docker context to inspect Compose status and bounded logs.
Do not restart the Docker daemon or prune images/volumes as a first step.

`check` is read-only; `verify` deliberately creates a synthetic incident.
Stop any running session before verify, update or outage. The launcher
never deletes volumes. Labels and resource checks do not protect against
a malicious administrator or concurrent host changes.
