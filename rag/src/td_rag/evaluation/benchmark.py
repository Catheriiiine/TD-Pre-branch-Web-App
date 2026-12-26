"""Compare retrieval modes with one model, one corpus and frozen calibration."""

import asyncio
from dataclasses import replace

import numpy as np

from td_rag.evaluation.metrics import EvaluationCase
from td_rag.evaluation.runner import casesHash, evaluate
from td_rag.pipeline import RagPipeline
from td_rag.retrieval.retriever import LocalRetriever
from td_rag.schemas import RagError


async def benchmark(cases: list[EvaluationCase], pipeline: RagPipeline) -> dict:
    """Measure warmed retrieval and template response times without retuning labels."""
    if not isinstance(pipeline.retriever, LocalRetriever):
        raise RagError("invalid_benchmark", "Mode comparisons require LocalRetriever")
    reports = {}
    for mode in ("dense", "bm25", "hybrid"):
        trial = replace(pipeline, retriever=replace(pipeline.retriever, mode=mode))
        await asyncio.to_thread(trial.search, "bank account")
        report = await evaluate(cases, trial)
        latencies = {}
        for stage in ("retrieval_seconds", "answer_seconds"):
            values = [getattr(case, stage) for case in report.cases]
            latencies[stage] = {
                "median": float(np.median(values)),
                "p95": float(np.percentile(values, 95)),
            }
        report.metadata = {"mode": mode, "warm_latency": latencies}
        reports[mode] = report.model_dump(mode="json")
    return {
        "evaluation_hash": casesHash(cases),
        "calibration": pipeline.calibration.model_dump(mode="json"),
        "notes": [
            "Shared hybrid-development thresholds; no acceptance calibration.",
            "BM25 ranking still computes dense scores for the common evidence gate.",
            "Answer latency includes retrieval; do not add the separate retrieval latency.",
            "Warm single-process CPU measurements exclude model load and index build.",
        ],
        "modes": reports,
    }
