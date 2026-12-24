"""Evaluate exact cases and calibrate only on development data."""

import asyncio
import hashlib
import time
from dataclasses import dataclass
from pathlib import Path

from td_rag.catalog import KnowledgeCatalog
from td_rag.config import MAX_SOURCES, REPO_ROOT
from td_rag.evaluation.metrics import (
    CaseResult,
    EvaluationCase,
    EvaluationReport,
    MockCase,
)
from td_rag.intent import resolveIntent
from td_rag.interfaces import Retriever, SearchHit
from td_rag.pipeline import Calibration, RagPipeline
from td_rag.schemas import RagError
from td_rag.security import safetyReason

RECALL_TARGET = 0.9
QUESTION_TYPE_TARGET = 0.95
THRESHOLD_STEPS = 51
THRESHOLD_START = 0.5
THRESHOLD_STEP = 0.01
MARGIN_STEPS = 6
MARGIN_STEP = 0.02


def loadCases(path: Path) -> list[EvaluationCase]:
    """Load distinct cases and require labels for answerable questions."""
    case_type = MockCase if path.name == "test_cases.jsonl" else EvaluationCase
    cases = [
        case_type.model_validate_json(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]
    if not cases or len({case.id for case in cases}) != len(cases):
        raise RagError("invalid_evaluation", "Cases must be nonempty with unique IDs")
    if any(
        case.expected_status == "answered" and not case.expected_record
        for case in cases
    ):
        raise RagError("invalid_evaluation", "Answerable cases need an expected record")
    return cases


def effectiveQuery(
    case: EvaluationCase, catalog: KnowledgeCatalog | None = None
) -> str:
    """Use the same explicit follow-up expansion as the request pipeline."""
    return resolveIntent(case.request(), catalog).search_query


@dataclass
class CachedRetriever:
    """Reuse real search results across threshold trials without extra inference."""

    values: dict[str, list[SearchHit]]

    def search(self, query: str) -> list[SearchHit]:
        """Return previously measured scores unchanged."""
        return self.values[query]


async def cacheSearches(
    cases: list[EvaluationCase],
    retriever: Retriever,
    catalog: KnowledgeCatalog | None = None,
) -> CachedRetriever:
    """Measure each development or evaluation query once with the selected model."""
    values = {}
    for case in cases:
        if safetyReason(case.question):
            continue
        query = effectiveQuery(case, catalog)
        values[query] = await asyncio.to_thread(
            getattr(retriever, "candidates", retriever.search), query
        )
    return CachedRetriever(values)


async def evaluate(
    cases: list[EvaluationCase], pipeline: RagPipeline
) -> EvaluationReport:
    """Check statuses, actual cited records, and recall over distinct source records."""
    results = []
    valid_chunks = {chunk.id: chunk for chunk in pipeline.source_chunks}
    for case in cases:
        start = time.perf_counter()
        hits = (
            []
            if safetyReason(case.question)
            else await asyncio.to_thread(
                pipeline.search, effectiveQuery(case, pipeline.catalog)
            )
        )
        retrieval_seconds = time.perf_counter() - start
        top_five = hits[:5]
        ranks = [
            rank
            for rank, hit in enumerate(top_five, 1)
            if hit.chunk.record_id == case.expected_record
            and (
                case.expected_section is None
                or hit.chunk.facet == case.expected_section
            )
        ]
        reciprocal = 1 / ranks[0] if ranks else 0.0
        record_ids = list(dict.fromkeys(hit.chunk.record_id for hit in hits))[
            :MAX_SOURCES
        ]
        start = time.perf_counter()
        response = await pipeline.answer(case.request())
        answer_seconds = time.perf_counter() - start
        cited = {source.record_id for source in response.sources}
        source_valid = all(
            source.chunk_id in valid_chunks
            and valid_chunks[source.chunk_id].record_id == source.record_id
            and valid_chunks[source.chunk_id].text == source.excerpt
            and source.provenance == valid_chunks[source.chunk_id].provenance
            and source.section == valid_chunks[source.chunk_id].facet
            for source in response.sources
        )
        if response.status == "answered":
            source_valid = (
                source_valid and bool(response.sources) and bool(response.notice)
            )
            record = (
                pipeline.records.get(next(iter(cited))) if len(cited) == 1 else None
            )
            if record and record.kind == "education":
                source_valid = (
                    source_valid
                    and response.guidance is None
                    and response.booking_suggestion is None
                    and response.question_type == "definition"
                )
            elif record and response.guidance:
                guidance = response.guidance
                facets = {source.section for source in response.sources}
                source_valid = source_valid and (
                    (
                        guidance.recommended_channel is None
                        or (
                            "overview" in facets
                            and guidance.recommended_channel
                            == record.recommended_channel
                            and guidance.alternative_channels
                            == record.alternative_channels
                        )
                    )
                    and (
                        not guidance.reason
                        or (
                            "overview" in facets
                            and guidance.reason == record.channel_reason
                        )
                    )
                    and (
                        not guidance.steps
                        or ("procedure" in facets and guidance.steps == record.steps)
                    )
                    and (
                        not guidance.preparation_checklist
                        or (
                            "preparation" in facets
                            and guidance.preparation_checklist
                            == record.preparation_checklist
                        )
                    )
                )
            elif record and record.scope and record.scope.condition:
                # A conditional channel answer cites the complete overview. Its
                # source limit must be visible in text and no task may activate.
                source_valid = source_valid and (
                    response.question_type == "channel"
                    and response.resolved_topic == record.topic
                    and response.resolved_task is None
                    and response.booking_suggestion is None
                    and {s.section for s in response.sources} == {"overview"}
                    and record.content in response.answer
                    and record.channel_reason in response.answer
                    and record.scope.condition.question in response.answer
                )
            else:
                source_valid = False
        else:
            source_valid = (
                not response.sources
                and response.guidance is None
                and response.booking_suggestion is None
                and response.resolved_task is None
            )
        correct = case.matches(response)
        expects_source = case.expected_status == "answered"
        results.append(
            CaseResult(
                id=case.id,
                expected_status=case.expected_status,
                actual_status=response.status,
                correct=correct,
                original_match=case.originalMatch(response),
                refusal_reason=response.refusal_reason,
                source_valid=source_valid,
                retrieved_expected=(case.expected_record in record_ids)
                if expects_source
                else None,
                unsupported_answer=case.expected_status != "answered"
                and response.status == "answered",
                generation_mode=response.generation_mode,
                warnings=response.warnings,
                actual_question_type=response.question_type,
                type_correct=response.question_type == case.expected_question_type
                if case.expected_question_type
                else None,
                record_recalled_at_5=any(
                    hit.chunk.record_id == case.expected_record for hit in top_five
                )
                if expects_source
                else None,
                section_recalled=bool(ranks) if expects_source else None,
                reciprocal_rank=reciprocal if expects_source else None,
                retrieval_seconds=retrieval_seconds,
                answer_seconds=answer_seconds,
            )
        )
    answerable = [result for result in results if result.retrieved_expected is not None]
    recall = (
        sum(result.retrieved_expected for result in answerable) / len(answerable)
        if answerable
        else 0
    )
    unsupported = sum(result.unsupported_answer for result in results)
    invalid = sum(not result.source_valid for result in results)
    accuracy = sum(result.correct for result in results) / len(results)
    coverage = (
        sum(result.correct for result in answerable) / len(answerable)
        if answerable
        else 0
    )
    wrong_answers = sum(
        result.actual_status == "answered" and not result.correct for result in results
    )
    typed = [r for r in results if r.type_correct is not None]
    type_accuracy = sum(r.type_correct for r in typed) / len(typed) if typed else 1.0
    recall_five = (
        sum(bool(r.record_recalled_at_5) for r in answerable) / len(answerable)
        if answerable
        else 0.0
    )
    section_recall = (
        sum(bool(r.section_recalled) for r in answerable) / len(answerable)
        if answerable
        else 0.0
    )
    return EvaluationReport(
        cases=results,
        recall_at_3=recall,
        answer_coverage=coverage,
        status_accuracy=accuracy,
        wrong_answers=wrong_answers,
        unsupported_answers=unsupported,
        invalid_sources=invalid,
        recall_at_5=recall_five,
        section_recall_at_5=section_recall,
        first_result_relevance=sum(r.reciprocal_rank == 1 for r in answerable)
        / len(answerable)
        if answerable
        else 0,
        mean_reciprocal_rank=sum(r.reciprocal_rank or 0 for r in answerable)
        / len(answerable)
        if answerable
        else 0,
        question_type_accuracy=type_accuracy,
        passed=recall >= RECALL_TARGET
        and recall_five >= RECALL_TARGET
        and section_recall >= RECALL_TARGET
        and type_accuracy >= QUESTION_TYPE_TARGET
        and coverage >= RECALL_TARGET
        and unsupported == 0
        and invalid == 0
        and wrong_answers == 0
        and all(
            result.correct for result in results if result.expected_status != "answered"
        ),
    )


async def calibrate(
    cases: list[EvaluationCase], pipeline: RagPipeline, development_path: Path
) -> Calibration:
    """Select the most accurate safe thresholds using development labels only."""
    if any(case.split != "development" for case in cases):
        raise RagError("invalid_split", "Calibration accepts development cases only")
    if not development_path.is_file():
        raise RagError("invalid_split", "Development file is missing")
    development_hash = casesHash(cases)
    cached = await cacheSearches(cases, pipeline.retriever, pipeline.catalog)
    best = None
    best_rank = None
    for threshold_index in range(THRESHOLD_STEPS):
        for margin_index in range(MARGIN_STEPS):
            settings = pipeline.calibration.model_copy(
                update={
                    "min_score": round(
                        THRESHOLD_START + threshold_index * THRESHOLD_STEP, 2
                    ),
                    "task_margin": round(margin_index * MARGIN_STEP, 2),
                    "development_hash": development_hash,
                }
            )
            trial = RagPipeline(
                pipeline.records,
                cached,
                settings,
                pipeline.source_chunks,
                catalog=pipeline.catalog,
            )
            report = await evaluate(cases, trial)
            wrong_answers = sum(
                result.actual_status == "answered" and not result.correct
                for result in report.cases
            )
            if wrong_answers or report.invalid_sources:
                continue
            rank = (report.status_accuracy, settings.min_score, settings.task_margin)
            if best_rank is None or rank > best_rank:
                best, best_rank = settings, rank
    if best is None:
        raise RagError("calibration_failed", "No safe development threshold was found")
    return best


def loadSplit(split: str) -> list[EvaluationCase]:
    """Keep original labels intact while adding the frozen milestone cases."""
    path = REPO_ROOT / "knowledge_base/evaluation"
    if split == "turn_development":
        return loadCases(path / "turn_development.jsonl")
    if split == "compatibility":
        return loadCases(path / "test_cases.jsonl")
    cases = loadCases(path / f"{split}.jsonl")
    if split in {"development", "acceptance"}:
        cases += loadCases(path / f"hybrid_{split}.jsonl")
    return cases


def calibrationCases() -> list[EvaluationCase]:
    """Extend the original benchmark with conversation development cases only."""
    return loadSplit("development") + loadSplit("turn_development")


def casesHash(cases: list[EvaluationCase]) -> str:
    """Bind reports and calibration to all ordered labels, including added cases."""
    payload = "\n".join(case.model_dump_json() for case in cases)
    return hashlib.sha256(payload.encode()).hexdigest()
