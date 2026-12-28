"""Catalogue extension, authoring validation and caller-action contract tests."""

import argparse
import json
import os
from dataclasses import dataclass

import httpx
import pytest
from pydantic import ValidationError
from td_rag.catalog import KnowledgeCatalog, catalogFiles, defaultCatalog
from td_rag.cli import runCommand
from td_rag.config import REPO_ROOT, Settings
from td_rag.evaluation.metrics import EvaluationCase
from td_rag.evaluation.runner import effectiveQuery
from td_rag.generation.ollama import OllamaGenerator
from td_rag.ingestion.chunker import chunkRecords
from td_rag.ingestion.contracts import recordSchema
from td_rag.ingestion.loader import loadKnowledgeBase, loadRecords
from td_rag.intent import resolveIntent
from td_rag.interfaces import SearchHit
from td_rag.pipeline import Calibration, RagPipeline
from td_rag.retrieval.embeddings import LocalEmbedder
from td_rag.retrieval.retriever import LocalRetriever
from td_rag.retrieval.vector_index import VectorIndex
from td_rag.schemas import Chunk, RagError, RagRequest


@pytest.fixture(name="custom_settings")
def customSettings(tmp_path, records):
    """Extend a catalogue and add fictional records using JSON changes only."""
    catalog = defaultCatalog().model_dump()
    catalog["topics"].append(
        {"id": "pocket_safe", "name": "Pocket safe", "aliases": ["pocket safe"]}
    )
    catalog["tasks"].append(
        {"id": "open_pocket_safe", "name": "Open a pocket safe", "topic": "pocket_safe"}
    )
    catalog["files"] = ["procedures.json", "education.json"]
    procedure = records[0].model_dump(mode="json") | {
        "id": "mock-pocket-safe",
        "title": "Open a sample pocket safe",
        "topic": "pocket_safe",
        "task": "open_pocket_safe",
        "appointment_purpose": "open_pocket_safe",
        "recommended_channel": "branch",
        "alternative_channels": [],
        "keywords": ["pocket safe"],
        "content": "This fictional pocket safe procedure starts with a sample branch discussion.",
        "channel_reason": "The fictional procedure uses a branch.",
        "steps": ["Request a simulated discussion about the pocket safe."],
        "preparation_checklist": ["Prepare questions for the fictional discussion."],
    }
    education = loadRecords(Settings().education_path)[0].model_dump(mode="json") | {
        "id": "education-pocket-safe",
        "title": "What is a pocket safe?",
        "topic": "pocket_safe",
        "keywords": ["pocket safe"],
        "sections": [
            {
                "type": "definition",
                "text": "A pocket safe is a fictional concept used only in this software test.",
            }
        ],
    }
    (tmp_path / "catalog.json").write_text(json.dumps(catalog))
    (tmp_path / "procedures.json").write_text(json.dumps([procedure]))
    (tmp_path / "education.json").write_text(json.dumps([education]))
    return Settings(catalog_path=tmp_path / "catalog.json")


@dataclass
class CatalogRetriever:
    """Provide controlled evidence for real orchestration without model weights."""

    chunks: list[Chunk]

    def search(self, query: str) -> list[SearchHit]:
        """Return the test corpus with sufficient semantic evidence."""
        return [SearchHit(chunk, 0.95) for chunk in self.chunks]


def buildCustomPipeline(settings, embedder):
    """Construct the public pipeline with a custom data catalogue."""
    knowledge = loadKnowledgeBase(settings)
    chunks = chunkRecords(knowledge.records, embedder)
    return RagPipeline(
        {record.id: record for record in knowledge.records},
        CatalogRetriever(chunks),
        Calibration(
            min_score=0.7,
            task_margin=0.02,
            corpus_hash=knowledge.identity,
            model_identity="test",
            development_hash="test",
        ),
        chunks,
        catalog=knowledge.catalog,
    )


