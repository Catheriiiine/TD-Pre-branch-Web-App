"""Offline development comparisons. These experiments never publish an index."""

import json

import numpy as np

from td_rag.config import Settings
from td_rag.evaluation.runner import loadSplit
from td_rag.retrieval.embeddings import LocalEmbedder


def semanticIntent(embedder: LocalEmbedder) -> dict:
    """Compare raw question neighbours to disjoint development labels."""
    examples = [
        c
        for c in loadSplit("development")
        if c.expected_record and not (c.active_topic or c.active_task)
    ]
    probes = loadSplit("turn_development")
    vectors = embedder.encode([c.question for c in examples])
    queries = embedder.encode([c.question for c in probes], query=True)
    rows = []
    for case, similarities in zip(probes, queries @ vectors.T):
        best = int(np.argmax(similarities))
        rows.append(
            dict(
                id=case.id,
                nearest=examples[best].id,
                cosine=float(similarities[best]),
                expected=case.expected_record,
                proposed=examples[best].expected_record,
            )
        )
    return dict(
        examples=len(examples),
        supported=sum(bool(row["expected"]) for row in rows),
        correct=sum(row["expected"] == row["proposed"] for row in rows),
        unsupported=sum(not row["expected"] for row in rows),
        probes=rows,
    )


def chunkBoundaries(embedder: LocalEmbedder) -> list[dict]:
    """Measure whether each fictional instruction stays with its condition."""
    steps = [
        f"{n}. If the simulated request shows code {n}, check the sample form for a signature. "
        f"Continue to screen {n + 1} only after the sample form is complete."
        for n in range(1, 41)
    ]
    # Measure contiguous token spans. No fictional data enters the active catalogue.
    lengths = [embedder.countTokens(s) - 2 for s in steps]
    stops = np.cumsum(lengths)
    spans = list(zip(stops - lengths, stops))
    rows = []
    for limit in (128, 256, 384):
        # BGE wraps each passage in a start and end token.
        size = limit - 2
        for fraction in (0, 0.15):
            stride = size - round(size * fraction)
            windows = []
            for start in range(0, int(stops[-1]), stride):
                end = min(start + size, int(stops[-1]))
                windows.append((start, end))
                if end == stops[-1]:
                    break
            intact = sum(
                any(left <= a and b <= right for left, right in windows)
                for a, b in spans
            )
            rows.append(
                dict(
                    limit=limit,
                    overlap=fraction,
                    chunks=len(windows),
                    intact=intact,
                    repeated=sum(b - a for a, b in windows) - int(stops[-1]),
                )
            )
    return rows


def main() -> None:
    """Write local diagnostics for the explicitly prepared embedder."""
    settings = Settings()
    embedder = LocalEmbedder.load(settings)
    report = dict(
        model=embedder.identity,
        nearest_example=semanticIntent(embedder),
        fixed_windows=chunkBoundaries(embedder),
    )
    path = settings.cache_dir / "reports" / "development-experiments.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n")
    print(path)


if __name__ == "__main__":
    main()
