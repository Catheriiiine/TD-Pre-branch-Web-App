"""Small, explicit query normalization and scope checks for the mock corpus."""

import re

from td_rag.schemas import KnowledgeRecord

# Remove only explicit declarations that a topic is not requested. Do not erase
# negative questions such as "Is there no fee?", or a following "but" clause.
EXCLUDED_TOPIC = re.compile(
    r"\b(?:i|we)\s+(?:do not|don't)\s+(?:want|need)\s+"
    r"(?:to (?:know|hear|ask) (?:about )?|information (?:on|about) )"
    r".*?(?=[.!?;,]|\bbut\b|$)",
    re.IGNORECASE,
)
QUERY_ALIASES = (
    (r"\baccts?\b", "account"),
    (r"\bdocs?\b", "documents"),
    (r"\bneed 2\b", "need to"),
    (r"\bgo in\b", "visit a branch"),
    (r"\blost (my |the )?password\b", "forgot my password"),
    (r"\bwhat(?:'s| is) next\b", "next steps"),
    (r"\bit's\b", "it is"),
    (r"\b(?:actually|sorry),? (?:i meant |i mean )?", ""),
    (r"\b(?:signing|logging) in\b", "sign in"),
    (r"\bwhat's\b", "what is"),
    (r"\bget into (?:my |the )?banking profile\b", "sign in to online banking"),
    (r"\b(savings|chequing|checking) accounts\b", r"\1 account"),
    (r"\b(?:take|taking) out (?:some )?cash\b", "withdraw cash"),
    (r"\b(?:checking|everyday|daily banking) account\b", "chequing account"),
    (r"\baccount for day.to.day (?:spending|banking)\b", "chequing account"),
    (r"\btax[ -]free savings(?: account)?\b", "TFSA"),
    (r"\bbanknotes\b", "cash withdrawal"),
    (r"\blog[ -]?in\b", "online banking sign-in"),
)

# These are information categories, not additional banking facts. The current
# schema stores procedures, channels and preparation, but none of these details.
DETAIL_PATTERNS = {
    "ownership conditions": r"\b(joint\w*|co.owner\w*|spouse|partner|shared account)\b",
    "delivery or processing times": r"\b(how (?:long|soon)|delivery|processing time|turnaround|when.{0,30}(?:arrive|ready|receive))\b",
    "eligibility conditions": r"\b(eligib\w*|qualify|age|minor\w*|child\w*|non.resident\w*|citizen\w*|residen\w*|live (?:outside|abroad)|living (?:outside|abroad))\b",
    "funding requirements": r"\b((?:minimum|initial|opening|first) deposit|starting balance|how much (?:money|cash).{0,35}open|fund(?:ing)? (?:the |an? |my )?account)\b",
    "branch hours or appointment availability": r"\b(opening hours|business hours|branch hours|sunday|saturday|weekends?|available slots|availability)\b",
    "specific identity-document acceptance": r"\b(passport|driver'?s? licen[cs]e|birth certificate|health card)\b",
}


def requestedQuestion(question: str) -> str:
    """Keep requested clauses while preserving negation in actual questions."""
    return EXCLUDED_TOPIC.sub("", question.replace("’", "'")).strip(" .!?,;")


def normalizeQuery(question: str) -> str:
    """Map common task synonyms to the corpus vocabulary without changing cutoffs."""
    result = question
    for pattern, replacement in QUERY_ALIASES:
        result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)
    if re.search(r"\bcash withdrawal\b", result, re.IGNORECASE):
        result = re.sub(r"\bmachine\b", "ATM", result, flags=re.IGNORECASE)
    return result


def missingDetail(question: str) -> str | None:
    """Identify requested details that are absent from every current mock record."""
    for detail, pattern in DETAIL_PATTERNS.items():
        if re.search(pattern, question, re.IGNORECASE):
            return detail
    return None


def hasFacetEvidence(record: KnowledgeRecord, facet: str) -> bool:
    """Require the source field needed by the requested answer section."""
    if facet == "preparation":
        return bool(record.preparation_checklist)
    if facet == "overview":
        return bool(record.recommended_channel and record.channel_reason)
    return bool(record.content and record.steps)
