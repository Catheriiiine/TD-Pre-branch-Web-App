"""Tests for the session and chat routes, called the way the frontend will."""

from uuid import uuid4

from app.main import app
from fastapi.testclient import TestClient


def startSession(client: TestClient) -> str:
    """Create a session through the API and return its ID."""
    response = client.post("/api/v1/sessions")
    assert response.status_code == 201
    return response.json()["session_id"]


def test_chat_round_trip():
    client = TestClient(app)
    session_id = startSession(client)
    response = client.post(
        "/api/v1/chat",
        json={
            "session_id": session_id,
            "request_id": str(uuid4()),
            "message": "Can I open a TFSA?",
        },
    )
    assert response.status_code == 200
    assert response.json()["guidance"]["recommended_channel"] == "branch"


def test_empty_message_is_rejected_with_team_error_shape():
    client = TestClient(app)
    session_id = startSession(client)
    response = client.post(
        "/api/v1/chat",
        json={"session_id": session_id, "request_id": str(uuid4()), "message": ""},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert "message" in response.json()["error"]["field_errors"]


def test_unknown_session_returns_404():
    client = TestClient(app)
    response = client.post(
        "/api/v1/chat",
        json={
            "session_id": str(uuid4()),
            "request_id": str(uuid4()),
            "message": "Hello",
        },
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "session_expired"


def test_docs_show_team_error_shape():
    responses = app.openapi()["paths"]["/api/v1/chat"]["post"]["responses"]
    schema = responses["422"]["content"]["application/json"]["schema"]
    assert schema["$ref"].endswith("/ApiError")
