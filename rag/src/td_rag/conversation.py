"""Plan up to two requests and return bounded state to the caller."""

import re
from time import perf_counter
from typing import TYPE_CHECKING

from td_rag.catalog import KnowledgeCatalog
from td_rag.config import MAX_HISTORY, MAX_MESSAGE
from td_rag.coverage import phraseMatches
from td_rag.generation.chat import ChatInference
from td_rag.generation.composer import ResponseComposer
from td_rag.generation.ollama import OllamaGenerator
from td_rag.generation.validation import definitionOptions
from td_rag.intent import ADVICE, NEGATED_BOOKING, resolveIntent
from td_rag.interpretation.planner import (
    CARD_TYPE,
    CONDITIONAL_QUERY,
    CORRECTION,
    REPLACEMENT,
    Planner,
    cardSelection,
    cleanQuestion,
    independent,
    scopedRequest,
)
from td_rag.questions import requestedQuestion
from td_rag.schemas import (
    ConversationContext,
    ConversationTurn,
    InterpretedRequest,
    MessageInterpretation,
    PendingClarification,
    RagRequest,
    RagResponse,
    RagTurnResponse,
)
from td_rag.security import safetyReason, safetyResponse
from td_rag.timing import rankings

if TYPE_CHECKING:
    from td_rag.pipeline import RagPipeline

MAX_REQUESTS = 2
MAX_CONDITION_WORDS = 4
BOUNDARY = re.compile(r"(?:\s+(?:and(?: also)?|also|then|plus)\s+|[?!.;]+\s*)", re.I)
NEW_REQUEST = re.compile(
    r"^(?:please )?(?:how|what|where|which|do|can|could|is|are|should|must|would|will|"
    r"explain|define|tell|open|apply|replace|check|view|withdraw|reset|book|"
    r"schedule|prepare|get|show|help|i (?:need|want))\b",
    re.I,
)
SHARED = re.compile(r"\b(open|define|explain|what is|what are|replace)\b", re.I)


def splitRequests(question: str, catalog: KnowledgeCatalog) -> list[str]:
    """Separate requests while keeping conditions and negative qualifiers attached."""
    text = requestedQuestion(question)
    fragments = BOUNDARY.split(text)
    current = fragments[0].strip(" ,")
    parts = []
    for fragment in fragments[1:]:
        right = re.sub(r"^(?:also|then|and)\s+", "", fragment.strip(" ,"), flags=re.I)
        shared = SHARED.search(current)
        actionable = bool(
            NEW_REQUEST.match(current)
            or shared
            or re.search(r"\b(?:steps|process|need|want|would like)\b", current, re.I)
        )
        if not right:
            continue
        if (
            actionable
            and NEW_REQUEST.match(right)
            and not re.match(NEGATED_BOOKING, right.casefold())
        ):
            parts.append(current)
            current = right
        elif (
            shared
            and not ADVICE.search(current.casefold())
            and (
                catalog.matchTopics(right)
                or re.fullmatch(r"(?:(?:a|an) )?[a-zA-Z]{2,7}", right)
                and shared.group().lower()
                in {"define", "what is", "what are", "explain"}
            )
            and catalog.matchTopics(current)
            and not re.search(NEGATED_BOOKING, right.casefold())
        ):
            parts.append(current)
            current = shared.group() + " " + right
        else:
            current = f"{current}. {right}"
        if len(parts) >= MAX_REQUESTS:
            break
    return [*parts, current] if parts else [text or question]


def resolvePending(
    request: RagRequest, pipeline: "RagPipeline"
) -> RagRequest | RagResponse:
    """Bind a selection or short answer only to the immediately preceding prompt."""
    pending = request.pending
    if not pending:
        return request
    if pending.missing == "card_type":
        return cardSelection(request)
    text = requestedQuestion(request.question).casefold()
    if pending.missing == "access_problem":
        if text in {"yes", "yep", "yes please", "yes i am"}:
            return RagRequest(question=pending.question)
        if text in {"no", "nope"}:
            return RagResponse(
                status="clarification_needed", answer="What are you trying to access?"
            )
    for index, choice in enumerate(pending.choices, 1):
        if text == str(index):
            return request.model_copy(
                update={"question": choice.question, "pending": None}
            )
    if not pending.task:
        return request
    record = next(
        (
            r
            for r in pipeline.records.values()
            if r.task == pending.task and r.topic == pending.topic
        ),
        None,
    )
    if (
        not record
        or not record.scope.condition
        or pending.topic != request.active_topic
    ):
        return request
    condition = record.scope.condition
    if text in {
        "no",
        "nope",
        "no it isn't",
        "no it is not",
        "it looks normal",
        "looks normal",
        "it isn't",
        "it is not",
    }:
        return RagResponse(
            status="unsupported",
            answer="The available replacement procedure requires physical damage.",
        )
    if text in {"yes", "yes it is", "yes please", "yep"} or (
        phraseMatches(text, condition.phrases)
        and not re.search(r"\b(?:not|no|isn't|never)\b", text)
        and not set(pipeline.catalog.matchTopics(text)) - {record.topic}
        and not NEW_REQUEST.match(text)
        and len(text.split()) <= MAX_CONDITION_WORDS
    ):
        return request.model_copy(
            update={
                "question": pending.question,
                "pending": None,
                "active_task": record.task,
                "confirmed_condition": record.task,
            }
        )
    return request


