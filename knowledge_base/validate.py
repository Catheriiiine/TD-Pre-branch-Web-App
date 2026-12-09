from __future__ import annotations

import json
from pathlib import Path

BASE = Path(__file__).resolve().parent

VALID_STATUSES = {
    "answered",
    "unsupported",
    "clarification_needed",
    "answered_with_security_guidance",
    "refuse_sensitive_information",
}

ACTIVE_FILE = BASE / "knowledge_base.json"
TEST_FILES = (
    "acceptance.jsonl",
    "development.jsonl",
    "regression.jsonl",
    "test_cases.jsonl",
    "hybrid_acceptance.jsonl",
    "hybrid_development.jsonl",
)


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_jsonl(path: Path):
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path.name}:{line_number}: invalid JSON: {exc}") from exc
    return rows


def validate_active_records() -> tuple[list[dict], list[str]]:
    errors = []

    if not ACTIVE_FILE.exists():
        return [], [f"Missing active file: {ACTIVE_FILE.name}"]

    records = load_json(AACTIVE_FILE)

    if not isinstance(records, list):
        return [], f"{ACTIVE_FILE.name} must contain a JSON array"

    ids = [record.get("id") for record in records if isinstance(record, dict)]
    duplicate_ids = sorted({record_id for record_id in ids if ids.count(record_id) > 1})

    if duplicate_ids:
        errors.append(
            "Duplicate active record IDs: " + ", ".join(str(record_id) for record_id in duplicate_ids)
        )

    for record in records:
        record_id = record.get("id", "<missing>")
        required = ("id", "title", "intent", "keywords", "content", "recommended_channel")
        missing = [field for field in required if field not in record]
        if missing:
            errors.append(f"{record_id}: missing fields: {', '.join(missing)}")

        if record.get("provenance") != "mock":
            errors.append(f"{record_id}: active record provenance must be 'mock'")

        keywords = record.get("keywords")
        if not isinstance(keywords, list) or not keywords:
            errors.append(f"{record_id}: keywords must be a non-empty array")

    return records, errors


def validate_tests(active_ids: set[str]) -> list[str]:
    errors = []

    for filename in TEST_FILES:
        path = BASE / filename
        if not path.exists():
            continue

        try:
            rows = load_jsonl(path)
        except ValueError as exc:
            errors.append(str(exc))
            continue

        for row in rows:
            row_id = row.get("id", "<missing>")
            status = row.get("expected_status")

            if status not in VALID_STATUSES:
                errors.append(f"{filename}:{row_id}: invalid expected_status '{status}'")
                continue

            expected_record = row.get("expected_record")

            if status in {"unsupported", "clarification_needed", "refuse_sensitive_information"}:
                if expected_record is not None:
                    errors.append(
                        f"{filename}:{row_id}: {status} requires expected_record to be null"
                    )
            elif expected_record is not None and expected_record not in active_ids:
                errors.append(
                    f"{filename}:{row_id}: unknown expected_record '{expected_record}'"
                )

    return errors


def main() -> int:
    records, errors = validate_active_records()

    if isinstance(records, list):
        active_ids = {
            record["id"]
            for record in records
            if isinstance(record, dict) and isinstance(record.get("id"), str)
        }
        errors.extend(validate_tests(active_ids))

    if errors:
        print("Knowledge-base validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(
        f"Knowledge-base validation passed: "
        f"{len(records)} active mock records."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
