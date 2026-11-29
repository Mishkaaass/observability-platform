# Linux — local observability lab

Install Git, Python 3.11+ and Docker Engine with Compose v2 from trusted sources.
For an Ubuntu/Debian system, Git and Python are available from the normal package
manager; install Docker using https://docs.docker.com/engine/install/. Use a
non-root user with authorized access to a dedicated local Docker daemon. Docker
daemon access is a privileged capability; never chmod the Docker socket to 666.

In the repository root:

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose up -d --build
python3 scripts/integration-observability.py healthy
```

If the local Docker Engine reports socket permission denied, stop and verify
that you are authorized to administer that engine. On a dedicated Linux host
with the standard rootful local socket, an authorized sudo user may use:

```bash
sudo docker --host unix:///var/run/docker.sock info
sudo docker --host unix:///var/run/docker.sock compose up -d --build
sudo docker --host unix:///var/run/docker.sock compose ps
python3 scripts/integration-observability.py healthy
```

Use the same Docker engine for all Compose lifecycle commands (including stop).
Do not change socket permissions, kill unrelated processes, or switch a working
rootless/remote context to this rootful engine. Continue only after startup
and health verification succeed.

Open http://127.0.0.1:18003/hub in a local browser. See the
[README](../README.md) for traffic and outage drills. Stop using `docker compose
stop` to preserve data. No host pip packages are required to generate traffic.

For the outage and recovery exercises, if the lab was started with authorized
rootful Linux sudo access, use `python3 scripts/incident_drill.py down --linux-sudo`
and then `python3 scripts/incident_drill.py recover --linux-sudo`. Do not switch
engines or change socket permissions. To generate a bounded live session, run
`python3 scripts/traffic_stream.py mixed --seconds 600` in another terminal.
