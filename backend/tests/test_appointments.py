"""Tests for the mock appointment feature. Run from backend/:  python -m pytest"""

from datetime import date, datetime, timezone
from uuid import uuid4

import pytest
from app.api.errors import DomainError, install_error_handlers
from app.api.routes import appointments as appointment_routes
from app.repositories.booking_db import BookingDatabase
from app.repositories.memory_store import MemoryStore
from app.schemas.appointments import BookingRequest, CancelRequest, RescheduleRequest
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
    assert len(service.db.forSession(session.session_id)) == 1
    assert len(store.get_session(session.session_id).events) == 1


def test_one_session_can_book_several_appointments(service, store):
    session = store.create_session()
    first = service.book(makeRequest(session.session_id))
    second = service.book(
        makeRequest(session.session_id, slot_id="harbour:2026-12-14T10:00")
    )
    assert first.booking.id != second.booking.id
    listed = [b.id for b in service.listBookings(session.session_id)]
    assert listed == [first.booking.id, second.booking.id]


def cancelRequest(session_id, request_id=None):
    """Build a CancelRequest with a fresh request_id unless one is given."""
    return CancelRequest(session_id=session_id, request_id=request_id or uuid4())


def test_cancel_frees_the_slot_and_tells_the_chat(service, store):
    session = store.create_session()
    booked = service.book(makeRequest(session.session_id))
    response = service.cancel(booked.booking.id, cancelRequest(session.session_id))
    assert response.booking.status == "simulated_cancelled"
    assert response.event.type == "appointment.cancelled"
    assert "cancelled" in response.chat_turn.messages[0].content
    ids = [s.id for s in service.availability("harbour", MONDAY).slots]
    assert "harbour:2026-12-14T09:00" in ids  # open again
    service.book(
        makeRequest(store.create_session().session_id)
    )  # someone else can take it


def test_cancel_double_click_cancels_once(service, store):
    session = store.create_session()
    booked = service.book(makeRequest(session.session_id))
    request = cancelRequest(session.session_id)
    first = service.cancel(booked.booking.id, request)
    second = service.cancel(booked.booking.id, request)
    assert first.event.id == second.event.id
    assert (
        len(store.get_session(session.session_id).events) == 2
    )  # 1 confirmed + 1 cancelled


def test_cancelling_twice_with_new_request_is_rejected(service, store):
    session = store.create_session()
    booked = service.book(makeRequest(session.session_id))
    service.cancel(booked.booking.id, cancelRequest(session.session_id))
    with pytest.raises(DomainError) as error:
        service.cancel(booked.booking.id, cancelRequest(session.session_id))
    assert error.value.code == "already_cancelled"


def test_cannot_cancel_someone_elses_booking(service, store):
    booked = service.book(makeRequest(store.create_session().session_id))
    stranger = store.create_session()
    with pytest.raises(DomainError) as error:
        service.cancel(booked.booking.id, cancelRequest(stranger.session_id))
    assert error.value.code == "booking_not_found"


def test_cancel_unknown_booking(service, store):
    session = store.create_session()
    with pytest.raises(DomainError) as error:
        service.cancel("nope", cancelRequest(session.session_id))
    assert error.value.code == "booking_not_found"


def test_chat_context_falls_back_to_remaining_booking(service, store):
    session = store.create_session()
    first = service.book(makeRequest(session.session_id))
    second = service.book(
        makeRequest(session.session_id, slot_id="harbour:2026-12-14T10:00")
    )
    service.cancel(second.booking.id, cancelRequest(session.session_id))
    assert store.get_session(session.session_id).context.booking.id == first.booking.id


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


def test_http_list_and_cancel(client, store):
    session_id = store.create_session().session_id
    body = {
        "session_id": session_id,
        "request_id": str(uuid4()),
        "branch_id": "harbour",
        "slot_id": "harbour:2026-12-14T09:00",
        "purpose": "open_tfsa",
    }
    booking_id = client.post("/api/v1/appointments", json=body).json()["booking"]["id"]
    listed = client.get(f"/api/v1/sessions/{session_id}/appointments").json()
    assert [b["id"] for b in listed] == [booking_id]
    cancel = {"session_id": session_id, "request_id": str(uuid4())}
    response = client.post(f"/api/v1/appointments/{booking_id}/cancel", json=cancel)
    assert response.status_code == 200
    assert response.json()["booking"]["status"] == "simulated_cancelled"


# ---------- changing an appointment ----------


def rescheduleRequest(session_id, slot_id, purpose="open_tfsa", request_id=None):
    """Build a RescheduleRequest to move a booking to slot_id."""
    return RescheduleRequest(
        session_id=session_id,
        request_id=request_id or uuid4(),
        branch_id=slot_id.split(":")[0],
        slot_id=slot_id,
        purpose=purpose,
    )


