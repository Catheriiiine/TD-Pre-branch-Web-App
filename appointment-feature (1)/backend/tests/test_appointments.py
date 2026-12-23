"""Tests for the mock appointment feature. Run from backend/:  python -m pytest"""

from datetime import date, datetime, timezone
from uuid import uuid4

import pytest
from app.api.errors import DomainError, install_error_handlers
from app.api.routes import appointments as appointment_routes
from app.repositories.memory_store import MemoryStore
from app.schemas.appointments import BookingRequest
from app.services.appointments import (
    AppointmentService,
    loadBranches,
    loadChecklists,
    loadRules,
    loadTitles,
)
from fastapi import FastAPI
from fastapi.testclient import TestClient

# Pretend "now" is Friday 2026-12-11, 12:00 Toronto time (17:00 UTC).
NOW = datetime(2026, 12, 11, 17, 0, tzinfo=timezone.utc)
MONDAY = date(2026, 12, 14)
SATURDAY = date(2026, 12, 12)


@pytest.fixture
def store():
    """Fresh in-memory store with a fixed clock."""
    return MemoryStore(ttl_minutes=60, clock=lambda: NOW)


@pytest.fixture
def service(store):
    """Appointment service using the real data files."""
    return AppointmentService(
        store, loadBranches(), loadRules(), loadChecklists(), loadTitles()
    )


def makeRequest(
    session_id, slot_id="harbour:2026-12-14T09:00", purpose="open_tfsa", request_id=None
):
    """Build a BookingRequest with sensible defaults."""
    return BookingRequest(
        session_id=session_id,
        request_id=request_id or uuid4(),
        branch_id=slot_id.split(":")[0],
        slot_id=slot_id,
        purpose=purpose,
    )


# ---------- availability ----------


def test_weekday_has_slots(service):
    slots = service.availability("harbour", MONDAY).slots
    assert [s.id for s in slots][:2] == [
        "harbour:2026-12-14T09:00",
        "harbour:2026-12-14T09:30",
    ]
    assert len(slots) == 14  # 9:00 .. 15:30, 30 minutes each


def test_weekend_has_no_slots(service):
    assert service.availability("harbour", SATURDAY).slots == []


def test_today_past_and_far_future_have_no_slots(service):
    assert service.availability("harbour", date(2026, 12, 11)).slots == []  # today
    assert service.availability("harbour", date(2026, 12, 1)).slots == []  # past
    assert (
        service.availability("harbour", date(2027, 1, 30)).slots == []
    )  # beyond 14 days


def test_unknown_branch(service):
    with pytest.raises(DomainError) as error:
        service.availability("nowhere", MONDAY)
    assert error.value.code == "branch_not_found"


# ---------- booking ----------


def test_booking_returns_event_and_one_chat_message(service, store):
    session = store.create_session()
    response = service.book(makeRequest(session.session_id))
    assert response.event.type == "appointment.confirmed"
    assert response.event.booking_id == response.booking.id
    assert len(response.chat_turn.messages) == 1
    assert "Harbour Centre" in response.chat_turn.messages[0].content
    assert "No real appointment" in response.chat_turn.messages[0].content


def test_booked_slot_disappears_from_availability(service, store):
    service.book(makeRequest(store.create_session().session_id))
    ids = [s.id for s in service.availability("harbour", MONDAY).slots]
    assert "harbour:2026-12-14T09:00" not in ids


def test_same_request_id_twice_gives_one_booking(service, store):
    session = store.create_session()
    request = makeRequest(session.session_id)
    first = service.book(request)
    second = service.book(request)  # double-click / retry
    assert first.booking.id == second.booking.id
    assert len(store.bookings) == 1
    assert len(store.get_session(session.session_id).events) == 1


def test_second_booking_in_same_session_is_blocked(service, store):
    session = store.create_session()
    service.book(makeRequest(session.session_id))
    with pytest.raises(DomainError) as error:
        service.book(
            makeRequest(session.session_id, slot_id="harbour:2026-12-14T10:00")
        )
    assert error.value.code == "already_booked"


def test_taken_slot_is_blocked_for_another_session(service, store):
    service.book(makeRequest(store.create_session().session_id))
    with pytest.raises(DomainError) as error:
        service.book(makeRequest(store.create_session().session_id))
    assert error.value.code == "slot_taken"


@pytest.mark.parametrize(
    "slot_id",
    [
        "harbour:2026-12-12T09:00",
        "harbour:2026-12-14T09:15",
        "harbour:garbage",
        "maple:2026-12-14T09:00",
    ],
)
def test_invalid_slots_are_rejected(service, store, slot_id):
    request = makeRequest(store.create_session().session_id, slot_id=slot_id)
    request = request.model_copy(update={"branch_id": "harbour"})
    with pytest.raises(DomainError) as error:
        service.book(request)
    assert error.value.code == "invalid_slot"


def test_purpose_not_offered_at_branch(store):
    branches = [
        b.model_copy(update={"supported_purposes": ["open_tfsa"]})
        for b in loadBranches()
    ]
    restricted = AppointmentService(store, branches, loadRules())
    with pytest.raises(DomainError) as error:
        restricted.book(
            makeRequest(store.create_session().session_id, purpose="replace_debit")
        )
    assert error.value.code == "purpose_not_supported"


# ---------- HTTP routes ----------


@pytest.fixture
def client(store, service):
    """Tiny FastAPI app with only the appointment routes."""
    app = FastAPI()
    install_error_handlers(app)
    app.state.appointments = service
    app.include_router(appointment_routes.router)
    return TestClient(app)


def test_http_happy_path(client, store):
    assert len(client.get("/api/v1/branches").json()) == 3
    slots = client.get(
        "/api/v1/branches/harbour/availability", params={"date": "2026-12-14"}
    ).json()["slots"]
    body = {
        "session_id": store.create_session().session_id,
        "request_id": str(uuid4()),
        "branch_id": "harbour",
        "slot_id": slots[0]["id"],
        "purpose": "open_tfsa",
    }
    response = client.post("/api/v1/appointments", json=body)
    assert response.status_code == 200
    assert response.json()["event"]["type"] == "appointment.confirmed"


def test_http_error_shape(client):
    response = client.get(
        "/api/v1/branches/nowhere/availability", params={"date": "2026-12-14"}
    )
    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "branch_not_found",
            "message": "That branch is not part of the demo.",
            "field_errors": None,
        }
    }
