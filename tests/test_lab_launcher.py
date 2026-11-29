"""Fail closed before Compose mutations and never delete volumes."""

import pytest

from scripts import lab


def container(service="studio", checkout=None):
    return {
        "Config": {
            "Labels": {
                "com.docker.compose.project": "obs",
                "com.docker.compose.service": service,
                "com.docker.compose.project.working_dir": str(checkout or lab.ROOT),
            },
        },
        "State": {"Running": True},
    }


def test_scope_refuses_other_checkout_and_unknown_service():
    assert lab.check_scope([container()], "obs") == {"studio"}
    with pytest.raises(ValueError, match="shared"):
        lab.check_scope([container(checkout=lab.ROOT / "other")], "obs")
    with pytest.raises(ValueError, match="shared"):
        lab.check_scope([container(service="foreign")], "obs")


def test_failed_preflight_never_mutates(monkeypatch):
    calls = []

    def fail(prefix):
        raise ValueError("unsafe configuration")

    monkeypatch.setattr(lab, "preflight", fail)
    monkeypatch.setattr(lab, "run", lambda *args, **kwargs: calls.append(args))
    with pytest.raises(ValueError, match="unsafe"):
        lab.execute("start", ["docker"])
    assert not calls


def test_stop_only_uses_stop(monkeypatch):
    calls = []
    monkeypatch.setattr(
        lab,
        "preflight",
        lambda prefix: (["docker", "compose", "-p", "obs"], "obs", [container()]),
    )
    monkeypatch.setattr(lab, "run", lambda args, **kwargs: calls.append(args))
    lab.execute("stop", ["docker"])
    assert calls == [["docker", "compose", "-p", "obs", "stop"]]


def test_check_requires_all_services():
    with pytest.raises(ValueError, match="nine"):
        lab.check_running([container()], "obs")


def test_existing_resource_must_belong_to_project(monkeypatch):
    config = {
        "volumes": {"data": {"name": "obs_data"}},
        "networks": {},
    }

    def fake_run(args, capture=False):
        if args[1:3] == ["volume", "ls"]:
            return "obs_data"
        if args[1:3] == ["volume", "inspect"]:
            return '[{"Labels": {"com.docker.compose.project": "other"}}]'
        return ""

    monkeypatch.setattr(lab, "run", fake_run)
    with pytest.raises(ValueError, match="not owned"):
        lab.check_resources(["docker"], config, "obs")


def test_low_resource_update_does_not_build(monkeypatch):
    calls = []
    monkeypatch.setattr(
        lab,
        "preflight",
        lambda prefix: (["docker", "compose"], "obs", []),
    )
    monkeypatch.setattr(lab, "check_running", lambda *args: None)

    def low(*args, **kwargs):
        raise ValueError("low resources")

    monkeypatch.setattr(lab, "resources", low)
    monkeypatch.setattr(lab, "run", lambda *args, **kwargs: calls.append(args))
    with pytest.raises(ValueError, match="low resources"):
        lab.execute("update", ["docker"])
    assert not calls
