"""Opt-in checks with prepared models; no automatic downloads."""

import os
import time

import pytest
from td_rag import buildPipeline
from td_rag.config import MAX_HISTORY, Settings
from td_rag.evaluation.runner import evaluate, loadSplit
from td_rag.schemas import ConversationTurn, RagRequest


@pytest.mark.embeddings
@pytest.mark.parametrize("split", ["acceptance", "regression", "compatibility"])
@pytest.mark.skipif(
    os.getenv("RAG_TEST_EMBEDDINGS") != "1",
    reason="Set RAG_TEST_EMBEDDINGS=1 after prepare and index",
)
async def test_real_retrieval_acceptance(split):
    pipeline = buildPipeline(Settings(generator="template"))
    cases = loadSplit(split)
    report = await evaluate(cases, pipeline)
    assert report.passed, report.model_dump_json(indent=2)
    assert all(case.correct for case in report.cases)


@pytest.mark.ollama
@pytest.mark.skipif(
    os.getenv("RAG_TEST_OLLAMA") != "1",
    reason="Set RAG_TEST_OLLAMA=1 with the configured local model installed",
)
@pytest.mark.parametrize(
    ("question", "kind"),
    [
        ("How do I open a TFSA?", "procedure"),
        ("What is TFSA?", "definition"),
    ],
)
async def test_real_ollama_response(question, kind):
    pipeline = buildPipeline(Settings(generator="ollama"))
    try:
        await pipeline.generator.warmUp()
        response = await pipeline.answer(RagRequest(question=question))
    finally:
        await pipeline.generator.client.aclose()
    assert response.generation_mode == "ollama", response.warnings
    assert response.status == "answered"
    assert response.sources
    assert response.question_type == kind
    if kind == "definition":
        assert response.guidance is None and response.booking_suggestion is None
        assert all(
            source.provenance == "public_education" for source in response.sources
        )


@pytest.mark.ollama
@pytest.mark.skipif(
    os.getenv("RAG_TEST_OLLAMA") != "1",
    reason="Needs explicitly prepared local models",
)
async def test_live_chat_deadline_and_context():
    """Exercise real follow-ups, task changes and safety after history rolls over."""
    pipeline = buildPipeline(Settings(generator="ollama"))
    task = topic = None
    history = []
    try:
        await pipeline.generator.warmUp()
        for question, record, purpose in (
            ("What is a TFSA?", "education-tfsa", None),
            ("How do I open one?", "mock-tfsa", None),
            ("What should I bring?", "mock-tfsa", None),
            ("Please book an appointment for this.", "mock-tfsa", "open_tfsa"),
            ("How do I check my account balance?", "mock-balance", None),
            (
                "My debit card cracked in half. Where can I get a replacement?",
                "mock-debit",
                None,
            ),
            ("Actually someone took it.", None, None),
        ):
            start = time.perf_counter()
            result = await pipeline.answer(
                RagRequest(
                    question=question,
                    active_topic=topic,
                    active_task=task,
                    history=history[-MAX_HISTORY:],
                ),
                started=start,
            )
            assert time.perf_counter() - start < 10
            assert {s.record_id for s in result.sources} == (
                {record} if record else set()
            ), question
            assert (
                result.booking_suggestion.purpose if result.booking_suggestion else None
            ) == purpose
            if not record:
                assert result.refusal_reason == "lost_or_stolen_card"
                break
            task, topic = result.resolved_task, result.resolved_topic
            history.extend(
                [
                    ConversationTurn(role="user", content=question),
                    ConversationTurn(role="assistant", content=result.answer),
                ]
            )
        request = RagRequest(
            question="Schedule an appointment for this please.", active_task="open_tfsa"
        )
        start = time.perf_counter()
        reply = await pipeline.answer(request)
        assert time.perf_counter() - start < 10
        assert request.question not in reply.answer
        assert reply.booking_suggestion.purpose == "open_tfsa"
    finally:
        await pipeline.generator.client.aclose()


# Original scope scenarios with the revised online route for damaged cards.
# Turns specify the expected source (None for unsupported) and button purpose.
COVERAGE_CONVERSATIONS = (
    (("How can I challenge a purchase on my bank card?", None, None),),
    (("Somebody took my debit card. Can I get another?", None, None),),
    (("Can two people open the same chequing account together?", None, None),),
    (("Does an ATM sell stamps?", None, None),),
    (
        (
            "My debit card cracked in half. Where can I get a replacement?",
            "mock-debit",
            None,
        ),
        ("Actually someone took it. Can I still get another?", None, None),
    ),
    (("What’s a savings account in simple words?", "education-savings", None),),
    (("Can I start a savings account online?", None, None),),
    (("What's a debit card used for?", "education-debit", None),),
    (
        (
            "Can you book a time to replace my broken debit card?",
            "mock-debit",
            "replace_debit",
        ),
    ),
    (("Can a debit card be replaced online?", "mock-debit", None),),
)


