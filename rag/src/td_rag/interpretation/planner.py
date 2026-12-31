"""Interpret conversational subjects before resolving pronouns or querying evidence."""

import re
from dataclasses import dataclass
from time import perf_counter
from typing import TYPE_CHECKING

from td_rag.coverage import NEGATION, phraseMatches, simpleReference
from td_rag.evidence import clarification
from td_rag.generation.chat import ChatInference
from td_rag.intent import IntentHint, resolveIntent
from td_rag.interpretation.ollama import IntentChoice, OllamaIntentResolver
from td_rag.questions import missingDetail, requestedQuestion
from td_rag.schemas import (
    MessageInterpretation,
    PendingClarification,
    RagRequest,
    RagResponse,
)
from td_rag.timing import recordTime

if TYPE_CHECKING:
    from td_rag.pipeline import RagPipeline

CORRECTION = re.compile(
    r"^(?:no[, ]+)?(?:actually|sorry[, ]+i mean[t]?|i mean[t]?|i was talking about|that(?:'s| is) not what i (?:asked|meant)|no[, ]+(?:it is|it's))\b[ ,.!]*(?:i mean[t]?\s+)?",
    re.I,
)
PREFACE = re.compile(
    r"^(?:kinda stuck|while i am here|on another note|one more thing|new question|moving on|sorry|just curious)[,.! ]+",
    re.I,
)
ACCESS = re.compile(
    r"\b(?:won't let me in|(?:can(?:not|'t)|unable to|won't let me|trouble|struggling to) (?:get in(?:to)?|access|log on|sign on))\b"
)
MALFUNCTION = re.compile(
    r"\b(?:stopped working|not working|doesn't work|won't work|no longer works|isn't working|quit working)\b"
)
CHECK = re.compile(
    r"\b(?:check|test|tell|know|find out|still|whether)\b.{0,55}\b(?:works?|working|usable|functional)\b"
)
CARD = re.compile(r"\bcards?\b")
DAMAGE = re.compile(
    r"\b(?:broken|crack(?:ed)?|bent|chipped|damaged|broke|snapped|split)\b"
)
UNCERTAIN = re.compile(
    r"\b(?:think|maybe|might|possibly|seems?|looks like|not sure|could be)\b"
)
NEGATIVE_DAMAGE = re.compile(
    r"\b(?:not|isn't|isnt|never|no) (?:physically )?(?:broken|damaged|cracked|damage)\b"
)
CARD_TYPE = "Is it a debit card or a credit card?"
PHYSICAL = (
    "Is the debit card physically damaged, or does it look normal but no longer work?"
)
REPLACEMENT = "How do I replace my debit card?"
CONDITIONAL_QUERY = "Can I replace my debit card online?"
UNLISTED_TERM = re.compile(
    r"(?:what (?:is|are)|define|explain) (?:(?:a|an) )?([a-z]{3,7})$"
)
DETAILS = {
    "contribution limit": "contribution limits",
    "limit": "limits",
    "fee": "fees",
    "cost": "costs",
    "rate": "rates",
}


def cleanQuestion(question: str) -> str:
    """Strip conversation markers only after recording a correction."""
    text = requestedQuestion(question)
    corrected = CORRECTION.sub("", text)
    if corrected != text:
        corrected = re.sub(
            r"^not [^,.!?]+[, ]+but (?:rather )?", "", corrected, flags=re.I
        )
        corrected = re.sub(
            r", not (?:an? |the |my )?(?:credit card|debit card|tfsa|chequing account|savings account)$",
            "",
            corrected,
            flags=re.I,
        )
    return PREFACE.sub("", corrected) or question


def independent(request: RagRequest) -> RagRequest:
    """Drop incompatible context before resolving a new subject."""
    return RagRequest(question=request.question)


def scopedRequest(request: RagRequest, pipeline: "RagPipeline") -> RagRequest:
    """A newly described object or problem takes precedence over a pronoun."""
    text = request.question.casefold()
    previous = request.active_topic or pipeline.catalog.topicForTask(
        request.active_task
    )
    topics = pipeline.catalog.matchTopics(text)
    if (
        (topics and previous and previous not in topics)
        or (previous != "debit" and (CARD.search(text) or DAMAGE.search(text)))
        or (previous != "online_banking" and ACCESS.search(text))
    ):
        return independent(request)
    return request