async def test_new_topic_task_and_followups_work_from_json(custom_settings, embedder):
    pipeline = buildCustomPipeline(custom_settings, embedder)
    definition = await pipeline.answer(RagRequest(question="What is a pocket safe?"))
    assert definition.status == "answered"
    assert (
        definition.resolved_topic == "pocket_safe" and definition.resolved_task is None
    )
    assert definition.booking_suggestion is None
    opened = await pipeline.answer(
        RagRequest(
            question="How do I open one?", active_topic=definition.resolved_topic
        )
    )
    assert opened.resolved_task == "open_pocket_safe"
    assert opened.booking_suggestion.model_dump() == {
        "type": "suggest_booking",
        "label": "Request appointment",
        "purpose": "open_pocket_safe",
        "source_ids": [source.chunk_id for source in opened.sources],
    }
    prepared = await pipeline.answer(
        RagRequest(question="What should I bring?", active_task=opened.resolved_task)
    )
    assert prepared.status == "answered" and prepared.guidance.preparation_checklist
    assert prepared.booking_suggestion is None
    case = EvaluationCase(
        id="test",
        split="development",
        question="What is it?",
        active_task="open_pocket_safe",
        expected_status="answered",
        expected_record="education-pocket-safe",
    )
    assert effectiveQuery(case, pipeline.catalog) == "pocket safe: what is it"


@pytest.mark.parametrize("topic", ["loan", "transfers"])
async def test_registered_product_is_not_blocked_by_fixed_python_product_rules(
    custom_settings, embedder, topic
):
    path = custom_settings.catalog_path.parent
    catalog = json.loads(custom_settings.catalog_path.read_text())
    catalog["tasks"].append(
        {"id": "sample_loan_task", "name": "Sample loan task", "topic": topic}
    )
    custom_settings.catalog_path.write_text(json.dumps(catalog))
    record = json.loads((path / "education.json").read_text())[0]
    record.update({"topic": topic, "title": f"What is {topic}?", "keywords": [topic]})
    (path / "education.json").write_text(json.dumps([record]))
    pipeline = buildCustomPipeline(custom_settings, embedder)
    response = await pipeline.answer(RagRequest(question=f"What is {topic}?"))
    assert response.status == "answered" and response.resolved_topic == topic
    response = await pipeline.answer(
        RagRequest(question="What loan interest rate is available?")
    )
    assert response.status == "unsupported" and response.booking_suggestion is None


@pytest.mark.parametrize(
    "context",
    [
        {"active_topic": "unknown_topic"},
        {"active_task": "unknown_task"},
        {"active_topic": "tfsa", "active_task": "open_chequing"},
    ],
)
async def test_unknown_or_conflicting_caller_context_needs_clarification(
    make_pipeline, context
):
    response = await make_pipeline().answer(
        RagRequest(question="Book an appointment for it", **context)
    )
    assert response.status == "clarification_needed"
    assert response.booking_suggestion is None


@pytest.mark.parametrize(
    ("question", "has_action"),
    [
        ("Please book an appointment for a TFSA", True),
        ("How do I open a TFSA?", False),
        ("Does opening a TFSA need a branch?", False),
        ("What should I bring for a TFSA appointment?", False),
        ("How do I open a TFSA? Do not book an appointment.", False),
    ],
)
async def test_appointment_action_trigger_contract(make_pipeline, question, has_action):
    response = await make_pipeline().answer(RagRequest(question=question))
    assert response.status == "answered"
    assert bool(response.booking_suggestion) is has_action
    if has_action:
        assert response.booking_suggestion.label == "Request appointment"


async def test_general_appointment_action_uses_existing_record(make_pipeline):
    response = await make_pipeline(task="general_appointment").answer(
        RagRequest(question="Please book an appointment")
    )
    assert response.booking_suggestion.purpose == "general_appointment"
    assert {source.record_id for source in response.sources} == {"mock-appointment"}


async def test_fallback_preserves_action_and_llm_cannot_replace_it(make_pipeline):
    def handle(request):
        """Try to inject a model-owned booking action into the restricted output."""
        return httpx.Response(
            200,
            json={
                "done": True,
                "message": {
                    "content": json.dumps(
                        {
                            "answer": "Your appointment is confirmed.",
                            "source_ids": ["mock-tfsa:procedure:0"],
                            "booking_suggestion": {"purpose": "wrong_task"},
                        }
                    )
                },
            },
        )

    response = await make_pipeline(
        generator=OllamaGenerator(Settings(), httpx.MockTransport(handle))
    ).answer(RagRequest(question="Book a TFSA appointment"))
    assert response.generation_mode == "template" and response.warnings
    assert response.booking_suggestion.purpose == "open_tfsa"
    assert response.booking_suggestion.label == "Request appointment"


