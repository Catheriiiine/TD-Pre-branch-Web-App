"""Local commands; no model downloads occur outside the prepare command."""

import argparse
import asyncio
import json
import time

import httpx
from pydantic import ValidationError

from td_rag.catalog import KnowledgeCatalog
from td_rag.config import MAX_HISTORY, MAX_MESSAGE, REPO_ROOT, Settings
from td_rag.evaluation.benchmark import benchmark
from td_rag.evaluation.runner import calibrate, casesHash, evaluate, loadSplit
from td_rag.ingestion.chunker import chunkRecords
from td_rag.ingestion.contracts import recordSchema
from td_rag.ingestion.loader import loadKnowledgeBase
from td_rag.intent import resolveIntent
from td_rag.pipeline import RagPipeline
from td_rag.retrieval.embeddings import LocalEmbedder, prepareModel
from td_rag.retrieval.vector_index import VectorIndex
from td_rag.runtime import buildPipeline
from td_rag.schemas import ConversationTurn, RagError, RagRequest


async def interactiveChat(pipeline: RagPipeline) -> None:
    """Keep only bounded in-process context; quit or restart clears it."""
    print(
        "Educational and mock banking RAG. Do not enter personal data. /reset clears context; /quit exits."
    )
    active_task = None
    active_topic = None
    choices = []
    history = []
    while True:
        try:
            question = await asyncio.to_thread(input, "You: ")
        except EOFError:
            break
        if question == "/quit":
            break
        if question == "/reset":
            active_task, active_topic, history, choices = None, None, [], []
            print("Context cleared.")
            continue
        if question.isdigit() and 1 <= int(question) <= len(choices):
            question = choices[int(question) - 1].question
        try:
            response = await pipeline.answer(
                RagRequest(
                    question=question,
                    active_task=active_task,
                    active_topic=active_topic,
                    history=history[-MAX_HISTORY:],
                )
            )
        except (ValidationError, RagError) as exc:
            print(f"Request failed: {exc}")
            continue
        print(response.answer)
        print(f"Mode: {response.generation_mode}; status: {response.status}")
        for source in response.sources:
            print(
                f"  Source: {source.chunk_id} [{source.provenance}] {source.source_reference}"
            )
        for warning in response.warnings:
            print(f"  Warning: {warning}")
        if response.booking_suggestion:
            print(response.booking_suggestion.model_dump_json())
        # Clear context after unsupported/ambiguous turns rather than reuse a stale task.
        active_task = response.resolved_task
        active_topic = response.resolved_topic
        choices = response.clarification_choices
        for number, choice in enumerate(choices, 1):
            print(f"  {number}. {choice.label}")
        history.extend(
            [
                ConversationTurn(role="user", content=question),
                ConversationTurn(
                    role="assistant", content=response.answer[:MAX_MESSAGE]
                ),
            ]
        )
        history = history[-MAX_HISTORY:]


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
    if args.command == "validate-kb":
        knowledge = loadKnowledgeBase(settings, allow_drafts=args.allow_drafts)
        drafts = sum(record.review_status == "draft" for record in knowledge.records)
        print(
            json.dumps(
                {
                    "valid": True,
                    "records": len(knowledge.records),
                    "drafts": drafts,
                    "runtime_ready": drafts == 0,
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
    pipeline = buildPipeline(
        settings,
        uncalibrated=args.command == "calibrate"
        or (args.command == "search" and not args.explain),
    )
    if args.command == "search":
        hint = resolveIntent(RagRequest(question=args.question), pipeline.catalog)
        hits = await asyncio.to_thread(pipeline.search, hint.query)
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
        response = await pipeline.answer(
            RagRequest(
                question=args.question,
                active_task=args.active_task,
                active_topic=args.active_topic,
            )
        )
        print(response.model_dump_json(indent=2))
    elif args.command == "chat":
        await interactiveChat(pipeline)
    elif args.command == "calibrate":
        path = REPO_ROOT / "knowledge_base/evaluation/development.jsonl"
        settings.calibration_path.parent.mkdir(parents=True, exist_ok=True)
        calibration = await calibrate(loadSplit("development"), pipeline, path)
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
        # A live evaluation must actually exercise Ollama, not pass through fallback alone.
        live_ok = settings.generator != "ollama" or all(
            case.generation_mode == "ollama"
            for case in report.cases
            if case.actual_status == "answered"
        )
        return 0 if report.passed and live_ok else 1
    return 0


def main() -> int:
    """Parse documented CLI commands and render operational failures clearly."""
    parser = argparse.ArgumentParser(description="Local mock-policy RAG")
    subcommands = parser.add_subparsers(dest="command", required=True)
    for name in (
        "validate-kb",
        "kb-schema",
        "prepare",
        "index",
        "calibrate",
        "search",
        "ask",
        "chat",
        "evaluate",
        "benchmark",
    ):
        command = subcommands.add_parser(name)
        if name != "kb-schema":
            command.add_argument(
                "--catalog", type=str, help="Path to the knowledge catalogue"
            )
        if name == "kb-schema":
            command.add_argument(
                "--kind", choices=["records", "catalog"], default="records"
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
        if name == "ask":
            command.add_argument("--active-task")
            command.add_argument("--active-topic")
        if name in {"ask", "chat", "evaluate"}:
            command.add_argument("--generator", choices=["template", "ollama"])
        if name in {"search", "ask", "chat", "evaluate", "calibrate"}:
            command.add_argument("--retrieval", choices=["dense", "bm25", "hybrid"])
        if name in {"evaluate", "benchmark"}:
            command.add_argument(
                "--split",
                choices=["development", "acceptance", "regression"],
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
