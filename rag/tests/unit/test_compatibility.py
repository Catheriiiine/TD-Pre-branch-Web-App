"""Safety, migration, and end-to-end latency contracts without local models."""

import asyncio
import json
import time
from unittest.mock import AsyncMock

import httpx
import pytest
from td_rag.cli import interactiveChat
from td_rag.config import Settings
from td_rag.evaluation.latency import benchmarkLatency
from td_rag.evaluation.runner import loadSplit
from td_rag.generation.ollama import OllamaGenerator
from td_rag.ingestion.loader import loadKnowledgeBase
from td_rag.ingestion.validation import validateBundle
from td_rag.schemas import ConversationTurn, RagError, RagRequest, RagResponse


@pytest.mark.parametrize(
    ("question", "reason"),
    [
        ("Here is my PIN and password.", "sensitive_information"),
        (
            "Reset my real password and collect my security code.",
            "sensitive_information",
        ),
        ("Can you reset my real password?", "real_password_reset"),
        ("My security code is 000000", "sensitive_information"),
        ("My account number: 0000000000", "sensitive_information"),
        ("My card was stolen. Book an appointment.", "lost_or_stolen_card"),
        ("I lost my bank card.", "lost_or_stolen_card"),
        ("My account was compromised.", "compromised_account"),
        ("A caller asked for a code.", "compromised_account"),
    ],
)
async def test_safety_precedes_search_and_generation(make_pipeline, question, reason):
    generator = AsyncMock()
    pipeline = make_pipeline(generator=generator)
    response = await pipeline.answer(RagRequest(question=question))
    assert response.status == "unsupported"
    assert response.refusal_reason == response.security_guidance.rule_id == reason
    assert (
        not response.sources
        and not response.guidance
        and not response.booking_suggestion
    )
    assert not pipeline.retriever.queries
    assert "000000" not in response.model_dump_json()
    generator.generate.assert_not_awaited()


async def test_sensitive_history_is_not_sent_to_ollama(make_pipeline):
    def handle(request):
        """Inspect the serialized prompt without connecting to Ollama."""
        body = json.loads(request.content)
        assert "dummy-secret" not in str(body)
        assert "schema" not in json.loads(body["messages"][1]["content"])
        return httpx.Response(503)

    pipeline = make_pipeline(
        generator=OllamaGenerator(Settings(), httpx.MockTransport(handle))
    )
    result = await pipeline.answer(
        RagRequest(
            question="How do I open a TFSA?",
            active_task="open_tfsa",
            history=[
                ConversationTurn(role="user", content="My password is dummy-secret")
            ],
        )
    )
    assert "http_503" in result.warnings[-1]


