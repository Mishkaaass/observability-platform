"""Validate bounded charts, same-page navigation and failure semantics."""

import pytest
from fastapi.testclient import TestClient

from app import studio, studio_hub
from app import studio_hub_metrics as metrics

client = TestClient(studio.app)


def range_payload(values, name="rate"):
    return {
        "status": "success",
        "data": {
            "resultType": "matrix",
            "result": [{"metric": {"panel": name}, "values": values}],
        },
    }


def test_range_gaps_and_bounds():
    data = metrics.parse_range(range_payload([[0, "2"], [15, "NaN"], [30, "3"]]), 0, 30)
    assert data["series"]["rate"] == [[0, 2.0], [30, 3.0]]
    assert data["series"]["errors"] == []
    svg = metrics.chart_svg(data["series"]["rate"], 0, 30)
    assert "<line" not in svg
    with pytest.raises(ValueError, match="unknown"):
        metrics.parse_range(range_payload([], "<script>"), 0, 30)
    with pytest.raises(ValueError, match="time"):
        metrics.parse_range(range_payload([[16, "1"]]), 0, 30)


def mock_backends(monkeypatch):
    monkeypatch.setattr(
        studio_hub.overview,
        "snapshot",
        lambda: {
            "status": "ok",
            "metrics": {
                "scrape_up": 1,
                "availability": 0.9,
                "budget_remaining_percent": -9900,
                "burn_rate": 100,
            },
            "active_alerts": ["SLOFastBurn"],
        },
    )
    monkeypatch.setattr(
        studio_hub,
        "safe_charts",
        lambda: metrics.parse_range(range_payload([[0, "2"], [15, "3"]]), 0, 15),
    )
    monkeypatch.setattr(studio, "query_loki", lambda view: [])
    monkeypatch.setattr(studio_hub.catalog, "workload_target", lambda: "up")
    monkeypatch.setattr(
        studio_hub.catalog,
        "dashboard_catalog",
        lambda: dict.fromkeys(studio_hub.catalog.DASHBOARDS, "ready"),
    )
    monkeypatch.setattr(studio_hub.learning, "result", lambda m: {"state": "pass"})


def test_hub_workspace(monkeypatch):
    mock_backends(monkeypatch)
    page = client.get("/hub")
    assert page.status_code == 200
    for key in ("metrics", "alerts", "logs", "traces", "learn", "quiz", "tools"):
        assert f"tab={key}" in page.text
    assert "SLOFastBurn" in page.text
    assert "Developed by Moshe Bogo" in page.text
    assert "overview-deck" in page.text
    assert "3.00 req/s" in page.text
    assert "default-src 'none'" in page.headers["Content-Security-Policy"]
    assert "<iframe" not in page.text
    assert "<script" not in page.text
    assert "No matching requests" in client.get("/hub?tab=logs").text
    assert "Correct!" in client.get("/hub?question=1&answer=1").text
    assert "Evidence: PASS" in client.get("/hub?mission=metrics").text
    assert "No data" in client.get("/hub?tab=metrics").text
    assert "Tool reference" in client.get("/hub?tab=tools").text
    assert client.get("/hub.css").headers["content-type"].startswith("text/css")
    assert client.get("/hub?tab=arbitrary").status_code == 422
    assert client.get("/hub?view=arbitrary").status_code == 422
    assert client.get("/hub?trace_id=bad").status_code == 400
    assert client.get("/hub?question=1").status_code == 400
    assert client.get("/hub?question=0&answer=1").status_code == 400
    assert client.get("/hub?q=11").status_code == 400
    assert client.post("/hub").status_code == 405


def test_learning_and_quiz_do_not_query_unrelated_stores(monkeypatch):
    def forbidden():
        raise AssertionError("unexpected backend request")

    monkeypatch.setattr(studio_hub, "safe_charts", forbidden)
    monkeypatch.setattr(studio_hub.overview, "snapshot", forbidden)
    assert "EXERCISE 1 OF 7" in client.get("/hub?tab=learn").text
    assert "Correct!" in client.get("/hub?question=1&answer=1").text