def test_change_moves_booking_and_frees_old_time(service, store):
    session = store.create_session()
    booked = service.book(makeRequest(session.session_id))
    moved = service.reschedule(
        booked.booking.id,
        rescheduleRequest(session.session_id, "maple:2026-12-15T13:00"),
    )
    assert moved.booking.id == booked.booking.id  # same appointment, new time
    assert moved.booking.branch_id == "maple"
    assert moved.event.type == "appointment.rescheduled"
    assert "changed to Maple Square" in moved.chat_turn.messages[0].content
    old = [s.id for s in service.availability("harbour", MONDAY).slots]
    new = [s.id for s in service.availability("maple", date(2026, 12, 15)).slots]
    assert "harbour:2026-12-14T09:00" in old  # old time open again
    assert "maple:2026-12-15T13:00" not in new  # new time now taken


def test_change_to_taken_time_is_refused(service, store):
    other = store.create_session()
    service.book(makeRequest(other.session_id, slot_id="harbour:2026-12-14T10:00"))
    session = store.create_session()
    booked = service.book(makeRequest(session.session_id))
    with pytest.raises(DomainError) as error:
        service.reschedule(
            booked.booking.id,
            rescheduleRequest(session.session_id, "harbour:2026-12-14T10:00"),
        )
    assert error.value.code == "slot_taken"


def test_change_double_click_changes_once(service, store):
    session = store.create_session()
    booked = service.book(makeRequest(session.session_id))
    request = rescheduleRequest(session.session_id, "harbour:2026-12-14T11:00")
    first = service.reschedule(booked.booking.id, request)
    second = service.reschedule(booked.booking.id, request)
    assert first.event.id == second.event.id


def test_cannot_change_cancelled_or_someone_elses_booking(service, store):
    session = store.create_session()
    booked = service.book(makeRequest(session.session_id))
    stranger = store.create_session()
    with pytest.raises(DomainError) as error:
        service.reschedule(
            booked.booking.id,
            rescheduleRequest(stranger.session_id, "harbour:2026-12-14T11:00"),
        )
    assert error.value.code == "booking_not_found"
    service.cancel(booked.booking.id, cancelRequest(session.session_id))
    with pytest.raises(DomainError) as error:
        service.reschedule(
            booked.booking.id,
            rescheduleRequest(session.session_id, "harbour:2026-12-14T11:00"),
        )
    assert error.value.code == "booking_cancelled"


def test_change_to_same_time_is_rejected(service, store):
    session = store.create_session()
    booked = service.book(makeRequest(session.session_id))
    with pytest.raises(DomainError) as error:
        service.reschedule(
            booked.booking.id,
            rescheduleRequest(session.session_id, "harbour:2026-12-14T09:00"),
        )
    assert error.value.code == "nothing_changed"


# ---------- 3 bookings in 15 days ----------

THREE_TIMES = [
    "harbour:2026-12-14T09:00",
    "harbour:2026-12-16T09:00",
    "harbour:2026-12-25T15:30",  # last day of the 15-day window (Dec 11 + 14)
]


def test_fourth_booking_in_15_days_is_refused(service, store):
    session = store.create_session()
    for slot in THREE_TIMES:
        service.book(makeRequest(session.session_id, slot_id=slot))
    with pytest.raises(DomainError) as error:
        service.book(
            makeRequest(session.session_id, slot_id="harbour:2026-12-17T09:00")
        )
    assert error.value.code == "booking_limit_reached"
    # Another person is not affected by this person's limit.
    service.book(
        makeRequest(
            store.create_session().session_id, slot_id="harbour:2026-12-17T09:00"
        )
    )


def test_cancelling_one_makes_room_and_changing_is_allowed_at_the_limit(service, store):
    session = store.create_session()
    booked = [
        service.book(makeRequest(session.session_id, slot_id=s)) for s in THREE_TIMES
    ]
    # At the limit, changing an existing booking still works.
    service.reschedule(
        booked[0].booking.id,
        rescheduleRequest(session.session_id, "harbour:2026-12-14T10:00"),
    )
    service.cancel(booked[1].booking.id, cancelRequest(session.session_id))
    service.book(makeRequest(session.session_id, slot_id="harbour:2026-12-17T09:00"))


# ---------- saved bookings (database) ----------


def test_bookings_survive_a_restart(tmp_path):
    path = tmp_path / "bookings.sqlite3"
    rules = loadRules()
    store1 = MemoryStore(ttl_minutes=60, clock=lambda: NOW)
    service1 = AppointmentService(
        store1, loadBranches(), rules, database=BookingDatabase(path)
    )
    session = store1.create_session()
    booked = service1.book(makeRequest(session.session_id))

    # "Restart": brand-new memory, same database file.
    store2 = MemoryStore(ttl_minutes=60, clock=lambda: NOW)
    service2 = AppointmentService(
        store2, loadBranches(), rules, database=BookingDatabase(path)
    )
    ids = [s.id for s in service2.availability("harbour", MONDAY).slots]
    assert "harbour:2026-12-14T09:00" not in ids  # still taken
    with pytest.raises(DomainError) as error:
        service2.book(makeRequest(store2.create_session().session_id))
    assert error.value.code == "slot_taken"
    # The original person can still see and cancel their booking.
    assert [b.id for b in service2.listBookings(session.session_id)] == [
        booked.booking.id
    ]
    service2.cancel(booked.booking.id, cancelRequest(session.session_id))


