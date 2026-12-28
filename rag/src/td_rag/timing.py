"""Collect per-turn timings only during explicit benchmarks."""

from contextvars import ContextVar
from time import perf_counter

PROCESSING_SECONDS = 9.0

measurements: ContextVar[dict[str, float] | None] = ContextVar(
    "measurements", default=None
)


def recordTime(stage: str, start: float) -> None:
    """Store elapsed seconds in the calling benchmark's context."""
    values = measurements.get()
    if values is not None:
        values[stage] = values.get(stage, 0.0) + perf_counter() - start


# One ranking per part. The live evaluator reads this after output is flushed.
rankings: ContextVar[list[list[tuple[str, str]]] | None] = ContextVar(
    "rankings", default=None
)