def test_outage_and_unknown_are_not_healthy(monkeypatch):
    mock_backends(monkeypatch)
    monkeypatch.setattr(
        studio_hub.overview,
        "snapshot",
        lambda: {
            "status": "ok",
            "metrics": {
                "scrape_up": 0,
                "availability": None,
                "budget_remaining_percent": None,
            },
            "active_alerts": ["WorkloadDown"],
        },
    )
    page = client.get("/hub")
    assert "Orders API unreachable" in page.text
    assert "WorkloadDown" in page.text
    assert "No data" in page.text


def test_partial_not_healthy(monkeypatch):
    mock_backends(monkeypatch)
    monkeypatch.setattr(studio_hub, "safe_charts", lambda: None)
    page = client.get("/hub")
    assert page.status_code == 503
    assert "Grafana datasource unavailable" in page.text
    assert "Partial evidence" in page.text
    assert client.get("/api/hub/charts").status_code == 503


def test_below_target_with_no_active_alerts(monkeypatch):
    mock_backends(monkeypatch)
    monkeypatch.setattr(
        studio_hub.overview,
        "snapshot",
        lambda: {
            "status": "ok",
            "metrics": {
                "scrape_up": 1,
                "availability": 0.6666666667,
                "budget_remaining_percent": -33233.333333,
            },
            "active_alerts": [],
        },
    )
    page = client.get("/hub")
    assert page.status_code == 200
    assert "success below target" in page.text
    assert "No alert is firing now" in page.text
    assert "Inspect failed requests" in page.text
    assert "Exceeded" in page.text
    assert "333.3× allowed error rate" in page.text
    assert "5-minute error budget" in page.text
    assert "Changing scenario does not erase failures" in page.text
    assert "-33,233.33%" not in page.text


def test_historical_samples_are_not_current_values(monkeypatch):
    mock_backends(monkeypatch)
    monkeypatch.setattr(
        studio_hub,
        "safe_charts",
        lambda: metrics.parse_range(range_payload([[0, "2"]]), 0, 15),
    )
    page = client.get("/hub")
    assert "No data now" in page.text
    assert "Last sample: 2.00 req/s at 00:00:00 UTC" in page.text
    assert "No samples in this window" in page.text


def test_first_exercise_generates_traffic(monkeypatch):
    mock_backends(monkeypatch)
    page = client.get("/hub?tab=learn&lesson=metrics")
    assert "generate_traffic.py healthy --count 12" in page.text
    assert "not request success" in page.text


def test_live_refresh_is_opt_in_and_limited_to_telemetry(monkeypatch):
    mock_backends(monkeypatch)
    assert 'src="/hub-live.js"' not in client.get("/hub").text
    page = client.get("/hub?tab=logs&view=slow&live=1")
    assert 'src="/hub-live.js"' in page.text
    assert "view=slow" in page.text
    assert "Pause live" in page.text
    assert 'src="/hub-live.js"' not in client.get("/hub?tab=learn&live=1").text
    assert client.get("/hub?live=bad").status_code == 422


def test_tool_specific_workspaces(monkeypatch):
    mock_backends(monkeypatch)
    monkeypatch.setattr(studio_hub, "direct_charts", studio_hub.safe_charts)
    assert "traffic_stream.py mixed" in client.get("/hub?tab=traffic").text
    assert "Prometheus API" in client.get("/hub?tab=prometheus").text
    assert "Open RED dashboard" in client.get("/hub?tab=grafana").text
    assert "Loki query explorer" in client.get("/hub?tab=logs").text
    assert "Open Alertmanager" in client.get("/hub?tab=alerts").text
    assert "incident_drill.py down" in client.get("/hub?lesson=outage").text