@pytest.mark.parametrize(
    "mutation",
    [
        "duplicate_topic",
        "duplicate_task",
        "duplicate_alias",
        "missing_topic",
        "duplicate_file",
    ],
)
def test_invalid_catalog_references_are_rejected(mutation):
    payload = defaultCatalog().model_dump()
    if mutation == "duplicate_topic":
        payload["topics"].append(payload["topics"][0])
    elif mutation == "duplicate_task":
        payload["tasks"].append(payload["tasks"][0])
    elif mutation == "duplicate_alias":
        payload["topics"][1]["aliases"].append("TFSA")
    elif mutation == "missing_topic":
        payload["tasks"][0]["topic"] = "absent"
    else:
        payload["files"].append(payload["files"][0])
    with pytest.raises(ValidationError):
        KnowledgeCatalog.model_validate(payload)


@pytest.mark.parametrize(
    "name",
    [
        "../outside.json",
        "/tmp/outside.json",
        "https://example.com/data.json",
        "templates/education.json",
        "data.txt",
    ],
)
def test_catalog_file_boundaries(tmp_path, name):
    catalog = defaultCatalog().model_copy(update={"files": [name]})
    with pytest.raises(RagError):
        catalogFiles(catalog, tmp_path / "catalog.json")


def test_symlink_escape_is_rejected(tmp_path):
    root = tmp_path / "kb"
    root.mkdir()
    outside = tmp_path / "outside.json"
    outside.write_text("[]")
    (root / "alias.json").symlink_to(outside)
    catalog = defaultCatalog().model_copy(update={"files": ["alias.json"]})
    with pytest.raises(RagError):
        catalogFiles(catalog, root / "catalog.json")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("task", "missing"),
        ("topic", "missing"),
        ("appointment_purpose", "missing"),
        ("steps", []),
    ],
)
def test_record_errors_identify_file_id_and_field(custom_settings, field, value):
    path = custom_settings.catalog_path.parent / "procedures.json"
    payload = json.loads(path.read_text())
    payload[0][field] = value
    path.write_text(json.dumps(payload))
    with pytest.raises(RagError) as caught:
        loadKnowledgeBase(custom_settings)
    assert (
        str(path) in str(caught.value)
        and "mock-pocket-safe" in str(caught.value)
        and field in str(caught.value)
    )


def test_catalog_changes_invalidate_index_and_calibration(
    custom_settings, embedder, tmp_path
):
    knowledge = loadKnowledgeBase(custom_settings)
    chunks = chunkRecords(knowledge.records, embedder)
    index_path = tmp_path / "index"
    VectorIndex.build(
        chunks,
        embedder.encode([c.text for c in chunks]),
        knowledge.identity,
        embedder.identity,
    ).save(index_path)
    calibration = Calibration(
        min_score=0.7,
        task_margin=0.02,
        corpus_hash=knowledge.identity,
        model_identity=embedder.identity,
        development_hash="test",
    )
    path = tmp_path / "calibration.json"
    path.write_text(calibration.model_dump_json())
    catalog = json.loads(custom_settings.catalog_path.read_text())
    catalog["topics"][0]["aliases"].append("new alias")
    custom_settings.catalog_path.write_text(json.dumps(catalog))
    updated = loadKnowledgeBase(custom_settings)
    assert updated.identity != knowledge.identity
    with pytest.raises(RagError, match="Run index"):
        VectorIndex.load(index_path, updated.identity, embedder.identity)
    with pytest.raises(RagError, match="calibrate"):
        Calibration.load(path, updated.identity, embedder.identity)


def test_templates_validate_as_drafts_and_are_not_runtime_content():
    settings = Settings(
        catalog_path=REPO_ROOT / "knowledge_base/templates/catalog.json"
    )
    knowledge = loadKnowledgeBase(settings, allow_drafts=True)
    assert len(knowledge.records) == 2 and all(
        r.review_status == "draft" for r in knowledge.records
    )
    assert all(r.reviewed_at is None for r in knowledge.records)
    with pytest.raises(RagError, match="draft"):
        loadKnowledgeBase(settings)
    assert len(loadKnowledgeBase(Settings()).records) == 13


