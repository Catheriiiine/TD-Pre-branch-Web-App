from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from threading import RLock
from typing import Any
from uuid import uuid4

from app.api.errors import DomainError
from app.schemas.appointments import (
    Booking,
    BookingCancelledEvent,
    BookingConfirmedEvent,
    BookingRescheduledEvent,
)
from app.schemas.chat import ChatMessage, Session
from app.schemas.common import TaskIntent
from pydantic import BaseModel

Clock = Callable[[], datetime]
# The RAG parts see at most this many recent messages (plan.md section 4).
MAX_HISTORY_MESSAGES = 20


def utcNow() -> datetime:
    """Return the current time in UTC."""
    return datetime.now(timezone.utc)


@dataclass
class ConversationContext:
    messages: list[ChatMessage] = field(default_factory=list)
    active_intent: TaskIntent | None = None
    booking: Booking | None = None
    # Private state the answer engine keeps between turns (td_rag's next_context).
    engine_state: Any = None


@dataclass
class SessionState:
    session: Session
    context: ConversationContext = field(default_factory=ConversationContext)
    events: list[
        BookingConfirmedEvent | BookingCancelledEvent | BookingRescheduledEvent
    ] = field(default_factory=list)
    requests: dict[str, tuple[dict, BaseModel]] = field(default_factory=dict)


class MemoryStore:
    """One-process store. Callers hold lock through each complete mutation."""

    def __init__(self, ttl_minutes: int, clock: Clock = utcNow):
        self.clock = clock
        self.ttl = timedelta(minutes=ttl_minutes)
        self.lock = RLock()
        self.sessions: dict[str, SessionState] = {}
        self.bookings: dict[str, Booking] = {}
        self.reserved_slots: set[str] = set()

    def createSession(self) -> Session:
        """Start a new session and clear out expired ones."""
        with self.lock:
            self.sessions = {
                key: value
                for key, value in self.sessions.items()
                if value.session.expires_at > self.clock()
            }
            session = Session(
                session_id=str(uuid4()), expires_at=self.clock() + self.ttl
            )
            self.sessions[session.session_id] = SessionState(session=session)
            return session

    def getSession(self, session_id: str) -> SessionState:
        """Return a live session and extend its expiry, or raise session_expired."""
        state = self.sessions.get(session_id)
        if state is None or state.session.expires_at <= self.clock():
            self.sessions.pop(session_id, None)
            raise DomainError(
                404,
                "session_expired",
                "This conversation has expired. Start a new conversation to continue.",
            )
        state.session.expires_at = self.clock() + self.ttl
        return state

    @staticmethod
    def replay(state: SessionState, key: str, payload: dict) -> BaseModel | None:
        """Return the saved answer for a retried request, or raise 409 if the details changed."""
        cached = state.requests.get(key)
        if cached is None:
            return None
        original, result = cached
        if original != payload:
            raise DomainError(
                409,
                "request_conflict",
                "This request ID was already used with different details.",
            )
        return result

    @staticmethod
    def remember(
        state: SessionState, key: str, payload: dict, result: BaseModel
    ) -> None:
        """Save a finished answer so a retry with the same request ID gets it back."""
        state.requests[key] = (payload, result)

    @staticmethod
    def addTurn(
        state: SessionState,
        user_message: ChatMessage,
        assistant_message: ChatMessage,
        intent: TaskIntent | None,
    ) -> None:
        """Add one exchange to the history, keep the newest messages, update the task."""
        context = state.context
        context.messages.extend([user_message, assistant_message])
        context.messages = context.messages[-MAX_HISTORY_MESSAGES:]
        if intent is not None:
            context.active_intent = intent
