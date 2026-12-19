"""Validate authored records and catalogue references before model loading."""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from td_rag.catalog import KnowledgeCatalog, catalogFiles, defaultCatalog, loadCatalog
from td_rag.config import REPO_ROOT, Settings
from td_rag.ingestion.contracts import RECORD_ADAPTER
from td_rag.schemas import KnowledgeRecord, RagError


def loadRecords(
    path: Path, catalog: KnowledgeCatalog | None = None, *, allow_drafts: bool = False
) -> list[KnowledgeRecord]:
    """Report every invalid record with a file, ID and field; never fetch sources."""
    catalog = catalog if catalog is not None else defaultCatalog()
    try:
        payload = json.loads(path.read_bytes())
    except (OSError, ValueError) as exc:
        raise RagError("invalid_corpus", f"{path}: file: {exc}") from exc
    if not isinstance(payload, list) or not payload:
        raise RagError("invalid_corpus", f"{path}: records: expected a nonempty array")
    records, errors, seen = [], [], set()
    topics = {topic.id for topic in catalog.topics}
    for position, value in enumerate(payload):
        record_id = (
            value.get("id", f"row {position}")
            if isinstance(value, dict)
            else f"row {position}"
        )
        try:
            normalized = (
                {"kind": "procedure", **value} if isinstance(value, dict) else value
            )
            record = RECORD_ADAPTER.validate_python(normalized)
            if record.id in seen:
                raise ValueError("id: record IDs must be unique")
            seen.add(record.id)
            if record.review_status == "draft" and not allow_drafts:
                raise ValueError(
                    "review_status: draft records cannot be loaded at runtime"
                )
            if record.kind == "procedure":
                topic = catalog.topicForTask(record.task)
                if topic is None:
                    raise ValueError("task: unknown catalogue task")
                if record.topic is not None and record.topic != topic:
                    raise ValueError("topic: does not match the task's topic")
                record.topic = topic
            if record.topic not in topics:
                raise ValueError("topic: unknown catalogue topic")
            if (
                record.appointment_purpose is not None
                and catalog.topicForTask(record.appointment_purpose) is None
            ):
                raise ValueError("appointment_purpose: unknown catalogue task")
            records.append(record)
        except ValidationError as exc:
            for error in exc.errors(
                include_url=False, include_context=False, include_input=False
            ):
                field = ".".join(str(part) for part in error["loc"]) or "record"
                errors.append(f"{path}: record {record_id}: {field}: {error['msg']}")
        except ValueError as exc:
            errors.append(f"{path}: record {record_id}: {exc}")
    if errors:
        raise RagError("invalid_corpus", "\n".join(errors))
    return records


def corpusHash(
    records: list[KnowledgeRecord], catalog: KnowledgeCatalog | None = None
) -> str:
    """Bind content plus catalogue behavior to the index/calibration identity."""
    catalog = catalog if catalog is not None else defaultCatalog()
    payload = {
        "records": [record.model_dump(mode="json") for record in records],
        "catalog": catalog.model_dump(mode="json"),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


@dataclass
class KnowledgeBase:
    """One validated catalogue and its normalized source records."""

    catalog: KnowledgeCatalog
    records: list[KnowledgeRecord]

    @property
    def identity(self) -> str:
        """Compute the canonical identity used by indexing and runtime checks."""
        return corpusHash(self.records, self.catalog)


def loadKnowledgeBase(
    settings: Settings, *, allow_drafts: bool = False
) -> KnowledgeBase:
    """Load only declared local files; keep legacy path overrides explicit."""
    catalog = loadCatalog(settings.catalog_path)
    paths = catalogFiles(catalog, settings.catalog_path)
    # Retain the two existing Settings overrides for Python callers. A custom
    # catalogue is authoritative; mixing it with legacy overrides is an error.
    overrides = {}
    for field, original in (
        ("corpus_path", "mock/banking_tasks.json"),
        ("education_path", "education/concepts.json"),
    ):
        path = getattr(settings, field)
        if path != REPO_ROOT / "knowledge_base" / original:
            if settings.catalog_path != REPO_ROOT / "knowledge_base/catalog.json":
                raise RagError(
                    "invalid_catalog",
                    "Use catalogue files instead of legacy path overrides with a custom catalogue",
                )
            overrides[(settings.catalog_path.parent / original).resolve()] = (
                path.resolve()
            )
    records, errors = [], []
    origins: dict[str, Path] = {}
    for path in paths:
        actual_path = overrides.get(path, path)
        try:
            loaded = loadRecords(actual_path, catalog, allow_drafts=allow_drafts)
            for record in loaded:
                if record.id in origins:
                    errors.append(
                        f"{actual_path}: record {record.id}: id: document IDs must be unique across files (also in {origins[record.id]})"
                    )
                else:
                    origins[record.id] = actual_path
            records.extend(loaded)
        except RagError as exc:
            errors.append(str(exc))
    if errors:
        raise RagError("invalid_corpus", "\n".join(errors))
    return KnowledgeBase(catalog, records)


def loadCorpus(settings: Settings) -> list[KnowledgeRecord]:
    """Preserve the record-list helper while loading the active catalogue."""
    return loadKnowledgeBase(settings).records
