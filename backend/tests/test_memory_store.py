"""Tests for the in-memory conversation store."""

from datetime import datetime, timedelta, timezone

import pytest
from app.api.errors import DomainError
from app.repositories.memory_store import MAX_HISTORY_MESSAGES, MemoryStore
from app.schemas.chat import ChatMessage, ChatTurn

START = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)


def makeMessage(text: str, role: str = "user") -> ChatMessage:
    """Build a chat message for tests."""
    return ChatMessage(id=text, role=role, content=text, created_at=START)


def test_new_session_can_be_found():
    store = MemoryStore(ttl_minutes=60)
    session = store.createSession()
    state = store.getSession(session.session_id)
    assert state.session.session_id == session.session_id


def test_unknown_session_is_rejected():
    store = MemoryStore(ttl_minutes=60)
    with pytest.raises(DomainError) as error:
        store.getSession("not-a-real-id")
    assert error.value.status == 404
    assert error.value.code == "session_expired"


def test_session_expires_after_inactivity():
    now = [START]
    store = MemoryStore(ttl_minutes=60, clock=lambda: now[0])
    session = store.createSession()
    now[0] = START + timedelta(minutes=61)
    with pytest.raises(DomainError):
        store.getSession(session.session_id)


def test_add_turn_keeps_newest_messages_and_task():
    store = MemoryStore(ttl_minutes=60)
    state = store.getSession(store.createSession().session_id)
    for number in range(15):
        store.addTurn(
            state,
            makeMessage(f"q{number}"),
            makeMessage(f"a{number}", "assistant"),
            "open_tfsa",
        )
    assert len(state.context.messages) == MAX_HISTORY_MESSAGES
    assert state.context.messages[-1].content == "a14"
    assert state.context.active_intent == "open_tfsa"


def test_follow_up_without_task_keeps_previous_task():
    store = MemoryStore(ttl_minutes=60)
    state = store.getSession(store.createSession().session_id)
    store.addTurn(state, makeMessage("q1"), makeMessage("a1", "assistant"), "open_tfsa")
    store.addTurn(state, makeMessage("q2"), makeMessage("a2", "assistant"), None)
    assert state.context.active_intent == "open_tfsa"


def test_retry_returns_saved_answer_and_rejects_changed_details():
    store = MemoryStore(ttl_minutes=60)
    state = store.getSession(store.createSession().session_id)
    answer = ChatTurn(session_id="s", request_id="r", messages=[])
    store.remember(state, "r", {"message": "hi"}, answer)
    assert store.replay(state, "r", {"message": "hi"}) is answer
    with pytest.raises(DomainError) as error:
        store.replay(state, "r", {"message": "different"})
    assert error.value.status == 409
