"""Learning pages do not execute commands or manufacture live evidence."""

from fastapi.testclient import TestClient

from app import studio_learning
from app.studio import app

client = TestClient(app)


def test_quiz_feedback_and_bounds():
    page = client.get("/learn")
    assert page.status_code == 200
    assert "Knowledge check" in page.text
    assert "incident_drill.py down" in page.text
    assert "incident_drill.py recover" in page.text
    assert "--linux-sudo" in page.text
    assert "Correct!" in client.get("/learn/quiz/1/1").text
    assert "Not quite" in client.get("/learn/quiz/1/2").text
    assert client.get("/learn/quiz/0/1").status_code == 404
    assert client.get("/learn/quiz/1/4").status_code == 404
    assert client.get("/api/learn/check/arbitrary").status_code == 422
    assert client.post("/api/learn/check/metrics").status_code == 405
    assert "default-src 'none'" in page.headers["Content-Security-Policy"]


def test_live_check_never_fabricates_success(monkeypatch):
    monkeypatch.setattr(
        studio_learning,
        "snapshot",
        lambda: {"metrics": None, "active_alerts": None},
    )
    response = client.get("/api/learn/check/metrics")
    assert response.status_code == 503
    assert response.json()["state"] == "unknown"

    def snapshot():
        return {
            "metrics": {"scrape_up": 0, "budget_remaining_percent": None},
            "active_alerts": ["WorkloadDown"],
        }

    monkeypatch.setattr(studio_learning, "snapshot", snapshot)
    assert client.get("/api/learn/check/outage").json()["state"] == "pass"
    assert client.get("/api/learn/check/recovery").json()["state"] == "pending"
    assert client.get("/api/learn/check/budget").json()["state"] == "pending"
