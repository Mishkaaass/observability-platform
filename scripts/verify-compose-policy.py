#!/usr/bin/env python3
"""Fail closed on changes to the lab's resolved Compose security contract."""

import json
import re
import sys
from pathlib import Path

SERVICES = {
    "starter",
    "prometheus",
    "alertmanager",
    "grafana",
    "studio",
    "loki",
    "alloy",
    "inventory",
    "tempo",
}
PORTS = {
    "starter": (18000, 8000),
    "prometheus": (19090, 9090),
    "alertmanager": (19093, 9093),
    "grafana": (13000, 3000),
    "studio": (18003, 8002),
}
BUILDS = {
    "starter": ".",
    "studio": ".",
    "inventory": ".",
    "grafana": "monitoring/grafana",
    "alloy": "monitoring/collector",
    "tempo": "monitoring/tempo",
    "prometheus": "monitoring/prometheus",
    "alertmanager": "monitoring/alertmanager",
    "loki": "monitoring/loki",
}
BINDS = {
    "prometheus": {"monitoring/prometheus": "/etc/prometheus"},
    "alertmanager": {"monitoring/alertmanager": "/etc/alertmanager"},
    "grafana": {
        "monitoring/grafana/provisioning": "/etc/grafana/provisioning",
        "monitoring/grafana/dashboards": "/etc/grafana/lab-dashboards",
    },
    "loki": {"monitoring/loki/loki.yml": "/etc/loki/local-config.yaml"},
    "alloy": {"monitoring/collector/config.yaml": "/etc/otelcol/config.yaml"},
    "tempo": {"monitoring/tempo/tempo.yml": "/etc/tempo/tempo.yml"},
}
DATA = {
    "starter": {"workload-logs": ("/var/log/observability", False)},
    "prometheus": {"prometheus-data": ("/prometheus", False)},
    "alertmanager": {"alertmanager-data": ("/alertmanager", False)},
    "grafana": {"grafana-data": ("/var/lib/grafana", False)},
    "loki": {"loki-data": ("/loki", False)},
    "alloy": {
        "workload-logs": ("/var/log/observability", True),
        "alloy-data": ("/var/lib/alloy/data", False),
    },
    "tempo": {"tempo-data": ("/var/tempo", False)},
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_ports(name, service):
    ports = service.get("ports", [])
    if name not in PORTS:
        require(not ports, f"{name}: internal service has published ports")
        return
    require(len(ports) == 1, f"{name}: unexpected port count")
    port = ports[0]
    require(
        port.get("host_ip") == "127.0.0.1"
        and port.get("protocol", "tcp") == "tcp"
        and (int(port["published"]), int(port["target"])) == PORTS[name],
        f"{name}: unexpected port exposure",
    )


def verify_mounts(name, service, root):
    binds = {}
    data = {}
    for mount in service.get("volumes", []):
        source = mount["source"]
        target = mount["target"]
        readonly = mount.get("read_only", False)
        if mount["type"] == "bind":
            require(readonly is True, f"{name}: writable bind")
            relative = Path(source).resolve().relative_to(root).as_posix()
            require(relative not in binds, f"{name}: duplicate bind")
            binds[relative] = target
        elif mount["type"] == "volume":
            require(source not in data, f"{name}: duplicate data mount")
            data[source] = (target, readonly)
        else:
            raise ValueError(f"{name}: unexpected mount type")
    require(binds == BINDS.get(name, {}), f"{name}: unexpected host mounts")
    require(data == DATA.get(name, {}), f"{name}: unexpected data mounts")


def verify(config, root):
    services = config["services"]
    require(set(services) == SERVICES, "unexpected service set")
    networks = config["networks"]
    require(set(networks) == {"default", "trace-backend"}, "unexpected networks")
    require(networks["trace-backend"].get("internal") is True, "trace net exposed")
    expected_volumes = {source for mounts in DATA.values() for source in mounts}
    require(set(config["volumes"]) == expected_volumes, "unexpected volumes")
    for volume in config["volumes"].values():
        require(not volume.get("external"), "external volume not allowed")
        require(not volume.get("driver_opts"), "volume driver options not allowed")
        require(volume.get("driver", "local") == "local", "non-local volume")
    for name, service in services.items():
        require(service.get("read_only") is True, f"{name}: writable root")
        require(set(service.get("cap_drop", [])) == {"ALL"}, f"{name}: caps")
        require(
            set(service.get("security_opt", [])) == {"no-new-privileges:true"},
            f"{name}: security options",
        )
        for field in (
            "privileged",
            "cap_add",
            "devices",
            "device_cgroup_rules",
            "network_mode",
            "pid",
            "ipc",
            "volumes_from",
            "use_api_socket",
        ):
            require(not service.get(field), f"{name}: forbidden {field}")
        require(
            re.fullmatch(r"[1-9][0-9]*:[0-9]+", str(service.get("user"))) is not None,
            f"{name}: explicit non-root user required",
        )
        require(int(service.get("pids_limit", 0)) > 0, f"{name}: PID limit")
        require(int(service.get("mem_limit", 0)) > 0, f"{name}: memory limit")
        if name in BUILDS:
            build = service["build"]
            require(
                Path(build["context"]).resolve() == (root / BUILDS[name]).resolve(),
                f"{name}: unexpected build context",
            )
            require(not build.get("privileged"), f"{name}: privileged build")
            require(not build.get("entitlements"), f"{name}: build entitlements")
            require(
                build.get("dockerfile", "Dockerfile") == "Dockerfile",
                f"{name}: unexpected Dockerfile",
            )
        else:
            require(not service.get("build"), f"{name}: unexpected build")
            require(
                re.fullmatch(r".+@sha256:[a-f0-9]{64}", service.get("image", ""))
                is not None,
                f"{name}: image not digest-pinned",
            )
        expected = {"default"}
        if name in {"inventory", "tempo"}:
            expected = {"trace-backend"}
        elif name in {"starter", "studio", "alloy"}:
            expected = {"default", "trace-backend"}
        require(set(service["networks"]) == expected, f"{name}: network scope")
        verify_ports(name, service)
        verify_mounts(name, service, root)
        logging = service.get("logging", {})
        require(logging.get("driver") == "local", f"{name}: logging driver")
        require(
            logging.get("options") == {"max-size": "10m", "max-file": "2"},
            f"{name}: log rotation policy",
        )


def main():
    try:
        verify(json.load(sys.stdin), Path(__file__).resolve().parents[1])
    except (ValueError, TypeError, KeyError, OSError) as exc:
        print(f"[FAIL] Compose safety contract: {exc}", file=sys.stderr)
        return 1
    print("[PASS] Compose safety contract: nine services and fixed local boundaries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
