"""Comparable dense, lexical and fused retrieval with separate evidence scores."""

from dataclasses import dataclass
from time import perf_counter
from typing import Literal

from td_rag.config import CANDIDATE_CHUNKS, RRF_K, TOP_CHUNKS
from td_rag.interfaces import Embedder, SearchHit
from td_rag.retrieval.vector_index import VectorIndex, normalizeVectors
from td_rag.schemas import RagError
from td_rag.timing import recordTime


@dataclass
class LocalRetriever:
    """Combine independent candidate lists without adding incompatible raw scores."""

    embedder: Embedder
    index: VectorIndex
    mode: Literal["dense", "bm25", "hybrid"] = "hybrid"

    def search(self, query: str) -> list[SearchHit]:
        """Return the top five fused candidates for normal caller inspection."""
        return self.candidates(query)[:TOP_CHUNKS]

    def candidates(self, query: str) -> list[SearchHit]:
        """Keep the candidate pool available for section selection after search."""
        start = perf_counter()
        vector = normalizeVectors(self.embedder.encode([query], query=True))[0]
        recordTime("embedding", start)
        if len(vector) != self.index.vectors.shape[1]:
            raise RagError("model_mismatch", "Query model and index dimensions differ")
        start = perf_counter()
        dense = self.index.vectors @ vector
        recordTime("dense", start)
        start = perf_counter()
        lexical = self.index.lexical.score(query)
        recordTime("bm25", start)
        dense_order = sorted(
            range(len(dense)), key=lambda i: (-float(dense[i]), self.index.chunks[i].id)
        )[:CANDIDATE_CHUNKS]
        lexical_order = sorted(
            (i for i in range(len(lexical)) if lexical[i] > 0),
            key=lambda i: (-float(lexical[i]), self.index.chunks[i].id),
        )[:CANDIDATE_CHUNKS]
        dense_ranks = {i: rank for rank, i in enumerate(dense_order, 1)}
        lexical_ranks = {i: rank for rank, i in enumerate(lexical_order, 1)}
        pool = set(dense_order) | set(lexical_order)
        if self.mode == "dense":
            pool = set(dense_order)
        elif self.mode == "bm25":
            pool = set(lexical_order)
        hits = []
        for index in pool:
            fused = sum(
                1 / (RRF_K + ranks[index])
                for ranks in (dense_ranks, lexical_ranks)
                if index in ranks
            )
            score = (
                fused
                if self.mode == "hybrid"
                else float(dense[index] if self.mode == "dense" else lexical[index])
            )
            hits.append(
                SearchHit(
                    self.index.chunks[index],
                    score,
                    float(dense[index]),
                    float(lexical[index]),
                    dense_ranks.get(index),
                    lexical_ranks.get(index),
                    fused,
                )
            )
        return sorted(hits, key=lambda hit: (-hit.score, hit.chunk.id))
