"""Load shared RAG resources independently of CLI or HTTP frameworks."""

from td_rag.config import Settings
from td_rag.generation.ollama import OllamaGenerator
from td_rag.generation.template import TemplateGenerator
from td_rag.ingestion.loader import loadKnowledgeBase
from td_rag.pipeline import Calibration, RagPipeline
from td_rag.retrieval.embeddings import LocalEmbedder
from td_rag.retrieval.retriever import LocalRetriever
from td_rag.retrieval.vector_index import VectorIndex


def buildPipeline(settings: Settings, *, uncalibrated: bool = False) -> RagPipeline:
    """Load validated resources once; backend callers should reuse this instance."""
    knowledge = loadKnowledgeBase(settings)
    records = knowledge.records
    embedder = LocalEmbedder.load(settings)
    corpus_hash = knowledge.identity
    index = VectorIndex.load(
        settings.cache_dir / "index", corpus_hash, embedder.identity
    )
    calibration = (
        Calibration(
            min_score=1,
            task_margin=1,
            corpus_hash=corpus_hash,
            model_identity=embedder.identity,
            development_hash="pending",
        )
        if uncalibrated
        else Calibration.load(settings.calibration_path, corpus_hash, embedder.identity)
    )
    generator = (
        OllamaGenerator(settings)
        if settings.generator == "ollama"
        else TemplateGenerator()
    )
    return RagPipeline(
        {record.id: record for record in records},
        LocalRetriever(embedder, index, settings.retrieval_mode),
        calibration,
        index.chunks,
        generator,
        catalog=knowledge.catalog,
    )
