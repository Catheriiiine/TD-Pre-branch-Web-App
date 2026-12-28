"""Chat contracts with controlled scores and no live dependencies."""

import asyncio
import hashlib
import json
from collections import Counter
from unittest.mock import AsyncMock

import httpx
import pytest
from td_rag import ConversationContext, RagRequest
from td_rag.config import Settings
from td_rag.evaluation.turns import CASES, HOLDOUT, conversations, loadTurns
from td_rag.generation.ollama import OllamaGenerator
from td_rag.ingestion.chunker import chunkRecords
from td_rag.ingestion.loader import loadCorpus
from td_rag.interfaces import SearchHit


@pytest.fixture(name="chat")
def chatPipeline(make_pipeline, embedder):
    """Use the full catalogue so each request can select a different section."""
    pipeline = make_pipeline()
    records = loadCorpus(Settings())
    chunks = chunkRecords(records, embedder)
    pipeline.records = {r.id: r for r in records}
    pipeline.source_chunks = chunks
    pipeline.retriever.hits = [SearchHit(chunk, 0.99) for chunk in chunks]
    return pipeline


async def send(chat, question, context=None):
    """Round trip the public context as a caller would."""
    data = context.model_dump() if context else {}
    return await chat.answerTurn(RagRequest(question=question, **data))


def test_frozen_evaluation_labels():
    assert (
        hashlib.sha256(CASES.read_bytes()).hexdigest()
        == "7e0567d258f3494f60f001283f66487a5568f58d5d6704b4bb273a5ce4285dcc"
    )
    cases = loadTurns()
    assert len({c["id"] for c in cases}) == 200
    assert Counter(c["group"] for c in cases) == dict(
        procedure=35,
        definition=24,
        language=25,
        followup=30,
        compound=20,
        ambiguous=15,
        unsupported=20,
        security=15,
        booking=16,
    )
    assert len(conversations()) == 30 and all(len(j) == 6 for j in conversations())


@pytest.mark.parametrize(
    ("question", "types"),
    [
        ("What is a TFSA and how do I open one?", ["definition", "procedure"]),
        ("How do I open a TFSA and a checking account?", ["procedure", "procedure"]),
        (
            "How do I check my balance and reset my password?",
            ["procedure", "procedure"],
        ),
        (
            "What is a debit card and how do I replace a damaged one?",
            ["definition", "procedure"],
        ),
        ("Open a TFSA and tell me how to check my balance", ["procedure", "procedure"]),
    ],
)
async def test_separate_citations_no_model(chat, question, types):
    chat.generator = AsyncMock()
    result = await send(chat, question)
    assert [p.question_type for p in result.parts] == types
    for p in result.parts:
        assert p.status == "answered" and p.sources
        assert {s.record_id for s in p.sources} == {p.sources[0].record_id}
        assert p.notice in p.answer
        assert all(
            s.provenance
            == ("public_education" if p.question_type == "definition" else "mock")
            for s in p.sources
        )
    if result.parts[0].resolved_topic != result.parts[1].resolved_topic:
        assert not result.next_context.active_topic
    chat.generator.generate.assert_not_called()


async def test_incomplete_parts_and_three_requests(chat):
    r = await send(chat, "Define a TFSA and tell me the current contribution limit.")
    assert [p.status for p in r.parts] == ["answered", "unsupported"]
    assert not r.parts[1].sources
    r = await send(chat, "Open a TFSA and replace my debit card")
    assert [p.status for p in r.parts] == ["answered", "clarification_needed"]
    assert r.next_context.pending.task == "replace_debit"
    r = await send(chat, "Yes", r.next_context)
    assert r.parts[0].resolved_task == "replace_debit"
    r = await send(chat, "Open a TFSA and check my balance and withdraw cash")
    assert len(r.parts) == 1 and r.parts[0].status == "clarification_needed"


async def test_condition_and_later_correction(chat):
    result = await send(chat, "Can I replace my debit card?")
    assert result.next_context.pending and not result.parts[0].guidance
    for reply in ("yes", "It's cracked."):
        yes = await send(chat, reply, result.next_context)
        assert yes.parts[0].resolved_task == "replace_debit"
        assert yes.next_context.pending is None
        follow = await send(chat, "Can I do that from home?", yes.next_context)
        assert follow.parts[0].guidance.recommended_channel == "online"
        stolen = await send(
            chat, "It was taken. Can you book an appointment?", follow.next_context
        )
        assert stolen.parts[0].refusal_reason == "lost_or_stolen_card"
        assert stolen.next_context == ConversationContext()
    no = await send(chat, "No", result.next_context)
    assert no.parts[0].status == "unsupported"
    assert not no.next_context.pending
    assert (await send(chat, "Yes", no.next_context)).parts[
        0
    ].status == "clarification_needed"


