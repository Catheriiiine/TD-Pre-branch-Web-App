"""Use the local model to classify a request, never to manufacture search evidence."""

import json
from dataclasses import dataclass

from td_rag.catalog import KnowledgeCatalog
from td_rag.generation.chat import ChatInference
from td_rag.schemas import RagRequest, Schema
from td_rag.security import safetyReason


class IntentChoice(Schema):
    """A proposed subject and detail. Python checks both against the original request."""

    topic: str
    kind: str
    also: str


@dataclass
class OllamaIntentResolver:
    """Constrain the model to this catalogue and unresolved or unsupported subjects."""

    catalog: KnowledgeCatalog
    inference: ChatInference

    async def resolve(self, request: RagRequest) -> IntentChoice | None:
        """Use at most one previous exchange and never pass safety reports."""
        topics = {t.id: t.name for t in self.catalog.topics}
        kinds = [
            "definition",
            "channel",
            "procedure",
            "preparation",
            "check_functionality",
            "unknown",
            "unsupported",
        ]
        context = {
            "previous": request.active_topic
            or self.catalog.topicForTask(request.active_task)
        }
        if request.interpretation:
            context["intent"] = request.interpretation.model_dump(exclude_none=True)
        if request.pending:
            context["waiting_for"] = request.pending.missing or request.pending.task
        if not self.catalog.matchTopics(request.question):
            context["last"] = [
                t.content[:180]
                for t in request.history[-2:]
                if not safetyReason(t.content)
            ]
        prompt = (
            "Classify the current banking question. Respect corrections and new subjects. "
            "card means unspecified card. Never assume debit or damage. "
            "channel means where or whether a visit is necessary. "
            "Return JSON topic, kind, also (second request or none). "
            "Use unknown if unclear. Do not answer the question.\n"
            f"Topics: {json.dumps(topics)}\nTasks: {', '.join(t.id for t in self.catalog.tasks)}\n"
            f"Context: {json.dumps(context)}\nCurrent: {json.dumps(request.question)}"
        )
        result = await self.inference.complete(
            "intent",
            prompt,
            {
                "topic": [*topics, "card", "unknown"],
                "kind": kinds,
                "also": ["none", *kinds],
            },
            self.inference.model.settings.intent_tokens,
        )
        return IntentChoice(**result) if result else None
