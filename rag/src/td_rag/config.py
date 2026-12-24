"""Typed configuration and explicit resource limits."""

from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
CHUNK_TOKENS = 384
TOP_CHUNKS = 5
CANDIDATE_CHUNKS = 10
BM25_K1 = 1.5
BM25_B = 0.75
RRF_K = 60
DENSE_TEXT_VERSION = "source-sections-v1"
LEXICAL_VERSION = "unicode-bm25-v1"
RETRIEVAL_VERSION = "catalogue-sections-v4"
MAX_SOURCES = 3
MAX_HISTORY = 6
MAX_MESSAGE = 2000
MAX_CONTEXT_CHARS = 6000
MAX_HISTORY_CHARS = 2000
CONTEXT_TOKENS = 4096
OUTPUT_TOKENS = 384
PROMPT_OVERHEAD_TOKENS = 256
CONNECT_TIMEOUT = 5
SCHEMA_VERSION = 3
CHUNK_VERSION = "sections-v3"
MOCK_NOTICE = "Simulated guidance from mock records; not verified TD policy."


EDUCATION_NOTICE = (
    "General financial education from public sources; not TD policy or personal advice."
)


class Settings(BaseSettings):
    """Read optional local overrides without requiring an environment file."""

    model_config = SettingsConfigDict(
        env_prefix="RAG_", env_file=REPO_ROOT / "rag/.env", extra="ignore"
    )
    catalog_path: Path = REPO_ROOT / "knowledge_base/catalog.json"
    corpus_path: Path = REPO_ROOT / "knowledge_base/mock/banking_tasks.json"
    education_path: Path = REPO_ROOT / "knowledge_base/education/concepts.json"
    retrieval_mode: Literal["dense", "bm25", "hybrid"] = "hybrid"
    cache_dir: Path = REPO_ROOT / ".cache/rag"
    calibration_path: Path = REPO_ROOT / "rag/calibration.json"
    model_id: str = "BAAI/bge-small-en-v1.5"
    model_revision: str = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
    generator: Literal["template", "ollama"] = "template"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:1.7b"
    ollama_think: bool = False
    generation_timeout: float = Field(default=9, gt=0)
    context_tokens: int = Field(default=CONTEXT_TOKENS, ge=2048)
    intent_tokens: int = Field(default=32, ge=16, le=128)
    output_tokens: int = Field(default=64, gt=0, le=OUTPUT_TOKENS)

    @field_validator(
        "catalog_path", "corpus_path", "education_path", "cache_dir", "calibration_path"
    )
    @classmethod
    def resolvePath(cls, value: Path) -> Path:
        """Resolve relative paths consistently from the repository root."""
        return value if value.is_absolute() else REPO_ROOT / value

    @field_validator("ollama_url")
    @classmethod
    def requireLocalUrl(cls, value: str) -> str:
        """Keep prototype questions on a loopback Ollama endpoint."""
        from urllib.parse import urlparse

        parsed = urlparse(value)
        if (
            parsed.scheme != "http"
            or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
            or parsed.username
            or parsed.password
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Ollama must use a local HTTP origin")
        return value.rstrip("/")