def test_live_preference_survives_navigation(monkeypatch):
    mock_backends(monkeypatch)
    page = client.get("/hub?live=1")
    assert "tab=metrics&amp;live=1" in page.text
    assert "tab=logs&amp;live=1" in page.text
    assert 'src="/hub-live.js"' in page.text
    assert "script-src 'self'" in page.headers["Content-Security-Policy"]
    assert "connect-src 'self'" in page.headers["Content-Security-Policy"]
    lesson = client.get("/hub?tab=learn&live=1")
    assert 'src="/hub-live.js"' not in lesson.text
    assert "tab=overview&amp;live=1" in lesson.text


def test_traffic_requires_same_origin_token_and_valid_scenario(monkeypatch):
    from app import studio_traffic

    calls = []
    monkeypatch.setattr(
        studio_traffic.session,
        "start",
        lambda mode, seconds: calls.append((mode, seconds)) or True,
    )
    fields = {"token": studio_traffic.TOKEN, "mode": "healthy", "seconds": "60"}
    origin = {"Origin": "http://testserver"}
    assert client.post("/hub/traffic", data=fields).status_code == 403
    assert (
        client.post(
            "/hub/traffic", data=fields, headers={"Origin": "http://evil.invalid"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/hub/traffic", data={**fields, "token": "wrong"}, headers=origin
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/hub/traffic", data={**fields, "mode": "arbitrary"}, headers=origin
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/hub/traffic", data={**fields, "seconds": "99999"}, headers=origin
        ).status_code
        == 400
    )
    assert not calls
    response = client.post(
        "/hub/traffic", data=fields, headers=origin, follow_redirects=False
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/hub?tab=overview&live=1"
    assert calls == [("healthy", 60)]
    assert "token" not in client.get("/api/hub/traffic").json()
    response = client.post(
        "/hub/traffic",
        data={**fields, "mode": "incident"},
        headers={**origin, "Accept": "application/json"},
    )
    assert response.status_code == 200
    assert calls[-1] == ("incident", 60)
    assert "token" not in response.json()


def test_traffic_rejects_cross_site_and_oversize_form():
    from app import studio_traffic

    fields = {"token": studio_traffic.TOKEN, "mode": "healthy", "seconds": "60"}
    response = client.post(
        "/hub/traffic",
        data=fields,
        headers={"Origin": "http://testserver", "Sec-Fetch-Site": "cross-site"},
    )
    assert response.status_code == 403
    response = client.post(
        "/hub/traffic",
        data={**fields, "token": "a" * 600},
        headers={"Origin": "http://testserver"},
    )
    assert response.status_code == 413
    assert client.get("/hub/traffic").status_code == 405


def test_grafana_is_catalog_not_duplicate_metrics(monkeypatch):
    mock_backends(monkeypatch)

    def forbidden():
        raise AssertionError("catalog must not query metric ranges")

    monkeypatch.setattr(studio_hub, "safe_charts", forbidden)
    page = client.get("/hub?tab=grafana")
    assert page.status_code == 200
    assert page.text.count("Provisioned") == 2
    assert "Expected panels" in page.text
    assert 'class="spark"' not in page.text
    assert "Open SLO dashboard" in page.text


def test_grafana_unavailable_is_not_provisioned(monkeypatch):
    monkeypatch.setattr(
        studio_hub.catalog,
        "dashboard_catalog",
        lambda: dict.fromkeys(studio_hub.catalog.DASHBOARDS, "unknown"),
    )
    page = client.get("/hub?tab=grafana")
    assert page.status_code == 503
    assert "Unavailable" in page.text
    assert "Provisioned" not in page.text


def test_traces_accept_normal_orders(monkeypatch):
    mock_backends(monkeypatch)
    trace_id = "a" * 32
    event = {
        "timestamp": "2026-11-29T00:00:00+00:00",
        "event": "workload_request",
        "route": "/lab/order",
        "status": 200,
        "duration_ms": 20,
        "trace_id": trace_id,
    }
    monkeypatch.setattr(studio, "query_loki", lambda view: [event])
    page = client.get("/hub?tab=traces")
    assert "Recent traced orders" in page.text
    assert trace_id in page.text
    assert "All orders" in page.text
