"""Regression checks for detail coverage, normalization and scoped negation."""

import pytest
from td_rag.intent import resolveIntent
from td_rag.questions import normalizeQuery, requestedQuestion
from td_rag.schemas import RagRequest


@pytest.mark.parametrize(
    "question",
    [
        "Can I open a chequing account jointly with my spouse?",
        "How soon will a replacement debit card arrive?",
        "Can I open a TFSA while living abroad?",
        "What initial deposit is required for a chequing account?",
        "Can I use my passport for this TFSA appointment?",
        "Is the branch open on Saturday?",
    ],
)
async def test_missing_policy_details_do_not_reach_generation(make_pipeline, question):
    pipeline = make_pipeline()
    response = await pipeline.answer(RagRequest(question=question))
    assert response.status == "unsupported"
    assert response.sources == []
    assert pipeline.retriever.queries == []


async def test_excluded_topic_does_not_block_requested_procedure(make_pipeline):
    response = await make_pipeline(task="open_chequing").answer(
        RagRequest(
            question="I don't want information about fees. How do I open a checking account?"
        )
    )
    assert response.status == "answered"
    assert response.resolved_task == "open_chequing"


@pytest.mark.parametrize(
    "question",
    [
        "Is there no fee for opening a chequing account?",
        "I do not want to know about fees, but what is the TFSA contribution limit?",
        "How do I open a chequing account and what does it cost?",
    ],
)
async def test_active_unsupported_questions_are_not_erased(make_pipeline, question):
    result = await make_pipeline().answer(RagRequest(question=question))
    assert result.status == "unsupported"


def test_aliases_change_query_not_user_question():
    request = RagRequest(question="Can a machine give me banknotes?")
    hint = resolveIntent(request)
    assert hint.query == "can a atm give me cash withdrawal"
    assert request.question == "Can a machine give me banknotes?"
    assert normalizeQuery("tax-free savings account") == "TFSA"


def test_only_explicit_exclusion_clauses_are_removed():
    question = "I don't want to know about fees but I need the eligibility rules."
    assert "eligibility" in requestedQuestion(question)
    assert "fees" not in requestedQuestion(question)


async def test_followup_without_context_requests_clarification(make_pipeline):
    pipeline = make_pipeline()
    response = await pipeline.answer(RagRequest(question="Can you help me with that?"))
    assert response.status == "clarification_needed"
    assert not pipeline.retriever.queries


def test_normalize_inflection_and_action_aliases_without_erasing_negation():
    assert (
        normalizeQuery("I cannot get into my banking profile")
        == "I cannot sign in to online banking"
    )
    assert normalizeQuery("Explain savings accounts") == "Explain savings account"
    assert normalizeQuery("Do not take out cash") == "Do not withdraw cash"
    assert (
        normalizeQuery("My login does not work")
        == "My online banking sign-in does not work"
    )
