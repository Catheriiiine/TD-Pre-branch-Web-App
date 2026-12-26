"""Keep source sections and ordered steps intact where token limits permit."""

import re

from td_rag.config import CHUNK_TOKENS
from td_rag.interfaces import Embedder
from td_rag.schemas import Chunk, KnowledgeRecord, RagError


def chunkRecords(records: list[KnowledgeRecord], embedder: Embedder) -> list[Chunk]:
    """Split sections at sentence boundaries with stable section-local identifiers."""
    chunks = []
    for record in records:
        sections = {
            "overview": [
                record.content,
                record.channel_reason,
                f"Primary channel: {record.recommended_channel}."
                + (
                    f" Alternatives: {', '.join(record.alternative_channels)}."
                    if record.alternative_channels
                    else ""
                ),
            ],
            "procedure": [f"{i}. {step}" for i, step in enumerate(record.steps, 1)],
            "preparation": record.preparation_checklist,
        }
        if record.kind == "education":
            sections = {"definition": [section.text for section in record.sections]}
        for facet, entries in sections.items():
            heading = f"{record.title} | {record.topic} | {facet}\n"
            search_heading = heading + " ".join(record.keywords) + "\n"
            parts = []
            current = ""
            for entry in entries:
                # Do not split numbered step prefixes from their text.
                sentences = re.split(r"(?<=[!?])\s+|(?<=[a-z.]\.)\s+", entry)
                for sentence in sentences:
                    if embedder.countTokens(search_heading + sentence) > CHUNK_TOKENS:
                        raise RagError(
                            "oversized_sentence",
                            f"Shorten a sentence in {record.id}/{facet}; no truncation used",
                        )
                    candidate = "\n".join(filter(None, [current, sentence]))
                    if embedder.countTokens(search_heading + candidate) > CHUNK_TOKENS:
                        parts.append(current)
                        current = sentence
                    else:
                        current = candidate
            if current:
                parts.append(current)
            for number, part in enumerate(parts):
                chunks.append(
                    Chunk(
                        id=f"{record.id}:{facet}:{number}",
                        record_id=record.id,
                        task=record.task,
                        facet=facet,
                        text=heading + part,
                        topic=record.topic,
                        kind=record.kind,
                        provenance=record.provenance,
                        version=record.version,
                        search_text=search_heading + part,
                    )
                )
    return chunks