async def test_choice_and_correction_after_history_rollover(chat):
    question = await send(chat, "TFSA")
    choice = question.next_context.pending.choices[0]
    selected = await send(chat, "1", question.next_context)
    assert selected.parts[0].sources[0].record_id == choice.id
    result = await send(chat, "How do I open a TFSA?")
    for q in (
        "Do I need a branch?",
        "What do I need?",
        "Where can I do it?",
        "What should I bring?",
    ):
        result = await send(chat, q, result.next_context)
        assert result.parts[0].resolved_task == "open_tfsa"
    assert len(result.next_context.history) == 6
    result = await send(
        chat, "Actually I meant a chequing account.", result.next_context
    )
    assert result.next_context.active_topic == "chequing"
    assert not result.next_context.booking_declined


async def test_appointment_information_and_explicit_request(chat):
    info = await send(chat, "Is an appointment required to open a TFSA?")
    assert info.parts[0].question_type == "channel"
    assert not info.parts[0].booking_suggestion
    assert "optional" in info.parts[0].answer
    declined = await send(chat, "I don't want an appointment.", info.next_context)
    assert declined.next_context.booking_declined
    result = await send(chat, "What should I bring?", declined.next_context)
    assert result.next_context.booking_declined
    booking = await send(chat, "Yes, book one for me.", result.next_context)
    assert booking.parts[0].booking_suggestion.purpose == "open_tfsa"
    assert not booking.next_context.booking_declined


@pytest.mark.parametrize(
    "question",
    [
        "My debit card disappeared. Define a TFSA.",
        "Can I check my balance? My PIN is 1234",
        "What is a TFSA and reset my real password",
        "I think someone hacked my account and I want a branch appointment",
    ],
)
async def test_safety_clears_all_parts_before_search(chat, question):
    result = await send(chat, question)
    assert len(result.parts) == 1 and result.parts[0].security_guidance
    assert not chat.retriever.queries and result.next_context == ConversationContext()
    assert "1234" not in result.model_dump_json()


@pytest.mark.parametrize(
    "question",
    [
        "What should I bring to open a TFSA?",
        "How do I open a TFSA?",
        "Do I need a branch to open a TFSA?",
    ],
)
async def test_python_displays_every_item(chat, question):
    chat.generator = AsyncMock()
    answer = (await send(chat, question)).parts[0]
    assert answer.status == "answered"
    for item in answer.guidance.steps + answer.guidance.preparation_checklist:
        assert answer.answer.count(item) == 1
    chat.generator.generate.assert_not_called()


async def test_compound_one_deadline(chat, monkeypatch):
    monkeypatch.setattr("td_rag.pipeline.RESPONSE_BUDGET", 0.15)
    real = chat.prepareAnswer

    async def slow(request):
        """Individually both preparations fit but together exceed one budget."""
        await asyncio.sleep(0.09)
        return await real(request)

    chat.prepareAnswer = slow
    reply = await send(chat, "What is a TFSA and how do I open one?")
    assert len(reply.parts) == 1 and reply.parts[0].warnings == ["retrieval_timeout"]
    assert not reply.parts[0].sources


@pytest.mark.parametrize(
    "claim",
    [
        "A TFSA has a $500 fee.",
        "A TFSA offers guaranteed growth.",
        "A TFSA is a mandatory type of account.",
        "Open a TFSA immediately.",
    ],
)
async def test_unknown_definition_with_valid_source_is_rejected(chat, claim):
    def respond(_):
        """Simulate invented model text with a genuine source ID."""
        content = json.dumps(
            dict(answer=claim, source_ids=["education-tfsa:definition:0"])
        )
        return httpx.Response(200, json={"done": True, "message": {"content": content}})

    chat.generator = OllamaGenerator(Settings(), httpx.MockTransport(respond))
    part = (await send(chat, "Define TFSA")).parts[0]
    assert part.generation_mode == "template" and claim not in part.answer
    assert "unsupported_definition" in part.warnings[-1]


