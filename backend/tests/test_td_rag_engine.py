"""Tests for the td_rag adapter, using a fake pipeline so no models are needed."""

import asyncio

import pytest

pytest.importorskip("td_rag")

from app.api.errors import DomainError  # noqa: E402
from app.repositories.memory_store import ConversationContext  # noqa: E402
from app.services.td_rag_engine import TdRagEngine  # noqa: E402
from td_rag.schemas import (  # noqa: E402
    BookingSuggestion,
    Guidance,
    RagError,
    RagResponse,
    RagTurnResponse,
    SourceReference,
)
from td_rag.schemas import ConversationContext as RagContext  # noqa: E402

CITATION = SourceReference(
    record_id="mock-tfsa",
    chunk_id="mock-tfsa:overview",
    title="Open a sample TFSA",
    excerpt="This fictional TFSA-opening procedure starts with an appointment.",
    source_reference="mock://banking/tfsa",
)


def tfsaTurn() -> RagTurnResponse:
    """Build the kind of turn the pipeline returns for a TFSA question."""
    part = RagResponse(
        status="answered",
        answer="You can start a TFSA with a branch appointment.",
        resolved_task="open_tfsa",
        guidance=Guidance(
            recommended_channel="branch",
            alternative_channels=["online"],
            reason="The sample procedure uses an appointment.",
            steps=["Request an appointment"],
            preparation_checklist=["Photo ID"],
        ),
        sources=[CITATION],
        booking_suggestion=BookingSuggestion(
            purpose="open_tfsa", source_ids=["mock-tfsa"]
        ),
    )
    return RagTurnResponse(
        parts=[part],
        next_context=RagContext(active_task="open_tfsa", active_topic="tfsa"),
        answer="You can start a TFSA with a branch appointment.",
        citations=[CITATION],
    )


class FakePipeline:
    """Record each request and return a prepared turn, or raise an error."""

    def __init__(self, turn=None, error=None):
        self.turn = turn
        self.error = error
        self.requests = []

    async def answerTurn(self, request):
        """Return the prepared turn."""
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return self.turn


def ask(engine: TdRagEngine, message: str, context: ConversationContext):
    """Run one engine reply to completion."""
    return asyncio.run(engine.reply(message, context))


def test_turn_becomes_guidance_sources_and_booking_action():
    engine = TdRagEngine(FakePipeline(turn=tfsaTurn()))
    result = ask(engine, "How do I open a TFSA?", ConversationContext())
    assert result.intent == "open_tfsa"
    assert result.draft.content.startswith("You can start a TFSA")
    assert result.draft.guidance.recommended_channel == "branch"
    assert result.draft.guidance.alternative_channels == ["online"]
    assert result.draft.guidance.checklist == ["Photo ID"]
    assert result.draft.guidance.sources[0].policy_id == "mock-tfsa"
    assert result.draft.actions[0].purpose == "open_tfsa"


def test_previous_rag_context_is_sent_back():
    pipeline = FakePipeline(turn=tfsaTurn())
    engine = TdRagEngine(pipeline)
    first = ask(engine, "How do I open a TFSA?", ConversationContext())
    ask(
        engine,
        "What should I bring?",
        ConversationContext(engine_state=first.engine_state),
    )
    assert pipeline.requests[0].active_task is None
    assert pipeline.requests[1].active_task == "open_tfsa"
    assert pipeline.requests[1].question == "What should I bring?"


def test_unknown_task_keeps_card_without_task_or_booking():
    turn = tfsaTurn()
    turn.parts[0].resolved_task = "open_mortgage"
    turn.parts[0].booking_suggestion = None
    result = ask(
        TdRagEngine(FakePipeline(turn=turn)), "Mortgage?", ConversationContext()
    )
    assert result.draft.guidance.intent is None
    assert result.draft.actions == []


def test_checklist_only_answer_keeps_checklist_and_sources():
    turn = tfsaTurn()
    turn.parts[0].guidance = Guidance(preparation_checklist=["Photo ID"])
    turn.parts[0].booking_suggestion = None
    result = ask(
        TdRagEngine(FakePipeline(turn=turn)),
        "What should I bring?",
        ConversationContext(),
    )
    assert result.draft.guidance.recommended_channel is None
    assert result.draft.guidance.checklist == ["Photo ID"]
    assert result.draft.guidance.sources[0].policy_id == "mock-tfsa"


def test_definition_answer_keeps_sources():
    turn = tfsaTurn()
    turn.parts[0].guidance = None
    turn.parts[0].resolved_task = None
    turn.parts[0].booking_suggestion = None
    result = ask(
        TdRagEngine(FakePipeline(turn=turn)), "What is a TFSA?", ConversationContext()
    )
    assert result.draft.guidance.intent is None
    assert result.draft.guidance.sources[0].title == "Open a sample TFSA"


def test_pipeline_error_becomes_503():
    engine = TdRagEngine(FakePipeline(error=RagError("index_missing", "no index")))
    with pytest.raises(DomainError) as error:
        ask(engine, "Hello", ConversationContext())
    assert error.value.status == 503
    assert error.value.code == "assistant_unavailable"
