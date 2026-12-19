"""Stateless evidence selection over ranked passages and explicit question types."""

import asyncio
import json
import threading
from dataclasses import dataclass, field, replace
from pathlib import Path

from pydantic import Field

from td_rag.catalog import KnowledgeCatalog, defaultCatalog
from td_rag.config import MAX_CONTEXT_CHARS, RETRIEVAL_VERSION
from td_rag.coverage import mentionsProcedureCondition, procedureCoverage
from td_rag.evidence import assembleResponse, clarification, conditionalChannel
from td_rag.generation.template import TemplateGenerator
from td_rag.intent import IntentHint, resolveIntent
from td_rag.interfaces import Generator, Retriever, SearchHit
from td_rag.questions import missingDetail, requestedQuestion
from td_rag.schemas import (
    Chunk,
    KnowledgeRecord,
    RagError,
    RagRequest,
    RagResponse,
    Schema,
)


class Calibration(Schema):
    """Raw semantic evidence cutoffs, bound to corpus/model/retrieval versions."""

    min_score: float = Field(ge=-1, le=1)
    task_margin: float = Field(ge=0, le=2)
    corpus_hash: str
    model_identity: str
    development_hash: str
    retrieval_version: str = RETRIEVAL_VERSION

    @classmethod
    def load(cls, path: Path, corpus_hash: str, model_identity: str) -> "Calibration":
        """Reject legacy cutoffs instead of interpreting cosine as a fused score."""
        try:
            payload = json.loads(path.read_text())
            if payload.get("retrieval_version") != RETRIEVAL_VERSION:
                raise ValueError("Retrieval changed")
            calibration = cls.model_validate(payload)
            if (calibration.corpus_hash, calibration.model_identity) != (
                corpus_hash,
                model_identity,
            ):
                raise ValueError("Corpus or model changed")
            return calibration
        except (OSError, ValueError) as exc:
            raise RagError(
                "calibration_required", "Run calibrate using development cases"
            ) from exc