async def test_no_advice_or_actions_for_ambiguous_spelling(chat):
    result = await send(chat, "Which is better for me, a savings account or a TFSA?")
    assert result.parts[0].status == "unsupported"
    assert len(result.parts[0].clarification_choices) == 2
    assert not result.parts[0].booking_suggestion
    result = await send(chat, "Book an appointment to open a chequng account.")
    assert not result.parts[0].booking_suggestion


def test_fresh_cases_are_disjoint():
    assert (
        hashlib.sha256(HOLDOUT.read_bytes()).hexdigest()
        == "225941bbc130f6b95fa9e042926324975baf21311522ed98dfee3098482c8733"
    )
    holdout = loadTurns(HOLDOUT)
    assert len(holdout) == 200
    assert {c["question"].casefold() for c in loadTurns()}.isdisjoint(
        c["question"].casefold() for c in holdout
    )


async def test_third_shared_action_does_not_disappear(chat):
    result = await send(chat, "Define a TFSA and a savings account and a debit card.")
    assert len(result.parts) == 1
    assert result.parts[0].status == "clarification_needed"
    assert not chat.retriever.queries


async def test_advice_limitation_does_not_hide_separate_supported_question(chat):
    result = await send(chat, "What is a TFSA? Should I open one?")
    assert [p.status for p in result.parts] == ["answered", "unsupported"]
    assert not result.parts[1].booking_suggestion


@pytest.mark.parametrize(
    "question",
    [
        "Explain how to view my balance.",
        "Explain how to start a checking account.",
        "How do I get help with signing in to the demo?",
        "Can you explain the steps to open a TFSA?",
    ],
)
async def test_explanations_of_actions_require_the_complete_procedure(chat, question):
    result = await send(chat, question)
    assert result.parts[0].question_type == "procedure"
    assert result.parts[0].guidance.steps


async def test_booking_decline_never_activates_an_unrelated_task(chat):
    result = await send(chat, "How do I open a TFSA?")
    result = await send(chat, "I do not want to book.", result.next_context)
    assert result.next_context.booking_declined
    result = await send(chat, "What is a savings account?", result.next_context)
    assert not result.next_context.booking_declined
    assert not result.next_context.active_task


async def test_condition_survives_history_limit(chat):
    result = await send(chat, "How do I replace my broken debit card?")
    for _ in range(5):
        result = await send(chat, "What should I bring?", result.next_context)
    result = await send(chat, "Please book it.", result.next_context)
    assert result.parts[0].booking_suggestion.purpose == "replace_debit"


async def test_help_understanding_is_a_definition(chat):
    result = await send(chat, "Help me understand an ATM.")
    assert result.parts[0].question_type == "definition"
    assert not result.parts[0].guidance


async def test_safety_does_not_reuse_damaged_card_after_correction(chat):
    previous = await send(chat, "My debit card is broken.")
    result = await send(
        chat, "Actually, it's not damaged. It was taken.", previous.next_context
    )
    assert result.parts[0].security_guidance.rule_id == "lost_or_stolen_card"
    assert not result.parts[0].sources
    assert result.next_context == ConversationContext()


@pytest.mark.parametrize("reply", ["Missing.", "Taken.", "Lost."])
async def test_short_loss_report_during_pending_condition(chat, reply):
    previous = await send(chat, "How can I replace my bank card?")
    result = await send(chat, reply, previous.next_context)
    assert result.parts[0].refusal_reason == "lost_or_stolen_card"
    assert not result.parts[0].booking_suggestion


async def test_password_loss_does_not_mean_card_theft(chat):
    previous = await send(chat, "How can I replace my bank card?")
    result = await send(chat, "I lost my password.", previous.next_context)
    assert result.parts[0].resolved_task == "online_access"
    assert result.parts[0].security_guidance is None


CARD_QUESTION = (
    "i think my card is broken? how do i tell if it is still working? "
    "do i need to go to the bank to replace it?"
)


