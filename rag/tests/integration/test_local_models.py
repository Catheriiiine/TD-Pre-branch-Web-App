"""Opt-in checks with prepared models; no automatic downloads."""

import os

import pytest
from td_rag import buildPipeline
from td_rag.config import Settings
from td_rag.evaluation.runner import evaluate, loadSplit
from td_rag.schemas import ConversationTurn, RagRequest


@pytest.mark.embeddings
@pytest.mark.parametrize("split", ["acceptance", "regression"])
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
    reason="Set RAG_TEST_OLLAMA=1 with gemma4:e4b installed",
)
@pytest.mark.parametrize(
    ("question", "kind"),
    [
        ("How do I open a TFSA?", "procedure"),
        ("What is TFSA?", "definition"),
    ],
)
async def test_real_gemma_response(question, kind):
    pipeline = buildPipeline(Settings(generator="ollama"))
    response = await pipeline.answer(RagRequest(question=question))
    assert response.generation_mode == "ollama", response.warnings
    assert response.status == "answered"
    assert response.sources
    assert response.question_type == kind
    if kind == "definition":
        assert response.guidance is None and response.booking_suggestion is None
        assert all(
            source.provenance == "public_education" for source in response.sources
        )


# Frozen before the source coverage fix. Each conversation starts with empty context.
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
            "replace_debit",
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
            if not source or (source == "mock-debit" and purpose is None):
                assert result.guidance is result.resolved_task is None, question
                assert not result.clarification_choices, question
            task, topic = result.resolved_task, result.resolved_topic
            history.extend(
                [
                    ConversationTurn(role="user", content=question),
                    ConversationTurn(role="assistant", content=result.answer),
                ]
            )
