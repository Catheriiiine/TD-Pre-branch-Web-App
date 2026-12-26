# RAG catalogue and appointment contract — 2026-11-27

## Implemented scope

RAG now exposes a stable appointment-button payload and supports JSON-owned topics, tasks, aliases and content-file selection. The knowledge-base teammate owns source content. The application teammates own rendering, button clicks, booking availability and confirmation. No frontend or backend code was changed.

The 13 existing records and five evaluation files were preserved byte-for-byte. New draft templates contain placeholders and synthetic examples, not new banking facts. The active catalogue lists only the existing procedure and definition files. Some registered topic names have no content; these remain unsupported until reviewed records exist. This replaces fixed product-name refusals without treating a catalogue entry as factual evidence.

```mermaid
flowchart LR
    C[JSON catalogue and reviewed records] --> V[Validate references and record types]
    V --> R[RAG retrieval and response]
    R --> A[booking_suggestion with label and purpose]
    A --> B[Caller renders button]
    B --> F[Teammate booking feature]
```

## Public contract and authoring tools

- Existing `buildPipeline`, `RagRequest`, `RagResponse`, `booking_suggestion.type`, `purpose` and `source_ids` remain. The action adds `label: "Request appointment"`.
- Topic, task and purpose IDs are bounded string identifiers checked against the catalogue, replacing fixed Python enums. Existing IDs retain their values. Callers must handle newly registered task IDs.
- Unknown or inconsistent caller context returns clarification without an action. General appointment requests use the existing general-appointment record; explicit requests and branch procedure/channel guidance emit an action. Definitions, preparation-only requests and declined bookings do not.
- Actions are application-owned and survive template fallback. LLM output cannot replace action fields. Successful model prose is a separate result from a usable button payload.
- `validate-kb` performs offline authoring checks and aggregates record/file errors. `--allow-drafts` checks draft content without authorizing runtime use. `kb-schema --kind catalog|records` exports editor schemas from the validation models.
- The catalogue uses explicit relative JSON paths. URL paths, absolute paths, escapes, symlink escapes, duplicate resolved files and nested template paths are rejected. No directory scan loads content automatically.
- Topic/task names and aliases are catalogue data. Longer overlapping aliases take precedence; aliases remain hints rather than a prerequisite for semantic search. Follow-ups use the authored topic name so opaque IDs do not become search text.
- `coverage`/`exclusions` remain authoring metadata. Additional detail types such as rates, fees, limits, eligibility and timing still require RAG support. This milestone adds no general advice or fraud flow.

## Compatibility and migration

The index schema is now version 3 and retrieval contract is `catalogue-sections-v3`. The source identity includes normalized records and the catalogue. Catalogue changes therefore invalidate old index/calibration identity. Existing records, record IDs and current chunk IDs remain intact. An explicit index rebuild was completed locally, followed by development-only calibration.

The legacy `Settings(corpus_path=..., education_path=...)` overrides remain supported with the default catalogue. Custom catalogues use their own file list and reject mixed legacy overrides. New integrations should use `catalog_path` or `--catalog`. The pipeline loads the catalogue once at startup; it stores no conversation sessions.

Calibration kept the prior numeric values: **0.67** minimum cosine and **0.02** ambiguity margin. No threshold was lowered to fit acceptance labels.

- Corpus/catalogue identity: `f1d0be92214de881e47d5e4b3361e505bb4cd6b23c1ecede685155f99132d68c`.
- Development cases identity: `714f6a0804459dd47988efa55b0000072596bc92e13f1a4a668f12cc978205a4`.
- Embedding model identity: `BAAI/bge-small-en-v1.5@5c38ec7c405ec4b44b94cc5a9bb96e735b38267a`.

## Validation results

| Check | Result |
| --- | --- |
| Default offline suite | 130 passed; 5 explicit model checks skipped |
| Suite with prepared BGE | 133 passed; 2 Ollama checks skipped |
| New-topic BGE check | A synthetic topic/task added through JSON answered a definition and an opening follow-up, with the correct action purpose |
| Action contract tests | Explicit request, branch guidance, general purpose, follow-up, preparation, declined booking, invalid context and model fallback passed |
| Authoring checks | Draft examples validate only in authoring mode; published review dates, references, duplicate IDs, missing files and path boundaries tested |
| Schema export | Both committed schemas match the Pydantic exports |
| Ruff and root-config Pylint | Passed |

The BGE extension test uses isolated synthetic fixtures and the frozen current cutoffs to exercise the extension mechanism. It is not a calibration or quality assessment of a new production content release. Each real content release still needs development calibration and evaluation.

| Saved split | Correct status and source | Wrong/unsupported answers | Invalid source results |
| --- | --- | --- | --- |
| development | 56/56 | 0 / 0 | 0 |
| acceptance | 56/56 | 0 / 0 | 0 |
| regression | 21/21 | 0 / 0 | 0 |

These sets were already used in prior development. Their scores show regression compatibility, not independent held-out accuracy. Their labels were not changed in this milestone. No new live Ollama run was performed; provider failure and output-field isolation were tested with mocked HTTP responses. Historical general-appointment model-prose limits are not declared fixed.

## Checked response examples

| Question | Result | Appointment purpose |
| --- | --- | --- |
| What is TFSA? | answered | No action |
| Please book an appointment | answered | general_appointment |
| Could I schedule a meeting with someone at a branch? | answered | general_appointment |
| I would like to speak to someone at a branch. | answered | general_appointment |
| How do I open a TFSA? | answered | open_tfsa |
| What should I bring for a TFSA appointment? | answered | No action |

Both historical general-appointment questions now have verified template-mode action payloads. This does not claim that the booking feature is connected or that the optional model always produces valid prose.

## Reproduce and hand off

```bash
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag validate-kb
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag validate-kb --catalog knowledge_base/templates/catalog.json --allow-drafts
PYTHONPATH=rag/src rag/.venv/bin/python -m pytest rag/tests -q
PYTHONPATH=rag/src RAG_TEST_EMBEDDINGS=1 HF_HUB_OFFLINE=1 rag/.venv/bin/python -m pytest rag/tests -q
rag/.venv/bin/ruff check rag
rag/.venv/bin/ruff format --check rag
PYTHONPATH=rag/src PYLINTHOME=.cache/pylint rag/.venv/bin/pylint --rcfile=.pylintrc --reports=n --score=n rag/src/td_rag rag/tests
```

See [knowledge-base templates and commands](../knowledge_base/README.md#catalogue-and-authoring-tools), [appointment caller contract](../rag/README.md#catalogue-and-appointment-action-contract), and [exact changes](../RAG_CATALOG_CHANGELOG.md). Local raw results and the task-start snapshot are in ignored `.cache/rag/catalog/`. Dependencies, models and generated index snapshots remain local; no package installation or model download was needed.