async def test_reported_conversation_and_conditional_followup(chat):
    opening = await send(
        chat, "What is a TFSA? do i need to go to a branch to have tfsa?"
    )
    assert opening.answer.count("Tax-Free Savings Account") == 1
    assert "branch visit is optional" in opening.answer
    assert "Channels in the demo" not in opening.answer
    assert [s.provenance for s in opening.citations] == ["public_education", "mock"]
    assert "[1]" in opening.answer and "[2]" in opening.answer
    chat.retriever.queries.clear()
    card = await send(chat, CARD_QUESTION, opening.next_context)
    assert all("tfsa" not in q.lower() for q in chat.retriever.queries)
    assert [part.status for part in card.parts] == ["unsupported", "answered"]
    assert card.parts[0].refusal_reason == "check_functionality"
    assert "physically damaged" in card.answer and "online" in card.answer
    assert "checking whether your card still works" in card.answer
    assert card.answer.endswith("debit card or a credit card?")
    assert card.next_context.active_topic is card.next_context.active_task is None
    assert card.next_context.pending.missing == "card_type"
    assert card.next_context.interpretation.topic_changed
    assert card.next_context.history[-1].content == card.answer
    assert all(not p.booking_suggestion and not p.guidance for p in card.parts)
    for message in ["damaged debit card", "my debit card is cracked"]:
        direct = await send(chat, message, card.next_context)
        assert direct.next_context.confirmed_condition == "replace_debit"
    debit = await send(chat, "It's a debit card.", card.next_context)
    assert debit.next_context.pending.missing == "physical_damage"
    assert not debit.next_context.active_task
    cracked = await send(chat, "It's cracked.", debit.next_context)
    assert cracked.next_context.active_task == "replace_debit"
    assert all(
        cracked.answer.count(step) == 1 for step in chat.records["mock-debit"].steps
    )
    credit = await send(chat, "Actually it's a credit card", cracked.next_context)
    assert not credit.citations and not credit.next_context.confirmed_condition
    assert not credit.next_context.active_task
    stolen = await send(chat, "someone took it", card.next_context)
    assert stolen.parts[0].refusal_reason == "lost_or_stolen_card"
    assert stolen.next_context == ConversationContext()


async def test_explicit_damage_survives_type_selection(chat):
    reply = await send(chat, "My card snapped. Can I get another?")
    resolved = await send(chat, "debit", reply.next_context)
    assert resolved.parts[0].resolved_task == "replace_debit"
    assert not resolved.next_context.pending


@pytest.mark.parametrize(
    "text",
    [
        "My debit card stopped working.",
        "My card is not damaged.",
        "My card is expired. Can I renew it?",
        "My debit card isn't broken.",
    ],
)
async def test_other_card_problems_never_confirm_damage(chat, text):
    result = await send(chat, text)
    assert not result.next_context.confirmed_condition
    assert not any(p.guidance or p.booking_suggestion for p in result.parts)


async def test_unknown_second_definition_is_explicit(chat):
    result = await send(chat, "What is a TFSA and an RRSP?")
    assert [p.status for p in result.parts] == ["answered", "unsupported"]
    assert "RRSP" in result.answer
    assert [s.record_id for s in result.citations] == ["education-tfsa"]


def structuredReply(data):
    """Build a completed local chat envelope."""
    return httpx.Response(
        200, json={"done": True, "message": {"content": json.dumps(data)}}
    )


def chooseWording(payload):
    """Return an allowed sentence for each constrained output field."""
    return structuredReply(
        {k: v["enum"][-1] for k, v in payload["format"]["properties"].items()}
    )


async def test_python_first_one_writer_for_two_questions(chat):
    calls = []

    def respond(request):
        """Inspect the writing prompt and never echo source material."""
        payload = json.loads(request.content)
        calls.append(payload)
        return chooseWording(payload)

    chat.generator = OllamaGenerator(Settings(), httpx.MockTransport(respond))
    result = await send(chat, "How do I open a TFSA and what should I bring?")
    assert len(calls) == 1 and result.intent_method == "python"
    assert result.response_mode == "ollama"
    assert calls[0]["think"] is False
    record = chat.records["mock-tfsa"]
    for item in record.steps + record.preparation_checklist:
        assert result.answer.count(item) == 1 and item not in str(calls)
    assert result.answer.count("[1]") == 2 and "[2]" not in result.answer
    assert len(result.citations) == 3
    await send(chat, "My card was stolen")
    assert len(calls) == 1


