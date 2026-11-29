"""Fixed catalog metadata and target handling."""

from app import studio_catalog as catalog


def test_catalog_verifies_real_metadata(monkeypatch):
    def payload(host, port, path):
        assert (host, port) == ("grafana", 3000)
        uid = path.rsplit("/", 1)[1]
        title, panels = catalog.DASHBOARDS[uid]
        return {
            "dashboard": {
                "uid": uid,
                "title": title,
                "panels": [{"title": panel, "targets": [{}]} for panel in panels],
            }
        }

    monkeypatch.setattr(catalog, "read_json", payload)
    assert set(catalog.dashboard_catalog().values()) == {"ready"}


def test_catalog_rejects_changed_or_unavailable_metadata(monkeypatch):
    monkeypatch.setattr(catalog, "read_json", lambda *args: {"dashboard": {}})
    assert set(catalog.dashboard_catalog().values()) == {"unknown"}
    uid = "observability-overview"
    assert not catalog.dashboard_matches(
        {"dashboard": {"uid": uid, "title": "changed", "panels": []}}, uid
    )


def test_target_uses_only_workload(monkeypatch):
    def payload(host, port, path):
        assert (host, port, path) == (
            "prometheus",
            9090,
            "/api/v1/targets?state=active",
        )
        return {
            "status": "success",
            "data": {
                "activeTargets": [
                    {"labels": {"job": "other"}, "health": "down"},
                    {"labels": {"job": "workload"}, "health": "up"},
                ]
            },
        }

    monkeypatch.setattr(catalog, "read_json", payload)
    assert catalog.workload_target() == "up"
