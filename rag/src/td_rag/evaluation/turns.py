"""Measure complete chat turns with source, action, and visible item checks."""

import asyncio
import hashlib
import json
import re
import resource
import sys
from itertools import cycle, islice
from pathlib import Path
from time import perf_counter

from td_rag.config import REPO_ROOT
from td_rag.evaluation.latency import (
    GENERATION_TARGET,
    MEDIAN_TARGET,
    P95_TARGET,
    TURN_LIMIT,
    displayTurn,
    distribution,
)
from td_rag.pipeline import RagPipeline
from td_rag.schemas import ConversationContext, RagRequest, RagResponse
from td_rag.timing import measurements, rankings

RELEVANCE_TARGET = 0.95
CASES = REPO_ROOT / "knowledge_base/evaluation/turns.jsonl"
SECTIONS = {
    "procedure": "procedure",
    "appointment": "procedure",
    "definition": "definition",
    "preparation": "preparation",
    "channel": "overview",
}


HOLDOUT = CASES.with_name("holdout.jsonl")
DIALOG_DEVELOPMENT = CASES.with_name("dialog_development.jsonl")
DIALOG_EVALUATION = CASES.with_name("dialog_evaluation.jsonl")


def loadTurns(path: Path = CASES) -> list[dict]:
    """Read the separately frozen labels. Never use these cases for calibration."""
    return [json.loads(line) for line in path.read_text().splitlines()]


def checkPart(pipeline: RagPipeline, expected: dict, part: RagResponse) -> list[str]:
    """Check the actual displayed text alongside evidence and structured fields."""
    errors = []
    if part.status != expected["status"]:
        errors.append("status")
    if expected.get("reason") and (
        not part.security_guidance
        or part.security_guidance.rule_id != expected["reason"]
        or part.refusal_reason != expected["reason"]
        or part.security_guidance.message not in part.answer
    ):
        errors.append("safety")
    booking = part.booking_suggestion
    if (booking.purpose if booking else None) != expected.get("booking") or (
        booking and booking.source_ids != [s.chunk_id for s in part.sources]
    ):
        errors.append("booking")
    if not expected.get("record"):
        if part.sources or part.guidance:
            errors.append("unexpected_evidence")
        return errors
    record = pipeline.records[expected["record"]]
    kind = expected["kind"]
    if (
        part.question_type != kind
        or part.resolved_topic
        != (None if expected.get("conditional") else record.topic)
        or part.resolved_task != (None if expected.get("conditional") else record.task)
    ):
        errors.append("intent")
    sections = {SECTIONS[kind]}
    if "procedure" in sections:
        sections.add("overview")
    chunks = {
        c.id: c
        for c in pipeline.source_chunks
        if c.record_id == record.id and c.facet in sections
    }
    if (
        not chunks
        or set(chunks) != {s.chunk_id for s in part.sources}
        or any(
            source.record_id != record.id
            or source.excerpt != chunks[source.chunk_id].text
            or source.section != chunks[source.chunk_id].facet
            or source.source_reference != record.source_reference
            or source.provenance != record.provenance
            or source.version != record.version
            or source.reviewed_at != record.reviewed_at
            for source in part.sources
        )
    ):
        errors.append("sources")
    if part.notice not in part.answer:
        errors.append("notice")
    if kind == "definition" and part.guidance:
        errors.append("education_action")
    if kind in {"procedure", "appointment", "preparation"}:
        preparation = kind == "preparation"
        items = record.preparation_checklist if preparation else record.steps
        field = "preparation_checklist" if preparation else "steps"
        lines = [
            f"- {item}" if preparation else f"{i}. {item}"
            for i, item in enumerate(items, 1)
        ]
        if (
            getattr(part.guidance, field, None) != items
            or "\n".join(lines) not in part.answer
            or any(part.answer.count(item) != 1 for item in items)
        ):
            errors.append("items")
    if expected.get("conditional"):
        if (
            not part.pending
            or part.pending.missing != expected["missing"]
            or part.guidance
            or part.booking_suggestion
        ):
            errors.append("condition")
    elif kind == "channel" and (
        not part.guidance
        or part.guidance.recommended_channel != record.recommended_channel
        or part.guidance.alternative_channels != record.alternative_channels
        or record.content not in part.answer
    ):
        errors.append("channel")
    return errors


