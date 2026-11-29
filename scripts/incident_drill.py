#!/usr/bin/env python3
"""Fail-fast local incident drill, with explicit authorized Linux sudo option."""

import argparse
import http.client
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(args, capture=False, timeout=180):
    result = subprocess.run(
        args,
        cwd=ROOT,
        check=True,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        timeout=timeout,
    )
    return result.stdout.strip() if capture else ""


def engine(use_sudo):
    if os.environ.get("DOCKER_HOST") or os.environ.get("DOCKER_CONTEXT"):
        raise ValueError("Remove endpoint overrides and select a trusted local context")
    if use_sudo:
        if not sys.platform.startswith("linux"):
            raise ValueError("--linux-sudo is for an authorized rootful Linux engine")
        prefix = ["sudo", "docker", "--host", "unix:///var/run/docker.sock"]
    else:
        context = run(["docker", "context", "show"], capture=True)
        host = run(
            [
                "docker",
                "context",
                "inspect",
                context,
                "--format",
                "{{.Endpoints.docker.Host}}",
            ],
            capture=True,
        )
        if not host.startswith(("unix://", "npipe://")):
            raise ValueError("Refusing a non-local Docker context")
        prefix = ["docker", "--context", context]
    run(prefix + ["info", "--format", "{{.ServerVersion}}"], capture=True)
    return prefix


def validate_container(data):
    labels = data["Config"]["Labels"]
    checkout = labels.get("com.docker.compose.project.working_dir")
    if (
        not checkout
        or Path(checkout).resolve() != ROOT
        or labels.get("com.docker.compose.service") != "starter"
    ):
        raise ValueError("Container does not belong to this checkout's starter service")
    ports = data["HostConfig"]["PortBindings"]
    expected = [{"HostIp": "127.0.0.1", "HostPort": "18000"}]
    if ports != {"8000/tcp": expected}:
        raise ValueError("Unexpected Orders API port binding")
    return data["State"]["Running"]


def container(prefix):
    compose = prefix + ["compose", "-f", str(ROOT / "compose.yaml")]
    cid = run(compose + ["ps", "--all", "--quiet", "starter"], capture=True)
    if not re.fullmatch(r"[a-f0-9]{12,64}", cid):
        raise ValueError("Expected exactly one existing lab starter container")
    data = json.loads(run(prefix + ["inspect", cid], capture=True))
    if len(data) != 1:
        raise ValueError("Unexpected container inspection result")
    return cid, validate_container(data[0])


def verify(stage):
    if stage == "healthy":
        connection = http.client.HTTPConnection("127.0.0.1", 18003, timeout=4)
        try:
            connection.request("GET", "/api/hub/traffic")
            response = connection.getresponse()
            raw = response.read(8193)
            if response.status != 200 or len(raw) > 8192:
                raise ValueError("Cannot confirm traffic session is stopped")
            state = json.loads(raw)["state"]
            if state not in {"idle", "stopped", "finished", "failed"}:
                raise ValueError("Stop the browser traffic session before an outage")
        finally:
            connection.close()
    run(
        [sys.executable, str(ROOT / "scripts/integration-observability.py"), stage],
        timeout=300,
    )


def drill(stage, prefix):
    cid, running = container(prefix)
    if stage == "recover":
        if running:
            print("Already running; checking current state, not a recovery transition.")
        else:
            run(prefix + ["start", cid])
        verify("recovered")
        return
    if not running:
        raise ValueError("Orders API already stopped; run recover first")
    verify("healthy")
    try:
        run(prefix + ["stop", cid])
        verify("down")
    except (OSError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt):
        print("Outage check interrupted or failed; attempting recovery.", flush=True)
        run(prefix + ["start", cid])
        raise
    print("Observe WorkloadDown now; run recover immediately after inspection.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["down", "recover"])
    parser.add_argument("--linux-sudo", action="store_true")
    args = parser.parse_args()
    try:
        drill(args.stage, engine(args.linux_sudo))
    except (
        OSError,
        ValueError,
        KeyError,
        subprocess.SubprocessError,
        http.client.HTTPException,
    ) as exc:
        raise SystemExit(
            f"[STOP] {exc}. Verify the same local Docker engine and checkout. "
            "On authorized rootful Linux, use --linux-sudo; never chmod the socket."
        ) from None


if __name__ == "__main__":
    main()
