# Standalone RAG knowledge base

The catalogue selects seven fictional procedures and six public educational definitions. This university prototype cannot access accounts, verify banking policy or reserve appointments. The scripted frontend is separate.

## Catalogue and authoring tools

```mermaid
flowchart LR
    Catalog[catalog.json] --> Mock[Mock procedures]
    Catalog --> Education[Reviewed definitions]
    Mock --> Validate[validate-kb]
    Education --> Validate
    Registry[Mock source registry] --> Validate
    Tests[Evaluation labels] --> Validate
    Validate --> Index[Explicit index build]
    Rules[Safety messages] --> Safety[Before retrieval]
    Safety -->|Ordinary question| Search[Hybrid search]
    Index --> Search
    Safety -->|Sensitive or urgent| Stop[Decline and show safety message]
```

- `catalog.json` owns task IDs, topic IDs, aliases and paths to active content. Paths are relative to the catalogue. Aliases help retrieval and cannot support citations.
- `mock/banking_tasks.json` contains reviewed sample procedures. Use `task` for a catalogue ID. The migration mapped the former `intent` field to `task`. Keep stable document IDs, `mock` provenance, `mock://` citations and `sample_reviewed` status. Sample review covers the fictional scenario only.
- `education/concepts.json` contains authored definitions. Keep the public source title, URL, review date, version and `public_education` provenance. Definitions cannot contain procedure, routing or appointment data.
- `sources/source_registry.json` mirrors each mock document's ID, version, review date, title, provenance and source reference. Change the record and its registry entry together.
- `rules/security_guidance.json` supplies the reviewed messages for the application safety checks. These messages are separate from retrieval evidence. Restart the process after changing them.
- `drafts/` preserves the original scenarios, routing proposals, source metadata and public references for review. The old `loader_active` flag has no runtime effect. Neither this directory nor `templates/` can be selected by the active catalogue. Public references require owner, dates, approval evidence, visible citations and an explicit scope decision before customer-facing use.
- `templates/` contains draft authoring examples. `schemas/` contains editor schemas exported from the RAG models. Keep all generated files synchronized.

## Procedure scope

Use literal `scope.actions` phrases, optional `scope.excludes` phrases and a condition with explicit phrases and a clarification question when needed. Supply overview text, a channel reason, ordered steps and preparation items. The four allowed channels are `online`, `phone`, `atm` and `branch`. Alternatives must be unique and exclude the primary channel.

| Simulated task | Primary | Alternatives |
| --- | --- | --- |
| Open chequing | Online | Branch |
| Replace a physically damaged debit card | Online | Phone, branch |
| Open TFSA | Online | Phone, branch |
| Withdraw cash | ATM | Branch |
| Check balance | Online | Phone, ATM |
| Get sign-in help | Online | Phone |
| Request a branch meeting | Online | Phone, branch |

A branch alternative alone does not trigger a button. A supported explicit appointment request or a procedure recommending a branch as the primary channel can produce `booking_suggestion`. The caller owns the appointment feature. Loss and theft are outside routine replacement.

## Validation and evaluation

From the repository root, with the dependencies in `rag/.venv`, run

```bash
export PYTHONPATH=rag/src
rag/.venv/bin/python knowledge_base/validate.py
rag/.venv/bin/python -m td_rag validate-kb --catalog knowledge_base/templates/catalog.json --allow-drafts
rag/.venv/bin/python -m td_rag kb-schema --kind records > knowledge_base/schemas/records.schema.json
rag/.venv/bin/python -m td_rag kb-schema --kind catalog > knowledge_base/schemas/catalog.schema.json
```

The wrapper runs the same offline checks as `td_rag validate-kb`. The bundled catalogue also checks the source registry, safety messages, evaluation IDs and references. Draft validation never activates a record.

After changing the corpus or catalogue, run `index`, then `calibrate`, then `evaluate --split` for development, acceptance, regression and compatibility. Calibration reads development labels only. Preserve original acceptance data. Record any cases that inform a fix.

The compatibility split loads `evaluation/test_cases.jsonl` without changing the draft labels in `test_statuses.json`. Results show both `original_match` and the active contract check. For a sensitive disclosure or theft, RAG returns `unsupported` with the corresponding `refusal_reason` and `security_guidance`. It returns no routine procedure, citation or booking action. A generic refusal fails the security check.

See [RAG setup and checks](../rag/README.md) and [performance and compatibility results](../docs/rag-compatibility.md).