def conversations() -> list[list[dict]]:
    """Exercise thirty six-turn journeys, carrying the real previous result."""
    journeys = []
    for name, action in (
        ("tfsa", "open a TFSA"),
        ("chequing", "open a chequing account"),
        ("balance", "check my balance"),
        ("cash", "withdraw cash"),
        ("access", "get help signing in"),
    ):
        record = "mock-" + name
        for opening in (
            "How do I",
            "Help me",
            "Can I",
            "I need to",
            "Show me how to",
            "What are the steps to",
        ):
            steps = [
                (f"{opening} {action}?", "procedure", record),
                ("What should I bring?", "preparation", record),
                ("Where can I do that?", "channel", record),
                ("What paperwork do I need for this?", "preparation", record),
                (
                    "Actually, how do I open a TFSA?"
                    if name != "tfsa"
                    else "Actually, how do I open a chequing account?",
                    "procedure",
                    "mock-tfsa" if name != "tfsa" else "mock-chequing",
                ),
                (
                    "Can I do it from home?",
                    "channel",
                    "mock-tfsa" if name != "tfsa" else "mock-chequing",
                ),
            ]
            journeys.append(
                [
                    dict(
                        id=f"journey-{len(journeys) + 1}-{i}",
                        group="conversation",
                        question=q,
                        parts=[dict(status="answered", record=r, kind=k)],
                    )
                    for i, (q, k, r) in enumerate(steps, 1)
                ]
            )
    return journeys


async def measureTurn(
    pipeline: RagPipeline, case: dict, context: ConversationContext
) -> tuple[dict, ConversationContext]:
    """Start before request construction and stop after flushing every response part."""
    times = {}
    traces = []
    timer = measurements.set(times)
    trace = rankings.set(traces)
    try:
        start = perf_counter()
        request = RagRequest(question=case["question"], **context.model_dump())
        result = await pipeline.answerTurn(request, started=start)
        output_start = perf_counter()
        displayTurn(result)
        times["display"] = perf_counter() - output_start
        times["total"] = perf_counter() - start
    finally:
        measurements.reset(timer)
        rankings.reset(trace)
    errors = [] if len(case["parts"]) == len(result.parts) else ["part_count"]
    visible = result.answer
    expected_sources = list(
        dict.fromkeys(s.chunk_id for p in result.parts for s in p.sources)
    )
    records = list(dict.fromkeys(s.record_id for s in result.citations))
    references = set(re.findall(r"\[(\d+)\]", visible))
    if [s.chunk_id for s in result.citations] != expected_sources or references != {
        str(i + 1) for i in range(len(records))
    }:
        errors.append("visible_sources")
    if case.get("visible", "").lower() not in visible.lower():
        errors.append("visible_text")
    for part in result.parts:
        if part.security_guidance and part.security_guidance.message not in visible:
            errors.append("visible_safety")
        if part.pending and part.pending.missing == "card_type" and part.sources:
            if (
                "physically damaged" not in visible
                or result.next_context.active_task
                or result.next_context.confirmed_condition
            ):
                errors.append("visible_condition")
        if (
            part.refusal_reason == "check_functionality"
            and "checking whether" not in visible
        ):
            errors.append("visible_limitation")
        if part.guidance:
            items = part.guidance.steps or part.guidance.preparation_checklist
            if any(visible.count(item) != 1 for item in items):
                errors.append("visible_items")
        if part.booking_suggestion and part.booking_suggestion.label not in visible:
            errors.append("visible_booking")
    if case["group"] == "correction" and not (
        result.next_context.interpretation
        and result.next_context.interpretation.correction
    ):
        errors.append("correction")
    if case["group"] == "switch" and not (
        result.next_context.interpretation
        and result.next_context.interpretation.topic_changed
    ):
        errors.append("switch")
    ranks = []
    raw_ranks = []
    for i, label in enumerate(case["parts"]):
        if i < len(result.parts):
            errors.extend(checkPart(pipeline, label, result.parts[i]))
        if label.get("record"):
            target = (label["record"], SECTIONS[label["kind"]])
            order = traces[i] if i < len(traces) else []
            raw_ranks.append(order.index(target) + 1 if target in order[:5] else None)
            # Use the actual detected facet, never an expected topic, to route results.
            kind = result.parts[i].question_type if i < len(result.parts) else "unknown"
            routed = [item for item in order if item[1] == SECTIONS.get(kind)]
            ranks.append(routed.index(target) + 1 if target in routed[:5] else None)
    warnings = [w for part in result.parts for w in part.warnings]
    if "retrieval_timeout" in warnings:
        errors.append("timeout")
    generated = result.response_mode == "ollama"
    fallback = any(w.startswith("ollama_fallback:") for w in warnings)
    return dict(
        id=case["id"],
        group=case["group"],
        errors=errors,
        ranks=ranks,
        raw_ranks=raw_ranks,
        timings=times,
        warnings=warnings,
        generated=generated,
        safety=bool(result.parts[0].security_guidance),
        interpreted=result.intent_method == "ollama",
        answer=result.answer,
        attempted=generated or fallback,
        actual=[(p.status, p.question_type, p.resolved_topic) for p in result.parts],
        explanations=[p.answer for p in result.parts if p.generation_mode == "ollama"],
    ), result.next_context


