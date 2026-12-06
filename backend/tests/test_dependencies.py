"""Tests for building the shared store and the mock RAG parts."""

from app.config import Settings
from app.dependencies import (
    getDetector,
    getGenerator,
    getRetriever,
    getStore,
    loadPolicies,
)
from app.repositories.dev_records import DEV_RECORDS
from app.repositories.memory_store import ConversationContext


def test_store_is_shared_between_calls():
    assert getStore() is getStore()


def test_sample_records_used_when_no_knowledge_file(tmp_path):
    settings = Settings(data_directory=tmp_path)
    assert loadPolicies(settings) == DEV_RECORDS


def test_knowledge_file_used_when_present(tmp_path):
    record = DEV_RECORDS[0]
    (tmp_path / "knowledge_base.json").write_text(f"[{record.model_dump_json()}]")
    settings = Settings(data_directory=tmp_path)
    assert loadPolicies(settings) == [record]


def test_mock_rag_recommends_branch_for_tfsa():
    context = ConversationContext()
    message = "Can I open a TFSA?"
    intent = getDetector().detect(message, context)
    policies = getRetriever().retrieve(message, intent, context)
    draft = getGenerator().generate(message, context, intent, policies)
    assert intent.intent == "open_tfsa"
    assert draft.guidance.recommended_channel == "branch"
    assert draft.actions[0].type == "open_booking"
