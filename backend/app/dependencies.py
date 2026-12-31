"""Build the shared store and RAG parts once, and hand them to the routes."""

from functools import lru_cache

from pydantic import TypeAdapter

from app.config import Settings
from app.repositories.dev_records import DEV_RECORDS
from app.repositories.memory_store import MemoryStore
from app.schemas.knowledge import KnowledgeRecord
from app.services.chat_service import ChatService
from app.services.engines import AnswerEngine, RuleBasedEngine
from app.services.rag.local_retriever import LocalRetriever
from app.services.rag.mock_generator import MockGenerator
from app.services.rag.rule_based_intent import RuleBasedIntentDetector

KNOWLEDGE_FILE = "knowledge_base.json"


@lru_cache
def getSettings() -> Settings:
    """Read the settings once."""
    return Settings()


def loadPolicies(settings: Settings) -> list[KnowledgeRecord]:
    """Load the knowledge base file if it exists, otherwise the sample records."""
    path = settings.data_directory / KNOWLEDGE_FILE
    if not path.exists():
        return DEV_RECORDS
    return TypeAdapter(list[KnowledgeRecord]).validate_json(path.read_text())


@lru_cache
def getStore() -> MemoryStore:
    """Return the one conversation store shared by every request."""
    return MemoryStore(ttl_minutes=getSettings().session_ttl_minutes)


@lru_cache
def getDetector() -> RuleBasedIntentDetector:
    """Return the intent detector."""
    return RuleBasedIntentDetector()


@lru_cache
def getRetriever() -> LocalRetriever:
    """Return the retriever, loaded with the policy records."""
    return LocalRetriever(loadPolicies(getSettings()))


@lru_cache
def getGenerator() -> MockGenerator:
    """Return the answer generator."""
    return MockGenerator()


@lru_cache
def getEngine() -> AnswerEngine:
    """Return the answer engine chosen by the ANSWER_ENGINE setting."""
    if getSettings().answer_engine == "td_rag":
        # Imported only in this mode, so rule-based runs and tests need no models.
        from td_rag import buildPipeline
        from td_rag.config import Settings as RagSettings

        from app.services.td_rag_engine import TdRagEngine

        return TdRagEngine(buildPipeline(RagSettings()))
    return RuleBasedEngine(getDetector(), getRetriever(), getGenerator())


@lru_cache
def getChatService() -> ChatService:
    """Return the chat service, wired to the shared store and answer engine."""
    return ChatService(getStore(), getEngine())