def summarize(rows: list[dict], live: bool) -> dict:
    """Keep deterministic answers separate from attempted generations."""
    total = distribution([r["timings"]["total"] for r in rows])
    calls = [r for r in rows if r["attempted"]]
    generated = [r["timings"]["total"] for r in rows if r["generated"]]
    ranks = [rank for r in rows for rank in r["ranks"]]
    raw = [rank for r in rows for rank in r["raw_ranks"]]
    follow = [r for r in rows if r["group"] in {"followup", "conversation"}]
    relevance = ranks.count(1) / len(ranks) if ranks else None
    recall = sum(rank is not None for rank in ranks) / len(ranks) if ranks else None
    rate = len(generated) / len(calls) if calls else None
    intent = sum(
        not set(r["errors"]).intersection({"intent", "status", "part_count", "safety"})
        for r in rows
    ) / len(rows)
    follow_rate = sum(not r["errors"] for r in follow) / len(follow) if follow else None
    intents = [r for r in rows if "intent" in r["timings"]]
    valid_intent = (
        sum(r["interpreted"] for r in intents) / len(intents) if intents else None
    )
    eligible = sum(not r["safety"] for r in rows)
    groups = {
        name: [r for r in rows if r["group"] == name]
        for name in sorted({r["group"] for r in rows})
    }
    passed = (
        (valid_intent is None or valid_intent >= GENERATION_TARGET)
        and all(not r["errors"] for r in rows)
        and (relevance is None or relevance >= RELEVANCE_TARGET)
        and (recall is None or recall == 1.0)
        and total["median"] < MEDIAN_TARGET
        and total["p95"] < P95_TARGET
        and total["maximum"] < TURN_LIMIT
        and (
            not live or not any(r["group"] == "definition" for r in rows) or bool(calls)
        )
        and (
            not calls
            or (
                rate >= GENERATION_TARGET
                and distribution(generated)["median"] < MEDIAN_TARGET
            )
        )
    )
    return dict(
        passed=passed,
        intent_attempts=len(intents),
        intent_valid_rate=valid_intent,
        two_calls=sum("writing" in r["timings"] for r in intents),
        non_safety_written_fraction=len(generated) / eligible if eligible else None,
        fallback_count=eligible - len(generated),
        group_accuracy={
            name: sum(not r["errors"] for r in group) / len(group)
            for name, group in groups.items()
        },
        total=total,
        correct=sum(not r["errors"] for r in rows),
        intent_accuracy=intent,
        followup_accuracy=follow_rate,
        first_result_relevance=relevance,
        recall_at_5=recall,
        raw_first_result_relevance=raw.count(1) / len(raw) if raw else None,
        raw_recall_at_5=sum(v is not None for v in raw) / len(raw) if raw else None,
        attempted=len(calls),
        generated=len(generated),
        generation_rate=rate,
        generated_fraction=len(generated) / len(rows),
        generated_latency=distribution(generated) if generated else None,
        turns=rows,
    )


async def evaluateTurns(pipeline: RagPipeline, suite: str, live: bool) -> dict:
    """Run synthetic questions, controlled conversations or a concurrent diagnostic."""
    path = {
        "holdout": HOLDOUT,
        "dialog": DIALOG_EVALUATION,
        "dialog-dev": DIALOG_DEVELOPMENT,
        "intent": DIALOG_EVALUATION,
    }.get(suite, CASES)
    cases = loadTurns(path)
    rows = []
    if suite == "intent":
        cases = [c for c in cases if c["group"] in {"correction", "vague"}][:50]
    if suite == "concurrent":
        for size in (2, 4):
            queries = [c for c in cases if c["group"] == "definition"][:size]
            results = await asyncio.gather(
                *(measureTurn(pipeline, c, ConversationContext()) for c in queries)
            )
            for row, _ in results:
                rows.append(row | {"callers": size})
    elif suite == "conversation":
        for journey in conversations():
            state = ConversationContext()
            for case in journey:
                row, state = await measureTurn(pipeline, case, state)
                rows.append(row)
    else:
        if suite == "compound":
            cases = list(
                islice(cycle(c for c in cases if c["group"] == "compound"), 50)
            )
        for case in cases:
            row, _ = await measureTurn(
                pipeline, case, ConversationContext(**case["context"])
            )
            rows.append(row)
    if suite == "intent" and live:
        for row in rows:
            if "intent" not in row["timings"]:
                row["errors"].append("missing_intent_attempt")
    return summarize(rows, live) | dict(
        suite=suite,
        fixture_hash=hashlib.sha256(
            json.dumps(conversations(), sort_keys=True).encode()
            if suite == "conversation"
            else path.read_bytes()
        ).hexdigest(),
        corpus_hash=pipeline.calibration.corpus_hash,
        model_identity=pipeline.calibration.model_identity,
        peak_python_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        * (1 if sys.platform == "darwin" else 1024),
    )