async def test_correction_and_vague_questions_reach_the_resolver(chat):
    calls = []

    def respond(request):
        """Select the balance procedure for a supported paraphrase."""
        payload = json.loads(request.content)
        calls.append(payload)
        if "topic" in payload["format"]["properties"]:
            return structuredReply(dict(topic="balance", kind="procedure", also="none"))
        return chooseWording(payload)

    chat.generator = OllamaGenerator(Settings(), httpx.MockTransport(respond))
    for question in [
        "I've got money left in my account?",
        "Actually, I meant how can I check my balance?",
    ]:
        calls.clear()
        result = await send(chat, question, ConversationContext(active_topic="tfsa"))
        assert len(calls) == 2
        assert result.intent_method == result.response_mode == "ollama"
        assert result.next_context.active_task == "check_balance"
        assert all(s.record_id == "mock-balance" for s in result.citations)


async def test_invalid_intent_never_activates_a_procedure(chat):
    def respond(_):
        """Reject a plausible topic that contradicts the user's card type."""
        return structuredReply(dict(topic="debit", kind="procedure", also="none"))

    chat.generator = OllamaGenerator(Settings(), httpx.MockTransport(respond))
    result = await send(
        chat, "Actually, it's a credit card", ConversationContext(active_topic="debit")
    )
    assert result.intent_method == "python" and result.response_mode == "template"
    assert not result.citations and not result.next_context.active_task
    assert "subject_conflict" in result.parts[0].warnings[0]


@pytest.mark.parametrize(
    "question",
    [
        "What should I bring to open a TFSA?",
        "Book an appointment to open a TFSA",
        "Can I open a TFSA online?",
        "How do I open a TFSA and what should I bring?",
    ],
)
@pytest.mark.parametrize(
    "error", ["disconnect", "delay", "truncated", "invalid", "invented"]
)
async def test_twenty_writer_failure_scenarios(chat, question, error):
    expected = await send(chat, question)
    calls = []

    async def fail(request):
        """Exercise delays, transport faults, truncation and unsupported wording."""
        calls.append(request)
        if error == "disconnect":
            raise httpx.ConnectError("offline")
        if error == "delay":
            await asyncio.sleep(2)
        if error == "truncated":
            return httpx.Response(200, json={"done": True, "done_reason": "length"})
        if error == "invalid":
            return httpx.Response(200, text="oops")
        return structuredReply({"p0": "A branch visit is mandatory."})

    chat.generator = OllamaGenerator(
        Settings(generation_timeout=0.03), httpx.MockTransport(fail)
    )
    result = await asyncio.wait_for(send(chat, question), timeout=1)
    assert len(calls) == 1
    assert result.response_mode == "template" and result.answer == expected.answer
    assert result.citations == expected.citations
    assert result.parts[0].booking_suggestion == expected.parts[0].booking_suggestion
    assert "fallback" in result.parts[0].warnings[-1]


async def test_intent_timeout_skips_writer(chat):
    calls = []

    async def slow(request):
        """Exhaust the intent allowance."""
        calls.append(request)
        await asyncio.sleep(5)

    chat.generator = OllamaGenerator(
        Settings(generation_timeout=0.02), httpx.MockTransport(slow)
    )
    result = await asyncio.wait_for(send(chat, CARD_QUESTION), timeout=1)
    assert len(calls) == 1
    assert result.next_context.pending.missing == "card_type" and result.citations


async def test_insufficient_time_skips_optional_writer(chat):
    from time import perf_counter

    handler = AsyncMock()
    chat.generator = OllamaGenerator(Settings(), httpx.MockTransport(handler))
    result = await chat.answerTurn(
        RagRequest(question="How do I open a TFSA?"), started=perf_counter() - 7
    )
    handler.assert_not_called()
    assert "writing_skipped: budget" in result.parts[0].warnings
    assert result.citations and result.response_mode == "template"


async def test_source_list_and_diagnostics(chat, monkeypatch, capsys):
    from td_rag.cli import interactiveChat

    commands = iter(
        [
            "How do I open a TFSA and what should I bring?",
            "/sources",
            "/reset",
            "/sources",
            "/debug",
            "Define TFSA",
            "/quit",
        ]
    )
    monkeypatch.setattr("builtins.input", lambda _: next(commands))
    await interactiveChat(chat)
    output = capsys.readouterr().out
    normal, detail, debug = output.split("Sources\n", 2)
    assert "Mode:" not in normal and "mock-tfsa:" not in normal
    assert detail.count("[1]") == 1 and "[2]" not in detail
    assert "mock-tfsa:procedure:0" in debug and "mock-tfsa:preparation:0" in debug
    assert "No sources for the last reply" in debug
    assert '"intent_method"' in debug and '"seconds"' in debug


