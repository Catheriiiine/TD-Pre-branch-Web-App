"""Versioned local index with atomic snapshot publication and no pickle loading."""

import hashlib
import json
import uuid
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from pydantic import TypeAdapter

from td_rag.config import (
    BM25_B,
    BM25_K1,
    CHUNK_VERSION,
    DENSE_TEXT_VERSION,
    LEXICAL_VERSION,
    SCHEMA_VERSION,
)
from td_rag.retrieval.lexical import LexicalIndex
from td_rag.schemas import Chunk, RagError

MATRIX_DIMENSIONS = 2


def normalizeVectors(vectors: NDArray[np.float32]) -> NDArray[np.float32]:
    """Reject unusable embeddings and normalize each row for cosine similarity."""
    if (
        vectors.ndim != MATRIX_DIMENSIONS
        or not vectors.size
        or not np.isfinite(vectors).all()
    ):
        raise RagError("invalid_vectors", "Vectors must be a finite nonempty matrix")
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    if np.any(norms == 0):
        raise RagError("invalid_vectors", "Embedding vectors cannot be zero")
    return np.asarray(vectors / norms, dtype=np.float32)


@dataclass
class VectorIndex:
    """Read-only in-memory representation of a validated snapshot."""

    chunks: list[Chunk]
    vectors: NDArray[np.float32]
    manifest: dict
    lexical: LexicalIndex

    @classmethod
    def build(
        cls,
        chunks: list[Chunk],
        vectors: NDArray[np.float32],
        corpus_hash: str,
        model_identity: str,
    ) -> "VectorIndex":
        """Build an index with explicit corpus, chunker and embedding identities."""
        normalized = normalizeVectors(vectors)
        if len(chunks) != len(normalized):
            raise RagError("invalid_vectors", "Chunk and vector counts differ")
        return cls(
            chunks,
            normalized,
            {
                "schema_version": SCHEMA_VERSION,
                "chunk_version": CHUNK_VERSION,
                "dense_text_version": DENSE_TEXT_VERSION,
                "lexical_version": LEXICAL_VERSION,
                "bm25_k1": BM25_K1,
                "bm25_b": BM25_B,
                "corpus_hash": corpus_hash,
                "model_identity": model_identity,
                "dimensions": normalized.shape[1],
                "count": len(chunks),
            },
            LexicalIndex.build([chunk.search_text for chunk in chunks]),
        )

    def save(self, directory: Path) -> None:
        """Publish a complete snapshot before changing the current pointer."""
        directory.mkdir(parents=True, exist_ok=True)
        name = uuid.uuid4().hex
        snapshot = directory / name
        snapshot.mkdir()
        vector_path = snapshot / "vectors.npy"
        chunk_path = snapshot / "chunks.json"
        np.save(vector_path, self.vectors, allow_pickle=False)
        chunk_path.write_text(json.dumps([chunk.model_dump() for chunk in self.chunks]))
        lexical_path = snapshot / "lexical.json"
        lexical_path.write_text(json.dumps(self.lexical.documents, sort_keys=True))
        manifest = self.manifest | {
            "lexical_hash": hashlib.sha256(lexical_path.read_bytes()).hexdigest(),
            "vectors_hash": hashlib.sha256(vector_path.read_bytes()).hexdigest(),
            "chunks_hash": hashlib.sha256(chunk_path.read_bytes()).hexdigest(),
        }
        (snapshot / "manifest.json").write_text(json.dumps(manifest, indent=2))
        pointer = directory / f"CURRENT.{name}.tmp"
        pointer.write_text(name)
        pointer.replace(directory / "CURRENT")

    @classmethod
    def load(
        cls, directory: Path, corpus_hash: str, model_identity: str
    ) -> "VectorIndex":
        """Reject missing, corrupt, mismatched or stale snapshots with a rebuild hint."""
        try:
            name = (directory / "CURRENT").read_text().strip()
            if len(name) != len(uuid.uuid4().hex) or any(
                c not in "0123456789abcdef" for c in name
            ):
                raise ValueError("Invalid snapshot pointer")
            snapshot = directory / name
            manifest = json.loads((snapshot / "manifest.json").read_text())
            expected = {
                "schema_version": SCHEMA_VERSION,
                "chunk_version": CHUNK_VERSION,
                "dense_text_version": DENSE_TEXT_VERSION,
                "lexical_version": LEXICAL_VERSION,
                "bm25_k1": BM25_K1,
                "bm25_b": BM25_B,
                "corpus_hash": corpus_hash,
                "model_identity": model_identity,
            }
            if any(manifest.get(key) != value for key, value in expected.items()):
                raise ValueError("Index does not match corpus, model or chunker")
            for filename, key in [
                ("vectors.npy", "vectors_hash"),
                ("chunks.json", "chunks_hash"),
                ("lexical.json", "lexical_hash"),
            ]:
                if (
                    hashlib.sha256((snapshot / filename).read_bytes()).hexdigest()
                    != manifest[key]
                ):
                    raise ValueError("Index checksum mismatch")
            chunks = TypeAdapter(list[Chunk]).validate_json(
                (snapshot / "chunks.json").read_bytes()
            )
            vectors = np.load(snapshot / "vectors.npy", allow_pickle=False)
            if vectors.shape != (manifest["count"], manifest["dimensions"]) or len(
                chunks
            ) != len(vectors):
                raise ValueError("Invalid index shape")
            lexical = LexicalIndex.build([chunk.search_text for chunk in chunks])
            if json.loads((snapshot / "lexical.json").read_text()) != lexical.documents:
                raise ValueError("Lexical statistics do not match source chunks")
            return cls(chunks, normalizeVectors(vectors), manifest, lexical)
        except (OSError, ValueError, KeyError, TypeError, RagError) as exc:
            raise RagError(
                "index_unavailable", "Run index to build a valid current snapshot"
            ) from exc
