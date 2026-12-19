"""Select supported sections and assemble application-owned result fields."""

from td_rag.config import EDUCATION_NOTICE, MOCK_NOTICE
from td_rag.intent import IntentHint
from td_rag.schemas import (
    BookingSuggestion,
    Chunk,
    ClarificationChoice,
    Guidance,
    KnowledgeRecord,
    RagResponse,
    SourceReference,
)

MAX_CHOICES = 3


def clarification(records: list[KnowledgeRecord], hint: IntentHint) -> RagResponse:
    """Offer a bounded set of complete questions supported by indexed documents."""
    choices = []
    for record in records:
        if hint.topic and record.topic != hint.topic:
            continue
        if record.kind == "education":
            question = record.title
        elif hint.question_type == "preparation":
            question = f"What should I bring for {record.title.lower()}?"
        else:
            question = f"What is the procedure to {record.title.lower()}?"
        choices.append(
            ClarificationChoice(id=record.id, label=question, question=question)
        )
        if len(choices) == MAX_CHOICES:
            break
    return RagResponse(
        status="clarification_needed",
        question_type=hint.question_type,
        answer="Which question would you like help with?"
        if choices
        else "Please clarify the banking topic and what you want to know.",
        clarification_choices=choices,
    )


def sourceReferences(
    record: KnowledgeRecord, chunks: list[Chunk]
) -> list[SourceReference]:
    """Expose indexed evidence with the authored provenance and version."""
    return [
        SourceReference(
            record_id=record.id,
            chunk_id=chunk.id,
            title=record.title,
            excerpt=chunk.text,
            source_reference=record.source_reference,
            provenance=record.provenance,
            source_title=record.source_title or record.title,
            reviewed_at=record.reviewed_at,
            version=record.version,
            section=chunk.facet,
        )
        for chunk in chunks
    ]


def conditionalChannel(
    record: KnowledgeRecord, chunks: list[Chunk], hint: IntentHint
) -> RagResponse:
    """Explain the limited source without activating its task or offering a button."""
    return RagResponse(
        status="answered",
        question_type=hint.question_type,
        answer=f"{MOCK_NOTICE}\n\n{record.content} {record.channel_reason} {record.scope.condition.question}",
        resolved_topic=record.topic,
        sources=sourceReferences(record, chunks),
    )


def assembleResponse(
    record: KnowledgeRecord, chunks: list[Chunk], hint: IntentHint
) -> RagResponse:
    """Copy only selected evidence fields; never attach booking to education."""
    sources = sourceReferences(record, chunks)
    notice = EDUCATION_NOTICE if record.kind == "education" else MOCK_NOTICE
    kind = hint.question_type
    if kind == "unknown":
        kind = "definition" if record.kind == "education" else "procedure"
    guidance = None
    booking = None
    if record.kind == "education":
        text = "\n".join(section.text for section in record.sections)
    else:
        guidance = Guidance()
        if hint.facet == "preparation":
            guidance.preparation_checklist = record.preparation_checklist
            text = "Sample preparation checklist:\n" + "\n".join(
                f"- {item}" for item in record.preparation_checklist
            )
        elif hint.facet == "overview":
            guidance.recommended_channel = record.recommended_channel
            guidance.reason = record.channel_reason
            text = f"Sample channel: {record.recommended_channel}. {record.content} {record.channel_reason}"
        else:
            guidance.recommended_channel = record.recommended_channel
            guidance.reason = record.channel_reason
            guidance.steps = record.steps
            text = "Sample procedure:\n" + "\n".join(
                f"{i}. {step}" for i, step in enumerate(record.steps, 1)
            )
        if not hint.declines_booking and (
            hint.question_type == "appointment"
            or (
                hint.question_type in {"procedure", "channel"}
                and record.recommended_channel == "branch"
            )
        ):
            booking = BookingSuggestion(
                purpose=record.appointment_purpose or record.task,
                source_ids=[s.chunk_id for s in sources],
            )
            text += (
                "\nYou can request a simulated appointment. No booking has been made."
            )
    return RagResponse(
        status="answered",
        answer=f"{notice}\n\n{text}",
        resolved_task=record.task,
        resolved_topic=record.topic,
        question_type=kind,
        guidance=guidance,
        sources=sources,
        booking_suggestion=booking,
        notice=notice,
    )
