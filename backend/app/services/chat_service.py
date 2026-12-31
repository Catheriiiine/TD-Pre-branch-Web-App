"""Run one chat turn: ask the answer engine, then save the turn."""

from copy import deepcopy
from typing import Literal
from uuid import uuid4

from app.repositories.memory_store import MemoryStore
from app.schemas.chat import ChatMessage, ChatRequest, ChatTurn
from app.services.engines import AnswerEngine


class ChatService:
    """Coordinate the conversation store and the answer engine for each message."""

    def __init__(self, store: MemoryStore, engine: AnswerEngine):
        self.store = store
        self.engine = engine

    async def handleMessage(self, request: ChatRequest) -> ChatTurn:
        """Answer one customer message using the conversation so far."""
        session_id = str(request.session_id)
        request_id = str(request.request_id)
        payload = {"message": request.message}
        with self.store.lock:
            state = self.store.getSession(session_id)
            saved = self.store.replay(state, request_id, payload)
            if saved is not None:
                return saved
            context = deepcopy(state.context)

        # The engine can take seconds, so the store is not locked while it works.
        result = await self.engine.reply(request.message, context)

        with self.store.lock:
            state = self.store.getSession(session_id)
            saved = self.store.replay(state, request_id, payload)
            if saved is not None:
                return saved
            user_message = self.makeMessage("user", request.message)
            assistant_message = self.makeMessage("assistant", result.draft.content)
            self.store.addTurn(state, user_message, assistant_message, result.intent)
            if result.engine_state is not None:
                state.context.engine_state = result.engine_state
            turn = ChatTurn(
                session_id=session_id,
                request_id=request_id,
                messages=[user_message, assistant_message],
                guidance=result.draft.guidance,
                actions=result.draft.actions,
            )
            self.store.remember(state, request_id, payload, turn)
            return turn

    def makeMessage(
        self, role: Literal["user", "assistant"], content: str
    ) -> ChatMessage:
        """Create a chat message stamped with the store's clock."""
        return ChatMessage(
            id=str(uuid4()), role=role, content=content, created_at=self.store.clock()
        )
