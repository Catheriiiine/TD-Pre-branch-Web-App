"""Answer engines: the replaceable part that turns one message into an answer."""

from dataclasses import dataclass
from typing import Any, Protocol

from app.repositories.memory_store import ConversationContext
from app.schemas.chat import AssistantDraft
from app.schemas.common import TaskIntent
from app.services.rag.interfaces import Generator, IntentDetector, Retriever


@dataclass
class EngineResult:
    """What an engine returns for one message."""

    draft: AssistantDraft
    intent: TaskIntent | None
    engine_state: Any = None


class AnswerEngine(Protocol):
    """Anything that can answer one message, given the conversation so far."""

    async def reply(self, message: str, context: ConversationContext) -> EngineResult:
        """Answer one customer message."""


class RuleBasedEngine:
    """Keyword-rule baseline: detect the task, retrieve a record, fill a template."""

    def __init__(
        self, detector: IntentDetector, retriever: Retriever, generator: Generator
    ):
        self.detector = detector
        self.retriever = retriever
        self.generator = generator

    async def reply(self, message: str, context: ConversationContext) -> EngineResult:
        """Answer with keyword rules and templates."""
        intent = self.detector.detect(message, context)
        policies = self.retriever.retrieve(message, intent, context)
        draft = self.generator.generate(message, context, intent, policies)
        return EngineResult(draft=draft, intent=intent.intent)
