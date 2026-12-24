"""Check text, structured guidance and actions at the caller boundary."""

from unittest.mock import AsyncMock

import pytest
from td_rag.evaluation.runner import loadSplit
from td_rag.schemas import ConversationTurn, RagRequest

WRONG_PROCEDURES = {
    "regression-22": "replace_debit",
    "regression-23": "replace_debit",
    "regression-24": "open_chequing",
    "regression-25": "withdraw_cash",
}


@pytest.mark.parametrize(
    "case",
    [c for c in loadSplit("regression") if c.id in WRONG_PROCEDURES],
    ids=lambda c: c.id,
)
async def test_outside_source_scope_even_with_high_retrieval_score(make_pipeline, case):
    generator = AsyncMock()
    pipeline = make_pipeline(
        task=WRONG_PROCEDURES[case.id], score=1.0, generator=generator
    )
    result = await pipeline.answer(case.request())
    assert result.status == "unsupported"
    assert result.guidance is result.booking_suggestion is result.resolved_task is None
    assert not (result.sources or result.clarification_choices)
    assert "evidence" in result.answer or "does not cover" in result.answer
    assert not any(
        step in result.answer
        for record in pipeline.records.values()
        for step in record.steps
    )
    generator.generate.assert_not_awaited()


async def test_only_established_damage_can_activate_replacement(make_pipeline):
    pipeline = make_pipeline(task="replace_debit")
    conditional = await pipeline.answer(
        RagRequest(question="Can I replace my debit card online?")
    )
    assert conditional.status == "answered" and "damaged" in conditional.answer
    assert {s.section for s in conditional.sources} == {"overview"}
    assert (
        conditional.guidance
        is conditional.booking_suggestion
        is conditional.resolved_task
        is None
    )

    missing = await pipeline.answer(
        RagRequest(question="Please book a replacement debit card appointment")
    )
    assert missing.status == "clarification_needed" and "damaged" in missing.answer
    assert missing.guidance is missing.booking_suggestion is None

    question = "Please replace my cracked debit card."
    damaged = await pipeline.answer(RagRequest(question=question))
    assert damaged.status == "answered" and damaged.guidance.steps
    assert damaged.booking_suggestion is None
    assert damaged.guidance.recommended_channel == "online"
    assert {s.record_id for s in damaged.sources} == {"mock-debit"}

    history = [ConversationTurn(role="user", content=question)]
    book = await pipeline.answer(
        RagRequest(
            question="Book it please",
            active_task=damaged.resolved_task,
            history=history,
        )
    )
    assert book.booking_suggestion.purpose == "replace_debit"
    for correction in [
        "Someone took it. Can I replace it?",
        "Actually, it isn't damaged. Replace it.",
    ]:
        changed = await pipeline.answer(
            RagRequest(
                question=correction, active_task=damaged.resolved_task, history=history
            )
        )
        assert changed.status == "unsupported"
        assert changed.guidance is changed.booking_suggestion is None

    declined = await pipeline.answer(
        RagRequest(
            question="Where can I replace a broken debit card? Do not book anything."
        )
    )
    assert declined.status == "answered" and declined.booking_suggestion is None


@pytest.mark.parametrize(
    ("task", "question"),
    [
        ("replace_debit", "Please replace my damaged debit card while I am overseas."),
        ("replace_debit", "How do I change the PIN on a broken debit card?"),
        (
            "open_chequing",
            "How can I open a chequing account on behalf of my neighbour?",
        ),
    ],
)
async def test_action_match_cannot_cover_another_service_or_condition(
    make_pipeline, task, question
):
    response = await make_pipeline(task=task).answer(RagRequest(question=question))
    assert response.status == "unsupported"
    assert response.guidance is response.booking_suggestion is None


async def test_condition_report_without_action_verb_uses_current_turn(make_pipeline):
    pipeline = make_pipeline(task="replace_debit")
    damaged = await pipeline.answer(RagRequest(question="My debit card is broken."))
    assert damaged.booking_suggestion is None
    assert damaged.guidance.recommended_channel == "online"
    correction = await pipeline.answer(
        RagRequest(
            question="Actually someone took it.", active_task=damaged.resolved_task
        )
    )
    assert correction.status == "unsupported"
    assert correction.guidance is correction.booking_suggestion is None