async def test_authoring_commands_do_not_load_models(monkeypatch, capsys):
    def rejectPipeline(*args, **kwargs):
        """Authoring commands must not initialize inference resources."""
        raise AssertionError("Unexpected model initialization")

    monkeypatch.setattr("td_rag.cli.buildPipeline", rejectPipeline)
    assert (
        await runCommand(
            argparse.Namespace(command="validate-kb", allow_drafts=False), Settings()
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["runtime_ready"] is True
    assert (
        await runCommand(
            argparse.Namespace(command="kb-schema", kind="records"), Settings()
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out) == recordSchema()


def test_exported_schemas_match_the_models():
    root = REPO_ROOT / "knowledge_base/schemas"
    assert json.loads((root / "records.schema.json").read_text()) == recordSchema()
    assert (
        json.loads((root / "catalog.schema.json").read_text())
        == KnowledgeCatalog.model_json_schema()
    )


async def test_alias_match_is_not_required_to_use_retrieved_evidence(
    custom_settings, embedder
):
    pipeline = buildCustomPipeline(custom_settings, embedder)
    response = await pipeline.answer(RagRequest(question="How can I get started?"))
    assert response.status == "answered"
    assert response.resolved_task == "open_pocket_safe"


def test_longest_alias_and_channel_modifiers_preserve_specific_topics():
    catalog = defaultCatalog()
    assert catalog.matchTopics("tax-free savings account") == ["tfsa"]
    assert catalog.matchTopics("TFSA branch appointment online banking") == ["tfsa"]


def test_draft_review_date_cannot_be_published_without_review(custom_settings):
    path = custom_settings.catalog_path.parent / "education.json"
    payload = json.loads(path.read_text())
    payload[0]["reviewed_at"] = None
    path.write_text(json.dumps(payload))
    with pytest.raises(RagError, match="review"):
        loadKnowledgeBase(custom_settings, allow_drafts=True)


def test_duplicate_ids_across_catalog_files_are_rejected(custom_settings):
    path = custom_settings.catalog_path.parent / "education.json"
    payload = json.loads(path.read_text())
    payload[0]["id"] = "mock-pocket-safe"
    path.write_text(json.dumps(payload))
    with pytest.raises(RagError, match="unique across files"):
        loadKnowledgeBase(custom_settings)


def test_missing_file_has_clear_catalog_validation_error(custom_settings):
    payload = json.loads(custom_settings.catalog_path.read_text())
    payload["files"].append("missing.json")
    custom_settings.catalog_path.write_text(json.dumps(payload))
    with pytest.raises(RagError, match="missing.json"):
        loadKnowledgeBase(custom_settings)


def test_followup_search_uses_topic_name_instead_of_opaque_id():
    payload = defaultCatalog().model_dump()
    payload["topics"].append(
        {"id": "topic_001", "name": "Pocket safe", "aliases": ["pocket safe"]}
    )
    catalog = KnowledgeCatalog.model_validate(payload)
    hint = resolveIntent(
        RagRequest(question="How do I open one?", active_topic="topic_001"), catalog
    )
    assert hint.query == "pocket safe: how do i open one"


@pytest.mark.embeddings
@pytest.mark.skipif(
    os.getenv("RAG_TEST_EMBEDDINGS") != "1",
    reason="Requires the explicitly prepared local embedding model",
)
async def test_json_only_extension_with_prepared_bge(custom_settings):
    knowledge = loadKnowledgeBase(custom_settings)
    embedder = LocalEmbedder.load(Settings())
    chunks = chunkRecords(knowledge.records, embedder)
    index = VectorIndex.build(
        chunks,
        embedder.encode([chunk.text for chunk in chunks]),
        knowledge.identity,
        embedder.identity,
    )
    frozen = json.loads(Settings().calibration_path.read_text())
    pipeline = RagPipeline(
        {record.id: record for record in knowledge.records},
        LocalRetriever(embedder, index),
        Calibration(
            min_score=frozen["min_score"],
            task_margin=frozen["task_margin"],
            corpus_hash=knowledge.identity,
            model_identity=embedder.identity,
            development_hash="synthetic fixture; not a deployment calibration",
        ),
        chunks,
        catalog=knowledge.catalog,
    )
    definition = await pipeline.answer(RagRequest(question="What is a pocket safe?"))
    assert definition.status == "answered"
    assert {source.record_id for source in definition.sources} == {
        "education-pocket-safe"
    }
    assert definition.booking_suggestion is None
    procedure = await pipeline.answer(
        RagRequest(
            question="How do I open one?", active_topic=definition.resolved_topic
        )
    )
    assert procedure.status == "answered"
    assert procedure.booking_suggestion.purpose == "open_pocket_safe"