def nextContext(
    request: RagRequest,
    parts: list[RagResponse],
    catalog: KnowledgeCatalog,
    answer: str,
    interpretation: MessageInterpretation,
) -> ConversationContext:
    """Avoid choosing an implicit subject after unrelated answers or safety events."""
    if any(part.security_guidance for part in parts):
        return ConversationContext()
    pending = next((p.pending for p in parts if p.pending), None)
    topics = {p.resolved_topic for p in parts if p.resolved_topic}
    topic = None
    if pending:
        topic = pending.topic
    elif len(topics) == 1 and (
        len(parts) == 1 or all(p.status == "answered" for p in parts)
    ):
        topic = next(iter(topics))
    task = next(
        (
            p.resolved_task
            for p in reversed(parts)
            if p.resolved_task and p.resolved_topic == topic
        ),
        None,
    )
    if pending and pending.task:
        task = None
    history = [turn for turn in request.history if not safetyReason(turn.content)]
    history.extend(
        [
            ConversationTurn(role="user", content=request.question),
            ConversationTurn(
                role="assistant",
                content=answer[:MAX_MESSAGE],
            ),
        ]
    )
    same = topic and topic == (
        request.active_topic or catalog.topicForTask(request.active_task)
    )
    declined = bool(
        (same and request.booking_declined)
        or re.search(NEGATED_BOOKING, request.question.casefold().replace("’", "'"))
    )
    return ConversationContext(
        interpretation=interpretation,
        active_task=task,
        active_topic=topic,
        pending=pending,
        confirmed_condition=task
        if task and request.confirmed_condition == task
        else None,
        booking_declined=bool(
            topic and declined and not any(p.booking_suggestion for p in parts)
        ),
        history=history[-MAX_HISTORY:],
    )


def standalone(part: RagResponse) -> RagTurnResponse:
    """Clear stale context after safety and timeout responses."""
    return RagTurnResponse(
        parts=[part], answer=part.answer, next_context=ConversationContext()
    )


async def retrievePart(
    planner: Planner, request: RagRequest, item: str | RagResponse
) -> RagResponse:
    """Retrieve once per detail, with one distinct recovery search if interpretation failed."""
    trace = rankings.get()
    if isinstance(item, RagResponse):
        if trace is not None:
            trace.append([])
        return item
    pipeline = planner.pipeline
    unknown_card = (
        "card_type" in planner.interpretation.missing_information
        and item == CONDITIONAL_QUERY
    )
    current = (
        RagRequest(question=item)
        if unknown_card
        else request.model_copy(update={"question": item})
    )
    part = await pipeline.answer(
        current, started=planner.inference.started, chat=True, compound=True
    )
    if unknown_card:
        pending = PendingClarification(question=REPLACEMENT, missing="card_type")
        if part.pending and part.sources and part.resolved_task is None:
            part.pending = pending
            part.resolved_topic = None
            part.answer = part.answer.replace(
                "Is your debit card physically damaged?", CARD_TYPE
            )
        elif "retrieval_timeout" not in part.warnings:
            part = RagResponse(
                status="clarification_needed", answer=CARD_TYPE, pending=pending
            )
    elif part.refusal_reason == "insufficient_evidence" and not planner.attempted:
        hint = resolveIntent(current, pipeline.catalog)
        choice = await planner.classify(current, hint)
        revised = planner.rephrase(current, hint, choice)
        if revised != item:
            if trace is not None:
                trace.pop()
            part = await pipeline.answer(
                current.model_copy(update={"question": revised}),
                started=planner.inference.started,
                chat=True,
                compound=True,
            )
    return part