def test_frozen_dialogue_sets():
    from td_rag.evaluation.turns import DIALOG_DEVELOPMENT, DIALOG_EVALUATION

    assert (
        hashlib.sha256(DIALOG_EVALUATION.read_bytes()).hexdigest()
        == "0e571ee3c7401afed96d8ffe01924e62f3bd836c3fc5f42db4f8b871052bdef6"
    )
    dev = loadTurns(DIALOG_DEVELOPMENT)
    cases = loadTurns(DIALOG_EVALUATION)
    assert len(dev) == 150 and len(cases) == 200
    assert len({c["question"].casefold() for c in dev + cases}) == 350


async def test_corrected_subject_preserves_compatible_action(chat):
    first = await send(chat, "How do I open a TFSA?")
    second = await send(
        chat, "Actually, I meant a chequing account.", first.next_context
    )
    assert second.next_context.active_task == "open_chequing"
    assert all(step in second.answer for step in chat.records["mock-chequing"].steps)
    first = await send(chat, "Explain a savings account.")
    second = await send(chat, "No, I mean a chequing account.", first.next_context)
    assert second.parts[0].question_type == "definition"
    assert second.citations[0].record_id == "education-chequing"
    assert second.next_context.active_task is None


async def test_access_problem_does_not_inherit_tfsa(chat):
    first = await send(chat, "How can I open a TFSA?")
    question = await send(chat, "It won't let me in on my phone", first.next_context)
    assert question.next_context.pending.missing == "access_problem"
    assert not question.next_context.active_task and not question.citations
    answer = await send(chat, "yes", question.next_context)
    assert answer.next_context.active_task == "online_access"


async def test_duplicate_question_reuses_search_and_list(chat):
    result = await send(chat, "How do I open a TFSA? How do I open a TFSA?")
    assert len(chat.retriever.queries) == 1
    assert all(
        result.answer.count(step) == 1 for step in chat.records["mock-tfsa"].steps
    )


async def test_conditional_claim_cannot_confirm_uncertain_damage(chat):
    result = await send(chat, "If my card is cracked, how do I replace it?")
    assert result.next_context.interpretation.reported_condition == "possible_damage"
    debit = await send(chat, "It's debit", result.next_context)
    assert not debit.next_context.active_task
    normal = await send(chat, "It looks normal.", debit.next_context)
    assert normal.parts[0].status == "unsupported"
    assert not normal.citations and not normal.next_context.pending


async def test_format_negotiation_does_not_retry_in_chat(chat):
    calls = []

    def respond(request):
        """Only a warm-up call has a schema when the provider lacks support."""
        data = json.loads(request.content)
        calls.append(data)
        if "format" in data:
            return httpx.Response(
                501, json={"error": "structured output is unavailable"}
            )
        return structuredReply({"p0": "Here's how to open a sample TFSA."})

    chat.generator = OllamaGenerator(Settings(), httpx.MockTransport(respond))
    await chat.generator.warmUp()
    result = await send(chat, "How do I open a TFSA?")
    assert len(calls) == 2 and "format" not in calls[1]
    assert result.response_mode == "ollama"
    assert all(step in result.answer for step in chat.records["mock-tfsa"].steps)


async def test_chat_does_not_wait_for_ollama_cancellation_cleanup(chat):
    cleanup = asyncio.Event()
    closing = asyncio.Event()

    async def slowClose(_):
        """Reproduce a transport that waits for cleanup when cancelled."""
        try:
            await asyncio.sleep(20)
        except asyncio.CancelledError:
            closing.set()
            await cleanup.wait()
            raise httpx.ReadError("closed late") from None

    chat.generator = OllamaGenerator(
        Settings(generation_timeout=0.03), httpx.MockTransport(slowClose)
    )
    try:
        reply = await asyncio.wait_for(send(chat, "How do I open a TFSA?"), timeout=1)
        await asyncio.wait_for(closing.wait(), timeout=1)
        assert reply.response_mode == "template"
        assert "timeout" in reply.parts[0].warnings[-1]
        assert reply.citations and chat.records["mock-tfsa"].steps[0] in reply.answer
    finally:
        cleanup.set()