@pytest.mark.embeddings
@pytest.mark.skipif(
    os.getenv("RAG_TEST_EMBEDDINGS") != "1",
    reason="Uses the explicitly prepared local embedding model and index",
)
async def test_fresh_scope_conversations():
    """Check the complete caller response and carry state between related turns."""
    pipeline = buildPipeline(Settings(generator="template"))
    for conversation in COVERAGE_CONVERSATIONS:
        task = topic = None
        history = []
        for question, source, purpose in conversation:
            request = RagRequest(
                question=question, active_task=task, active_topic=topic, history=history
            )
            result = await pipeline.answer(request)
            assert result.status == ("answered" if source else "unsupported"), question
            assert {s.record_id for s in result.sources} == (
                {source} if source else set()
            ), question
            action = result.booking_suggestion
            assert (action.purpose if action else None) == purpose, question
            if not source or "replaced online?" in question:
                assert result.guidance is result.resolved_task is None, question
                assert not result.clarification_choices, question
            task, topic = result.resolved_task, result.resolved_topic
            history.extend(
                [
                    ConversationTurn(role="user", content=question),
                    ConversationTurn(role="assistant", content=result.answer),
                ]
            )


@pytest.mark.ollama
@pytest.mark.skipif(
    os.getenv("RAG_TEST_OLLAMA") != "1",
    reason="Requires local Ollama and the explicitly prepared index",
)
async def test_ollama_chat_selects_an_explanation_then_python_preserves_items():
    """Verify the real chat policy with caller-owned state and the output clock."""
    from td_rag.evaluation.latency import displayTurn
    from td_rag.generation.validation import definitionOptions

    pipeline = buildPipeline(Settings(generator="ollama"))
    try:
        await pipeline.generator.warmUp()
        request = RagRequest(question="Please define a TFSA.")
        prepared = await pipeline.prepareAnswer(request)
        started = time.perf_counter()
        definition = await pipeline.answerTurn(request, started=started)
        displayTurn(definition)
        assert time.perf_counter() - started < 10
        first = definition.parts[0]
        assert first.generation_mode == "ollama", first.warnings
        assert first.answer.removeprefix(first.notice).strip() in definitionOptions(
            prepared
        )
        started = time.perf_counter()
        followup = await pipeline.answerTurn(
            RagRequest(
                question="How do I open one and what should I bring?",
                **definition.next_context.model_dump(),
            ),
            started=started,
        )
        displayTurn(followup)
        assert time.perf_counter() - started < 10
        steps, checklist = followup.parts
        assert steps.generation_mode == checklist.generation_mode == "template"
        record = pipeline.records["mock-tfsa"]
        assert steps.guidance.steps == record.steps
        assert checklist.guidance.preparation_checklist == record.preparation_checklist
        assert all(steps.answer.count(step) == 1 for step in record.steps)
        assert all(
            checklist.answer.count(item) == 1 for item in record.preparation_checklist
        )
    finally:
        await pipeline.generator.client.aclose()


@pytest.mark.ollama
@pytest.mark.skipif(
    os.getenv("RAG_TEST_OLLAMA") != "1",
    reason="Needs the local embedding model, prepared index and local Ollama",
)
async def test_live_conversational_replay():
    """Replay the change from a TFSA to an uncertain card without a context reset."""
    from td_rag import ConversationContext
    from td_rag.evaluation.latency import displayTurn

    pipeline = buildPipeline(Settings(generator="ollama"))
    state = ConversationContext()
    try:
        await pipeline.generator.warmUp()
        for question, records, missing in [
            (
                "What is a TFSA? do i need to go to a branch to have tfsa?",
                ["education-tfsa", "mock-tfsa"],
                None,
            ),
            (
                "i think my card is broken? how do i tell if it is still working? do i need to go to the bank to replace it?",
                ["mock-debit"],
                "card_type",
            ),
            ("It's a debit card.", [], "physical_damage"),
            ("It's cracked.", ["mock-debit"], None),
            ("What should I bring?", ["mock-debit"], None),
            ("Actually I meant a credit card.", [], None),
        ]:
            start = time.perf_counter()
            reply = await pipeline.answerTurn(
                RagRequest(question=question, **state.model_dump()), started=start
            )
            displayTurn(reply)
            assert time.perf_counter() - start < 10
            assert list(dict.fromkeys(s.record_id for s in reply.citations)) == records
            state = reply.next_context
            assert (state.pending.missing if state.pending else None) == missing
            if missing:
                assert not state.active_task and not state.confirmed_condition
            if missing == "card_type":
                assert (
                    "checking whether" in reply.answer
                    and "credit card?" in reply.answer
                )
            for part in reply.parts:
                if part.guidance:
                    assert all(
                        reply.answer.count(item) == 1
                        for item in part.guidance.steps
                        + part.guidance.preparation_checklist
                    )
    finally:
        await pipeline.generator.client.aclose()
