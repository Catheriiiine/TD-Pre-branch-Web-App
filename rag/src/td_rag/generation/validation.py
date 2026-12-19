"""Validation shared by schema-enforced and prompt-only JSON responses."""

import re

from pydantic import ValidationError

from td_rag.schemas import GeneratedAnswer, RagError, SourceReference

CLAIM_WORDS = r"\b(confirm\w*|booked|reserved|scheduled|verified|official)\b"
NEGATED_CLAIM = re.compile(
    r"\b(?:not(?! only\b)|never|no|cannot|can't|isn't|aren't|wasn't|weren't|hasn't|haven't)"
    r"\b[^.!?;,:]{0,70}$",
    re.IGNORECASE,
)


def hasUnsupportedClaim(text: str) -> bool:
    """Allow negative disclaimers, but reject positive authority/booking claims."""
    clauses = re.split(r"[.!?;,:]|\b(?:but|however|yet)\b", text, flags=re.IGNORECASE)
    for clause in clauses:
        for match in re.finditer(CLAIM_WORDS, clause, re.IGNORECASE):
            if not NEGATED_CLAIM.search(clause[: match.start()]):
                return True
    return False


def validateAnswer(envelope: object, sources: list[SourceReference]) -> GeneratedAnswer:
    """Validate completion, JSON, citations and claim boundaries in both modes."""
    if not isinstance(envelope, dict):
        raise RagError("invalid_envelope", "Model response must be an object")
    if envelope.get("done") is not True or envelope.get("done_reason") == "length":
        raise RagError("incomplete_output", "Model did not finish its answer")
    try:
        content = envelope["message"]["content"]
        answer = GeneratedAnswer.model_validate_json(content)
    except (ValidationError, ValueError, KeyError, TypeError) as exc:
        raise RagError(
            "invalid_json", "Model did not return the required JSON schema"
        ) from exc
    valid_ids = {source.chunk_id for source in sources}
    inline_ids = re.findall(r"\[([^\]]+)\]", answer.answer)
    if not set(answer.source_ids).issubset(valid_ids) or any(
        value not in valid_ids for value in inline_ids
    ):
        raise RagError("unknown_source", "Model cited an unknown source")
    if hasUnsupportedClaim(answer.answer):
        raise RagError(
            "unsupported_claim", "Model claimed unsupported authority or booking status"
        )
    return answer