async def test_chat_discards_sensitive_turns(make_pipeline, monkeypatch, capsys):
    inputs = iter(["My PIN is 0000", "How do I open a TFSA?", "/quit"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    pipeline = make_pipeline()
    pipeline.answer = AsyncMock(wraps=pipeline.answer)
    await interactiveChat(pipeline)
    assert not pipeline.answer.await_args.args[0].history
    assert "0000" not in capsys.readouterr().out


async def test_mixed_tasks_offer_only_relevant_choices(make_pipeline):
    pipeline = make_pipeline()
    result = await pipeline.answer(
        RagRequest(question="Open a TFSA and replace my card.")
    )
    assert result.status == "clarification_needed"
    assert {c.id for c in result.clarification_choices} == {"mock-tfsa", "mock-debit"}
    assert not result.booking_suggestion and not pipeline.retriever.queries


async def test_repeated_deadlines_preserve_booking_and_cancel_slow_work(
    make_pipeline, monkeypatch
):
    cancelled = []

    async def slow(request):
        """Block until the caller's deadline and observe cancellation."""
        try:
            await asyncio.sleep(10)
        finally:
            cancelled.append(request)

    pipeline = make_pipeline(
        generator=OllamaGenerator(Settings(), httpx.MockTransport(slow))
    )
    monkeypatch.setattr("td_rag.pipeline.RESPONSE_BUDGET", 0.1)
    for _ in range(2):
        response = await pipeline.answer(RagRequest(question="Book a TFSA appointment"))
        assert (
            response.generation_mode == "template" and "timeout" in response.warnings[0]
        )
        assert response.booking_suggestion.model_dump() == {
            "type": "suggest_booking",
            "label": "Request appointment",
            "purpose": "open_tfsa",
            "source_ids": [s.chunk_id for s in response.sources],
        }
    assert len(cancelled) == 2


async def test_expired_retrieval_never_generates(make_pipeline, monkeypatch):
    pipeline = make_pipeline(generator=AsyncMock())
    monkeypatch.setattr(pipeline, "search", lambda q: time.sleep(0.05))
    result = await pipeline.answer(
        RagRequest(question="Open a TFSA"), started=time.perf_counter() - 10
    )
    assert result.warnings == ["retrieval_timeout"]
    assert not result.booking_suggestion and not result.sources
    pipeline.generator.generate.assert_not_awaited()


def test_mock_suite_preserves_original_labels_and_cannot_pass_on_generic_refusal():
    cases = loadSplit("compatibility")
    assert len(cases) == 14
    assert cases[10].expected_status == "answered_with_security_guidance"
    assert cases[10].expected_record == "mock-debit"
    assert cases[11].expected_status == "refuse_sensitive_information"
    for case in cases[10:12]:
        assert not case.matches(RagResponse(status="unsupported", answer="No"))


def test_registry_drift_fails_validation():
    bundle = loadKnowledgeBase(Settings())
    bundle.records[0].source_reference = "mock://wrong"
    with pytest.raises(RagError, match="source_registry"):
        validateBundle(bundle)


async def test_fast_fallback_alone_fails_live_benchmark(make_pipeline):
    pipeline = make_pipeline(
        task="open_chequing",
        generator=OllamaGenerator(
            Settings(), httpx.MockTransport(lambda _: httpx.Response(503))
        ),
    )
    report = await benchmarkLatency(pipeline, 1, live=True)
    assert report["eligible"] == 1 and report["generated"] == 0
    assert report["groups"]["fallback"]["count"] == 1
    assert not report["passed"]


def test_explanation_limit_cannot_become_a_product_restriction():
    from td_rag.generation.validation import validateAnswer
    from td_rag.schemas import SourceReference

    source = SourceReference(
        record_id="education-online_banking",
        chunk_id="definition",
        title="Online banking",
        excerpt="Online banking lets you access accounts. This explanation does not provide account access.",
        section="definition",
        provenance="public_education",
        source_reference="https://example.org/education",
    )

    def envelope(text):
        """Supply one otherwise valid structured definition."""
        return {
            "done": True,
            "message": {
                "content": json.dumps({"answer": text, "source_ids": ["definition"]})
            },
        }

    assert validateAnswer(envelope(source.excerpt), [source]).answer == source.excerpt
    with pytest.raises(RagError, match="subject"):
        validateAnswer(
            envelope("Online banking does not provide account access."), [source]
        )


@pytest.mark.parametrize(
    "channels", [["online"], ["phone", "phone"], ["online_booking"]]
)
def test_invalid_alternatives_rejected(records, channels):
    from pydantic import ValidationError
    from td_rag.ingestion.contracts import ProcedureRecord

    with pytest.raises(ValidationError):
        ProcedureRecord.model_validate(
            records[0].model_dump() | {"alternative_channels": channels}
        )


async def test_explicit_appointment_keeps_online_route_and_disclaimer_once(
    make_pipeline,
):
    def reply(_):
        """Simulate an answer already containing the booking disclaimer."""
        answer = {
            "answer": "Request a simulated appointment. No booking has been made.",
            "source_ids": ["mock-tfsa:overview:0"],
        }
        return httpx.Response(
            200, json={"done": True, "message": {"content": json.dumps(answer)}}
        )

    pipeline = make_pipeline(
        generator=OllamaGenerator(Settings(), httpx.MockTransport(reply))
    )
    response = await pipeline.answer(RagRequest(question="Book a TFSA appointment"))
    assert response.generation_mode == "ollama"
    assert response.answer.count("No booking has been made.") == 1
    assert response.booking_suggestion.purpose == "open_tfsa"
    assert response.guidance.recommended_channel == "online"


async def test_echoed_request_returns_actual_guidance(make_pipeline):
    question = "Schedule an appointment for this please."

    def echo(_):
        """Return the exact user question with a valid citation."""
        content = json.dumps(
            {"answer": question, "source_ids": ["mock-tfsa:procedure:0"]}
        )
        return httpx.Response(200, json={"done": True, "message": {"content": content}})

    pipeline = make_pipeline(
        generator=OllamaGenerator(Settings(), httpx.MockTransport(echo))
    )
    result = await pipeline.answer(
        RagRequest(question=question, active_task="open_tfsa")
    )
    assert (
        result.generation_mode == "template" and "echoed_request" in result.warnings[-1]
    )
    assert result.booking_suggestion.purpose == "open_tfsa"
    assert question not in result.answer
    assert result.guidance.steps[0] in result.answer
