"""Regression tests for unsafe configuration changes before Docker startup."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "compose_policy", ROOT / "scripts/verify-compose-policy.py"
)
policy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(policy)


def test_internal_ports_rejected():
    with pytest.raises(ValueError, match="internal service"):
        policy.verify_ports("loki", {"ports": [{"target": 3100}]})


def test_public_bind_rejected():
    port = {"host_ip": "0.0.0.0", "published": "18000", "target": 8000}
    with pytest.raises(ValueError, match="port exposure"):
        policy.verify_ports("starter", {"ports": [port]})


def test_socket_mount_rejected():
    mount = {
        "type": "bind",
        "source": "/var/run/docker.sock",
        "target": "/var/run/docker.sock",
        "read_only": False,
    }
    with pytest.raises(ValueError, match="writable bind"):
        policy.verify_mounts("studio", {"volumes": [mount]}, ROOT)


def test_alloy_cannot_write_workload_logs():
    mount = {
        "type": "volume",
        "source": "workload-logs",
        "target": "/var/log/observability",
        "read_only": False,
    }
    with pytest.raises(ValueError, match="host mounts|data mounts"):
        policy.verify_mounts("alloy", {"volumes": [mount]}, ROOT)
