"""Explicit model download and offline-only inference."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from td_rag.config import Settings
from td_rag.schemas import RagError

QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


def prepareModel(settings: Settings) -> Path:
    """Download a model explicitly and record the immutable resolved snapshot."""
    try:
        from huggingface_hub import snapshot_download

        snapshot = Path(
            snapshot_download(
                repo_id=settings.model_id,
                revision=settings.model_revision,
                cache_dir=settings.cache_dir / "models",
                allow_patterns=["*.json", "*.txt", "*.safetensors", "*.model"],
                ignore_patterns=["onnx/*", "openvino/*"],
            )
        )
        descriptor = {
            "model_id": settings.model_id,
            "revision": snapshot.name,
            "path": str(snapshot.resolve()),
        }
        settings.cache_dir.mkdir(parents=True, exist_ok=True)
        destination = settings.cache_dir / "embedding.json"
        temporary = destination.with_suffix(".tmp")
        temporary.write_text(json.dumps(descriptor, indent=2) + "\n")
        temporary.replace(destination)
        return snapshot
    except ImportError as exc:
        raise RagError(
            "missing_dependency", "Install the rag embeddings extra"
        ) from exc


@dataclass
class LocalEmbedder:
    """Load a prepared BGE model on CPU without network access."""

    model: Any
    identity: str

    @classmethod
    def load(cls, settings: Settings) -> "LocalEmbedder":
        """Validate the snapshot descriptor before loading model weights."""
        try:
            descriptor = json.loads((settings.cache_dir / "embedding.json").read_text())
            snapshot = Path(descriptor["path"])
            if descriptor["model_id"] != settings.model_id or not snapshot.is_dir():
                raise ValueError("Prepared model does not match configuration")
            if settings.model_revision not in {"main", descriptor["revision"]}:
                raise ValueError("Run prepare for the configured immutable revision")
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(
                str(snapshot),
                device="cpu",
                local_files_only=True,
                trust_remote_code=False,
            )
            return cls(model, f"{descriptor['model_id']}@{descriptor['revision']}")
        except (OSError, KeyError, ValueError, ImportError) as exc:
            raise RagError(
                "model_not_prepared", "Install embeddings dependencies and run prepare"
            ) from exc

    def encode(self, texts: list[str], *, query: bool = False) -> NDArray[np.float32]:
        """Normalize passage vectors; apply the BGE instruction only to queries."""
        inputs = [QUERY_PREFIX + text for text in texts] if query else texts
        if any(self.countTokens(text) > self.model.max_seq_length for text in inputs):
            raise RagError(
                "query_too_long", "Shorten the question; it exceeds model tokens"
            )
        return np.asarray(
            self.model.encode(
                inputs, normalize_embeddings=True, show_progress_bar=False
            ),
            dtype=np.float32,
        )

    def countTokens(self, text: str) -> int:
        """Measure actual tokenizer length without silently truncating text."""
        return len(self.model.tokenizer.encode(text, truncation=False))
