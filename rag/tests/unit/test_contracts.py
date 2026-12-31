"""Input boundaries, calibration split protection and offline operation."""

import json

import pytest
from pydantic import ValidationError
from td_rag.config import REPO_ROOT, Settings
from td_rag.evaluation.runner import calibrate, loadCases
from td_rag.pipeline import Calibration
from td_rag.retrieval.embeddings import LocalEmbedder
from td_rag.schemas import RagError, RagRequest


@pytest.mark.parametrize("question", ["", "   ", "x" * 2001])
def test_invalid_questions_are_rejected(question):
    with pytest.raises(ValidationError):
        RagRequest(question=question)


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com",
        "http://localhost.evil",
        "http://user:secret@localhost",
        "http://127.0.0.1/api/chat",
    ],
)
def test_only_local_ollama_origins_are_allowed(url):
    with pytest.raises(ValidationError):
        Settings(ollama_url=url)


def test_missing_model_does_not_attempt_download(tmp_path):
    with pytest.raises(RagError, match="prepare"):
        LocalEmbedder.load(Settings(cache_dir=tmp_path))


def test_changed_model_requires_new_calibration(tmp_path):
    path = tmp_path / "calibration.json"
    path.write_text(
        json.dumps(
            {
                "min_score": 0.8,
                "task_margin": 0.1,
                "corpus_hash": "corpus",
                "model_identity": "old",
                "development_hash": "development",
            }
        )
    )
    with pytest.raises(RagError, match="calibrate"):
        Calibration.load(path, "corpus", "new")


@pytest.mark.parametrize("split", ["acceptance", "regression"])
async def test_non_development_cases_cannot_calibrate(make_pipeline, split):
    path = REPO_ROOT / f"knowledge_base/evaluation/{split}.jsonl"
    with pytest.raises(RagError, match="development"):
        await calibrate(loadCases(path), make_pipeline(), path)


def test_evaluation_splits_have_distinct_ids_and_equal_sizes():
    development = loadCases(REPO_ROOT / "knowledge_base/evaluation/development.jsonl")
    acceptance = loadCases(REPO_ROOT / "knowledge_base/evaluation/acceptance.jsonl")
    assert len(development) == len(acceptance) == 30
    assert not {case.id for case in development} & {case.id for case in acceptance}
