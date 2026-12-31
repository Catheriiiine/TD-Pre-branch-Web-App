"""Tests for the health check and the shared error format."""

from app.main import app
from fastapi.testclient import TestClient


def test_health_reports_ok():
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "mode": "rules"}


def test_unknown_url_uses_team_error_shape():
    client = TestClient(app)
    response = client.get("/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "http_error"
