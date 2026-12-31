"""Tests for running chat turns through the store and the rule-based engine."""

import asyncio
from uuid import uuid4

import pytest
from app.api.errors import DomainError
from app.repositories.dev_records import DEV_RECORDS
from app.repositories.memory_store import MemoryStore
from app.schemas.chat import ChatRequest
from app.services.chat_service import ChatService
from app.services.engines import RuleBasedEngine
from app.services.rag.local_retriever import LocalRetriever
from app.services.rag.mock_generator import MockGenerator
from app.services.rag.rule_based_intent import RuleBasedIntentDetector


def makeService() -> ChatService:
    """Build a chat service with an empty store and the sample records."""
    engine = RuleBasedEngine(
        RuleBasedIntentDetector(), LocalRetriever(DEV_RECORDS), MockGenerator()
    )
    return ChatService(MemoryStore(ttl_minutes=60), engine)


def makeRequest(session_id: str, message: str, request_id=None) -> ChatRequest:
    """Build a chat request with a new request ID unless one is given."""
    return ChatRequest(
        session_id=session_id, request_id=request_id or uuid4(), message=message
    )


def send(service: ChatService, request: ChatRequest):
    """Run one chat turn to completion."""
    return asyncio.run(service.handleMessage(request))


def test_tfsa_question_recommends_branch_and_opens_booking():
    service = makeService()
    session_id = service.store.createSession().session_id
    turn = send(service, makeRequest(session_id, "Can I open a TFSA?"))
    assert [message.role for message in turn.messages] == ["user", "assistant"]
    assert turn.guidance.recommended_channel == "branch"
    assert turn.actions[0].type == "open_booking"


def test_follow_up_uses_previous_task():
    service = makeService()
    session_id = service.store.createSession().session_id
    send(service, makeRequest(session_id, "Can I open a TFSA?"))
    turn = send(service, makeRequest(session_id, "What should I bring?"))
    assert turn.guidance.intent == "open_tfsa"
    assert "Government photo ID" in turn.guidance.checklist
    assert turn.actions == []


def test_unknown_question_gets_no_guidance():
    service = makeService()
    session_id = service.store.createSession().session_id
    turn = send(service, makeRequest(session_id, "What's the weather?"))
    assert turn.guidance is None
    assert turn.actions == []


def test_retry_returns_same_answer_without_saving_twice():
    service = makeService()
    session_id = service.store.createSession().session_id
    request = makeRequest(session_id, "I need cash")
    first = send(service, request)
    second = send(service, request)
    assert second is first
    state = service.store.getSession(session_id)
    assert len(state.context.messages) == 2


def test_reused_request_id_with_new_message_is_rejected():
    service = makeService()
    session_id = service.store.createSession().session_id
    request_id = uuid4()
    send(service, makeRequest(session_id, "I need cash", request_id))
    with pytest.raises(DomainError) as error:
        send(service, makeRequest(session_id, "Open a TFSA", request_id))
    assert error.value.status == 409


def test_unknown_session_is_rejected():
    service = makeService()
    with pytest.raises(DomainError) as error:
        send(service, makeRequest(str(uuid4()), "Hello"))
    assert error.value.status == 404