def test_database_refuses_double_booking_from_two_servers(tmp_path):
    path = tmp_path / "bookings.sqlite3"
    rules = loadRules()
    store_a = MemoryStore(ttl_minutes=60, clock=lambda: NOW)
    store_b = MemoryStore(ttl_minutes=60, clock=lambda: NOW)
    server_a = AppointmentService(
        store_a, loadBranches(), rules, database=BookingDatabase(path)
    )
    server_b = AppointmentService(
        store_b, loadBranches(), rules, database=BookingDatabase(path)
    )
    server_a.book(makeRequest(store_a.create_session().session_id))
    with pytest.raises(DomainError) as error:
        server_b.book(makeRequest(store_b.create_session().session_id))
    assert error.value.code == "slot_taken"


def test_unknown_session_without_bookings_still_expires(service):
    with pytest.raises(DomainError) as error:
        service.listBookings(str(uuid4()))
    assert error.value.code == "session_expired"


def test_http_reschedule(client, store):
    session_id = store.create_session().session_id
    body = {
        "session_id": session_id,
        "request_id": str(uuid4()),
        "branch_id": "harbour",
        "slot_id": "harbour:2026-12-14T09:00",
        "purpose": "open_tfsa",
    }
    booking_id = client.post("/api/v1/appointments", json=body).json()["booking"]["id"]
    change = {**body, "request_id": str(uuid4()), "slot_id": "harbour:2026-12-14T11:00"}
    response = client.post(f"/api/v1/appointments/{booking_id}/reschedule", json=change)
    assert response.status_code == 200
    assert response.json()["booking"]["starts_at"].startswith("2026-12-14T11:00")


# ---------- "Other" topic ----------


def test_other_topic_is_saved_and_shown_in_chat(service, store):
    session = store.create_session()
    request = makeRequest(session.session_id, purpose="general_appointment")
    request = request.model_copy(update={"note": "  Question about   a joint account "})
    response = service.book(request)
    assert response.booking.note == "Question about a joint account"
    assert (
        "Other: Question about a joint account"
        in response.chat_turn.messages[0].content
    )
    assert (
        service.listBookings(session.session_id)[0].note
        == "Question about a joint account"
    )


def test_change_keeps_note_unless_a_new_one_is_given(service, store):
    session = store.create_session()
    request = makeRequest(session.session_id, purpose="general_appointment")
    booked = service.book(request.model_copy(update={"note": "Joint account"}))
    moved = service.reschedule(
        booked.booking.id,
        rescheduleRequest(
            session.session_id,
            "harbour:2026-12-14T10:00",
            purpose="general_appointment",
        ),
    )
    assert moved.booking.note == "Joint account"
    # Same time, new topic only: that's a real change.
    retopic = rescheduleRequest(
        session.session_id, "harbour:2026-12-14T10:00", purpose="general_appointment"
    ).model_copy(update={"note": "Power of attorney"})
    assert (
        service.reschedule(booked.booking.id, retopic).booking.note
        == "Power of attorney"
    )


def test_note_longer_than_200_characters_is_rejected():
    with pytest.raises(ValueError):
        BookingRequest(
            session_id=uuid4(),
            request_id=uuid4(),
            branch_id="harbour",
            slot_id="harbour:2026-12-14T09:00",
            purpose="general_appointment",
            note="x" * 201,
        )


def test_old_database_file_gets_the_note_column(tmp_path):
    import sqlite3  # pylint: disable=import-outside-toplevel

    path = tmp_path / "old.sqlite3"
    old = sqlite3.connect(path)
    old.executescript(
        """CREATE TABLE bookings (id TEXT PRIMARY KEY, session_id TEXT NOT NULL,
        slot_id TEXT NOT NULL, branch_id TEXT NOT NULL, purpose TEXT NOT NULL,
        starts_at TEXT NOT NULL, ends_at TEXT NOT NULL, timezone TEXT NOT NULL,
        status TEXT NOT NULL, created_at TEXT NOT NULL);
        INSERT INTO bookings VALUES ('b1', 's1', 'harbour:2026-12-14T09:00', 'harbour',
        'open_tfsa', '2026-12-14T09:00:00-05:00', '2026-12-14T09:30:00-05:00',
        'America/Toronto', 'simulated_confirmed', '2026-12-11T12:00:00+00:00');"""
    )
    old.commit()
    old.close()
    database = BookingDatabase(path)
    assert database.get("b1")[2].note is None
    assert database.isTaken("harbour:2026-12-14T09:00")
