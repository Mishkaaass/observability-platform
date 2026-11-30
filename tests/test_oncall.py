"""Fail-closed state transitions, synthetic isolation and control boundaries."""

import time

from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

from app import main, studio
from app import studio_oncall as oc


def test_canary_not_in_customer_counters():
    before = REGISTRY.get_sample_value(
        "obs_http_requests_total", {"route": "/lab/order", "status": "2xx"}
    )
    main.record_workload("/lab/canary", 200, time.perf_counter() - 0.35, "a" * 32)
    assert REGISTRY.get_sample_value("obs_canary_last_duration_seconds") >= 0.35
    assert REGISTRY.get_sample_value("obs_canary_last_status_code") == 200
    assert (
        REGISTRY.get_sample_value(
            "obs_http_requests_total", {"route": "/lab/order", "status": "2xx"}
        )
        == before
    )
    assert (
        REGISTRY.get_sample_value(
            "obs_http_requests_total", {"route": "/lab/canary", "status": "2xx"}
        )
        is None
    )


def test_control_rejects_unauthorized_and_wrong_phase(monkeypatch):
    drill = oc.Drill()
    monkeypatch.setattr(oc, "drill", drill)
    client = TestClient(studio.app)
    form = {"token": oc.TOKEN, "action": "rollback"}
    headers = {"Origin": "http://testserver"}
    assert client.post("/hub/oncall", data=form).status_code == 403
    assert client.post("/hub/oncall", data=form, headers=headers).status_code == 409
    assert (
        client.post(
            "/hub/oncall", data={**form, "token": "wrong"}, headers=headers
        ).status_code
        == 403
    )
    assert client.get("/hub/oncall").status_code == 405
    assert "token" not in client.get("/api/hub/oncall").json()
    page = client.get("/hub?tab=oncall")
    assert page.status_code == 200
    assert "Start drill" in page.text
    assert "On-call incident lab" in page.text


def test_diagnosis_repair_and_fresh_verification(monkeypatch):
    drill = oc.Drill()
    now = time.time()
    drill.data = {
        "phase": "observing",
        "started": now - 10,
        "fault_at": now - 5,
        "healthy": 0,
        "probes": 0,
        "evidence": None,
    }
    sample = {"trace_id": "a" * 32, "ms": 350, "stamp": now}
    drill.update("observing", sample, None)
    assert drill.data["phase"] == "observing"
    drill.update("observing", sample, {"stamp": now, "ms": 350, "alert": True})
    assert drill.data["phase"] == "investigate"
    assert not drill.act("inventory")
    monkeypatch.setattr(oc, "collect", lambda *_: {"trace_id": "a" * 32})
    assert drill.act("collect")
    assert drill.act("orders")
    assert drill.data["phase"] == "investigate"
    assert drill.act("inventory")
    assert drill.data["phase"] == "diagnosed"
    assert drill.act("silence")
    assert drill.data["phase"] == "diagnosed"
    assert drill.act("rollback")
    assert drill.data["phase"] == "recovering"
    assert drill.act("verify")
    assert drill.data["phase"] == "recovering"
    good = {"trace_id": "b" * 32, "ms": 50, "stamp": time.time()}
    for _ in range(3):
        drill.update("recovering", good, None)
    assert not drill.data["recovery_ready"]
    drill.update("recovering", good, {"stamp": now - 10, "ms": 50, "alert": False})
    assert not drill.data["recovery_ready"]
    drill.update(
        "recovering", good, {"stamp": time.time(), "ms": 50, "alert": True}
    )
    assert not drill.data["recovery_ready"]
    drill.update(
        "recovering", good, {"stamp": time.time(), "ms": 50, "alert": False}
    )
    assert drill.data["recovery_ready"]
    assert drill.act("verify")
    assert drill.data["phase"] == "resolved"
