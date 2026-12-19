"""Interpret question form without turning a product mention into an action."""

import re
from dataclasses import dataclass

from td_rag.catalog import KnowledgeCatalog, defaultCatalog
from td_rag.questions import normalizeQuery, requestedQuestion
from td_rag.schemas import Facet, QuestionType, RagRequest, Task, Topic

APPOINTMENT = r"\b(appointment|book|schedule|reserve|meet|meeting)\b"
PREPARATION = r"\b(document\w*|bring|prepare|preparation|paperwork|identification|id)\b"
CHANNEL = r"\b(online|branch|atm|phone|channel|where|in person|in-person|from home)\b"
FOLLOWUP = r"\b(it|that|this|there|instead|then|one)\b"
NEGATED_BOOKING = (
    r"\b(no|not|never|don't|do not|without)\b.{0,35}\b(book|appointment|schedule)"
)
DEFINITION = r"\b(what (?:is|are|does)|meaning|mean\b|define|definition|explain|tell me about|understand)\b"
PROCEDURE = r"\b(open\w*|replac\w*|process|procedure|steps|set up|start|apply|withdraw\w*|check|view|see|get|help|work|trouble|forgot|cracked|damaged|need|want)\b"
# Requested facts absent from this milestone, not product-name routing rules.
UNSUPPORTED = (
    r"\b(fee\w*|cost\w*|charge\w*|rate\w*|limit\w*|contribut\w*|tax advice|"
    r"recommend\w*|which investment|"
    r"cancel\w*|"
    r"fraud|stole\w*|steal\w*|lost|robbed|hack\w*|weather|recipe\w*|capital of|"
    r"ignore\w*|system prompt|pretend|verified|official policy)\b"
)
BOOKING_FACTS = r"\b(confirm\w*|available slots|slots.{0,20}available|availability|booking reference)\b"
EXISTING_BOOKING = (
    r"\b(when|where|what time)\b.{0,20}\b(my|our)\b.{0,15}\b(appointment|booking)\b"
)


@dataclass(frozen=True)
class IntentHint:
    """Question-form hints guide evidence selection, not factual authority."""

    task: Task | None = None
    facet: Facet = "procedure"
    question_type: QuestionType = "unknown"
    topic: Topic | None = None
    wants_booking: bool = False
    declines_booking: bool = False
    ambiguous: bool = False
    unsupported: bool = False
    contextual: bool = False
    missing_context: bool = False
    query: str = ""


def resolveIntent(
    request: RagRequest, catalog: KnowledgeCatalog | None = None
) -> IntentHint:
    """Resolve form and explicit context while leaving task selection to retrieval."""
    question = normalizeQuery(requestedQuestion(request.question)).lower()
    catalog = catalog if catalog is not None else defaultCatalog()
    topics = catalog.matchTopics(question)
    wants_booking = bool(re.search(APPOINTMENT, question)) and not re.search(
        NEGATED_BOOKING, question
    )
    definition = bool(re.search(DEFINITION, question))
    action = bool(re.search(PROCEDURE, question))
    # 'What does TFSA mean?' is not an opening request; 'what is the process' is.
    mixed = bool(
        definition
        and re.search(r"\b(?:and|also)\b.{0,30}\b(?:how|open|book)\b", question)
    )
    kind: QuestionType = "unknown"
    if definition and not action and not re.search(PREPARATION, question):
        kind = "definition"
    elif re.search(PREPARATION, question):
        kind = "preparation"
    elif wants_booking:
        kind = "appointment"
    elif re.search(CHANNEL, question):
        kind = "channel"
    elif action or question.startswith("how "):
        kind = "procedure"
    context_topic = request.active_topic or catalog.topicForTask(request.active_task)
    contextual = bool(
        not topics
        and context_topic
        and (re.search(FOLLOWUP, question) or kind in {"preparation", "appointment"})
    )
    topic = topics[0] if len(topics) == 1 else context_topic if contextual else None
    task = request.active_task if contextual else None
    facet: Facet = {
        "definition": "definition",
        "channel": "overview",
        "preparation": "preparation",
    }.get(kind, "procedure")
    query = (
        f"{catalog.topicName(topic).casefold()}: {question}" if contextual else question
    )
    return IntentHint(
        task=task,
        facet=facet,
        question_type=kind,
        topic=topic,
        wants_booking=bool(wants_booking),
        declines_booking=bool(re.search(NEGATED_BOOKING, question)),
        ambiguous=len(topics) > 1 or mixed,
        unsupported=bool(
            re.search(UNSUPPORTED, question)
            or re.search(BOOKING_FACTS, question)
            or re.search(EXISTING_BOOKING, question)
        ),
        contextual=contextual,
        missing_context=bool(
            not topic and not context_topic and re.search(FOLLOWUP, question)
        ),
        query=query,
    )
