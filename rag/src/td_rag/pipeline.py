"""Stateless evidence selection over ranked passages and explicit question types."""

import asyncio
import json
import threading
from dataclasses import dataclass, field, replace
from pathlib import Path
from time import perf_counter

from pydantic import Field

from td_rag.catalog import KnowledgeCatalog, defaultCatalog
from td_rag.config import MAX_CONTEXT_CHARS, RETRIEVAL_VERSION
from td_rag.conversation import answerTurn
from td_rag.coverage import mentionsProcedureCondition, procedureCoverage
from td_rag.evidence import assembleResponse, clarification, conditionalChannel
from td_rag.generation.template import TemplateGenerator
from td_rag.intent import IntentHint, resolveIntent
from td_rag.interfaces import Generator, Retriever, SearchHit
from td_rag.questions import missingDetail, requestedQuestion
from td_rag.schemas import (
    Chunk,
    KnowledgeRecord,
    PendingClarification,
    RagError,
    RagRequest,
    RagResponse,
    RagTurnResponse,
    Schema,
)
from td_rag.security import safetyReason, safetyResponse
from td_rag.timing import PROCESSING_SECONDS, rankings, recordTime

RESPONSE_BUDGET = PROCESSING_SECONDS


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

    async def answerTurn(
        self, request: RagRequest, *, started: float | None = None
    ) -> RagTurnResponse:
        """Answer a complete chat turn, including two separately cited questions."""
        return await answerTurn(self, request, started)

    async def answer(
        self,
        request: RagRequest,
        *,
        started: float | None = None,
        chat: bool = False,
        compound: bool = False,
    ) -> RagResponse:
        """Share the chat deadline between retrieval and validated generation."""
        entered = perf_counter()
        start = entered if started is None else started
        reason = safetyReason(
            request.question,
            card_context=request.active_task == "replace_debit"
            or request.active_topic == "debit",
        )
        recordTime("input", entered)
        if reason:
            return safetyResponse(reason)
        if request.history:
            request = request.model_copy(
                update={
                    "history": [
                        t for t in request.history if not safetyReason(t.content)
                    ]
                }
            )
        prepared = None
        try:
            async with asyncio.timeout(RESPONSE_BUDGET - (perf_counter() - start)):
                prepared = await self.prepareAnswer(request)
                recordTime("preparation_total", entered)
                if (
                    compound
                    or prepared.question_type == "preparation"
                    or (chat and prepared.question_type != "definition")
                ):
                    return prepared
                if prepared.status != "answered" or (
                    prepared.guidance is None and prepared.question_type != "definition"
                ):
                    return prepared
                generation_start = perf_counter()
                try:
                    return await self.generator.generate(request, prepared)
                finally:
                    recordTime("generation_total", generation_start)
        except TimeoutError:
            if prepared is None:
                return RagResponse(
                    status="unsupported",
                    answer="The demo is temporarily unavailable. Please try again.",
                    warnings=["retrieval_timeout"],
                )
            prepared.warnings.append(
                "ollama_fallback: timeout; using the template answer"
            )
            return prepared

    async def prepareAnswer(self, request: RagRequest) -> RagResponse:
        """Select evidence and prepare the complete response before generation."""
        trace = rankings.get()
        if trace is not None:
            trace.append([])
        if not self.catalog.validContext(request):
            return RagResponse(
                status="clarification_needed",
                answer="Please specify the banking topic again; the supplied topic or task context is unknown or inconsistent.",
            )
        hint = resolveIntent(request, self.catalog)
        detail = missingDetail(requestedQuestion(request.question))
        topic_records = [r for r in self.records.values() if r.topic == hint.topic]
        covered_topic = hint.topic is None or bool(topic_records)
        if hint.advice:
            requested_topics = self.catalog.matchTopics(hint.text)
            choices = clarification(
                [
                    r
                    for r in self.records.values()
                    if r.kind == "education" and r.topic in requested_topics
                ],
                replace(hint, topic=None),
            )
            return RagResponse(
                status="unsupported",
                answer="I cannot choose an account for you or give personal advice. I can explain the available terms.",
                clarification_choices=choices.clarification_choices,
                pending=choices.pending,
            )
        if hint.ambiguous and any(
            not any(r.topic == topic for r in self.records.values())
            for topic in self.catalog.matchTopics(hint.text)
        ):
            return RagResponse(
                status="unsupported",
                answer="The available knowledge does not cover this request.",
            )
        if detail or hint.unsupported or not covered_topic:
            return RagResponse(
                status="unsupported",
                question_type=hint.question_type,
                answer=f"The available records do not specify {detail}."
                if detail
                else "The available knowledge does not cover this request.",
            )
        if (
            hint.declines_booking
            and not hint.topic
            and not hint.ambiguous
            and not hint.contextual
        ):
            return RagResponse(
                status="unsupported",
                answer="No appointment has been requested.",
                resolved_task=request.active_task,
                resolved_topic=request.active_topic
                or self.catalog.topicForTask(request.active_task),
            )
        if (
            not hint.topic
            and not hint.ambiguous
            and "card" in hint.text.split()
            and "replace" not in hint.text
            and "replacement" not in hint.text
        ):
            return RagResponse(
                status="clarification_needed", answer="Which type of card do you mean?"
            )
        if hint.question_type == "unknown" and mentionsProcedureCondition(
            hint.text, topic_records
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
            records = (
                list(self.records.values()) if hint.topic or hint.ambiguous else []
            )
            if hint.ambiguous:
                topics = self.catalog.matchTopics(hint.query)
                if len(topics) > 1:
                    records = [
                        record
                        for topic in topics
                        for record in records
                        if record.topic == topic and record.kind == "procedure"
                    ]
            return clarification(records, hint)
        search_start = perf_counter()
        candidates = await asyncio.to_thread(self.search, hint.search_query)
        if trace is not None:
            trace[-1] = [(hit.chunk.record_id, hit.chunk.facet) for hit in candidates]
        hits = self.eligible(candidates, hint)
        recordTime("retrieval", search_start)
        # With an explicit topic, rank only records that can answer this request.
        # Preserve the ambiguity check for queries with no identified topic.
        scope_hint = hint
        if (
            request.confirmed_condition
            and request.confirmed_condition == request.active_task
            and self.catalog.topicForTask(request.active_task) == hint.topic
        ):
            scope_hint = replace(hint, task=request.active_task)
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
                refusal_reason="insufficient_evidence",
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
                pending=PendingClarification(
                    question=request.question, topic=record.topic, task=record.task
                ),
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
        return assembleResponse(record, chunks, hint)
