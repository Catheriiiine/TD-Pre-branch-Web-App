"""Source validation and index integrity tests using temporary directories."""

import json

import numpy as np
import pytest
from td_rag.ingestion.chunker import chunkRecords
from td_rag.ingestion.loader import loadRecords
from td_rag.retrieval.retriever import LocalRetriever
from td_rag.retrieval.vector_index import VectorIndex
from td_rag.schemas import RagError


def test_index_roundtrip_and_stale_detection(tmp_path, chunks, embedder):
    index = VectorIndex.build(
        chunks, embedder.encode([c.text for c in chunks]), "corpus", embedder.identity
    )
    index.save(tmp_path)
    loaded = VectorIndex.load(tmp_path, "corpus", embedder.identity)
    assert loaded.chunks == chunks
    assert LocalRetriever(embedder, loaded).search("tfsa")[0].chunk.task == "open_tfsa"
    for corpus, model in [("changed", embedder.identity), ("corpus", "other-model")]:
        with pytest.raises(RagError, match="Run index"):
            VectorIndex.load(tmp_path, corpus, model)


def test_corrupt_index_is_rejected(tmp_path, chunks, embedder):
    VectorIndex.build(
        chunks, embedder.encode([c.text for c in chunks]), "corpus", embedder.identity
    ).save(tmp_path)
    snapshot = tmp_path / (tmp_path / "CURRENT").read_text()
    (snapshot / "chunks.json").write_text("[]")
    with pytest.raises(RagError):
        VectorIndex.load(tmp_path, "corpus", embedder.identity)


@pytest.mark.parametrize("vector", [[[0, 0]], [[float("nan"), 1]]])
def test_bad_vectors_are_rejected(chunks, vector):
    with pytest.raises(RagError):
        VectorIndex.build(chunks[:1], np.array(vector), "corpus", "model")


def test_duplicate_and_unlabelled_records_are_rejected(tmp_path, records):
    path = tmp_path / "records.json"
    record = records[0].model_dump(mode="json")
    for payload in [
        [record, record],
        [record | {"provenance": "verified"}],
        [record | {"steps": [" "]}],
    ]:
        path.write_text(json.dumps(payload))
        with pytest.raises(RagError):
            loadRecords(path)


def test_chunking_preserves_all_steps_and_limits(records, embedder):
    record = records[0].model_copy(update={"steps": ["Do this sample step. " * 50] * 4})
    chunks = chunkRecords([record], embedder)
    assert all(embedder.countTokens(chunk.text) <= 384 for chunk in chunks)
    procedure = "\n".join(chunk.text for chunk in chunks if chunk.facet == "procedure")
    assert procedure.count("Do this sample step.") == 200
    assert len({chunk.id for chunk in chunks}) == len(chunks)


def test_oversized_sentence_is_not_silently_truncated(records, embedder):
    record = records[0].model_copy(update={"content": "word " * 500})
    with pytest.raises(RagError, match="Shorten"):
        chunkRecords([record], embedder)