async def prepareParts(planner: Planner, request: RagRequest) -> list[RagResponse]:
    """Resolve follow-ups between requests without carrying a conflicting subject."""
    pipeline = planner.pipeline
    questions = splitRequests(request.question, pipeline.catalog)
    if len(questions) > MAX_REQUESTS:
        return [
            RagResponse(
                status="clarification_needed",
                answer="Which two requests would you like to handle first?",
            )
        ]
    if requestedQuestion(request.question).casefold() in {
        "yes",
        "no",
        "yep",
        "nope",
        "yes please",
    }:
        return [
            RagResponse(
                status="clarification_needed",
                answer="Which question are you answering?",
            )
        ]
    current = request
    parts = []
    for question in dict.fromkeys(questions):
        current = scopedRequest(
            current.model_copy(update={"question": question}), pipeline
        )
        plan = await planner.plan(current)
        if len(parts) + len(plan) > MAX_REQUESTS:
            return [
                RagResponse(
                    status="clarification_needed",
                    answer="Which two requests would you like to handle first?",
                )
            ]
        for item in plan:
            part = await retrievePart(planner, current, item)
            if part.security_guidance or "retrieval_timeout" in part.warnings:
                return [part]
            parts.append(part)
            if len(questions) > 1:
                current = current.model_copy(
                    update={
                        "active_task": part.resolved_task,
                        "active_topic": part.resolved_topic,
                        "pending": None,
                    }
                )
    return parts


def updateInterpretation(info: MessageInterpretation, parts: list[RagResponse]) -> None:
    """Remember only validated subjects and distinguish candidate and confirmed tasks."""
    for part in parts:
        pending = part.pending
        unknown_card = pending and pending.missing == "card_type"
        checking = part.refusal_reason == "check_functionality"
        info.requests.append(
            InterpretedRequest(
                topic="card" if unknown_card or checking else part.resolved_topic,
                intent="check_functionality" if checking else part.question_type,
                candidate_task="replace_debit"
                if unknown_card
                else part.resolved_task or (pending.task if pending else None),
            )
        )
        if pending:
            missing = pending.missing or (
                "physical_damage" if pending.task == "replace_debit" else "selection"
            )
            if missing not in info.missing_information:
                info.missing_information.append(missing)


async def answerTurn(
    pipeline: "RagPipeline", request: RagRequest, started: float | None = None
) -> RagTurnResponse:
    """Share a single clock across safety, interpretation, retrieval and writing."""
    start = perf_counter() if started is None else started
    reason = safetyReason(
        request.question,
        card_context=request.active_topic == "debit"
        or request.active_task == "replace_debit"
        or bool(request.pending and request.pending.missing == "card_type")
        or bool(
            request.interpretation and "card" in request.interpretation.mentioned_topics
        ),
    )
    if reason:
        return standalone(safetyResponse(reason))
    model = (
        pipeline.generator if isinstance(pipeline.generator, OllamaGenerator) else None
    )
    inference = ChatInference(model, start)
    catalog = pipeline.catalog
    previous = request.active_topic or catalog.topicForTask(request.active_task)
    correction = bool(CORRECTION.match(requestedQuestion(request.question)))
    topics = catalog.matchTopics(request.question)
    info = MessageInterpretation(
        requests=[], mentioned_topics=topics, correction=correction
    )
    planner = Planner(pipeline, request, inference, info)
    resolved = resolvePending(request, pipeline)
    if isinstance(resolved, RagResponse):
        parts = [resolved]
        info.use_previous_context = True
    else:
        if resolved is not request:
            info.use_previous_context = True
        cleaned = resolved.model_copy(
            update={"question": cleanQuestion(resolved.question)}
        )
        scoped = scopedRequest(cleaned, pipeline)
        info.topic_changed = bool(
            previous and (scoped is not cleaned or (topics and previous not in topics))
        )
        if (
            correction
            and not topics
            and not re.search(r"\b(?:it|that|this)\b", scoped.question, re.I)
        ):
            scoped = independent(scoped)
        parts = await prepareParts(planner, scoped)
    if parts[0].security_guidance or "retrieval_timeout" in parts[0].warnings:
        return standalone(parts[0])
    updateInterpretation(info, parts)
    answer, citations, written = await ResponseComposer(parts, inference).compose(
        request.question, correction
    )
    if (
        written
        and len(parts) == 1
        and parts[0].question_type == "definition"
        and parts[0].sources
    ):
        part = parts[0]
        part.generation_mode = "ollama"
        # Keep the legacy single-definition part extractive for callers.
        options = definitionOptions(part)
        original = next(
            (
                line
                for line in options[1:]
                if line.removeprefix(options[0]).strip() in answer
            ),
            options[0],
        )
        part.answer = part.notice + "\n\n" + original
    for warning in inference.warnings:
        parts[0].warnings.append(
            "ollama_fallback: " + warning
            if warning.startswith("writing_fallback")
            else warning
        )
    context = nextContext(request, parts, catalog, answer, info)
    for part in parts:
        if (
            part.resolved_task
            and part.resolved_task == context.active_task
            and part.sources
            and pipeline.records[part.sources[0].record_id].scope.condition
            and part.question_type != "preparation"
        ):
            context.confirmed_condition = part.resolved_task
    return RagTurnResponse(
        answer=answer,
        citations=citations,
        parts=parts,
        next_context=context,
        response_mode="ollama" if written else "template",
        intent_method=info.resolution_method,
    )