def cardSelection(request: RagRequest) -> RagRequest | RagResponse:
    """Only bind an explicit selection to the outstanding card-type question."""
    text = cleanQuestion(request.question).casefold()
    if re.fullmatch(
        r"(?:(?:it's|it is|its|this is) )?(?:(?:a|my) )?credit(?: card)?", text
    ):
        return RagResponse(
            status="unsupported",
            answer="I don't have a credit card replacement procedure in this demo.",
        )
    if re.fullmatch(
        r"(?:(?:it's|it is|its|this is) )?(?:(?:a|my) )?(?:debit(?: card)?|bank card|access card)",
        text,
    ):
        if (
            request.interpretation
            and request.interpretation.reported_condition == "physical_damage"
        ):
            return RagRequest(
                question="How do I replace my physically damaged debit card?"
            )
        return RagResponse(
            status="clarification_needed",
            answer=PHYSICAL,
            resolved_topic="debit",
            pending=PendingClarification(
                question=request.pending.question,
                task="replace_debit",
                topic="debit",
                missing="physical_damage",
            ),
        )
    if text in {"yes", "no", "yep", "nope"}:
        return RagResponse(
            status="clarification_needed", answer=CARD_TYPE, pending=request.pending
        )
    return request


@dataclass
class Planner:
    """At most one model interpretation per message, including retrieval recovery."""

    pipeline: "RagPipeline"
    original: RagRequest
    inference: ChatInference
    interpretation: MessageInterpretation
    attempted: bool = False

    async def classify(
        self, request: RagRequest, hint: IntentHint
    ) -> IntentChoice | None:
        """Check model choices against named subjects, exclusions and known request forms."""
        if self.attempted or not self.inference.model:
            return None
        self.attempted = True
        resolver = OllamaIntentResolver(self.pipeline.catalog, self.inference)
        choice = await resolver.resolve(self.original)
        if not choice:
            return None
        named = self.pipeline.catalog.matchTopics(hint.text)
        if (
            named
            and choice.topic not in named
            and choice.topic not in {"card", "unknown"}
        ) or (
            choice.topic == "debit"
            and "debit" not in named
            and request.active_topic != "debit"
            and not CARD.search(hint.text)
        ):
            self.inference.warnings.append("intent_fallback: subject_conflict")
            return None
        if choice.topic == "debit" and not named and request.active_topic != "debit":
            choice.topic = "card"
        self.interpretation.resolution_method = "ollama"
        return choice

    def cardPlan(
        self, request: RagRequest, hint: IntentHint
    ) -> list[RagResponse | str] | None:
        """Only an overview may be retrieved when the card type is unknown."""
        text = hint.text
        named = self.pipeline.catalog.matchTopics(text)
        if set(named) - {"debit"} or not (
            CARD.search(text) or request.active_topic == "debit"
        ):
            return None
        record = next(
            (r for r in self.pipeline.records.values() if r.task == "replace_debit"),
            None,
        )
        if not record or not record.scope or not record.scope.condition:
            return None
        actions = phraseMatches(text, record.scope.actions)
        if (
            phraseMatches(text, record.scope.excludes)
            or any(NEGATION.search(text[: m.start()]) for m in actions)
            or re.search(
                r"\b(?:pin|activate|activation|blocked|declined|unlock|freeze|delivery|overseas|abroad|international)\b",
                text,
            )
        ):
            return None
        if NEGATIVE_DAMAGE.search(text) or any(
            NEGATION.search(text[: m.start()])
            for m in phraseMatches(text, record.scope.condition.phrases)
        ):
            return [
                RagResponse(
                    status="unsupported",
                    answer="The replacement procedure in this demo only covers physical damage.",
                )
            ]
        check = CHECK.search(text)
        damage = DAMAGE.search(text)
        malfunction = MALFUNCTION.search(text)
        if not (check or damage or actions or malfunction):
            return None
        known = bool(
            re.search(r"\b(?:debit|bank card|access card)\b", text)
            or request.active_topic == "debit"
        )
        confirmed = (
            damage
            and not UNCERTAIN.search(text)
            and not malfunction
            and not re.search(
                r"\b(?:if|whether|is my|is the|could it be)\b.{0,30}" + DAMAGE.pattern,
                text,
            )
        )
        if confirmed:
            self.interpretation.reported_condition = "physical_damage"
        elif damage or malfunction:
            self.interpretation.reported_condition = (
                "malfunction" if malfunction else "possible_damage"
            )
        parts = []
        if not known and "card" not in self.interpretation.mentioned_topics:
            self.interpretation.mentioned_topics.append("card")
        if check:
            parts.append(
                RagResponse(
                    status="unsupported",
                    refusal_reason="check_functionality",
                    answer="I don't have instructions for checking whether your card still works.",
                )
            )
            if not actions and not damage:
                return parts
        if not known:
            self.interpretation.missing_information = ["card_type"]
            if actions or damage:
                parts.append(CONDITIONAL_QUERY)
            else:
                parts.append(
                    RagResponse(
                        status="clarification_needed",
                        answer=CARD_TYPE,
                        pending=PendingClarification(
                            question=REPLACEMENT, missing="card_type"
                        ),
                    )
                )
            return parts
        if check or (not confirmed and (malfunction or damage)):
            if confirmed:
                parts.append(
                    "Can I replace my damaged debit card online?"
                    if hint.question_type == "channel"
                    else "How do I replace my damaged debit card?"
                )
            else:
                parts.append(
                    RagResponse(
                        status="clarification_needed",
                        answer=PHYSICAL,
                        resolved_topic="debit",
                        pending=PendingClarification(
                            question=REPLACEMENT,
                            task="replace_debit",
                            topic="debit",
                            missing="physical_damage",
                        ),
                    )
                )
            return parts
        return None

    def rephrase(
        self, request: RagRequest, hint: IntentHint, choice: IntentChoice | None
    ) -> str:
        """Apply a proposed match only when the user supplies compatible language."""
        text = hint.text
        if not choice or choice.kind in {"unsupported", "unknown"} or hint.ambiguous:
            return request.question
        if re.search(r"\b(?:not|never|no|don't|isn't)\b", text):
            return request.question
        if (
            choice.topic == "online_banking"
            and ACCESS.search(text)
            and re.search(r"\b(?:banking|phone|app|account|profile)\b", text)
        ):
            return "I need help signing in to online banking. " + text
        if (
            choice.topic == "balance"
            and re.search(r"\b(?:left|remaining|available|got)\b", text)
            and re.search(r"\b(?:money|account|funds)\b", text)
        ):
            return f"Check my account balance. {text}"
        if (
            choice.topic == "atm"
            and re.search(r"\b(?:notes|bills|money)\b", text)
            and re.search(r"\b(?:take out|draw out|machine|take .+ out)\b", text)
        ):
            return f"Withdraw cash. {text}"
        if choice.topic == hint.topic and hint.question_type == "unknown":
            if choice.kind == "definition" and re.search(
                r"\b(?:basics|purpose|stands? for|simple terms|plain english|new to|used for)\b",
                text,
            ):
                return f"Explain {text}"
            if choice.kind == "procedure" and re.search(
                r"\b(?:opening|setting up|getting started|apply)\b", text
            ):
                return f"How do I {text}"
        return request.question

    def correctSubject(self, hint: IntentHint) -> str | None:
        """Carry a single compatible request form to a corrected product."""
        previous = self.original.interpretation
        if previous and len(previous.requests) == 1:
            last = previous.requests[0]
            if last.intent == "definition":
                return f"What is {hint.text}?"
            former = next(
                (
                    r
                    for r in self.pipeline.records.values()
                    if r.task and r.task == last.candidate_task
                ),
                None,
            )
            compatible = [
                r
                for r in self.pipeline.records.values()
                if r.scope
                and r.topic == hint.topic
                and former
                and set(former.scope.actions).intersection(r.scope.actions)
            ]
            if len(compatible) == 1 and last.intent in {
                "procedure",
                "preparation",
                "channel",
            }:
                opening = {
                    "procedure": "How do I",
                    "preparation": "What should I bring to",
                    "channel": "Where can I",
                }[last.intent]
                return f"{opening} {compatible[0].title}?"
        return None

    async def plan(self, request: RagRequest) -> list[str | RagResponse]:
        """Prefer Python. Ask the model for corrections, ambiguity and missed intents."""
        start = perf_counter()
        hint = resolveIntent(request, self.pipeline.catalog)
        self.interpretation.use_previous_context |= hint.contextual
        known_limit = hint.unsupported or hint.advice or missingDetail(hint.text)
        card = None if known_limit else self.cardPlan(request, hint)
        recordTime("python_intent", start)
        choice = None
        known_unsupported = hint.topic and not any(
            r.topic == hint.topic for r in self.pipeline.records.values()
        )
        if self.interpretation.correction or (
            not known_limit
            and not known_unsupported
            and (
                hint.ambiguous
                or hint.question_type == "unknown"
                or ACCESS.search(hint.text)
                or (not hint.topic and not hint.declines_booking)
                or self.interpretation.missing_information
            )
        ):
            choice = await self.classify(request, hint)
        if card:
            return card
        if (
            not hint.topic
            and not hint.ambiguous
            and not hint.missing_context
            and (term := UNLISTED_TERM.fullmatch(hint.text))
            and term[1] not in {"this", "that", "one", "there", "banking"}
        ):
            return [
                RagResponse(
                    status="unsupported",
                    answer=f"I don't have a reviewed definition of {term[1].upper()} in this demo.",
                )
            ]
        if hint.topic == "credit_card" and known_unsupported:
            return [
                RagResponse(
                    status="unsupported",
                    answer="I don't have information about credit cards in this demo.",
                )
            ]
        if (
            self.interpretation.correction
            and hint.topic
            and hint.question_type == "unknown"
            and not known_limit
            and not known_unsupported
            and simpleReference(hint.text, hint, self.pipeline.catalog)
        ):
            if revised := self.correctSubject(hint):
                return [revised]
        if (
            hint.contextual
            and hint.question_type == "preparation"
            and simpleReference(hint.text, hint, self.pipeline.catalog)
            and not known_limit
        ):
            return ["What should I bring?"]
        if known_limit:
            if hint.unsupported and not hint.advice and not missingDetail(hint.text):
                detail = next(
                    (
                        value
                        for word, value in DETAILS.items()
                        if re.search(r"\b" + word + r"s?\b", hint.text)
                    ),
                    None,
                )
                if detail:
                    return [
                        RagResponse(
                            status="unsupported",
                            answer=f"I don't have information about {detail} in this demo.",
                        )
                    ]
            return [request.question]
        if ACCESS.search(hint.text) and not hint.topic:
            if (
                not choice
                or choice.topic != "online_banking"
                or choice.kind in {"unknown", "unsupported"}
            ):
                return [
                    RagResponse(
                        status="clarification_needed",
                        answer="Are you having trouble signing in to online banking?",
                        pending=PendingClarification(
                            topic="online_banking",
                            question="I need help signing in to online banking.",
                            missing="access_problem",
                        ),
                    )
                ]
        revised = self.rephrase(request, hint, choice)
        if revised != request.question:
            return [revised]
        if (
            choice
            and not hint.topic
            and not hint.ambiguous
            and not hint.missing_context
            and choice.kind != "unsupported"
        ):
            if choice.topic == "card" and re.search(
                r"\b(?:plastic|chip|tap|swipe|cards?)\b", hint.text
            ):
                return [
                    RagResponse(
                        status="clarification_needed",
                        answer=CARD_TYPE,
                        pending=PendingClarification(
                            question=REPLACEMENT, missing="card_type"
                        ),
                    )
                ]
            if hint.question_type == "unknown":
                candidates = [
                    r for r in self.pipeline.records.values() if r.topic == choice.topic
                ]
                if candidates:
                    return [clarification(candidates, hint)]
        return [request.question]
