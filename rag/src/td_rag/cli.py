"""Local commands; no model downloads occur outside the prepare command."""

import argparse
import asyncio
import json
import time
from pathlib import Path

import httpx
from pydantic import ValidationError

from td_rag.catalog import KnowledgeCatalog
from td_rag.config import REPO_ROOT, Settings
from td_rag.evaluation.benchmark import benchmark
from td_rag.evaluation.latency import benchmarkLatency, displaySources, displayTurn
from td_rag.evaluation.runner import (
    calibrate,
    calibrationCases,
    casesHash,
    evaluate,
    loadSplit,
)
from td_rag.evaluation.turns import evaluateTurns
from td_rag.generation.ollama import OllamaGenerator
from td_rag.ingestion.chunker import chunkRecords
from td_rag.ingestion.contracts import recordSchema
from td_rag.ingestion.loader import loadKnowledgeBase
from td_rag.ingestion.source_drafts import (
    generatedAt,
    generateSourceDrafts,
    writeDrafts,
)
from td_rag.ingestion.validation import validateBundle
from td_rag.intent import resolveIntent
from td_rag.pipeline import RagPipeline
from td_rag.retrieval.embeddings import LocalEmbedder, prepareModel
from td_rag.retrieval.vector_index import VectorIndex
from td_rag.runtime import buildPipeline
from td_rag.schemas import ConversationContext, RagError, RagRequest, RagTurnResponse
from td_rag.security import safetyReason, safetyResponse
from td_rag.timing import measurements


async def interactiveChat(pipeline: RagPipeline, debug: bool = False) -> None:
    """Keep only bounded in-process context; quit or restart clears it."""
    print(
        "Public education and source-referenced procedures. Procedure sources are not independently verified. Not personal financial advice. Do not enter personal data. /help for commands."
    )
    context = ConversationContext()
    response = None
    while True:
        try:
            question = await asyncio.to_thread(input, "You: ")
        except EOFError:
            break
        started = time.perf_counter()
        if question == "/quit":
            break
        if question == "/help":
            print(
                "/sources  Full references    /debug  Toggle diagnostics    /reset  Clear chat    /quit  Exit"
            )
            continue
        if question == "/debug":
            debug = not debug
            print("Diagnostics on." if debug else "Diagnostics off.")
            continue
        if question == "/sources":
            displaySources(response, detailed=True)
            continue
        if question == "/reset":
            response = None
            context = ConversationContext()
            print("Context cleared.")
            continue
        times = {}
        timer = measurements.set(times if debug else None)
        try:
            response = await pipeline.answerTurn(
                RagRequest(question=question, **context.model_dump()), started=started
            )
        except ValidationError:
            print("Enter a non-empty question of up to 2,000 characters.")
            continue
        except RagError as exc:
            print(f"Request failed: {exc}")
            continue
        finally:
            measurements.reset(timer)
        displayTurn(response)
        if debug:
            times["total"] = time.perf_counter() - started
            print(
                json.dumps(
                    dict(
                        intent_method=response.intent_method,
                        response_mode=response.response_mode,
                        parts=[
                            dict(
                                intent=p.question_type,
                                status=p.status,
                                topic=p.resolved_topic,
                                evidence=[s.chunk_id for s in p.sources],
                                warnings=p.warnings,
                            )
                            for p in response.parts
                        ],
                        seconds={k: round(v, 4) for k, v in times.items()},
                    ),
                    indent=2,
                )
            )
        context = response.next_context


async def modelMetadata(settings: Settings) -> dict:
    """Record installed Ollama digests when a live evaluation is requested."""
    if settings.generator != "ollama":
        return {}
    try:
        async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
            result = await client.get(f"{settings.ollama_url}/api/tags")
            result.raise_for_status()
        matches = [
            model
            for model in result.json()["models"]
            if model["name"] == settings.ollama_model
        ]
        return {
            "ollama_model": settings.ollama_model,
            "ollama_digest": matches[0]["digest"] if matches else "not_installed",
        }
    except (httpx.HTTPError, ValueError, KeyError):
        return {"ollama_model": settings.ollama_model, "ollama_digest": "unavailable"}


