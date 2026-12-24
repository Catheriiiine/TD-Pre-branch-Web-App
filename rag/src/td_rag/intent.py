"""Interpret question form without turning a product mention into an action."""

import re
from dataclasses import dataclass

from td_rag.catalog import KnowledgeCatalog, defaultCatalog
from td_rag.questions import normalizeQuery, requestedQuestion
from td_rag.schemas import Facet, QuestionType, RagRequest, Task, Topic

APPOINTMENT = r"\b(appointments?|book(?:ing)?|schedule|reserve|meet|meeting|arrange)\b"
PREPARATION = r"\b(document\w*|bring|take along|prepare|preparation|paperwork|identification|id|what (?:do|will) (?:i|we) need(?: for (?:it|this|that))?$)\b"
CHANNEL = r"\b(online|branch|atm|phone|channel|where|in person|in-person|from home)\b"
FOLLOWUP = r"\b(it|that|this|there|instead|then|one)\b"
NEGATED_BOOKING = (
    r"\b(no|not|never|don't|do not|without)\b.{0,35}\b(book|appointment|schedule)"
)
DEFINITION = r"\b(describe|what (?:exactly )?(?:is|are|does)|meaning|mean\b|define|definition|explain|tell me about|understand)\b"
PROCEDURE = r"\b(open\w*|replac\w*|process|procedure|steps|set up|start|apply|withdraw\w*|check|view|see|get|help|work|trouble|forgot|cracked|damaged|need|look up|locked out|sign[ -]in|reset|want)\b"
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
    text: str = ""
    advice: bool = False
    booking_info: bool = False
    corrected: bool = False
    topic_name: str = ""
    task_name: str = ""

    @property
    def search_query(self) -> str:
        """Include the requested section when the topic and intent are clear."""
        if self.topic and self.question_type not in {"unknown", "definition"}:
            return f"{self.topic_name}: {self.text} {self.task_name} {self.facet}"
        if self.question_type == "definition" and self.topic and not self.contextual:
            return f"{self.topic_name}: {self.text} definition"
        return self.query


ADVICE = re.compile(
    r"\b(?:best|recommend\w*|right for (?:me|us)|better for|suitable for|"
    r"should (?:i|we) (?:open|pick|choose|invest|buy)|which .{0,35}should (?:i|we) (?:get|choose|open))\b"
)
BOOKING_INFO = re.compile(
    r"\b(?:required|necessary|optional|mandatory|without|have to|must|"
    r"(?:do|would|will) (?:i|we) need|is (?:a|an) (?:meeting|appointment) needed)\b"
)
REQUEST_BOOKING = re.compile(
    r"\b(?:book|schedule|reserve|arrange|request|make|want|would like|i'd like|need|meet)\b"
)


def oneEdit(word: str, target: str) -> bool:
    """Compare one insertion, deletion or substitution without fuzzy phrase matching."""
    if len(word) == len(target):
        return sum(a != b for a, b in zip(word, target)) == 1
    if abs(len(word) - len(target)) != 1:
        return False
    short, long = sorted((word, target), key=len)
    return any(short == long[:i] + long[i + 1 :] for i in range(len(long)))


def correctSpelling(text: str, catalog: KnowledgeCatalog) -> tuple[str, bool]:
    """Only repair unique catalogue words in a recognizable question or action."""
    if not re.search(
        r"\b(?:how|what|can|could|please|define|explain|replace|open|check|view|see|start|need|help|apply|want)\b",
        text,
    ):
        return text, False
    words = {
        word
        for topic in catalog.topics
        for alias in topic.aliases
        for word in re.findall(r"[a-z]{5,}", alias.casefold())
    }

    def repair(match: re.Match) -> str:
        """Leave known and ambiguous words intact."""
        word = match.group()
        if word in words:
            return word
        candidates = [w for w in words if oneEdit(word, w)]
        return candidates[0] if len(candidates) == 1 else word

    fixed = re.sub(r"\b[a-z]{5,}\b", repair, text)
    if fixed != text and catalog.matchTopics(fixed) != catalog.matchTopics(text):
        return fixed, True
    return text, False


def resolveIntent(
    request: RagRequest, catalog: KnowledgeCatalog | None = None
) -> IntentHint:
    """Resolve product, question form, action and booking permission independently."""
    catalog = catalog if catalog is not None else defaultCatalog()
    question, corrected = correctSpelling(
        normalizeQuery(requestedQuestion(request.question)).casefold().strip(), catalog
    )
    topics = catalog.matchTopics(question)
    context_topic = request.active_topic or catalog.topicForTask(request.active_task)
    appointment = bool(re.search(APPOINTMENT, question))
    declined = bool(re.search(NEGATED_BOOKING, question))
    info = appointment and bool(BOOKING_INFO.search(question))
    wants_booking = (
        appointment
        and bool(REQUEST_BOOKING.search(question))
        and not (info or declined or corrected)
    )
    definition = bool(re.search(DEFINITION, question))
    action = bool(re.search(PROCEDURE, question))
    mixed = definition and bool(
        re.search(r"\b(?:and|also)\b.{0,30}\b(?:how|open|book)\b", question)
    )
    kind: QuestionType = "unknown"
    if re.search(PREPARATION, question):
        kind = "preparation"
    elif definition and not re.search(
        r"\b(?:how|open\w*|replac\w*|steps|process|apply|procedure|check|withdraw|reset|trouble|help(?! (?:me |us )?understand))\b",
        question,
    ):
        kind = "definition"
    elif wants_booking:
        kind = "appointment"
    elif (
        info
        or re.search(CHANNEL, question)
        and not (
            topics == ["online_banking"]
            and not re.search(r"\b(?:where|branch|phone|channel|from home)\b", question)
        )
    ):
        kind = "channel"
    elif action or question.startswith("how "):
        kind = "procedure"
    contextual = bool(
        not topics
        and context_topic
        and (
            re.search(FOLLOWUP, question)
            or kind in {"preparation", "appointment", "channel"}
            or re.search(
                r"\b(?:cracked|broken|damaged|snapped|bent|chipped)\b", question
            )
        )
    )
    topic = topics[0] if len(topics) == 1 else context_topic if contextual else None
    task = request.active_task if contextual else None
    facet: Facet = {
        "definition": "definition",
        "channel": "overview",
        "preparation": "preparation",
    }.get(kind, "procedure")
    task_names = [
        t.name
        for t in catalog.tasks
        if t.topic == topic and (task is None or task == t.id)
    ]
    query = question
    if topic and (contextual or corrected):
        query = f"{catalog.topicName(topic).casefold()}: {question}"

    return IntentHint(
        task=task,
        facet=facet,
        question_type=kind,
        topic=topic,
        wants_booking=wants_booking,
        booking_info=info,
        corrected=corrected,
        declines_booking=declined
        or (request.booking_declined and topic == context_topic and not wants_booking),
        ambiguous=len(topics) > 1 or mixed,
        unsupported=bool(
            re.search(UNSUPPORTED, question)
            or re.search(BOOKING_FACTS, question)
            or re.search(EXISTING_BOOKING, question)
        ),
        advice=bool(ADVICE.search(question)),
        contextual=contextual,
        missing_context=bool(
            not topic and not context_topic and re.search(FOLLOWUP, question)
        ),
        query=query,
        text=question,
        topic_name=catalog.topicName(topic).casefold() if topic else "",
        task_name=task_names[0] if len(task_names) == 1 else "",
    )
