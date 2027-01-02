"""Draft source generation stays outside the runtime corpus."""

import json

from td_rag.config import REPO_ROOT, Settings
from td_rag.ingestion.drafting import draftSources


def test_draft_sources_writes_inactive_records(tmp_path):
    output = tmp_path / "generated_procedures.json"

    message = draftSources(
        output,
        Settings().catalog_path,
        Settings().corpus_path,
    )

    drafts = json.loads(output.read_text())
    assert len(drafts) == 7
    assert all(record["review_status"] == "draft" for record in drafts)
    assert all(record["source_reference"].startswith("https://") for record in drafts)
    assert "inactive draft" in message

    active = json.loads((REPO_ROOT / "knowledge_base/mock/banking_tasks.json").read_text())
    assert len(active) == 7