async def runCommand(args: argparse.Namespace, settings: Settings) -> int:
    """Execute one command and return a process exit status."""
    if args.command == "kb-schema":
        schema = (
            KnowledgeCatalog.model_json_schema()
            if args.kind == "catalog"
            else recordSchema()
        )
        print(json.dumps(schema, indent=2))
        return 0
    if args.command == "draft-sources":
        output = Path(args.output)
        if not output.is_absolute():
            output = REPO_ROOT / output
        drafts = await generateSourceDrafts(
            REPO_ROOT / "knowledge_base/procedures/banking_tasks.json",
            REPO_ROOT / "knowledge_base/sources/source_registry.json",
            settings,
        )
        writeDrafts(output, drafts, force=args.force)
        print(
            json.dumps(
                {
                    "draft_records": len(drafts),
                    "output": str(output),
                    "generated_at": generatedAt(),
                    "model": settings.ollama_model,
                    "status": "draft; inactive until reviewed",
                },
                indent=2,
            )
        )
        return 0
    if args.command == "validate-kb":
        knowledge = loadKnowledgeBase(settings, allow_drafts=args.allow_drafts)
        if (
            settings.catalog_path == REPO_ROOT / "knowledge_base/catalog.json"
            and not args.allow_drafts
        ):
            validateBundle(knowledge)
        drafts = sum(record.review_status == "draft" for record in knowledge.records)
        needs_review = sum(
            record.review_status == "source_review_required"
            for record in knowledge.records
        )
        print(
            json.dumps(
                {
                    "valid": True,
                    "records": len(knowledge.records),
                    "drafts": drafts,
                    "source_review_required": needs_review,
                    "runtime_ready": drafts == 0 and needs_review == 0,
                    "corpus_hash": knowledge.identity,
                },
                indent=2,
            )
        )
        return 0
    if args.command == "prepare":
        print(await asyncio.to_thread(prepareModel, settings))
        return 0
    if args.command == "index":
        knowledge = loadKnowledgeBase(settings)
        records = knowledge.records
        embedder = LocalEmbedder.load(settings)
        chunks = chunkRecords(records, embedder)
        vectors = embedder.encode([chunk.text for chunk in chunks])
        index = VectorIndex.build(
            chunks, vectors, knowledge.identity, embedder.identity
        )
        index.save(settings.cache_dir / "index")
        print(f"Indexed {len(records)} reviewed documents in {len(chunks)} chunks.")
        return 0
    if args.command in {"ask", "search"} and (
        reason := safetyReason(
            args.question,
            card_context=getattr(args, "active_topic", None) == "debit"
            or getattr(args, "active_task", None) == "replace_debit",
        )
    ):
        result = safetyResponse(reason)
        if args.command == "ask":
            result = RagTurnResponse(
                parts=[result], answer=result.answer, next_context=ConversationContext()
            )
        print(result.model_dump_json(indent=2))
        return 0
    start = time.perf_counter()
    pipeline = buildPipeline(
        settings,
        uncalibrated=args.command == "calibrate"
        or (args.command == "search" and not args.explain),
    )
    load_time = time.perf_counter() - start
    try:
        return await runPipeline(args, settings, pipeline, load_time)
    finally:
        if isinstance(pipeline.generator, OllamaGenerator):
            await pipeline.generator.client.aclose()


