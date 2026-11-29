"""Real Chromium navigation through the Studio teaching pages on loopback."""

import os
import socket
import threading
import time

import pytest
import uvicorn

from app import studio, studio_hub
from app.studio import app

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_BROWSER_SECURITY") != "1", reason="explicit Chromium test job"
)


def test_learning_navigation(monkeypatch):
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
    monkeypatch.setattr(studio, "query_loki", lambda view: [])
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
                    for width in (1440, 390):
                        page.set_viewport_size({"width": width, "height": 900})
                        page.goto(hub_url)
                        assert page.evaluate(
                            "document.documentElement.scrollWidth <= innerWidth"
                        )
                        assert page.locator(".sidebar").is_visible()
                        assert page.locator(".stat").count() == 4
                finally:
                    browser.close()
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            assert not thread.is_alive()
