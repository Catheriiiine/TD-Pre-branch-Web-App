"""Handle credential disclosures and urgent concerns before retrieval."""

import re
from functools import cache
from typing import Literal

from td_rag.config import MOCK_NOTICE, REPO_ROOT
from td_rag.schemas import RagResponse, Schema, ScopePhrase, SecurityGuidance

CREDENTIAL = (
    r"(?:pin|password|passcode|security code|one[- ]time code|otp|account number)"
)
DISCLOSURE = re.compile(
    rf"\b{CREDENTIAL}\b\s*(?:is\b|[:=]|\d)|"
    rf"\b(?:here(?:'s| is| are)|collect|share|send|enter|verify|take|give)\b.{{0,30}}\b{CREDENTIAL}\b|"
    rf"\bmy {CREDENTIAL}\s+(?!and\b|for\b|to\b|in\b|on\b|help\b)\S+|"
    r"^\s*\d{4,8}\s*$|\b(?:\d[ -]?){12,19}\b"
)
THEFT = re.compile(
    r"\b(?:lost|stole[n]?|steal\w*|robbed|took|taken|misplaced|missing|disappeared)\b"
)
FRAUD = re.compile(
    r"\b(?:fraud\w*|scam\w*|hack\w*|phishing|compromised|unauthori[sz]ed)\b"
)


class SafetyRules(Schema):
    """Only reviewed simulated messages can be shown in this prototype."""

    version: ScopePhrase
    provenance: Literal["mock"]
    review_status: Literal["sample_reviewed"]
    sensitive_information: ScopePhrase
    lost_or_stolen_card: ScopePhrase
    compromised_account: ScopePhrase
    real_password_reset: ScopePhrase


@cache
def safetyRules() -> SafetyRules:
    """Load the fixed application safeguards independently of searchable documents."""
    path = REPO_ROOT / "knowledge_base/rules/security_guidance.json"
    return SafetyRules.model_validate_json(path.read_bytes())


def safetyReason(question: str, *, card_context: bool = False) -> str | None:
    """Identify a safety boundary without retaining the supplied text."""
    text = question.casefold().replace("’", "'")
    if DISCLOSURE.search(text):
        return "sensitive_information"
    if THEFT.search(text) and (
        re.search(r"\bcards?\b", text)
        or (card_context and not re.search(r"\b(?:password|login|sign[ -]in)\b", text))
    ):
        return "lost_or_stolen_card"
    if FRAUD.search(text) or re.search(
        r"\b(?:caller|message|text|email)\b.*\b(?:code|password|pin)\b", text
    ):
        return "compromised_account"
    if re.search(r"\breset (?:my |a )?(?:real |actual )password\b", text):
        return "real_password_reset"
    return None


def safetyResponse(reason: str) -> RagResponse:
    """Decline the operation and show only the authored safety message."""
    rules = safetyRules()
    message = getattr(rules, reason)
    return RagResponse(
        status="unsupported",
        refusal_reason=reason,
        answer=f"{MOCK_NOTICE}\n\n{message}",
        security_guidance=SecurityGuidance(
            rule_id=reason, message=message, version=rules.version
        ),
    )
