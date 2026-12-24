"""Validation shared by schema-enforced and prompt-only JSON responses."""

import re

from pydantic import ValidationError

from td_rag.schemas import GeneratedAnswer, RagError, RagResponse, SourceReference

EXPLANATION_SENTENCES = 2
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
    # A limit on the explanation must not become a limit on the product.
    # Observed in generated definitions that denied online account access.
    limited_definition = any(
        source.section == "definition"
        and "this explanation does not" in source.excerpt.casefold()
        for source in sources
    )
    if limited_definition and re.search(
        r"(?<!this explanation )\bdoes not\b", answer.answer, re.IGNORECASE
    ):
        raise RagError(
            "misattributed_limit",
            "The definition changed the subject of a source limitation",
        )
    if hasUnsupportedClaim(answer.answer):
        raise RagError(
            "unsupported_claim", "Model claimed unsupported authority or booking status"
        )
    return answer


def definitionOptions(response: RagResponse) -> list[str]:
    """Keep the defining statement intact while allowing one supporting sentence."""
    text = response.answer.removeprefix(response.notice).strip()
    first, *others = re.split(r"(?<=[.!?])\s+", text)
    return [first, *(f"{first} {other}" for other in others)]


def composeExplanation(response: RagResponse, explanation: str) -> str:
    """Preserve every canonical action, condition and required item in the reply."""
    if response.question_type == "definition":
        if explanation not in definitionOptions(response):
            raise RagError("unsupported_definition", "Use a complete source definition")
        return f"{response.notice}\n\n{explanation}"
    if response.question_type == "preparation":
        return response.answer
    if len(
        re.split(r"(?<=[.!?])\s+", explanation)
    ) > EXPLANATION_SENTENCES or re.search(
        r"\d|[$%]|\b(?:fee\w*|rates?|limits?|eligib\w*|required|mandatory|must|only|slots?|guarantee\w*|available tomorrow)\b",
        explanation,
        re.I,
    ):
        raise RagError(
            "unsupported_detail",
            "The explanation adds an unverified requirement or amount",
        )
    if response.booking_suggestion:
        explanation = explanation.removesuffix("No booking has been made.").strip()
    if not explanation or explanation in response.answer:
        return response.answer
    return response.answer.replace(
        response.notice, f"{response.notice}\n\n{explanation}", 1
    )
