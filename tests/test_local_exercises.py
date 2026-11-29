"""Check the local exercise limits and refusal paths without touching Docker."""

from copy import deepcopy

import pytest

from scripts import incident_drill, traffic_stream


def lab_container():
    return {
        "Config": {
            "Labels": {
                "com.docker.compose.project.working_dir": str(incident_drill.ROOT),
                "com.docker.compose.service": "starter",
            },
        },
        "HostConfig": {
            "PortBindings": {
                "8000/tcp": [{"HostIp": "127.0.0.1", "HostPort": "18000"}],
            },
        },
        "State": {"Running": True},
    }


def test_container_scope():
    original = lab_container()
    assert incident_drill.validate_container(original)
    other = deepcopy(original)
    other["Config"]["Labels"]["com.docker.compose.service"] = "inventory"
    with pytest.raises(ValueError, match="checkout"):
        incident_drill.validate_container(other)
    other = deepcopy(original)
    other["HostConfig"]["PortBindings"]["8000/tcp"][0]["HostIp"] = "0.0.0.0"
    with pytest.raises(ValueError, match="port"):
        incident_drill.validate_container(other)


def test_endpoint_override_refused(monkeypatch):
    monkeypatch.setenv("DOCKER_HOST", "tcp://example.invalid:2375")
    with pytest.raises(ValueError, match="overrides"):
        incident_drill.engine(False)


def test_failed_outage_restores(monkeypatch):
    calls = []
    monkeypatch.setattr(incident_drill, "container", lambda p: ("a" * 12, True))
    monkeypatch.setattr(incident_drill, "run", lambda args: calls.append(args))

    def fail(stage):
        if stage == "down":
            raise RuntimeError("not observed")

    monkeypatch.setattr(incident_drill, "verify", fail)
    with pytest.raises(RuntimeError, match="not observed"):
        incident_drill.drill("down", ["docker"])
    assert calls == [["docker", "stop", "a" * 12], ["docker", "start", "a" * 12]]


def test_stream_uses_fixed_paths_and_stops_on_unexpected_status(monkeypatch):
    paths = []

    def request(path):
        paths.append(path)
        return 200 if path == "/ready" else 404

    monkeypatch.setattr(traffic_stream, "request", request)
    with pytest.raises(RuntimeError, match="Unexpected HTTP"):
        traffic_stream.stream("mixed", 10)
    assert paths == ["/ready", "/lab/order/healthy"]
    assert set(traffic_stream.PATTERNS["mixed"]) == set(traffic_stream.EXPECTED)
    assert set(traffic_stream.PATTERNS["incident"]) <= set(traffic_stream.EXPECTED)


def test_failed_preflight_does_not_stop_service(monkeypatch):
    calls = []
    monkeypatch.setattr(incident_drill, "container", lambda p: ("a" * 12, True))
    monkeypatch.setattr(incident_drill, "run", lambda args: calls.append(args))

    def fail(stage):
        raise RuntimeError("preflight failed")

    monkeypatch.setattr(incident_drill, "verify", fail)
    with pytest.raises(RuntimeError, match="preflight failed"):
        incident_drill.drill("down", ["docker"])
    assert not calls


@pytest.mark.parametrize("mode", ["mixed", "incident"])
def test_stream_follows_pattern_and_deadline(monkeypatch, mode):
    clock = [0]
    paths = []

    def request(path):
        if path == "/ready":
            return 200
        kind = path.rsplit("/", 1)[1]
        paths.append(kind)
        return traffic_stream.EXPECTED[kind]

    def sleep(seconds):
        clock[0] += seconds

    monkeypatch.setattr(traffic_stream, "request", request)
    monkeypatch.setattr(traffic_stream.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(traffic_stream.time, "sleep", sleep)
    traffic_stream.stream(mode, 10)
    pattern = traffic_stream.PATTERNS[mode]
    assert paths == [pattern[i % len(pattern)] for i in range(10)]
    assert clock[0] == 10
