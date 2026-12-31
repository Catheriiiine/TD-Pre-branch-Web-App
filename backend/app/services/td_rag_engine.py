"""Adapter that answers chat messages with the team's td_rag pipeline (rag/)."""

from typing import get_args

from app.api.errors import DomainError
from app.repositories.memory_store import ConversationContext
from app.schemas.chat import AssistantDraft, Guidance, OpenBookingAction
from app.schemas.common import TaskIntent
from app.schemas.knowledge import SourceReference
from app.services.engines import EngineResult
from td_rag import RagPipeline, RagRequest, RagTurnResponse
from td_rag.schemas import RagError

KNOWN_TASKS = set(get_args(TaskIntent))
SERVICE_UNAVAILABLE = 503


def knownTask(task: str | None) -> TaskIntent | None:
    """Return the task if the backend's task list includes it, otherwise None."""
    return task if task in KNOWN_TASKS else None


def toGuidance(
    turn: RagTurnResponse, sources: list[SourceReference]
) -> Guidance | None:
    """Build the guidance card from the first part that has one, or from sources."""
    for part in turn.parts:
        if part.guidance is not None:
            return Guidance(
                intent=knownTask(part.resolved_task),
                recommended_channel=part.guidance.recommended_channel,
                alternative_channels=part.guidance.alternative_channels,
                reason=part.guidance.reason,
                steps=part.guidance.steps,
                checklist=part.guidance.preparation_checklist,
                sources=sources,
            )
    if sources:
        task = turn.parts[0].resolved_task if turn.parts else None
        return Guidance(intent=knownTask(task), sources=sources)
    return None


def toDraft(turn: RagTurnResponse) -> AssistantDraft:
    """Convert one td_rag turn into the backend's reply format."""
    sources = [
        SourceReference(
            policy_id=citation.record_id,
            title=citation.title,
            excerpt=citation.excerpt,
            provenance=citation.provenance,
        )
        for citation in turn.citations
    ]
    guidance = toGuidance(turn, sources)

    actions = [
        OpenBookingAction(
            purpose=part.booking_suggestion.purpose,
            policy_ids=part.booking_suggestion.source_ids,
        )
        for part in turn.parts
        if part.booking_suggestion and knownTask(part.booking_suggestion.purpose)
    ]
    content = turn.answer or "\n\n".join(part.answer for part in turn.parts)
    return AssistantDraft(content=content, guidance=guidance, actions=actions)


class TdRagEngine:
    """Answer each message with the RAG pipeline, keeping its context per session."""

    def __init__(self, pipeline: RagPipeline):
        self.pipeline = pipeline

    async def reply(self, message: str, context: ConversationContext) -> EngineResult:
        """Send the message and the previous RAG context; return the converted answer."""
        previous = context.engine_state
        fields = previous.model_dump() if previous is not None else {}
        try:
            turn = await self.pipeline.answerTurn(
                RagRequest(question=message, **fields)
            )
        except RagError as error:
            raise DomainError(
                SERVICE_UNAVAILABLE,
                "assistant_unavailable",
                "The assistant is unavailable right now. Please try again shortly.",
            ) from error
        return EngineResult(
            draft=toDraft(turn),
            intent=knownTask(turn.next_context.active_task),
            engine_state=turn.next_context,
        )
