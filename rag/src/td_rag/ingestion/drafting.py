"""Create inactive draft records from the repository's authored source data."""

import json
from pathlib import Path

from td_rag.schemas import RagError


SOURCE_ID_ALIASES = {
    "mock-access-card": "mock-access",
    "mock-online-access": "mock-access",
}


def draftSources(
    output: Path,
    catalog_path: Path,
    corpus_path: Path,
) -> str:
    """Copy reviewed sample procedures into inactive drafts tied to draft sources."""
    repo_root = catalog_path.parents[1]
    registry_path = repo_root / "knowledge_base/drafts/source_registry.json"
    try:
        registry = json.loads(registry_path.read_bytes())
        records = json.loads(corpus_path.read_bytes())
    except (OSError, json.JSONDecodeError) as exc:
        raise RagError(
            "draft_sources",
            f"Unable to read local draft source data: {exc}",
        ) from exc

    if not isinstance(registry, list) or not isinstance(records, list):
        raise RagError(
            "draft_sources",
            "Draft source registry and corpus must contain JSON arrays",
        )

    records_by_id = {
        record["id"]: record
        for record in records
        if isinstance(record, dict) and isinstance(record.get("id"), str)
    }
    drafts = []
    seen = set()
    for source in registry:
        if not isinstance(source, dict):
            raise RagError("draft_sources", "Draft source entries must be objects")
        source_id = source.get("source_id")
        record_id = SOURCE_ID_ALIASES.get(source_id, source_id)
        record = records_by_id.get(record_id)
        if record is None:
            raise RagError(
                "draft_sources",
                f"No reviewed procedure exists for draft source {source.get('source_id')}",
            )
        if source_id in seen:
            raise RagError("draft_sources", f"Duplicate draft source ID: {source_id}")
        seen.add(source_id)

        draft = dict(record)
        draft["id"] = source_id
        draft["title"] = source.get("title") or record["title"]
        draft["source_reference"] = source.get("url")
        draft["source_title"] = source.get("title", "")
        draft["review_status"] = "draft"
        draft["reviewed_at"] = None
        draft["published_at"] = source.get("effective_at")
        draft["provenance"] = "mock"
        drafts.append(draft)

    try:
        output = output if output.is_absolute() else Path.cwd() / output
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(drafts, indent=2) + "\n")
    except OSError as exc:
        raise RagError(
            "draft_sources",
            f"Unable to write draft records to {output}: {exc}",
        ) from exc
    return f"Wrote {len(drafts)} inactive draft records to {output}"