async def runPipeline(
    args: argparse.Namespace,
    settings: Settings,
    pipeline: RagPipeline,
    load_time: float,
) -> int:
    """Reuse one loaded pipeline and measure startup separately from chat turns."""
    if args.command in {"chat", "benchmark-latency", "evaluate-turns"}:
        warm_start = time.perf_counter()
        await asyncio.to_thread(pipeline.search, "bank account")
        if isinstance(pipeline.generator, OllamaGenerator):
            print("Loading local Ollama model…", flush=True)
            try:
                await pipeline.generator.warmUp()
            except httpx.HTTPError:
                print("Ollama warm-up failed. Template fallback is available.")
        warm_time = time.perf_counter() - warm_start
        if args.command == "evaluate-turns":
            reports = settings.cache_dir / "reports"
            reports.mkdir(parents=True, exist_ok=True)
            passed = True
            for i in range(1, args.runs + 1):
                report = await evaluateTurns(
                    pipeline, args.suite, live=settings.generator == "ollama"
                )
                report.update(
                    pipeline_load=load_time,
                    warm_up=warm_time,
                    output_tokens=settings.output_tokens,
                    context_tokens=settings.context_tokens,
                    **await modelMetadata(settings),
                )
                path = reports / f"turns-{args.suite}-{settings.generator}-{i}.json"
                path.write_text(json.dumps(report, indent=2) + "\n")
                print(
                    json.dumps(
                        {k: v for k, v in report.items() if k != "turns"}, indent=2
                    )
                )
                passed = passed and report["passed"]
            return 0 if passed else 1
        if args.command == "benchmark-latency":
            if args.turns < 1:
                raise RagError("invalid_benchmark", "Select at least one turn.")
            report = await benchmarkLatency(
                pipeline, args.turns, live=settings.generator == "ollama", chat=True
            )
            report.update(
                pipeline_load=load_time,
                warm_up=warm_time,
                context_tokens=settings.context_tokens,
                output_tokens=settings.output_tokens,
                **await modelMetadata(settings),
            )
            path = settings.cache_dir / "reports" / f"latency-{settings.generator}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(report, indent=2) + "\n")
            print(
                json.dumps({k: v for k, v in report.items() if k != "turns"}, indent=2)
            )
            return 0 if report["passed"] else 1
    if args.command == "search":
        hint = resolveIntent(RagRequest(question=args.question), pipeline.catalog)
        hits = await asyncio.to_thread(pipeline.search, hint.search_query)
        calibrated = args.explain
        diagnostics = []
        for hit in hits:
            reason = "eligible"
            if hint.question_type != "unknown" and hit.chunk.facet != hint.facet:
                reason = "section_mismatch"
            elif calibrated and hit.evidence_score < pipeline.calibration.min_score:
                reason = "below_semantic_floor"
            elif not calibrated:
                reason = "uncalibrated"
            diagnostics.append(
                {
                    **hit.__dict__,
                    "chunk": hit.chunk.model_dump(),
                    "evidence_decision": reason,
                }
            )
        print(
            json.dumps(
                {
                    "question_type": hint.question_type,
                    "requested_section": hint.facet,
                    "mode": settings.retrieval_mode,
                    "calibrated": calibrated,
                    "top_five": diagnostics[:5],
                    "candidate_pool": diagnostics,
                },
                indent=2,
            )
        )
    elif args.command == "ask":
        response = await pipeline.answerTurn(
            RagRequest(
                question=args.question,
                active_task=args.active_task,
                active_topic=args.active_topic,
            )
        )
        print(response.model_dump_json(indent=2))
    elif args.command == "chat":
        await interactiveChat(pipeline, args.debug)
    elif args.command == "calibrate":
        path = REPO_ROOT / "knowledge_base/evaluation/development.jsonl"
        settings.calibration_path.parent.mkdir(parents=True, exist_ok=True)
        calibration = await calibrate(calibrationCases(), pipeline, path)
        settings.calibration_path.write_text(
            calibration.model_dump_json(indent=2) + "\n"
        )
        print(calibration.model_dump_json(indent=2))
    elif args.command == "benchmark":
        report = await benchmark(loadSplit(args.split), pipeline)
        destination = settings.cache_dir / "reports" / f"{args.split}-benchmark.json"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2))
        return 0 if report["modes"]["hybrid"]["passed"] else 1
    elif args.command == "evaluate":
        cases = loadSplit(args.split)
        start = time.perf_counter()
        report = await evaluate(cases, pipeline)
        report.metadata = {
            "model_identity": pipeline.calibration.model_identity,
            "corpus_hash": pipeline.calibration.corpus_hash,
            "evaluation_hash": casesHash(cases),
            "calibration": pipeline.calibration.model_dump(),
            "retrieval_mode": settings.retrieval_mode,
            "elapsed_seconds": round(time.perf_counter() - start, 3),
            **await modelMetadata(settings),
        }
        destination = (
            settings.cache_dir
            / "reports"
            / f"{args.split}-{settings.retrieval_mode}-{settings.generator}.json"
        )
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(report.model_dump_json(indent=2) + "\n")
        print(report.model_dump_json(indent=2))
        # Preparation is always rendered locally. Check every attempted generation.
        attempts = [
            c
            for c in report.cases
            if c.generation_mode == "ollama"
            or any(w.startswith("ollama_fallback:") for w in c.warnings)
        ]
        live_ok = settings.generator != "ollama" or (
            bool(attempts) and all(c.generation_mode == "ollama" for c in attempts)
        )
        return 0 if report.passed and live_ok else 1
    return 0


