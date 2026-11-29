#!/usr/bin/env python3
"""Safe host-side lifecycle commands for this dedicated local checkout."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

if __package__:
    from .incident_drill import engine
else:
    from incident_drill import engine

ROOT = Path(__file__).resolve().parents[1]
MIN_PYTHON = (3, 11)
SERVICES = {
    "starter",
    "inventory",
    "studio",
    "prometheus",
    "grafana",
    "alertmanager",
    "loki",
    "alloy",
    "tempo",
}


def run(args, capture=False, text_input=None, timeout=120):
    result = subprocess.run(
        args,
        cwd=ROOT,
        check=True,
        text=True,
        input=text_input,
        stdout=subprocess.PIPE if capture else None,
        timeout=timeout,
    )
    return result.stdout.strip() if capture else ""


def check_scope(containers, project):
    seen = set()
    for item in containers:
        labels = item["Config"]["Labels"]
        service = labels.get("com.docker.compose.service")
        checkout = labels.get("com.docker.compose.project.working_dir")
        if (
            not checkout
            or Path(checkout).resolve() != ROOT
            or labels.get("com.docker.compose.project") != project
            or service not in SERVICES
            or service in seen
        ):
            raise ValueError("Project name is shared with another or unexpected lab")
        seen.add(service)
    return seen


def inspect_project(prefix, project):
    ids = run(
        prefix
        + [
            "ps",
            "-aq",
            "--filter",
            f"label=com.docker.compose.project={project}",
        ],
        capture=True,
    ).splitlines()
    if not ids:
        return []
    if len(ids) > len(SERVICES) or any(
        not re.fullmatch(r"[a-f0-9]{12,64}", cid) for cid in ids
    ):
        raise ValueError("Unexpected project containers")
    data = json.loads(run(prefix + ["inspect", *ids], capture=True))
    if not isinstance(data, list) or len(data) != len(ids):
        raise ValueError("Unexpected container inspection")
    check_scope(data, project)
    return data


def check_resources(prefix, config, project):
    # Refuse existing names owned by something other than this Compose project.
    for kind, group in (("volume", "volumes"), ("network", "networks")):
        output = run(prefix + [kind, "ls", "--format", "{{.Name}}"], capture=True)
        names = set(output.splitlines())
        for key, resource in config[group].items():
            name = resource["name"]
            if name not in names:
                continue
            items = json.loads(run(prefix + [kind, "inspect", name], capture=True))
            labels = (items[0].get("Labels") or {}) if len(items) == 1 else {}
            if (
                labels.get("com.docker.compose.project") != project
                or labels.get("com.docker.compose." + kind) != key
            ):
                raise ValueError(f"Existing {kind} is not owned by this lab")


def resources(prefix, building=False):
    free_gib = shutil.disk_usage(ROOT).free / 2**30
    print(f"Checkout filesystem available: {free_gib:.1f} GiB", flush=True)
    raw = run(prefix + ["info", "--format", "{{.MemTotal}}"], capture=True)
    memory_gib = int(raw) / 2**30
    print(f"Docker engine memory: {memory_gib:.1f} GiB", flush=True)
    meminfo = Path("/proc/meminfo")
    if sys.platform.startswith("linux") and meminfo.is_file():
        match = re.search(r"^MemAvailable:\s+(\d+) kB", meminfo.read_text(), re.M)
        if match:
            available = int(match[1]) / 2**20
            print(f"Linux available memory: {available:.1f} GiB", flush=True)
            if available < 1:
                print("[WARN] Low available memory; avoid image builds.", flush=True)
            if building and available < 0.5:
                raise ValueError("Less than 512 MiB available; free memory first")
    if building and free_gib < 2:
        raise ValueError("Less than 2 GiB free on checkout filesystem")
    if memory_gib < 6 or free_gib < 10:
        print("[WARN] Limited resources; review requirements before building.")


def preflight(prefix):
    base = prefix + [
        "compose",
        "--project-directory",
        str(ROOT),
        "-f",
        str(ROOT / "compose.yaml"),
    ]
    raw = run(base + ["config", "--format", "json"], capture=True)
    run(
        [sys.executable, str(ROOT / "scripts/verify-compose-policy.py")],
        text_input=raw,
    )
    config = json.loads(raw)
    project = config["name"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,62}", project):
        raise ValueError("Unexpected project name")
    for key, volume in config["volumes"].items():
        if volume.get("name") != f"{project}_{key}":
            raise ValueError("Unexpected named volume scope")
    for key, network in config["networks"].items():
        if network.get("name") != f"{project}_{key}":
            raise ValueError("Unexpected network scope")
    existing = inspect_project(prefix, project)
    check_resources(prefix, config, project)
    print(f"[PASS] Trusted local engine and checkout scope: {project}", flush=True)
    return base + ["-p", project], project, existing


def check_running(containers, project):
    if check_scope(containers, project) != SERVICES:
        raise ValueError("Expected all nine services; run start")
    if not all(item["State"]["Running"] for item in containers):
        raise ValueError("A lab container is stopped; run start")
    print("[PASS] All nine lab containers running", flush=True)


def health():
    run(
        [sys.executable, str(ROOT / "scripts/integration-observability.py"), "healthy"],
        timeout=660,
    )


def execute(action, prefix):
    compose, project, existing = preflight(prefix)
    if action == "doctor":
        resources(prefix)
        return
    if action == "stop":
        if existing:
            run(compose + ["stop"], timeout=180)
        print("[PASS] Lab stopped; named volumes preserved", flush=True)
        return
    if action == "start":
        resources(prefix, building=True)
        run(compose + ["--parallel", "1", "up", "-d", "--build"], timeout=1800)
    elif action == "update":
        check_running(existing, project)
        resources(prefix, building=True)
        run(
            compose + ["--parallel", "1", "up", "-d", "--no-deps", "--build", "studio"],
            timeout=1800,
        )
    check_running(inspect_project(prefix, project), project)
    health()
    if action == "verify":
        print("Starting a bounded synthetic incident; this affects local SLO history.")
        run(
            [sys.executable, str(ROOT / "scripts/verify-live-session.py")],
            timeout=420,
        )
    print("Open http://127.0.0.1:18003/hub", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["doctor", "start", "check", "verify", "update", "stop"]
    )
    parser.add_argument("--linux-sudo", action="store_true")
    args = parser.parse_args()
    try:
        if sys.version_info < MIN_PYTHON:
            raise ValueError("Python 3.11+ required")
        if sys.prefix == sys.base_prefix:
            raise ValueError("Create and use the project-local .venv first")
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            raise ValueError("Run as a non-root user; sudo only the Docker command")
        if os.environ.get("COMPOSE_FILE"):
            raise ValueError("Unset COMPOSE_FILE; use the reviewed lab compose.yaml")
        execute(args.action, engine(args.linux_sudo))
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as exc:
        raise SystemExit(
            f"[STOP] {exc}. See docs/REQUIREMENTS.md; never change socket permissions."
        ) from None


if __name__ == "__main__":
    main()
