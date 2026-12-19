"""Deterministic resources; unit tests never load model weights or make HTTP calls."""

import socket
from dataclasses import dataclass, field

import numpy as np
import pytest
from td_rag.config import Settings
from td_rag.generation.template import TemplateGenerator
from td_rag.ingestion.chunker import chunkRecords
from td_rag.ingestion.loader import loadRecords
from td_rag.interfaces import SearchHit
from td_rag.pipeline import Calibration, RagPipeline


@pytest.fixture(autouse=True)
def blockUnitNetwork(monkeypatch, request):
    """Fail ordinary tests that unexpectedly attempt a network connection."""
    if request.node.get_closest_marker("embeddings") or request.node.get_closest_marker(
        "ollama"
    ):
        return

    def rejectConnection(*args, **kwargs):
        """Make accidental external calls an explicit test failure."""
        raise AssertionError("Network access is not allowed in ordinary RAG tests")

    monkeypatch.setattr(socket.socket, "connect", rejectConnection)


class FakeEmbedder:
    """Small deterministic vectors for index behavior, not retrieval quality claims."""

    identity = "fixture@v1"

    def encode(self, texts, *, query=False):
        """Map a few keywords to predictable orthogonal directions."""
        return np.array(
            [
                [
                    text.lower().count("tfsa") + 1,
                    text.lower().count("debit") + 1,
                    text.lower().count("cash") + 1,
                ]
                for text in texts
            ],
            dtype=np.float32,
        )

    def countTokens(self, text):
        """Approximate token counts for deterministic chunk-boundary tests only."""
        return len(text.split()) + 2


@dataclass
class FixedRetriever:
    """Supply controlled scores without copying pipeline decisions."""

    hits: list[SearchHit]
    queries: list[str] = field(default_factory=list)

    def search(self, query):
        """Record effective queries so follow-up behavior can be asserted."""
        self.queries.append(query)
        return self.hits


@pytest.fixture
def records():
    """Load the same reviewed mock corpus used by local demos."""
    return loadRecords(Settings().corpus_path)


@pytest.fixture
def embedder():
    """Provide a CPU-free fake embedding model."""
    return FakeEmbedder()


@pytest.fixture
def chunks(records, embedder):
    """Build actual source metadata using the production chunker."""
    return chunkRecords(records, embedder)


@pytest.fixture(name="make_pipeline")
def makePipeline(records, chunks):
    """Build pipelines with arranged evidence and an optional generator."""

    def build(task="open_tfsa", score=0.95, generator=None, extra=None):
        """Select test hits while leaving all orchestration behavior real."""
        hits = [SearchHit(chunk, score) for chunk in chunks if chunk.task == task]
        hits.extend(extra or [])
        hits.sort(key=lambda hit: hit.score, reverse=True)
        retriever = FixedRetriever(hits)
        calibration = Calibration(
            min_score=0.8,
            task_margin=0.05,
            corpus_hash="test",
            model_identity="fixture@v1",
            development_hash="test",
        )
        return RagPipeline(
            {record.id: record for record in records},
            retriever,
            calibration,
            chunks,
            generator or TemplateGenerator(),
        )

    return build
