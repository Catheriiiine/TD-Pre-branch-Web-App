from __future__ import annotations

import json
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parent

VALID_STATUSES = {
    "answered",
    "unsupported",
    "clarification_needed",
    "answered_with_security_guidance",
    "refuse_sensitive_information",
}

ACTIVE_FILE = BASE / "knowledge_base.json"
CONCEPTS_FILE = BASE / "concepts.json"
BANKING_TASKS_FILE = BASE / "banking_tasks.json"

TEST_FILES = (
    "acceptance.jsonl",
    "development.jsonl",
    "regression.jsonl",
    "test_cases.jsonl",
    "hybrid_acceptance.jsonl",
    "hybrid_development.jsonl",
)

ACTIVE_REQUIRED_FIELDS = (
    "id",
    "title",
    "intent",
    "keywords",
    "content",
    "recommended_channel",
)


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []

    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue

            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"{path.name}:{line_number}: invalid JSON: {exc}"
                ) from exc

    return rows


def validate_unique_ids(records: list[dict[str, Any]], label: str) -> list[str]:
    errors = []
    ids = [
        record.get("id")
        for record in records
        if isinstance(record, dict)
    ]
    duplicate_ids = sorted(
        record_id
        for record_id in set(ids)
        if record_id is not None and ids.count(record_id) > 1
    )

    for record_id in duplicate_ids:
        errors.append(f"Duplicate {label} record ID: {record_id}")

    return errors


def validate_active_index() -> tuple[list[dict[str, Any]], list[str]]:
    errors = []

    if not ACTIVE_FILE.exists():
        return [], [f"Missing active file: {ACTIVE_FILE.name}"]

    active_index = load_json(ACTIVE_FILE)

    if not isinstance(active_index, dict):
        return [], [f"{ACTIVE_FILE.name} must contain a JSON object"]

    if active_index.get("loader_active") is not True:
        errors.append(
            f"{ACTIVE_FILE.name}: loader_active must be true"
        )

    records = active_index.get("records")

    if not isinstance(records, list):
        return [], [f"{ACTIVE_FILE.name}: records must be a JSON array"]

    if not records:
        errors.append(f"{ACTIVE_FILE.name}: records must not be empty")

    errors.extend(validate_unique_ids(records, "active"))

    for record in records:
        record_id = record.get("id", "<missing>")
        missing = [
            field
            for field in ACTIVE_REQUIRED_FIELDS
            if field not in record
        ]

        if missing:
            errors.append(
                f"{record_id}: missing fields: {', '.join(missing)}"
            )

        if record.get("provenance") != "mock":
            errors.append(
                f"{record_id}: active record provenance must be 'mock'"
            )

        if "task" in record:
            errors.append(
                f"{record_id}: active records must use 'intent', not 'task'"
            )

        keywords = record.get("keywords")
        if not isinstance(keywords, list) or not keywords:
            errors.append(
                f"{record_id}: keywords must be a non-empty array"
            )

    return records, errors


def validate_concepts() -> tuple[set[str], list[str]]:
    errors = []

    if not CONCEPTS_FILE.exists():
        return set(), [f"Missing concepts file: {CONCEPTS_FILE.name}"]

    concepts = load_json(CONCEPTS_FILE)

    if not isinstance(concepts, list):
        return set(), [f"{CONCEPTS_FILE.name} must contain a JSON array"]

    errors.extend(validate_unique_ids(concepts, "concept"))

    ids = set()

    for concept in concepts:
        record_id = concept.get("id", "<missing>")
        ids.add(record_id)

        missing = [
            field
            for field in ("id", "title", "kind", "topic", "keywords", "sections")
            if field not in concept
        ]

        if missing:
            errors.append(
                f"{record_id}: missing fields: {', '.join(missing)}"
            )

        if concept.get("provenance") != "public_education":
            errors.append(
                f"{record_id}: concept provenance must be 'public_education'"
            )

    return ids, errors


def validate_draft_catalog() -> list[str]:
    errors = []

    if not BANKING_TASKS_FILE.exists():
        return [f"Missing banking task file: {BANKING_TASKS_FILE.name}"]

    records = load_json(BANKING_TASKS_FILE)

    if not isinstance(records, list):
        return [f"{BANKING_TASKS_FILE.name} must contain a JSON array"]

    errors.extend(validate_unique_ids(records, "banking task"))

    for record in records:
        record_id = record.get("id", "<missing>")

        if record.get("task") and "intent" not in record:
            errors.append(
                f"{record_id}: draft records must use 'intent'; found 'task'"
            )

        if record.get("provenance") == "mock":
            errors.append(
                f"{record_id}: mock records must not be placed in banking_tasks.json"
            )

        if record.get("review_status") == "approved":
            errors.append(
                f"{record_id}: approved status requires content-owner approval evidence"
            )

    return errors


def validate_tests(
    active_ids: set[str],
    concept_ids: set[str],
) -> list[str]:
    errors = []
    known_ids = active_ids | concept_ids

    for filename in TEST_FILES:
        path = BASE / filename

        if not path.exists():
            continue

        try:
            rows = load_jsonl(path)
        except ValueError as exc:
            errors.append
