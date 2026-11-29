#!/usr/bin/env python3
"""Safe host-side lifecycle commands for this dedicated local checkout."""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from incident_drill import engine

ROOT = Path(__file__).resolve().parents[1]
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
        prefix + ["ps", "-aq", "--filter", f"label=com.docker.compose.project={project}"],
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
        return
    if action == "stop":
        if existing:
            run(compose + ["stop"], timeout=180)
        print("[PASS] Lab stopped; named volumes preserved", flush=True)
        return
    if action == "start":
        run(compose + ["up", "-d", "--build"], timeout=1800)
    elif action == "update":
        check_running(existing, project)
        run(compose + ["up", "-d", "--no-deps", "--build", "studio"], timeout=1800)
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
        if sys.version_info < (3, 11):
            raise ValueError("Python 3.11+ required")
        if sys.prefix == sys.base_prefix:
            raise ValueError("Create and use the project-local .venv first")
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            raise ValueError("Run as a non-root user; sudo only the Docker command")
        if os.environ.get("COMPOSE_FILE"):
            raise ValueError("Unset COMPOSE_FILE; use the reviewed lab compose.yaml")
        execute(args.action, engine(args.linux_sudo))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        raise SystemExit(
            f"[STOP] {exc}. See docs/REQUIREMENTS.md; never change socket permissions."
        ) from None


if __name__ == "__main__":
    main()
