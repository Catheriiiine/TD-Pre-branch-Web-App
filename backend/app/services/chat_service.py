"""Run one chat turn: detect the task, retrieve policies, generate, then save."""

from typing import Literal
from uuid import uuid4

from app.repositories.memory_store import MemoryStore
from app.schemas.chat import ChatMessage, ChatRequest, ChatTurn
from app.services.rag.interfaces import Generator, IntentDetector, Retriever


class ChatService:
    """Coordinate the conversation store and the three RAG parts for each message."""

    def __init__(
        self,
        store: MemoryStore,
        detector: IntentDetector,
        retriever: Retriever,
        generator: Generator,
    ):
        self.store = store
        self.detector = detector
        self.retriever = retriever
        self.generator = generator

    def handleMessage(self, request: ChatRequest) -> ChatTurn:
        """Answer one customer message using the conversation so far."""
        session_id = str(request.session_id)
        request_id = str(request.request_id)
        payload = {"message": request.message}
        with self.store.lock:
            state = self.store.getSession(session_id)
            saved = self.store.replay(state, request_id, payload)
            if saved is not None:
                return saved

            context = state.context
            intent = self.detector.detect(request.message, context)
            policies = self.retriever.retrieve(request.message, intent, context)
            draft = self.generator.generate(request.message, context, intent, policies)

            user_message = self.makeMessage("user", request.message)
            assistant_message = self.makeMessage("assistant", draft.content)
            self.store.addTurn(state, user_message, assistant_message, intent.intent)

            turn = ChatTurn(
                session_id=session_id,
                request_id=request_id,
                messages=[user_message, assistant_message],
                guidance=draft.guidance,
                actions=draft.actions,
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
