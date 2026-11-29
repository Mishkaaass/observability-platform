"""Real Chromium navigation through the Studio teaching pages on loopback."""

import base64
import os
import socket
import threading
import time

import pytest
import uvicorn

from app import studio, studio_hub, studio_traffic
from app.studio import app

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_BROWSER_SECURITY") != "1", reason="explicit Chromium test job"
)


def test_learning_navigation(monkeypatch, capsys):
    from playwright.sync_api import expect, sync_playwright

    monkeypatch.setattr(
        studio_hub.overview,
        "snapshot",
        lambda: {"status": "ok", "metrics": None, "active_alerts": []},
    )
    monkeypatch.setattr(
        studio_hub,
        "safe_charts",
        lambda: {
            "start": 0,
            "end": 900,
            "series": dict.fromkeys(studio_hub.charts.KEYS, []),
        },
    )
    monkeypatch.setattr(studio_hub, "direct_charts", studio_hub.safe_charts)
    monkeypatch.setattr(studio_hub.catalog, "workload_target", lambda: "up")
    monkeypatch.setattr(
        studio_hub.catalog,
        "dashboard_catalog",
        lambda: dict.fromkeys(studio_hub.catalog.DASHBOARDS, "ready"),
    )
    monkeypatch.setattr(studio, "query_loki", lambda view: [])
    calls = []
    session_data = studio_traffic.TrafficSession.initial()
    session_data["remaining_seconds"] = 0

    def start(mode, seconds):
        calls.append((mode, seconds))
        session_data.update(studio_traffic.TrafficSession.initial())
        session_data.update(state="running", profile=mode, remaining_seconds=seconds)
        return True

    monkeypatch.setattr(studio_traffic.session, "start", start)
    monkeypatch.setattr(studio_traffic.session, "snapshot", lambda: session_data.copy())
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(128)
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [listener]}, daemon=True
        )
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                try:
                    page = browser.new_page()
                    response = page.goto(f"http://127.0.0.1:{port}/learn")
                    assert response is not None and response.status == 200
                    expect(page.get_by_role("heading", level=1)).to_contain_text(
                        "Engineering Lab"
                    )
                    expect(page.get_by_text("Check real evidence")).to_have_count(7)
                    expect(page.locator("section.question")).to_have_count(10)
                    page.get_by_role(
                        "link", name="Time series of measurements", exact=True
                    ).click()
                    expect(page.get_by_role("heading", name="Correct!")).to_be_visible()
                    page.get_by_role("link", name="Return to all questions").click()
                    page.get_by_role("link", name="Full request bodies").click()
                    expect(
                        page.get_by_role("heading", name="Not quite")
                    ).to_be_visible()
                    assert page.context.cookies() == []
                    csp = response.headers["content-security-policy"]
                    assert "default-src 'none'" in csp
                    hub_url = f"http://127.0.0.1:{port}/hub"
                    response = page.goto(hub_url)
                    assert response is not None and response.status == 200
                    nav = page.get_by_role("navigation", name="Workspace")
                    expect(nav.get_by_role("link", name="Overview")).to_have_attribute(
                        "aria-current", "page"
                    )
                    expect(
                        page.get_by_role("heading", name="Request performance")
                    ).to_be_visible()
                    expect(
                        page.get_by_role("link", name="Start guided lab")
                    ).to_be_visible()
                    page.get_by_role("button", name="Normal", exact=True).click()
                    assert calls == [("healthy", 300)]
                    expect(page.get_by_role("link", name="Pause live")).to_be_visible()
                    page.evaluate("window.liveTestMarker = 42")
                    session_data.update(responses=7, success=7)
                    expect(page.locator(".session-counts > div").first).to_contain_text(
                        "7", timeout=4000
                    )
                    assert page.evaluate("window.liveTestMarker") == 42
                    page.get_by_role("button", name="Incident", exact=True).click()
                    expect(page.locator('[data-traffic="profile"]')).to_have_text(
                        "Incident", timeout=4000
                    )
                    session_data.update(responses=4, success=2, server_errors=2)
                    expect(page.locator('[data-traffic="ratio"]')).to_have_text(
                        "50.0%", timeout=4000
                    )
                    page.get_by_role("button", name="Normal", exact=True).click()
                    expect(page.locator('[data-traffic="profile"]')).to_have_text(
                        "Normal", timeout=4000
                    )
                    session_data.update(responses=4, success=4)
                    expect(page.locator('[data-traffic="ratio"]')).to_have_text(
                        "100.0%", timeout=4000
                    )
                    assert calls == [
                        ("healthy", 300),
                        ("incident", 300),
                        ("healthy", 300),
                    ]
                    assert page.evaluate("window.liveTestMarker") == 42
                    nav.get_by_role("link", name="Traffic lab").click()
                    expect(page.get_by_role("link", name="Pause live")).to_be_visible()
                    page.get_by_role("link", name="Pause live").click()
                    expect(
                        page.get_by_text("Normal service", exact=True)
                    ).to_be_visible()
                    nav.get_by_role("link", name="Prometheus", exact=True).click()
                    expect(
                        page.get_by_role("heading", name="Explore actual PromQL")
                    ).to_be_visible()
                    page.get_by_role("link", name="Enable live").click()
                    expect(page.locator('script[src="/hub-live.js"]')).to_have_count(1)
                    page.get_by_role("link", name="Pause live").click()
                    expect(page.locator('script[src="/hub-live.js"]')).to_have_count(0)
                    nav.get_by_role("link", name="Grafana dashboards").click()
                    expect(
                        page.get_by_role("link", name="Open RED dashboard")
                    ).to_be_visible()
                    expect(page.locator(".dashboard-catalog")).to_have_count(2)
                    expect(page.locator(".spark")).to_have_count(0)
                    nav.get_by_role("link", name="Metrics & SLO").click()
                    expect(
                        page.get_by_role("heading", name="Reliability and error budget")
                    ).to_be_visible()
                    nav.get_by_role("link", name="Request logs").click()
                    expect(
                        page.get_by_text("No matching requests", exact=False)
                    ).to_be_visible()
                    nav.get_by_role("link", name="Request traces").click()
                    expect(
                        page.get_by_role("heading", name="Request timeline")
                    ).to_be_visible()
                    nav.get_by_role("link", name="Guided lab").click()
                    expect(
                        page.get_by_text("EXERCISE 1 OF 7", exact=False)
                    ).to_be_visible()
                    page.get_by_role("link", name="Next exercise").click()
                    expect(
                        page.get_by_text("EXERCISE 2 OF 7", exact=False)
                    ).to_be_visible()
                    nav.get_by_role("link", name="Knowledge check").click()
                    page.get_by_role(
                        "link", name="Time series of measurements", exact=False
                    ).click()
                    expect(page.get_by_role("heading", name="Correct!")).to_be_visible()
                    assert page.url.startswith(hub_url + "?")
                    assert page.locator("iframe").count() == 0
                    for width in (1440, 1024, 768, 390):
                        page.set_viewport_size({"width": width, "height": 900})
                        for tab, _, _ in studio_hub.ui.NAV:
                            response = page.goto(hub_url + "?tab=" + tab)
                            assert response is not None and response.status == 200
                            assert page.evaluate(
                                "document.documentElement.scrollWidth <= innerWidth"
                            ), tab
                            assert page.locator(".sidebar").is_visible()
                            expect(
                                page.get_by_text("Developed by Moshe Bogo", exact=True)
                            ).to_be_visible()
                        page.goto(hub_url)
                        assert page.locator(".stat").count() == 4
                    # Capture the actual UI with explicitly synthetic fixture data.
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
                    series = {
                        key: [[5 * i, base + (i % 7) * step] for i in range(61)]
                        for key, base, step in (
                            ("rate", 0.4, 0.1),
                            ("errors", 8, 2),
                            ("latency", 100, 40),
                            ("availability", 90, 0.5),
                            ("budget", -9900, 100),
                            ("burn", 100, 3),
                        )
                    }
                    monkeypatch.setattr(
                        studio_hub,
                        "safe_charts",
                        lambda: {"start": 0, "end": 300, "series": series},
                    )
                    session_data.update(
                        state="running",
                        profile="mixed",
                        responses=120,
                        success=108,
                        server_errors=12,
                        last_status=200,
                        last_duration_ms=25,
                        remaining_seconds=240,
                    )
                    page.set_viewport_size({"width": 1440, "height": 900})
                    page.goto(hub_url)
                    assert page.locator(".spark").count() == 3
                    assert page.locator(".overview-deck .panel").count() == 2
                    if os.getenv("CAPTURE_PREVIEW") == "1":
                        page.screenshot(
                            path="docs/assets/control-center-light.jpg",
                            type="jpeg",
                            quality=76,
                            full_page=True,
                        )
                    raw = page.screenshot(type="jpeg", quality=78, full_page=True)
                    encoded = base64.b64encode(raw).decode("ascii")
                    with capsys.disabled():
                        for index in range(0, len(encoded), 3000):
                            chunk = encoded[index : index + 3000]
                            print(f"LIGHT_PREVIEW_{index:06d}:{chunk}")
                finally:
                    browser.close()
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            assert not thread.is_alive()
