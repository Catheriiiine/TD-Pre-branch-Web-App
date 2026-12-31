"""End-to-end chat benchmark over local labelled questions, without response caching."""

import resource
import sys
from collections import defaultdict
from itertools import cycle, islice
from time import perf_counter

import numpy as np

from td_rag.evaluation.runner import casesHash, loadSplit
from td_rag.pipeline import RagPipeline
from td_rag.schemas import RagResponse, RagTurnResponse
from td_rag.timing import measurements

MEDIAN_TARGET = 6
P95_TARGET = 9
TURN_LIMIT = 10
GENERATION_TARGET = 0.9


def displaySources(response: RagTurnResponse | None, *, detailed: bool = False) -> None:
    """Use one number per source record while retaining all cited chunks."""
    if not response or not response.citations:
        if detailed:
            print("No sources for the last reply.")
        return
    print("\nSources")
    records = list(dict.fromkeys(source.record_id for source in response.citations))
    for i, record in enumerate(records, 1):
        group = [s for s in response.citations if s.record_id == record]
        first = group[0]
        title = (
            first.source_title
            if first.provenance == "public_education"
            else "Simulated — "
            + first.title.replace("a sample account", "an account").replace(
                "sample ", ""
            )
        )
        print(f"[{i}] {title}")
        if detailed:
            print(
                f"    {first.provenance} | {first.source_reference} | v{first.version}, reviewed {first.reviewed_at}"
            )
            for source in group:
                print(f"    {source.chunk_id} — {source.excerpt}")


def displayTurn(response: RagTurnResponse) -> None:
    """Display the same concise answer in live chat and timed evaluations."""
    print(response.answer)
    displaySources(response)
    sys.stdout.flush()


def displayResponse(response: RagResponse) -> None:
    """Print and flush the same complete reply in the chat and timed benchmark."""
    print(response.answer)
    print(f"Mode: {response.generation_mode}; status: {response.status}")
    for source in response.sources:
        print(
            f"  Source: {source.chunk_id} [{source.provenance}] {source.source_reference} (v{source.version}, reviewed {source.reviewed_at})"
        )
    for warning in response.warnings:
        print(f"  Warning: {warning}")
    if response.booking_suggestion:
        print(response.booking_suggestion.model_dump_json())
    for number, choice in enumerate(response.clarification_choices, 1):
        print(f"  {number}. {choice.label}")
    sys.stdout.flush()


def distribution(seconds: list[float]) -> dict:
    """Summarize sequential timings in seconds."""
    return {
        "count": len(seconds),
        "median": float(np.median(seconds)),
        "p95": float(np.percentile(seconds, 95)),
        "maximum": max(seconds),
    }


async def benchmarkLatency(
    pipeline: RagPipeline, turns: int, *, live: bool, chat: bool = False
) -> dict:
    """Time request construction through output flush, keeping provider failures visible."""
    cases = loadSplit("development") + loadSplit("acceptance")
    rows = []
    groups = defaultdict(list)
    attempts = generated = 0
    for case in islice(cycle(cases), turns):
        times = {}
        token = measurements.set(times)
        try:
            start = perf_counter()
            response = await pipeline.answer(case.request(), started=start, chat=chat)
            displayResponse(response)
            times["total"] = perf_counter() - start
        finally:
            measurements.reset(token)
        fallback = any(w.startswith("ollama_fallback:") for w in response.warnings)
        used = response.generation_mode == "ollama"
        attempts += int(fallback or used)
        generated += int(used)
        group = (
            response.generation_mode
            if response.status == "answered"
            else response.status
        )
        if fallback:
            group = "fallback"
        groups[group].append(times["total"])
        rows.append(
            dict(
                id=case.id,
                group=group,
                correct=case.matches(response),
                warnings=response.warnings,
                timings=times,
            )
        )
    total = distribution([row["timings"]["total"] for row in rows])
    rate = generated / attempts if attempts else 0
    passed = (
        total["median"] < MEDIAN_TARGET
        and total["p95"] < P95_TARGET
        and total["maximum"] < TURN_LIMIT
        and (
            not live
            or (
                rate >= GENERATION_TARGET
                and float(np.median(groups["ollama"])) < MEDIAN_TARGET
            )
        )
        and all(
            row["correct"] and "retrieval_timeout" not in row["warnings"]
            for row in rows
        )
    )
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return dict(
        passed=passed,
        total=total,
        groups={key: distribution(values) for key, values in groups.items()},
        eligible=attempts,
        generated=generated,
        ollama_rate=rate if live else None,
        generated_fraction=generated / turns,
        peak_python_rss_bytes=peak if sys.platform == "darwin" else peak * 1024,
        evaluation_hash=casesHash(cases),
        corpus_hash=pipeline.calibration.corpus_hash,
        turns=rows,
    )
