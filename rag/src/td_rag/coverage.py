"""Check applicability of a retrieved procedure before exposing source fields."""

import re
from collections.abc import Iterable
from typing import Literal

from td_rag.catalog import KnowledgeCatalog
from td_rag.intent import IntentHint
from td_rag.questions import normalizeQuery, requestedQuestion
from td_rag.schemas import KnowledgeRecord, RagRequest

Coverage = Literal["covered", "missing_condition", "outside"]

# A short booking, preparation or channel follow-up can refer to a known task.
# Unrecognized content words can change the requested service.
REFERENCE_WORDS = frozenset(
    """a an the my our i we me us you would could can do does should is are it
    that this there one for of on at in to with by instead then please how what
    which where need want like help get go getting arrange make request book
    schedule reserve appointment appointments time meeting meet speak talk
    someone branch visit simulated sample demo general online phone banking from home
    available possible channel bring prepare preparation paperwork documents
    identification take about some so person card physically was has been now yes next steps must required necessary optional without
    have will any use along may another not don't anything right i'd problem problems i'm""".split()
)
QUALIFIER = re.compile(
    r"\b(?:with|without|while|if|when|for|under|on behalf of|using)\b([^.!?;]*)"
)
NEGATION = re.compile(
    r"\b(?:not|never|don't|no longer|isn't|wasn't|isnt|wasnt)\s+"
    r"(?:(?:want to|need to|physically|actually|really|badly|visibly|even)\s+)*$"
)


def phraseMatches(text: str, phrases: list[str]) -> list[re.Match]:
    """Match whole literal expressions. A KB author does not supply regex."""
    return [
        match
        for phrase in phrases
        for match in re.finditer(
            r"(?<!\w)" + re.escape(phrase.casefold()) + r"(?!\w)", text
        )
    ]


def simpleReference(text: str, hint: IntentHint, catalog: KnowledgeCatalog) -> bool:
    """Recognize a reference to the selected topic without an extra action."""
    topic = next((topic for topic in catalog.topics if topic.id == hint.topic), None)
    if topic:
        for alias in sorted([topic.name, *topic.aliases], key=len, reverse=True):
            text = re.sub(
                r"(?<!\w)" + re.escape(alias.casefold()) + r"(?!\w)", " ", text
            )
    return set(re.findall(r"[\w']+", text)) <= REFERENCE_WORDS


def removeMatches(text: str, matches: Iterable[re.Match]) -> str:
    """Mask matched spans without shifting offsets, including overlapping spans."""
    chars = list(text)
    for match in matches:
        chars[match.start() : match.end()] = " " * len(match.group())
    return "".join(chars)


def mentionsProcedureCondition(text: str, records: list[KnowledgeRecord]) -> bool:
    """Recognize condition reports even when the customer omits an action verb."""
    return any(
        phraseMatches(text, scope.excludes)
        or (scope.condition and phraseMatches(text, scope.condition.phrases))
        for record in records
        if (scope := record.scope)
    )


def procedureCoverage(
    record: KnowledgeRecord,
    request: RagRequest,
    hint: IntentHint,
    catalog: KnowledgeCatalog,
) -> Coverage:
    """Require a supported action and give current-turn exclusions precedence."""
    if record.kind == "education":
        return "covered"
    scope = record.scope
    text = hint.text or normalizeQuery(requestedQuestion(request.question)).casefold()
    if scope is None or phraseMatches(text, scope.excludes):
        return "outside"
    reference = simpleReference(text, hint, catalog)
    inherited = hint.task == record.task and reference
    condition = scope.condition
    condition_matches = phraseMatches(text, condition.phrases) if condition else []
    if any(NEGATION.search(text[: match.start()]) for match in condition_matches):
        return "outside"
    actions = phraseMatches(text, scope.actions)
    if any(NEGATION.search(text[: match.start()]) for match in actions):
        return "outside"
    named_request = (
        hint.topic == record.topic
        and hint.question_type in {"appointment", "preparation", "channel"}
        and reference
    )
    # A damage report alone can imply replacement. An unrelated question that
    # mentions a damaged card cannot, e.g. "Change the PIN on my broken card".
    condition_only = bool(condition_matches) and simpleReference(
        removeMatches(text, condition_matches), hint, catalog
    )
    # An action match cannot establish an additional condition. Check the
    # customer's qualifier after removing the source-supported expressions.
    remainder = removeMatches(text, actions + condition_matches)
    if any(
        not simpleReference(match[1], hint, catalog)
        for match in QUALIFIER.finditer(remainder)
    ):
        return "outside"
    if not (actions or condition_only or named_request or inherited):
        return "outside"
    # A request for a general meeting may name a second, unsupported service.
    if (
        hint.wants_booking
        and not reference
        and actions
        and all(
            match.group() in {"meeting", "appointment", "meet"} for match in actions
        )
    ):
        return "outside"
    if condition and not condition_matches:
        if (inherited and hint.question_type == "preparation") or (
            hint.task == record.task == request.confirmed_condition
        ):
            # The caller can request the checklist for an already selected task.
            return "covered"
        if not (inherited and priorCondition(request, record, hint, catalog)):
            return "missing_condition"
    return "covered"


def priorCondition(
    request: RagRequest,
    record: KnowledgeRecord,
    hint: IntentHint,
    catalog: KnowledgeCatalog,
) -> bool:
    """Only an earlier customer statement can establish a missing prerequisite."""
    for turn in reversed(request.history):
        if turn.role != "user":
            continue
        text = normalizeQuery(requestedQuestion(turn.content)).casefold()
        if simpleReference(text, hint, catalog):
            continue
        topics = catalog.matchTopics(text)
        if topics and topics != [record.topic]:
            return False
        matches = phraseMatches(text, record.scope.condition.phrases)
        return bool(matches) and not (
            phraseMatches(text, record.scope.excludes)
            or any(NEGATION.search(text[: match.start()]) for match in matches)
        )
    return False
