"""Small replacement boundaries for embeddings, retrieval and generation."""

from dataclasses import dataclass
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from td_rag.schemas import Chunk, RagRequest, RagResponse


class Embedder(Protocol):
    """Encode queries and passages with the same model revision."""

    identity: str

    def encode(self, texts: list[str], *, query: bool = False) -> NDArray[np.float32]:
        """Return one normalized vector for each input text."""
        ...

    def countTokens(self, text: str) -> int:
        """Count model tokens including special tokens."""
        ...


@dataclass(frozen=True)
class SearchHit:
    """Scored chunk; the score is similarity, not confidence."""

    chunk: Chunk
    score: float
    dense_score: float | None = None
    bm25_score: float = 0.0
    dense_rank: int | None = None
    bm25_rank: int | None = None
    fused_score: float = 0.0

    @property
    def evidence_score(self) -> float:
        """Use raw semantic similarity for evidence gates, never a fused rank."""
        return self.score if self.dense_score is None else self.dense_score


class Retriever(Protocol):
    """Return ranked evidence without selecting banking actions."""

    def search(self, query: str) -> list[SearchHit]:
        """Find a bounded set of relevant source chunks."""
        ...


class Generator(Protocol):
    """Generate prose while preserving application-owned response fields."""

    async def generate(self, request: RagRequest, response: RagResponse) -> RagResponse:
        """Return a validated answer, or an explicitly disclosed fallback."""
        ...
