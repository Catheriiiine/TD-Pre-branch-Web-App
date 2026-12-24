"""Cross-check the bundled procedure registry and evaluation sets offline."""

import json

from td_rag.config import REPO_ROOT
from td_rag.evaluation.runner import calibrationCases, loadSplit
from td_rag.evaluation.turns import (
    CASES,
    DIALOG_DEVELOPMENT,
    DIALOG_EVALUATION,
    HOLDOUT,
    loadTurns,
)
from td_rag.ingestion.loader import KnowledgeBase
from td_rag.schemas import RagError, RagRequest
from td_rag.security import safetyRules


def validateBundle(knowledge: KnowledgeBase) -> None:
    """Detect stale identifiers, citations, review metadata and evaluation labels."""
    safetyRules()
    registry = REPO_ROOT / "knowledge_base/sources/source_registry.json"
    records = {r.id: r for r in knowledge.records}
    expected = [
        dict(
            source_id=r.id,
            source_reference=r.source_reference,
            title=r.title,
            provenance=r.provenance,
            version=r.version,
            reviewed_at=str(r.reviewed_at),
        )
        for r in records.values()
        if r.kind == "procedure"
    ]
    if sorted(
        json.loads(registry.read_bytes()), key=lambda x: x.get("source_id", "")
    ) != sorted(expected, key=lambda x: x["source_id"]):
        raise RagError(
            "invalid_registry",
            "source_registry.json must match the reviewed mock IDs and citation metadata",
        )
    seen = set()
    for split in ("development", "acceptance", "regression", "compatibility"):
        for case in calibrationCases() if split == "development" else loadSplit(split):
            if case.id in seen or (split != "compatibility" and case.split != split):
                raise RagError(
                    "invalid_evaluation", f"{case.id}: duplicate ID or incorrect split"
                )
            seen.add(case.id)
            if (
                case.expected_record is not None and case.expected_record not in records
            ) or not knowledge.catalog.validContext(case.request()):
                raise RagError(
                    "invalid_evaluation",
                    f"{case.id}: unknown record or invalid topic/task context",
                )

    for path in (CASES, HOLDOUT, DIALOG_DEVELOPMENT, DIALOG_EVALUATION):
        for row in loadTurns(path):
            request = RagRequest(question=row["question"], **row["context"])
            if row["id"] in seen or not knowledge.catalog.validContext(request):
                raise RagError(
                    "invalid_evaluation",
                    f"{row['id']}: invalid caller context or duplicate ID",
                )
            seen.add(row["id"])
            for part in row["parts"]:
                if part["status"] == "answered":
                    expected = records.get(part["record"])
                    if expected is None or (
                        part.get("booking") and part["booking"] != expected.task
                    ):
                        raise RagError(
                            "invalid_evaluation",
                            f"{row['id']}: unknown record or booking purpose",
                        )