@dataclass
class RagPipeline:
    """Keep retrieval and response assembly independent of HTTP and sessions."""

    records: dict[str, KnowledgeRecord]
    retriever: Retriever
    calibration: Calibration
    source_chunks: list[Chunk]
    generator: Generator = field(default_factory=TemplateGenerator)
    catalog: KnowledgeCatalog = field(default_factory=defaultCatalog)
    search_lock: object = field(default_factory=threading.Lock, repr=False)

    def search(self, query: str) -> list[SearchHit]:
        """Return the candidate pool under the embedding model's process lock."""
        with self.search_lock:
            method = getattr(self.retriever, "candidates", self.retriever.search)
            return method(query)

    def eligible(self, hits: list[SearchHit], hint: IntentHint) -> list[SearchHit]:
        """Use section type and semantic evidence without a hard task-ID lookup."""
        return [
            hit
            for hit in hits
            if hit.evidence_score >= self.calibration.min_score
            and (hint.question_type == "unknown" or hit.chunk.facet == hint.facet)
        ]

    async def answer(self, request: RagRequest) -> RagResponse:
        """Interpret, search, select complete supported evidence, then generate."""
        if not self.catalog.validContext(request):
            return RagResponse(
                status="clarification_needed",
                answer="Please specify the banking topic again; the supplied topic or task context is unknown or inconsistent.",
            )
        hint = resolveIntent(request, self.catalog)
        detail = missingDetail(requestedQuestion(request.question))
        topic_records = [r for r in self.records.values() if r.topic == hint.topic]
        covered_topic = hint.topic is None or bool(topic_records)
        if detail or hint.unsupported or not covered_topic:
            return RagResponse(
                status="unsupported",
                question_type=hint.question_type,
                answer=f"The available records do not specify {detail}."
                if detail
                else "The available knowledge does not cover this request.",
            )
        if hint.question_type == "unknown" and mentionsProcedureCondition(
            requestedQuestion(request.question).casefold(), topic_records
        ):
            hint = replace(hint, question_type="procedure", facet="procedure")
        if hint.topic and hint.question_type != "unknown" and not hint.ambiguous:
            kind = "education" if hint.question_type == "definition" else "procedure"
            if not any(r.kind == kind for r in topic_records):
                topic_name = self.catalog.topicName(hint.topic)
                return RagResponse(
                    status="unsupported",
                    question_type=hint.question_type,
                    answer=f"The reviewed knowledge base has no {kind} record for {topic_name}.",
                )
        if (
            hint.ambiguous
            or (hint.question_type == "unknown" and hint.topic)
            or hint.missing_context
            or (hint.question_type == "preparation" and not hint.topic)
        ):
            return clarification(list(self.records.values()), hint)
        hits = self.eligible(await asyncio.to_thread(self.search, hint.query), hint)
        # With an explicit topic, rank only records that can answer this request.
        # Preserve the ambiguity check for queries with no identified topic.
        scope_hint = hint
        if hint.contextual and not hint.task:
            topic_tasks = {r.task for r in topic_records if r.task}
            if len(topic_tasks) == 1:
                # A topic-only reference is unambiguous if it has one procedure.
                scope_hint = replace(hint, task=next(iter(topic_tasks)))
        coverage = {
            key: procedureCoverage(self.records[key], request, scope_hint, self.catalog)
            for key in dict.fromkeys(hit.chunk.record_id for hit in hits)
        }
        if hint.topic:
            hits = [
                hit
                for hit in hits
                if hit.chunk.topic == hint.topic
                and coverage[hit.chunk.record_id] != "outside"
            ]
        if not hits:
            return RagResponse(
                status="unsupported",
                question_type=hint.question_type,
                answer="I could not find sufficient evidence for that question in the reviewed knowledge base.",
            )
        selected = hits[0]
        records = list(dict.fromkeys(hit.chunk.record_id for hit in hits))
        # Compare semantic support between distinct interpretations, not RRF units.
        competitor = next(
            (
                hit
                for hit in hits
                if hit.chunk.task != selected.chunk.task
                or hit.chunk.topic != selected.chunk.topic
                or (
                    hint.question_type == "unknown"
                    and hit.chunk.kind != selected.chunk.kind
                )
            ),
            None,
        )
        if (
            competitor
            and (selected.evidence_score - competitor.evidence_score)
            < self.calibration.task_margin
        ):
            return clarification([self.records[key] for key in records], hint)
        record = self.records[selected.chunk.record_id]
        if hint.question_type == "unknown":
            return clarification([self.records[key] for key in records], hint)
        applicability = coverage[record.id]
        if applicability == "outside":
            return RagResponse(
                status="unsupported",
                question_type=hint.question_type,
                answer="The reviewed knowledge base has no procedure for this request.",
            )
        if applicability == "missing_condition" and hint.question_type != "channel":
            return RagResponse(
                status="clarification_needed",
                question_type=hint.question_type,
                answer=record.scope.condition.question,
                clarification_choices=clarification(
                    [record], hint
                ).clarification_choices,
            )
        # All parts of the selected authored section retain qualifiers and numbered steps.
        needed = {hint.facet, "overview"} if hint.facet == "procedure" else {hint.facet}
        chunks = [
            chunk
            for chunk in self.source_chunks
            if chunk.record_id == record.id and chunk.facet in needed
        ]
        if not chunks:
            raise RagError(
                "missing_sources", "Selected section has no indexed source chunks"
            )
        if sum(len(chunk.text) for chunk in chunks) > MAX_CONTEXT_CHARS:
            raise RagError(
                "evidence_too_large", "Split this section into smaller authored records"
            )
        if applicability == "missing_condition":
            return conditionalChannel(record, chunks, hint)
        response = assembleResponse(record, chunks, hint)
        return await self.generator.generate(request, response)