def main() -> int:
    """Parse documented CLI commands and render operational failures clearly."""
    parser = argparse.ArgumentParser(description="Local source-referenced RAG")
    subcommands = parser.add_subparsers(dest="command", required=True)
    for name in (
        "validate-kb",
        "kb-schema",
        "draft-sources",
        "prepare",
        "index",
        "calibrate",
        "search",
        "ask",
        "chat",
        "evaluate",
        "benchmark",
        "benchmark-latency",
        "evaluate-turns",
    ):
        command = subcommands.add_parser(name)
        if name not in {"kb-schema", "draft-sources"}:
            command.add_argument(
                "--catalog", type=str, help="Path to the knowledge catalogue"
            )
        if name == "kb-schema":
            command.add_argument(
                "--kind", choices=["records", "catalog"], default="records"
            )
        if name == "draft-sources":
            command.add_argument(
                "--output",
                default="knowledge_base/drafts/generated_procedures.json",
                help="Draft output file, outside the active catalogue",
            )
            command.add_argument(
                "--force", action="store_true", help="Replace an existing draft file"
            )
        if name == "validate-kb":
            command.add_argument(
                "--allow-drafts",
                action="store_true",
                help="Check authoring files; drafts remain blocked from runtime",
            )
        if name in {"search", "ask"}:
            command.add_argument("question")
        if name == "search":
            command.add_argument(
                "--explain",
                action="store_true",
                help="Apply saved semantic and section gates to diagnostics",
            )
        if name == "chat":
            command.add_argument("--debug", action="store_true")
        if name == "ask":
            command.add_argument("--active-task")
            command.add_argument("--active-topic")
        if name == "evaluate-turns":
            command.add_argument(
                "--suite",
                choices=[
                    "quality",
                    "holdout",
                    "conversation",
                    "compound",
                    "concurrent",
                    "dialog",
                    "dialog-dev",
                    "intent",
                ],
                default="quality",
            )
            command.add_argument("--runs", type=int, choices=range(1, 11), default=1)
        if name == "benchmark-latency":
            command.add_argument("--turns", type=int, default=120)
        if name in {"ask", "chat", "evaluate", "benchmark-latency", "evaluate-turns"}:
            command.add_argument("--generator", choices=["template", "ollama"])
        if name in {"search", "ask", "chat", "evaluate", "calibrate"}:
            command.add_argument("--retrieval", choices=["dense", "bm25", "hybrid"])
        if name in {"evaluate", "benchmark"}:
            command.add_argument(
                "--split",
                choices=[
                    "development",
                    "turn_development",
                    "acceptance",
                    "regression",
                    "compatibility",
                ],
                default="acceptance",
            )
    args = parser.parse_args()
    try:
        overrides = (
            {"generator": args.generator} if getattr(args, "generator", None) else {}
        )
        if getattr(args, "catalog", None):
            overrides["catalog_path"] = args.catalog
        if args.command == "benchmark":
            overrides["generator"] = "template"
        if getattr(args, "retrieval", None):
            overrides["retrieval_mode"] = args.retrieval
        return asyncio.run(runCommand(args, Settings(**overrides)))
    except (RagError, ValidationError, OSError, ValueError) as exc:
        print(f"Error [{getattr(exc, 'code', 'configuration')}]: {exc}")
        return 1
    except KeyboardInterrupt:
        return 130
