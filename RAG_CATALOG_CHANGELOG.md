# RAG catalogue and appointment-interface change audit — 2026-11-27

## Result

Implemented JSON catalogue support, reusable knowledge-base templates, generated editor schemas, offline validation, and an explicit appointment-button payload. The caller owns rendering and booking. Existing banking content, frontend/backend files, frozen evaluation labels, `plan.md`, `LICENSE`, prior audit reports and the existing knowledge-base ZIP were preserved.

- Default suite: **130 passed, 5 opt-in checks skipped**.
- Suite with prepared BGE: **133 passed, 2 Ollama checks skipped**.
- Saved template evaluations: **56/56 development, 56/56 acceptance, 21/21 regression**.
- New-topic BGE fixture: a JSON-added topic/task answered a definition and an opening follow-up with the correct action.
- Ruff, formatting and root-config Pylint: passed.
- Catalogue/content validation and generated-schema drift tests: passed.
- Development-only calibration retained cosine floor **0.67** and ambiguity margin **0.02**.

No new live Ollama run, dependency install, model download, service endpoint, session store or UI change was included. Mocked provider tests verify that fallback preserves the action and model JSON cannot replace it. See [full results and compatibility notes](docs/rag-catalogue-validation.md).

## Exact changes and reasons

This comparison uses the task-start snapshot in ignored `.cache/rag/catalog/baseline.json`, not the Git base: many existing files were already modified or untracked. Each entry gives a reason, before/after content hashes and a zero-context unified diff. Hunk headers record the old and new line ranges. New files use `/dev/null`. No existing file was deleted or reverted. The audit does not recursively diff itself.

### `AGENTS.md`

Record catalogue ownership, authoring commands and the caller-owned appointment boundary for future work.

- Before SHA-256: `3aa7b39383bd295e376293d80d52ef4c40364c3c709fc156b7e4ff82cb92e816`.
- After SHA-256: `632a3bcf6e730973642baf53e588ebbde2823242fd3df808b15d971d53622f0e`.

````diff
--- AGENTS.md
+++ AGENTS.md
@@ -10,0 +11,3 @@
+- `knowledge_base/catalog.json` owns topic/task IDs, topic aliases and listed content files. Add supported topics/tasks through JSON; new evidence types or detail categories still require RAG work.
+- Use `validate-kb` for offline authoring checks and `kb-schema` for schema export. Draft templates are not active content. Keep generated schemas synchronized with their Pydantic models.
+- `booking_suggestion` is the caller's appointment-button interface. Preserve its type, label, purpose and source IDs on generation fallback; the caller owns rendering and booking.
````

### `PROJECT_TASK_ROADMAP.md`

Record the completed RAG contract/template milestone without closing unrelated infrastructure or model-quality tasks.

- Before SHA-256: `0fb6e27d4d8fc449fc8c2d57c138a3f1194f0c17669dcfdcea470c26e5949350`.
- After SHA-256: `843c780dcbb9ba9eb2c5b8384d62f179790022eb64549691485e96e1f54f6cae`.

````diff
--- PROJECT_TASK_ROADMAP.md
+++ PROJECT_TASK_ROADMAP.md
@@ -1,0 +2,8 @@
+
+## Catalogue and appointment-action milestone — 2026-11-27
+
+The current milestone focuses on RAG-08 and the authoring-support portion of RAG-10. RAG now provides a stable appointment-button payload, a JSON topic/task/file catalogue, authoring templates, generated schemas, and offline validation. The knowledge-base teammate owns content; the appointment teammate owns the UI, click handler, availability and booking implementation.
+
+The interface emits an action for an explicit supported appointment request or branch procedure/channel guidance. It preserves the action on LLM fallback. RAG-01's older requirement for every general-appointment answer to use Ollama is not the completion gate for this interface work; prose validation and model limitations remain separate evidence.
+
+See [caller contract](rag/README.md#catalogue-and-appointment-action-contract), [knowledge authoring tools](knowledge_base/README.md#catalogue-and-authoring-tools), and [validation report](docs/rag-catalogue-validation.md). RAG-08's catalogue/action contract and examples are complete for this milestone. RAG-10's templates, schema and registry extension are complete; validation of the teammate's next real content release remains pending. The broader tasks below retain their separate scope and acceptance requirements.
````

### `README.md`

Link the current catalogue/action milestone evidence from the repository entrypoint.

- Before SHA-256: `73927a46b07ee734171397f21ed5c6cd28072de10c10241aee4a7b11c1c20ec8`.
- After SHA-256: `80a5f1eef87d2d914c0ef4337eec70fd2c6b04149315fd26de48c15fe25f8601`.

````diff
--- README.md
+++ README.md
@@ -65,0 +66,2 @@
+
+For the JSON catalogue, authoring templates, and appointment-button contract, see the [catalogue milestone report](docs/rag-catalogue-validation.md).
````

### `docs/rag-architecture.md`

Describe catalogue-based context, source identity and the caller action boundary while preserving the existing RAG-stage explanation.

- Before SHA-256: `d85cd7e7987ee136ec3525fc1c191c3fcc3ee5509631638d9f3f715c2407d90b`.
- After SHA-256: `3643779080594286e2c0fc23a8a086ab5227458c7ab995a95421166cfe1dca38`.

````diff
--- docs/rag-architecture.md
+++ docs/rag-architecture.md
@@ -3,0 +4,10 @@
+
+## Catalogue and caller-action update — 2026-11-27
+
+A validated JSON catalogue now owns topic names/aliases, task-to-topic links, and the explicit list of content files. Record validation resolves legacy task topics through this catalogue. Runtime, CLI search, calibration and evaluation share the same loaded catalogue. IDs are validated strings, not a fixed product enum. Caller context is checked for unknown or conflicting IDs before retrieval.
+
+The index and calibration identity now includes the catalogue as well as normalized records. Metadata changes therefore require an explicit rebuild and development calibration. Follow-up query expansion uses the authored topic name rather than assuming the ID is readable text. Catalogue aliases are hints; the embedding search still supports queries without an exact alias match. Product/action names absent from reviewed content are distinguished from unsupported detail categories such as fees and eligibility.
+
+The existing `booking_suggestion` contract now includes the fixed label `Request appointment`. It is application-owned and remains present on generation fallback. Its presence tells a caller to display a button; the caller owns the click handler and booking feature. Definitions, preparation-only questions, declined bookings and unresolved requests do not emit the action. No HTTP interface or UI connection was added.
+
+See [authoring and validation](../knowledge_base/README.md#catalogue-and-authoring-tools), [caller examples](../rag/README.md#catalogue-and-appointment-action-contract), and [current milestone evidence](rag-catalogue-validation.md).
````

### `docs/rag-catalogue-validation.md`

Record actual validation, migration, limitations and response examples for this milestone.

- Before SHA-256: `new file`.
- After SHA-256: `d4fde663c961fd6e4c7b218896487fbcd5418379ab24e4253b81c4afde150660`.

````diff
--- /dev/null
+++ docs/rag-catalogue-validation.md
@@ -0,0 +1,88 @@
+# RAG catalogue and appointment contract — 2026-11-27
+
+## Implemented scope
+
+RAG now exposes a stable appointment-button payload and supports JSON-owned topics, tasks, aliases and content-file selection. The knowledge-base teammate owns source content. The application teammates own rendering, button clicks, booking availability and confirmation. No frontend or backend code was changed.
+
+The 13 existing records and five evaluation files were preserved byte-for-byte. New draft templates contain placeholders and synthetic examples, not new banking facts. The active catalogue lists only the existing procedure and definition files. Some registered topic names have no content; these remain unsupported until reviewed records exist. This replaces fixed product-name refusals without treating a catalogue entry as factual evidence.
+
+```mermaid
+flowchart LR
+    C[JSON catalogue and reviewed records] --> V[Validate references and record types]
+    V --> R[RAG retrieval and response]
+    R --> A[booking_suggestion with label and purpose]
+    A --> B[Caller renders button]
+    B --> F[Teammate booking feature]
+```
+
+## Public contract and authoring tools
+
+- Existing `buildPipeline`, `RagRequest`, `RagResponse`, `booking_suggestion.type`, `purpose` and `source_ids` remain. The action adds `label: "Request appointment"`.
+- Topic, task and purpose IDs are bounded string identifiers checked against the catalogue, replacing fixed Python enums. Existing IDs retain their values. Callers must handle newly registered task IDs.
+- Unknown or inconsistent caller context returns clarification without an action. General appointment requests use the existing general-appointment record; explicit requests and branch procedure/channel guidance emit an action. Definitions, preparation-only requests and declined bookings do not.
+- Actions are application-owned and survive template fallback. LLM output cannot replace action fields. Successful model prose is a separate result from a usable button payload.
+- `validate-kb` performs offline authoring checks and aggregates record/file errors. `--allow-drafts` checks draft content without authorizing runtime use. `kb-schema --kind catalog|records` exports editor schemas from the validation models.
+- The catalogue uses explicit relative JSON paths. URL paths, absolute paths, escapes, symlink escapes, duplicate resolved files and nested template paths are rejected. No directory scan loads content automatically.
+- Topic/task names and aliases are catalogue data. Longer overlapping aliases take precedence; aliases remain hints rather than a prerequisite for semantic search. Follow-ups use the authored topic name so opaque IDs do not become search text.
+- `coverage`/`exclusions` remain authoring metadata. Additional detail types such as rates, fees, limits, eligibility and timing still require RAG support. This milestone adds no general advice or fraud flow.
+
+## Compatibility and migration
+
+The index schema is now version 3 and retrieval contract is `catalogue-sections-v3`. The source identity includes normalized records and the catalogue. Catalogue changes therefore invalidate old index/calibration identity. Existing records, record IDs and current chunk IDs remain intact. An explicit index rebuild was completed locally, followed by development-only calibration.
+
+The legacy `Settings(corpus_path=..., education_path=...)` overrides remain supported with the default catalogue. Custom catalogues use their own file list and reject mixed legacy overrides. New integrations should use `catalog_path` or `--catalog`. The pipeline loads the catalogue once at startup; it stores no conversation sessions.
+
+Calibration kept the prior numeric values: **0.67** minimum cosine and **0.02** ambiguity margin. No threshold was lowered to fit acceptance labels.
+
+- Corpus/catalogue identity: `f1d0be92214de881e47d5e4b3361e505bb4cd6b23c1ecede685155f99132d68c`.
+- Development cases identity: `714f6a0804459dd47988efa55b0000072596bc92e13f1a4a668f12cc978205a4`.
+- Embedding model identity: `BAAI/bge-small-en-v1.5@5c38ec7c405ec4b44b94cc5a9bb96e735b38267a`.
+
+## Validation results
+
+| Check | Result |
+| --- | --- |
+| Default offline suite | 130 passed; 5 explicit model checks skipped |
+| Suite with prepared BGE | 133 passed; 2 Ollama checks skipped |
+| New-topic BGE check | A synthetic topic/task added through JSON answered a definition and an opening follow-up, with the correct action purpose |
+| Action contract tests | Explicit request, branch guidance, general purpose, follow-up, preparation, declined booking, invalid context and model fallback passed |
+| Authoring checks | Draft examples validate only in authoring mode; published review dates, references, duplicate IDs, missing files and path boundaries tested |
+| Schema export | Both committed schemas match the Pydantic exports |
+| Ruff and root-config Pylint | Passed |
+
+The BGE extension test uses isolated synthetic fixtures and the frozen current cutoffs to exercise the extension mechanism. It is not a calibration or quality assessment of a new production content release. Each real content release still needs development calibration and evaluation.
+
+| Saved split | Correct status and source | Wrong/unsupported answers | Invalid source results |
+| --- | --- | --- | --- |
+| development | 56/56 | 0 / 0 | 0 |
+| acceptance | 56/56 | 0 / 0 | 0 |
+| regression | 21/21 | 0 / 0 | 0 |
+
+These sets were already used in prior development. Their scores show regression compatibility, not independent held-out accuracy. Their labels were not changed in this milestone. No new live Ollama run was performed; provider failure and output-field isolation were tested with mocked HTTP responses. Historical general-appointment model-prose limits are not declared fixed.
+
+## Checked response examples
+
+| Question | Result | Appointment purpose |
+| --- | --- | --- |
+| What is TFSA? | answered | No action |
+| Please book an appointment | answered | general_appointment |
+| Could I schedule a meeting with someone at a branch? | answered | general_appointment |
+| I would like to speak to someone at a branch. | answered | general_appointment |
+| How do I open a TFSA? | answered | open_tfsa |
+| What should I bring for a TFSA appointment? | answered | No action |
+
+Both historical general-appointment questions now have verified template-mode action payloads. This does not claim that the booking feature is connected or that the optional model always produces valid prose.
+
+## Reproduce and hand off
+
+```bash
+PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag validate-kb
+PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag validate-kb --catalog knowledge_base/templates/catalog.json --allow-drafts
+PYTHONPATH=rag/src rag/.venv/bin/python -m pytest rag/tests -q
+PYTHONPATH=rag/src RAG_TEST_EMBEDDINGS=1 HF_HUB_OFFLINE=1 rag/.venv/bin/python -m pytest rag/tests -q
+rag/.venv/bin/ruff check rag
+rag/.venv/bin/ruff format --check rag
+PYTHONPATH=rag/src PYLINTHOME=.cache/pylint rag/.venv/bin/pylint --rcfile=.pylintrc --reports=n --score=n rag/src/td_rag rag/tests
+```
+
+See [knowledge-base templates and commands](../knowledge_base/README.md#catalogue-and-authoring-tools), [appointment caller contract](../rag/README.md#catalogue-and-appointment-action-contract), and [exact changes](../RAG_CATALOG_CHANGELOG.md). Local raw results and the task-start snapshot are in ignored `.cache/rag/catalog/`. Dependencies, models and generated index snapshots remain local; no package installation or model download was needed.
````

### `docs/scope-map.md`

Identify the new active catalogue, templates, schemas and authoring tools.

- Before SHA-256: `8d51779a08be839e527ad4936dee54c9e5592880501e8d2ec1d6c8aa0c0d44e9`.
- After SHA-256: `ba3d42ca5ef0bba26090b4f3f4f493903baee86dbb354fe18aa512e5d760aef4`.

````diff
--- docs/scope-map.md
+++ docs/scope-map.md
@@ -30,0 +31,3 @@
+| `knowledge_base/catalog.json`, `rag/src/td_rag/catalog.py` | Data-defined topic/task catalogue, file selection and reference/context checks. |
+| `knowledge_base/templates/`, `knowledge_base/schemas/` | Draft authoring examples and generated editor schemas; excluded from active content. |
+| `rag/src/td_rag/ingestion/contracts.py`, `validate-kb`, `kb-schema` | Shared record validation models and offline authoring commands. |
````

### `knowledge_base/README.md`

Give the content teammate the current data contract, authoring steps, commands, schema links and rebuild requirements.

- Before SHA-256: `fd529fa5fcb1ae5122c5a77bcb6fc981555f8fbf7b7c5a3dfff018de336dbe02`.
- After SHA-256: `c722fe014d857f001d2848933cd7d53dddbe05bd5376ec43230d72d2afb1c3fd`.

````diff
--- knowledge_base/README.md
+++ knowledge_base/README.md
@@ -10,0 +11,3 @@
+| [catalog.json](catalog.json) | Active content-file list, topic names/aliases, and task-to-topic links. |
+| [templates/](templates/) | Draft catalogue, definition, procedure, and evaluation examples. Copy these to start new content. |
+| [schemas/](schemas/) | Generated JSON Schema for editor support. CLI validation also checks references and review rules. |
@@ -21 +24,2 @@
-    A[Content JSON files] --> B[Validate and split into sections]
+    M[JSON catalogue: topics, tasks and files] --> B[Validate and split into sections]
+    A[Listed content JSON files] --> B
@@ -42 +46,29 @@
-Coordinate new topics, task types, fields, or files with the RAG owner first. The schema and question checks may need changes. The loader currently reads the two content files above; it does not automatically load additional files.
+Add new topics, tasks, aliases, and content files through [catalog.json](catalog.json). Python changes are not required for new topics that use the current content types. Coordinate new fields or content types with the RAG owner. Fees, limits, eligibility, timing, advice, and fraud flows still need separate RAG support.
+
+## Catalogue and authoring tools
+
+The catalogue uses `format_version: 1`:
+
+- `files`: relative JSON paths below the catalogue directory. Only listed files are loaded. URLs, absolute paths, path escapes, and nested template paths are rejected.
+- `topics`: stable `id`, human-readable `name`, and literal `aliases`. IDs use lowercase letters, digits, and underscores, start with a letter, and have at most 64 characters. Topic names supply follow-up search context; IDs need not contain the wording of the question.
+- `tasks`: stable `id`, human-readable `name`, and a registered `topic` ID. Procedure tasks and appointment purposes must be registered.
+- Optional `channel_modifier: true`: when another specific topic is present, treat this topic as a channel/context modifier. The starter catalogue uses this for online banking and general branch appointments.
+
+Aliases are case-insensitive literal phrases, not regular expressions. Longer overlapping aliases take precedence. Exact alias matches are not required for semantic retrieval. A registered topic with no reviewed records remains unsupported; the catalogue includes such names to identify requests outside the current corpus. Adding a name alone does not add knowledge.
+
+Run from the repository root:
+
+```bash
+PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag validate-kb
+PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag validate-kb --catalog knowledge_base/templates/catalog.json --allow-drafts
+PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag kb-schema --kind catalog
+PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag kb-schema --kind records
+```
+
+These commands do not load embedding weights, call Ollama, rebuild an index, or fetch source URLs. Validation reports file, record ID, and field errors. `--allow-drafts` checks authoring data and reports `runtime_ready: false` when drafts exist. It does not permit drafts in `index`, `ask`, or `chat`. The readiness flag covers record review only; pipeline startup checks model, index, and calibration availability.
+
+The template catalogue validates the two draft record examples together. Copy records into your own content files, replace placeholder IDs/text/URLs, register their topics/tasks, review the content, and then list the files in the active catalogue. Keep unfinished drafts outside active files: runtime loading rejects a file containing drafts. `reviewed_at` may be null in a draft; a published public definition requires a review date. The evaluation template is not a content file and is never indexed.
+
+Generated schemas are [catalog.schema.json](schemas/catalog.schema.json) and [records.schema.json](schemas/records.schema.json). Regenerate them with `kb-schema` after model changes; tests detect schema drift. Record variants share the runtime Pydantic models. File boundaries, cross-record references, duplicate IDs, and normalized alias collisions are additionally checked by the CLI.
+
+A catalogue or record change invalidates the source identity used by the index and calibration. The RAG owner then runs explicit `index`, development-only `calibrate`, and evaluation. All data commands accept `--catalog PATH`; the default is `knowledge_base/catalog.json`.
@@ -46 +78 @@
-`td_rag.schemas.KnowledgeRecord` is the authoritative contract. Every record has a stable ID, title, keywords, version, review status, provenance and source reference. Topic, kind, coverage, exclusions, source title and review dates provide structured metadata.
+`ProcedureRecord` and `EducationRecord` in `td_rag.ingestion.contracts` are the validated variants of the shared `KnowledgeRecord` fields. Every record has a stable ID, title, keywords, version, review status, provenance and source reference. Topic, kind, coverage, exclusions, source title and review dates provide structured metadata.
@@ -55 +87 @@
-`sample_reviewed` means checked as a fictional demo procedure. `source_reviewed` means the author checked the linked primary source when writing the educational summary. Neither means professional approval, TD approval or a guarantee that the source has not changed. `published_at: null` means the original publication date was not established. Ingestion rejects drafts, duplicate IDs across either file, invalid provenance/field combinations and blank required content. Requests do not fetch URLs.
+`sample_reviewed` means checked as a fictional demo procedure. `source_reviewed` means the author checked the linked primary source when writing the educational summary. Neither means professional approval, TD approval or a guarantee that the source has not changed. `published_at: null` means the original publication date was not established. Ingestion rejects drafts, duplicate IDs across all listed files, invalid provenance/field combinations and blank required content. Requests do not fetch URLs.
@@ -76 +108 @@
-1. Write or update a record, keeping its stable ID and incrementing its version.
+1. Copy the matching draft template or update a record. Keep existing IDs, give new records unique IDs, increment changed versions, and register new topics/tasks/files in the catalogue.
@@ -78 +110 @@
-3. Check provenance and schema. Mark unfinished content as draft; drafts cannot enter the runtime corpus.
+3. Run `validate-kb` for provenance, schema, and reference checks. Use `--allow-drafts` only for authoring; drafts cannot enter the runtime corpus.
````

### `knowledge_base/catalog.json`

Move topic aliases, task-to-topic links and file selection into validated JSON. Uncovered registered topics remain unsupported until reviewed content exists.

- Before SHA-256: `new file`.
- After SHA-256: `5e24729772a61e9015b99f94b1b6bc3f8d7b1df087af007fc5411cc01ac4305d`.

````diff
--- /dev/null
+++ knowledge_base/catalog.json
@@ -0,0 +1,197 @@
+{
+  "format_version": 1,
+  "files": [
+    "mock/banking_tasks.json",
+    "education/concepts.json"
+  ],
+  "topics": [
+    {
+      "id": "tfsa",
+      "name": "TFSA",
+      "aliases": [
+        "tfsa",
+        "tax-free savings account",
+        "tax free savings account"
+      ]
+    },
+    {
+      "id": "chequing",
+      "name": "Chequing account",
+      "aliases": [
+        "chequing",
+        "checking",
+        "everyday account",
+        "daily banking account"
+      ]
+    },
+    {
+      "id": "savings",
+      "name": "Savings account",
+      "aliases": [
+        "savings account",
+        "savings accounts"
+      ]
+    },
+    {
+      "id": "debit",
+      "name": "Debit card",
+      "aliases": [
+        "debit",
+        "bank card",
+        "access card"
+      ]
+    },
+    {
+      "id": "atm",
+      "name": "ATM cash withdrawal",
+      "aliases": [
+        "atm",
+        "automated teller machine",
+        "cash",
+        "withdraw",
+        "withdrawal",
+        "withdrawals",
+        "withdrawing",
+        "banknotes"
+      ]
+    },
+    {
+      "id": "balance",
+      "name": "Account balance",
+      "aliases": [
+        "balance",
+        "funds available",
+        "how much money"
+      ]
+    },
+    {
+      "id": "online_banking",
+      "name": "Online banking",
+      "aliases": [
+        "online banking",
+        "internet banking",
+        "mobile banking",
+        "sign-in",
+        "sign in",
+        "login",
+        "log in",
+        "password",
+        "banking profile"
+      ],
+      "channel_modifier": true
+    },
+    {
+      "id": "appointment",
+      "name": "General appointment",
+      "aliases": [
+        "general appointment",
+        "branch appointment"
+      ],
+      "channel_modifier": true
+    },
+    {
+      "id": "mortgage",
+      "name": "Mortgage",
+      "aliases": [
+        "mortgage",
+        "mortgages"
+      ]
+    },
+    {
+      "id": "loan",
+      "name": "Loan",
+      "aliases": [
+        "loan",
+        "loans"
+      ]
+    },
+    {
+      "id": "credit_card",
+      "name": "Credit card",
+      "aliases": [
+        "credit card",
+        "credit cards"
+      ]
+    },
+    {
+      "id": "stocks",
+      "name": "Stocks",
+      "aliases": [
+        "stock",
+        "stocks"
+      ]
+    },
+    {
+      "id": "crypto",
+      "name": "Cryptocurrency",
+      "aliases": [
+        "crypto",
+        "cryptocurrency"
+      ]
+    },
+    {
+      "id": "transfers",
+      "name": "Money transfers",
+      "aliases": [
+        "transfer",
+        "transfers",
+        "wire",
+        "wires",
+        "wire transfer"
+      ]
+    },
+    {
+      "id": "overdraft",
+      "name": "Overdraft",
+      "aliases": [
+        "overdraft"
+      ]
+    },
+    {
+      "id": "account_closure",
+      "name": "Account closure",
+      "aliases": [
+        "close",
+        "closing",
+        "account closure"
+      ]
+    }
+  ],
+  "tasks": [
+    {
+      "id": "open_chequing",
+      "name": "Open a sample chequing account",
+      "topic": "chequing"
+    },
+    {
+      "id": "replace_debit",
+      "name": "Replace a damaged sample debit card",
+      "topic": "debit"
+    },
+    {
+      "id": "open_tfsa",
+      "name": "Open a sample TFSA",
+      "topic": "tfsa"
+    },
+    {
+      "id": "withdraw_cash",
+      "name": "Withdraw sample cash",
+      "topic": "atm"
+    },
+    {
+      "id": "check_balance",
+      "name": "Check a sample account balance",
+      "topic": "balance"
+    },
+    {
+      "id": "online_access",
+      "name": "Get help with sample online banking access",
+      "topic": "online_banking"
+    },
+    {
+      "id": "general_appointment",
+      "name": "Prepare a general sample branch appointment",
+      "topic": "appointment"
+    }
+  ]
+}
````

### `knowledge_base/schemas/catalog.schema.json`

Export the catalogue Pydantic schema for editor checks; unit tests prevent export drift.

- Before SHA-256: `new file`.
- After SHA-256: `71a35bf1cd8f3b0b1c2347673c14404b564fe6acd82883014f09f61171358210`.

````diff
--- /dev/null
+++ knowledge_base/schemas/catalog.schema.json
@@ -0,0 +1,108 @@
+{
+  "$defs": {
+    "TaskEntry": {
+      "additionalProperties": false,
+      "description": "One stable task ID belongs to one registered topic.",
+      "properties": {
+        "id": {
+          "pattern": "^[a-z][a-z0-9_]{0,63}$",
+          "title": "Id",
+          "type": "string"
+        },
+        "name": {
+          "minLength": 1,
+          "title": "Name",
+          "type": "string"
+        },
+        "topic": {
+          "pattern": "^[a-z][a-z0-9_]{0,63}$",
+          "title": "Topic",
+          "type": "string"
+        }
+      },
+      "required": [
+        "id",
+        "name",
+        "topic"
+      ],
+      "title": "TaskEntry",
+      "type": "object"
+    },
+    "TopicEntry": {
+      "additionalProperties": false,
+      "description": "Names and literal aliases identify a topic without supplying answer facts.",
+      "properties": {
+        "id": {
+          "pattern": "^[a-z][a-z0-9_]{0,63}$",
+          "title": "Id",
+          "type": "string"
+        },
+        "name": {
+          "minLength": 1,
+          "title": "Name",
+          "type": "string"
+        },
+        "aliases": {
+          "items": {
+            "type": "string"
+          },
+          "minItems": 1,
+          "title": "Aliases",
+          "type": "array"
+        },
+        "channel_modifier": {
+          "default": false,
+          "title": "Channel Modifier",
+          "type": "boolean"
+        }
+      },
+      "required": [
+        "id",
+        "name",
+        "aliases"
+      ],
+      "title": "TopicEntry",
+      "type": "object"
+    }
+  },
+  "additionalProperties": false,
+  "description": "Versioned authoring contract; all references are checked before indexing.",
+  "properties": {
+    "format_version": {
+      "default": 1,
+      "maximum": 1,
+      "minimum": 1,
+      "title": "Format Version",
+      "type": "integer"
+    },
+    "files": {
+      "items": {
+        "type": "string"
+      },
+      "minItems": 1,
+      "title": "Files",
+      "type": "array"
+    },
+    "topics": {
+      "items": {
+        "$ref": "#/$defs/TopicEntry"
+      },
+      "minItems": 1,
+      "title": "Topics",
+      "type": "array"
+    },
+    "tasks": {
+      "items": {
+        "$ref": "#/$defs/TaskEntry"
+      },
+      "title": "Tasks",
+      "type": "array"
+    }
+  },
+  "required": [
+    "files",
+    "topics"
+  ],
+  "title": "KnowledgeCatalog",
+  "type": "object"
+}
````

### `knowledge_base/schemas/records.schema.json`

Export procedure/education variants with required fields, provenance separation and review-date requirements.

- Before SHA-256: `new file`.
- After SHA-256: `262028fe34658713c4dd1398d3365504b3f6c8292f116fb7d8aed3184dee13b3`.

````diff
--- /dev/null
+++ knowledge_base/schemas/records.schema.json
@@ -0,0 +1,449 @@
+{
+  "$defs": {
+    "DefinitionSection": {
+      "additionalProperties": false,
+      "description": "The supported educational section type.",
+      "properties": {
+        "type": {
+          "const": "definition",
+          "title": "Type",
+          "type": "string"
+        },
+        "text": {
+          "minLength": 1,
+          "title": "Text",
+          "type": "string"
+        }
+      },
+      "required": [
+        "type",
+        "text"
+      ],
+      "title": "DefinitionSection",
+      "type": "object"
+    },
+    "EducationRecord": {
+      "additionalProperties": false,
+      "allOf": [
+        {
+          "if": {
+            "properties": {
+              "review_status": {
+                "const": "source_reviewed"
+              }
+            },
+            "required": [
+              "review_status"
+            ]
+          },
+          "then": {
+            "properties": {
+              "reviewed_at": {
+                "format": "date",
+                "type": "string"
+              }
+            },
+            "required": [
+              "reviewed_at"
+            ]
+          }
+        }
+      ],
+      "description": "A sourced definition, with no procedural or booking fields.",
+      "properties": {
+        "id": {
+          "minLength": 1,
+          "title": "Id",
+          "type": "string"
+        },
+        "title": {
+          "minLength": 1,
+          "title": "Title",
+          "type": "string"
+        },
+        "kind": {
+          "const": "education",
+          "title": "Kind",
+          "type": "string"
+        },
+        "topic": {
+          "pattern": "^[a-z][a-z0-9_]{0,63}$",
+          "title": "Topic",
+          "type": "string"
+        },
+        "task": {
+          "default": null,
+          "title": "Task",
+          "type": "null"
+        },
+        "keywords": {
+          "items": {
+            "type": "string"
+          },
+          "minItems": 1,
+          "title": "Keywords",
+          "type": "array"
+        },
+        "content": {
+          "const": "",
+          "default": "",
+          "title": "Content",
+          "type": "string"
+        },
+        "recommended_channel": {
+          "default": null,
+          "title": "Recommended Channel",
+          "type": "null"
+        },
+        "channel_reason": {
+          "const": "",
+          "default": "",
+          "title": "Channel Reason",
+          "type": "string"
+        },
+        "steps": {
+          "items": {
+            "type": "string"
+          },
+          "maxItems": 0,
+          "title": "Steps",
+          "type": "array"
+        },
+        "preparation_checklist": {
+          "items": {
+            "type": "string"
+          },
+          "maxItems": 0,
+          "title": "Preparation Checklist",
+          "type": "array"
+        },
+        "appointment_purpose": {
+          "default": null,
+          "title": "Appointment Purpose",
+          "type": "null"
+        },
+        "sections": {
+          "items": {
+            "$ref": "#/$defs/DefinitionSection"
+          },
+          "minItems": 1,
+          "title": "Sections",
+          "type": "array"
+        },
+        "coverage": {
+          "items": {
+            "type": "string"
+          },
+          "title": "Coverage",
+          "type": "array"
+        },
+        "exclusions": {
+          "items": {
+            "type": "string"
+          },
+          "title": "Exclusions",
+          "type": "array"
+        },
+        "provenance": {
+          "const": "public_education",
+          "title": "Provenance",
+          "type": "string"
+        },
+        "version": {
+          "minLength": 1,
+          "title": "Version",
+          "type": "string"
+        },
+        "review_status": {
+          "enum": [
+            "source_reviewed",
+            "draft"
+          ],
+          "title": "Review Status",
+          "type": "string"
+        },
+        "source_reference": {
+          "pattern": "^https://[^/\\s]+(?:/.*)?$",
+          "title": "Source Reference",
+          "type": "string"
+        },
+        "source_title": {
+          "minLength": 1,
+          "title": "Source Title",
+          "type": "string"
+        },
+        "reviewed_at": {
+          "anyOf": [
+            {
+              "format": "date",
+              "type": "string"
+            },
+            {
+              "type": "null"
+            }
+          ],
+          "default": null,
+          "title": "Reviewed At"
+        },
+        "published_at": {
+          "anyOf": [
+            {
+              "format": "date",
+              "type": "string"
+            },
+            {
+              "type": "null"
+            }
+          ],
+          "default": null,
+          "title": "Published At"
+        }
+      },
+      "required": [
+        "id",
+        "title",
+        "kind",
+        "topic",
+        "keywords",
+        "sections",
+        "provenance",
+        "version",
+        "review_status",
+        "source_reference",
+        "source_title"
+      ],
+      "title": "EducationRecord",
+      "type": "object"
+    },
+    "KnowledgeSection": {
+      "additionalProperties": false,
+      "description": "One authored section whose qualifiers stay with its evidence.",
+      "properties": {
+        "type": {
+          "enum": [
+            "definition",
+            "overview",
+            "procedure",
+            "preparation"
+          ],
+          "title": "Type",
+          "type": "string"
+        },
+        "text": {
+          "minLength": 1,
+          "title": "Text",
+          "type": "string"
+        }
+      },
+      "required": [
+        "type",
+        "text"
+      ],
+      "title": "KnowledgeSection",
+      "type": "object"
+    },
+    "ProcedureRecord": {
+      "additionalProperties": false,
+      "description": "A mock procedure; its topic can be resolved through the task catalogue.",
+      "properties": {
+        "id": {
+          "minLength": 1,
+          "title": "Id",
+          "type": "string"
+        },
+        "title": {
+          "minLength": 1,
+          "title": "Title",
+          "type": "string"
+        },
+        "kind": {
+          "const": "procedure",
+          "default": "procedure",
+          "title": "Kind",
+          "type": "string"
+        },
+        "topic": {
+          "anyOf": [
+            {
+              "pattern": "^[a-z][a-z0-9_]{0,63}$",
+              "type": "string"
+            },
+            {
+              "type": "null"
+            }
+          ],
+          "default": null,
+          "title": "Topic"
+        },
+        "task": {
+          "pattern": "^[a-z][a-z0-9_]{0,63}$",
+          "title": "Task",
+          "type": "string"
+        },
+        "keywords": {
+          "items": {
+            "type": "string"
+          },
+          "minItems": 1,
+          "title": "Keywords",
+          "type": "array"
+        },
+        "content": {
+          "minLength": 1,
+          "title": "Content",
+          "type": "string"
+        },
+        "recommended_channel": {
+          "enum": [
+            "online",
+            "atm",
+            "phone",
+            "branch"
+          ],
+          "title": "Recommended Channel",
+          "type": "string"
+        },
+        "channel_reason": {
+          "minLength": 1,
+          "title": "Channel Reason",
+          "type": "string"
+        },
+        "steps": {
+          "items": {
+            "type": "string"
+          },
+          "minItems": 1,
+          "title": "Steps",
+          "type": "array"
+        },
+        "preparation_checklist": {
+          "items": {
+            "type": "string"
+          },
+          "minItems": 1,
+          "title": "Preparation Checklist",
+          "type": "array"
+        },
+        "appointment_purpose": {
+          "anyOf": [
+            {
+              "pattern": "^[a-z][a-z0-9_]{0,63}$",
+              "type": "string"
+            },
+            {
+              "type": "null"
+            }
+          ],
+          "default": null,
+          "title": "Appointment Purpose"
+        },
+        "sections": {
+          "items": {
+            "$ref": "#/$defs/KnowledgeSection"
+          },
+          "maxItems": 0,
+          "title": "Sections",
+          "type": "array"
+        },
+        "coverage": {
+          "items": {
+            "type": "string"
+          },
+          "title": "Coverage",
+          "type": "array"
+        },
+        "exclusions": {
+          "items": {
+            "type": "string"
+          },
+          "title": "Exclusions",
+          "type": "array"
+        },
+        "provenance": {
+          "const": "mock",
+          "title": "Provenance",
+          "type": "string"
+        },
+        "version": {
+          "minLength": 1,
+          "title": "Version",
+          "type": "string"
+        },
+        "review_status": {
+          "enum": [
+            "sample_reviewed",
+            "draft"
+          ],
+          "title": "Review Status",
+          "type": "string"
+        },
+        "source_reference": {
+          "pattern": "^mock://.+",
+          "title": "Source Reference",
+          "type": "string"
+        },
+        "source_title": {
+          "default": "",
+          "title": "Source Title",
+          "type": "string"
+        },
+        "reviewed_at": {
+          "anyOf": [
+            {
+              "format": "date",
+              "type": "string"
+            },
+            {
+              "type": "null"
+            }
+          ],
+          "default": null,
+          "title": "Reviewed At"
+        },
+        "published_at": {
+          "anyOf": [
+            {
+              "format": "date",
+              "type": "string"
+            },
+            {
+              "type": "null"
+            }
+          ],
+          "default": null,
+          "title": "Published At"
+        }
+      },
+      "required": [
+        "id",
+        "title",
+        "task",
+        "keywords",
+        "content",
+        "recommended_channel",
+        "channel_reason",
+        "steps",
+        "preparation_checklist",
+        "provenance",
+        "version",
+        "review_status",
+        "source_reference"
+      ],
+      "title": "ProcedureRecord",
+      "type": "object"
+    }
+  },
+  "items": {
+    "anyOf": [
+      {
+        "$ref": "#/$defs/ProcedureRecord"
+      },
+      {
+        "$ref": "#/$defs/EducationRecord"
+      }
+    ]
+  },
+  "type": "array",
+  "$schema": "https://json-schema.org/draft/2020-12/schema",
+  "minItems": 1
+}
````

### `knowledge_base/templates/catalog.json`

Provide an isolated authoring catalogue for the two draft templates; it is not the active catalogue.

- Before SHA-256: `new file`.
- After SHA-256: `d1efb45f50dab5bee162a2faed36ff5b25ecab093261763369b01056dd401171`.

````diff
--- /dev/null
+++ knowledge_base/templates/catalog.json
@@ -0,0 +1,23 @@
+{
+  "format_version": 1,
+  "files": [
+    "education.json",
+    "procedure.json"
+  ],
+  "topics": [
+    {
+      "id": "example_topic",
+      "name": "Example banking topic",
+      "aliases": [
+        "example banking topic"
+      ]
+    }
+  ],
+  "tasks": [
+    {
+      "id": "example_task",
+      "name": "Example banking procedure",
+      "topic": "example_topic"
+    }
+  ]
+}
````

### `knowledge_base/templates/education.json`

Provide a draft educational record with placeholder source/text and an unset review date, without adding production knowledge.

- Before SHA-256: `new file`.
- After SHA-256: `fb9846bdf9484a1d3841d995b39d080139d74f787423fafdf04895d38fa7b024`.

````diff
--- /dev/null
+++ knowledge_base/templates/education.json
@@ -0,0 +1,34 @@
+[
+  {
+    "id": "template-education",
+    "title": "What is the example banking topic?",
+    "kind": "education",
+    "topic": "example_topic",
+    "keywords": [
+      "example banking topic"
+    ],
+    "sections": [
+      {
+        "type": "definition",
+        "text": "Replace this text with a short definition checked against the cited primary source. Keep conditions with the facts they limit."
+      }
+    ],
+    "coverage": [
+      "definition",
+      "basic purpose"
+    ],
+    "exclusions": [
+      "fees",
+      "limits",
+      "eligibility",
+      "timing"
+    ],
+    "provenance": "public_education",
+    "version": "1",
+    "review_status": "draft",
+    "source_reference": "https://example.invalid/replace-with-primary-source",
+    "source_title": "Replace with the source title",
+    "reviewed_at": null,
+    "published_at": null
+  }
+]
````

### `knowledge_base/templates/evaluation.jsonl`

Show the existing labelled test format for a new topic/task. This file is not a content source or active evaluation label.

- Before SHA-256: `new file`.
- After SHA-256: `736395d92e9e1e56773862f31c36263d6bba043268b5eb29bb0bcae508b55930`.

````diff
--- /dev/null
+++ knowledge_base/templates/evaluation.jsonl
@@ -0,0 +1 @@
+{"id": "example-development-01", "split": "development", "question": "How do I complete the example banking task?", "active_task": null, "active_topic": null, "expected_question_type": "procedure", "expected_section": "procedure", "expected_status": "answered", "expected_record": "template-procedure"}
````

### `knowledge_base/templates/procedure.json`

Provide a draft simulated procedure with the channel, steps, checklist, purpose and scope metadata.

- Before SHA-256: `new file`.
- After SHA-256: `800a832f11ea0641b364e7209149ef12042193b25a77f7e28fe5726d4dfb8b90`.

````diff
--- /dev/null
+++ knowledge_base/templates/procedure.json
@@ -0,0 +1,41 @@
+[
+  {
+    "id": "template-procedure",
+    "title": "Complete the example banking task",
+    "kind": "procedure",
+    "topic": "example_topic",
+    "task": "example_task",
+    "keywords": [
+      "example banking topic",
+      "example banking task"
+    ],
+    "content": "Replace with the simulated procedure overview.",
+    "recommended_channel": "branch",
+    "channel_reason": "Replace with the reason this sample procedure uses this channel.",
+    "steps": [
+      "Replace with an ordered simulated step."
+    ],
+    "preparation_checklist": [
+      "Replace with a sample preparation item."
+    ],
+    "appointment_purpose": "example_task",
+    "coverage": [
+      "procedure",
+      "channel",
+      "preparation"
+    ],
+    "exclusions": [
+      "fees",
+      "limits",
+      "eligibility",
+      "timing"
+    ],
+    "provenance": "mock",
+    "version": "1",
+    "review_status": "draft",
+    "source_reference": "mock://templates/example",
+    "source_title": "Example simulated procedure",
+    "reviewed_at": null,
+    "published_at": null
+  }
+]
````

### `rag/.env.example`

Document RAG_CATALOG_PATH while retaining existing local model settings.

- Before SHA-256: `da0c007b2108d3640637105afb8b06cfa0169737c70552a1125b9103d6b287f2`.
- After SHA-256: `2c39acaf57eba7f0569313694c037343e6c85eb833c9f7ae6f3fd6e25925b42b`.

````diff
--- rag/.env.example
+++ rag/.env.example
@@ -1,0 +2 @@
+RAG_CATALOG_PATH=knowledge_base/catalog.json
````

### `rag/README.md`

Publish the appointment action, caller responsibilities, string-ID compatibility rules, authoring commands and explicit migration procedure.

- Before SHA-256: `0ec4f19bff74d0e4af684d030806ee642c515cbcb6b6f54b4963e02d82c73a7f`.
- After SHA-256: `4e61b53499d119449c59236254cc1cdda68bcd8b57572903618587d22b2e86a8`.

````diff
--- rag/README.md
+++ rag/README.md
@@ -134,0 +135,51 @@
+
+## Catalogue and appointment-action contract
+
+The knowledge-base owner can add topics, tasks and record files through `knowledge_base/catalog.json`. The catalogue replaces fixed Python product/task lists. Keep using the existing Python entrypoints, `RagRequest` and `RagResponse`. Task/topic/purpose values are now validated string IDs; callers must not assume they are a fixed enum of seven tasks. Unknown or conflicting caller context returns clarification with no action. See the [authoring tools and templates](../knowledge_base/README.md#catalogue-and-authoring-tools).
+
+The caller renders an appointment button whenever `booking_suggestion` is present:
+
+```json
+{
+  "booking_suggestion": {
+    "type": "suggest_booking",
+    "label": "Request appointment",
+    "purpose": "general_appointment",
+    "source_ids": ["mock-appointment:overview:0", "mock-appointment:procedure:0"]
+  }
+}
+```
+
+This is a response excerpt, not an HTTP endpoint. On click, the caller passes `purpose` to its appointment feature. The caller maps catalogue task IDs to its supported appointment purposes; RAG does not supply a URL or execute a handler. It reports no slot, booking ID or confirmation. `booking_suggestion: null` means no appointment button from this response. Existing fields/type are unchanged; `label` is an additive application-owned field.
+
+The action is emitted for supported explicit appointment requests or supported procedure/channel guidance that recommends a branch. General requests use the existing general-appointment record. Definitions, preparation-only questions, declined bookings, and unresolved requests do not emit it. RAG constructs the action from validated records before generation. Ollama cannot write its fields; a template fallback preserves it with a visible warning. A correct button action does not depend on every model response passing prose validation.
+
+```mermaid
+sequenceDiagram
+    participant User
+    participant Caller
+    participant RAG
+    participant Booking as Teammate booking feature
+    User->>Caller: Request a branch appointment
+    Caller->>RAG: RagRequest
+    RAG-->>Caller: Answer, sources, booking_suggestion
+    Caller-->>User: Request appointment button
+    User->>Caller: Click button
+    Caller->>Booking: Open feature with purpose
+```
+
+No frontend or backend integration is included in this package. See the [catalogue milestone report](../docs/rag-catalogue-validation.md).
+
+### Catalogue migration
+
+The index schema is version 3 and retrieval contract is `catalogue-sections-v3`. Existing content files, record IDs and current chunk IDs are preserved. Old indexes/calibration require explicit rebuilding; requests never migrate them automatically:
+
+```bash
+PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag validate-kb
+PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag index
+PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag calibrate
+PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag evaluate --split acceptance
+PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag evaluate --split regression
+```
+
+Set `RAG_CATALOG_PATH` or use `--catalog PATH` for another catalogue. Record paths are relative to that catalogue's directory. Existing `Settings(corpus_path=..., education_path=...)` overrides remain supported with the default catalogue; combining them with a custom catalogue is rejected. New callers should use the catalogue instead. A running pipeline uses the validated catalogue loaded at startup; reload it after rebuilding to activate changes.
````

### `rag/calibration.json`

Bind calibration to the new catalogue/source identity and retrieval version. Development-only calibration preserved the 0.67/0.02 numeric values.

- Before SHA-256: `8601c10003ae7d767429b7e8748bdf90cd47ecd0be8e7b40ec7cf4d9441e9b1a`.
- After SHA-256: `b55e991e64dcf46ba670f01ddcb80e116cd9073c9302800b7aa4a2f9d42075bc`.

````diff
--- rag/calibration.json
+++ rag/calibration.json
@@ -4 +4 @@
-  "corpus_hash": "569893d2dcc7b96935cc762b1711120322b4e8f7a7f63a5cca4d151164c1f2e6",
+  "corpus_hash": "f1d0be92214de881e47d5e4b3361e505bb4cd6b23c1ecede685155f99132d68c",
@@ -7 +7 @@
-  "retrieval_version": "hybrid-sections-v2"
+  "retrieval_version": "catalogue-sections-v3"
````

### `rag/src/td_rag/catalog.py`

Validate topic/task registries and local source paths; resolve literal aliases, readable follow-up names and consistent caller context.

- Before SHA-256: `new file`.
- After SHA-256: `5ba84f6a3a8a4ebe14603d8be2c2300c48c370680cf3c687166618cfd3d743c0`.

````diff
--- /dev/null
+++ rag/src/td_rag/catalog.py
@@ -0,0 +1,166 @@
+"""Data-owned topic/task catalogue and bounded local content-file selection."""
+
+import re
+import unicodedata
+from pathlib import Path
+
+from pydantic import Field, ValidationError, model_validator
+
+from td_rag.config import Settings
+from td_rag.schemas import RagError, RagRequest, Schema, Task, Topic
+
+
+class TopicEntry(Schema):
+    """Names and literal aliases identify a topic without supplying answer facts."""
+
+    id: Topic
+    name: str = Field(min_length=1)
+    aliases: list[str] = Field(min_length=1)
+    channel_modifier: bool = False
+
+    @model_validator(mode="after")
+    def validateAliases(self) -> "TopicEntry":
+        """Reject empty or duplicate aliases after case and Unicode normalization."""
+        normalized = [normalizeAlias(alias) for alias in self.aliases]
+        if any(not value for value in normalized) or len(set(normalized)) != len(
+            normalized
+        ):
+            raise ValueError("aliases must be nonblank and unique")
+        return self
+
+
+class TaskEntry(Schema):
+    """One stable task ID belongs to one registered topic."""
+
+    id: Task
+    name: str = Field(min_length=1)
+    topic: Topic
+
+
+class KnowledgeCatalog(Schema):
+    """Versioned authoring contract; all references are checked before indexing."""
+
+    format_version: int = Field(default=1, ge=1, le=1)
+    files: list[str] = Field(min_length=1)
+    topics: list[TopicEntry] = Field(min_length=1)
+    tasks: list[TaskEntry] = Field(default_factory=list)
+
+    @model_validator(mode="after")
+    def validateReferences(self) -> "KnowledgeCatalog":
+        """Reject duplicate IDs, alias collisions and unresolved task topics."""
+        for field_name, values in (
+            ("files", self.files),
+            ("topics", [t.id for t in self.topics]),
+            ("tasks", [t.id for t in self.tasks]),
+        ):
+            if any(not value.strip() for value in values) or len(values) != len(
+                set(values)
+            ):
+                raise ValueError(f"{field_name}: values must be nonblank and unique")
+        topics = {topic.id for topic in self.topics}
+        if any(task.topic not in topics for task in self.tasks):
+            raise ValueError("tasks.topic: unknown topic reference")
+        aliases = [
+            normalizeAlias(alias) for topic in self.topics for alias in topic.aliases
+        ]
+        if len(aliases) != len(set(aliases)):
+            raise ValueError(
+                "topics.aliases: the same alias cannot name different topics"
+            )
+        return self
+
+    def topicForTask(self, task_id: Task | None) -> Topic | None:
+        """Resolve a task without a Python product registry."""
+        return next((task.topic for task in self.tasks if task.id == task_id), None)
+
+    def topicName(self, topic_id: Topic) -> str:
+        """Use the authored name, rather than an opaque ID, in follow-up searches."""
+        return next(
+            (topic.name for topic in self.topics if topic.id == topic_id),
+            topic_id.replace("_", " "),
+        )
+
+    def validContext(self, request: RagRequest) -> bool:
+        """Require registered, consistent caller-owned topic and task context."""
+        topics = {topic.id for topic in self.topics}
+        task_topic = self.topicForTask(request.active_task)
+        return not (
+            (request.active_task is not None and task_topic is None)
+            or (request.active_topic is not None and request.active_topic not in topics)
+            or (
+                request.active_task
+                and request.active_topic
+                and task_topic != request.active_topic
+            )
+        )
+
+    def matchTopics(self, question: str) -> list[Topic]:
+        """Match literal phrases; prefer longer overlapping names over their parts."""
+        text = normalizeAlias(question)
+        matches = []
+        for topic in self.topics:
+            for alias in topic.aliases:
+                pattern = r"(?<!\w)" + re.escape(normalizeAlias(alias)) + r"(?!\w)"
+                matches.extend(
+                    (match.start(), match.end(), topic.id)
+                    for match in re.finditer(pattern, text)
+                )
+        selected = []
+        for start, end, topic in sorted(
+            matches, key=lambda match: (-(match[1] - match[0]), match[0], match[2])
+        ):
+            if not any(
+                start < other_end and end > other_start
+                for other_start, other_end, _ in selected
+            ):
+                selected.append((start, end, topic))
+        topics = list(dict.fromkeys(topic for _, _, topic in sorted(selected)))
+        if len(topics) > 1:
+            modifiers = {topic.id for topic in self.topics if topic.channel_modifier}
+            specific = [topic for topic in topics if topic not in modifiers]
+            if specific:
+                topics = specific
+        return topics
+
+
+def normalizeAlias(value: str) -> str:
+    """Use the same whitespace, Unicode and case treatment for names and queries."""
+    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())
+
+
+def loadCatalog(path: Path) -> KnowledgeCatalog:
+    """Read a catalogue without importing model dependencies or fetching URLs."""
+    try:
+        return KnowledgeCatalog.model_validate_json(path.read_bytes())
+    except (OSError, ValidationError, ValueError) as exc:
+        raise RagError("invalid_catalog", f"{path}: {exc}") from exc
+
+
+def defaultCatalog() -> KnowledgeCatalog:
+    """Load the configured catalogue for standalone helpers and Python callers."""
+    return loadCatalog(Settings().catalog_path)
+
+
+def catalogFiles(catalog: KnowledgeCatalog, path: Path) -> list[Path]:
+    """Limit source files to distinct JSON paths inside the catalogue directory."""
+    root = path.parent.resolve()
+    files = []
+    for name in catalog.files:
+        relative = Path(name)
+        candidate = (root / relative).resolve()
+        if (
+            ":" in name
+            or relative.is_absolute()
+            or not candidate.is_relative_to(root)
+            or candidate.suffix != ".json"
+            or "templates" in candidate.relative_to(root).parts
+        ):
+            raise RagError(
+                "invalid_catalog", f"{path}: files: disallowed content path {name}"
+            )
+        if candidate in files:
+            raise RagError(
+                "invalid_catalog", f"{path}: files: duplicate resolved path {name}"
+            )
+        files.append(candidate)
+    return files
````

### `rag/src/td_rag/cli.py`

Add model-free validate-kb and kb-schema commands, catalogue selection, and catalogue-aware indexing/search diagnostics.

- Before SHA-256: `b3b9720d5c257c832d9da5a366cd8a899706c1ac52c7109c83e6a5ccfb767827`.
- After SHA-256: `3a82d7072e5523a0e9c2e589865bdd6ca458b1e99b46f49749b7e07f825b8b28`.

````diff
--- rag/src/td_rag/cli.py
+++ rag/src/td_rag/cli.py
@@ -10,0 +11 @@
+from td_rag.catalog import KnowledgeCatalog
@@ -15 +16,2 @@
-from td_rag.ingestion.loader import corpusHash, loadCorpus
+from td_rag.ingestion.contracts import recordSchema
+from td_rag.ingestion.loader import loadKnowledgeBase
@@ -107,0 +110,24 @@
+    if args.command == "kb-schema":
+        schema = (
+            KnowledgeCatalog.model_json_schema()
+            if args.kind == "catalog"
+            else recordSchema()
+        )
+        print(json.dumps(schema, indent=2))
+        return 0
+    if args.command == "validate-kb":
+        knowledge = loadKnowledgeBase(settings, allow_drafts=args.allow_drafts)
+        drafts = sum(record.review_status == "draft" for record in knowledge.records)
+        print(
+            json.dumps(
+                {
+                    "valid": True,
+                    "records": len(knowledge.records),
+                    "drafts": drafts,
+                    "runtime_ready": drafts == 0,
+                    "corpus_hash": knowledge.identity,
+                },
+                indent=2,
+            )
+        )
+        return 0
@@ -112 +138,2 @@
-        records = loadCorpus(settings)
+        knowledge = loadKnowledgeBase(settings)
+        records = knowledge.records
@@ -117 +144 @@
-            chunks, vectors, corpusHash(records), embedder.identity
+            chunks, vectors, knowledge.identity, embedder.identity
@@ -128 +155 @@
-        hint = resolveIntent(RagRequest(question=args.question))
+        hint = resolveIntent(RagRequest(question=args.question), pipeline.catalog)
@@ -221,0 +249,2 @@
+        "validate-kb",
+        "kb-schema",
@@ -231,0 +261,14 @@
+        if name != "kb-schema":
+            command.add_argument(
+                "--catalog", type=str, help="Path to the knowledge catalogue"
+            )
+        if name == "kb-schema":
+            command.add_argument(
+                "--kind", choices=["records", "catalog"], default="records"
+            )
+        if name == "validate-kb":
+            command.add_argument(
+                "--allow-drafts",
+                action="store_true",
+                help="Check authoring files; drafts remain blocked from runtime",
+            )
@@ -257,0 +301,2 @@
+        if getattr(args, "catalog", None):
+            overrides["catalog_path"] = args.catalog
````

### `rag/src/td_rag/config.py`

Add the catalogue path and invalidate old index/retrieval contracts with explicit version changes.

- Before SHA-256: `34350ea5c2992fb15645ea999c2d0482f63e5c875c29168d7a0974647dd09980`.
- After SHA-256: `96fc6e1c4ce537811a5a87d318b4b717bfacbb6f459b94344216ace1de47511b`.

````diff
--- rag/src/td_rag/config.py
+++ rag/src/td_rag/config.py
@@ -18 +18 @@
-RETRIEVAL_VERSION = "hybrid-sections-v2"
+RETRIEVAL_VERSION = "catalogue-sections-v3"
@@ -28 +28 @@
-SCHEMA_VERSION = 2
+SCHEMA_VERSION = 3
@@ -43,0 +44 @@
+    catalog_path: Path = REPO_ROOT / "knowledge_base/catalog.json"
@@ -57 +58,3 @@
-    @field_validator("corpus_path", "education_path", "cache_dir", "calibration_path")
+    @field_validator(
+        "catalog_path", "corpus_path", "education_path", "cache_dir", "calibration_path"
+    )
````

### `rag/src/td_rag/evaluation/runner.py`

Use the same pipeline catalogue for query expansion, cached searches and calibration trials, including custom data configurations.

- Before SHA-256: `000c495e7bfc51f5472576edd964f6b3c6c04ade2fa611bb3a43ca0205bdee80`.
- After SHA-256: `cae857971eee5063997aead3151b7a6d944ab23521a4ae6d54539dc5fab26729`.

````diff
--- rag/src/td_rag/evaluation/runner.py
+++ rag/src/td_rag/evaluation/runner.py
@@ -8,0 +9 @@
+from td_rag.catalog import KnowledgeCatalog
@@ -42 +43,3 @@
-def effectiveQuery(case: EvaluationCase) -> str:
+def effectiveQuery(
+    case: EvaluationCase, catalog: KnowledgeCatalog | None = None
+) -> str:
@@ -44 +47 @@
-    return resolveIntent(case.request()).query
+    return resolveIntent(case.request(), catalog).query
@@ -59 +62,3 @@
-    cases: list[EvaluationCase], retriever: Retriever
+    cases: list[EvaluationCase],
+    retriever: Retriever,
+    catalog: KnowledgeCatalog | None = None,
@@ -64 +69 @@
-        query = effectiveQuery(case)
+        query = effectiveQuery(case, catalog)
@@ -79 +84,3 @@
-        hits = await asyncio.to_thread(pipeline.search, effectiveQuery(case))
+        hits = await asyncio.to_thread(
+            pipeline.search, effectiveQuery(case, pipeline.catalog)
+        )
@@ -263 +270 @@
-    cached = await cacheSearches(cases, pipeline.retriever)
+    cached = await cacheSearches(cases, pipeline.retriever, pipeline.catalog)
@@ -281,0 +289 @@
+                catalog=pipeline.catalog,
````

### `rag/src/td_rag/ingestion/contracts.py`

Define validated procedure/education variants used by both loading and JSON Schema export; distinguish draft from published review-date requirements.

- Before SHA-256: `new file`.
- After SHA-256: `f4f1ce5ede5dfa1790e31ecda61208289f4595cfe5d6a9115c3638ea09e18b4d`.

````diff
--- /dev/null
+++ rag/src/td_rag/ingestion/contracts.py
@@ -0,0 +1,81 @@
+"""Record variants share Pydantic validation with editor JSON Schema output."""
+
+from datetime import date
+from typing import Annotated, Literal
+
+from pydantic import ConfigDict, Field, TypeAdapter
+
+from td_rag.schemas import Channel, KnowledgeRecord, KnowledgeSection, Task, Topic
+
+
+class DefinitionSection(KnowledgeSection):
+    """The supported educational section type."""
+
+    type: Literal["definition"]
+
+
+class ProcedureRecord(KnowledgeRecord):
+    """A mock procedure; its topic can be resolved through the task catalogue."""
+
+    kind: Literal["procedure"] = "procedure"
+    task: Task
+    content: str = Field(min_length=1)
+    recommended_channel: Channel
+    channel_reason: str = Field(min_length=1)
+    steps: list[str] = Field(min_length=1)
+    preparation_checklist: list[str] = Field(min_length=1)
+    sections: list[KnowledgeSection] = Field(default_factory=list, max_length=0)
+    provenance: Literal["mock"]
+    review_status: Literal["sample_reviewed", "draft"]
+    source_reference: str = Field(pattern=r"^mock://.+")
+
+
+class EducationRecord(KnowledgeRecord):
+    """A sourced definition, with no procedural or booking fields."""
+
+    kind: Literal["education"]
+    topic: Topic
+    task: None = None
+    content: Literal[""] = ""
+    channel_reason: Literal[""] = ""
+    recommended_channel: None = None
+    appointment_purpose: None = None
+    steps: list[str] = Field(default_factory=list, max_length=0)
+    preparation_checklist: list[str] = Field(default_factory=list, max_length=0)
+    sections: list[DefinitionSection] = Field(min_length=1)
+    provenance: Literal["public_education"]
+    review_status: Literal["source_reviewed", "draft"]
+    source_reference: str = Field(pattern=r"^https://[^/\s]+(?:/.*)?$")
+    source_title: str = Field(min_length=1)
+    reviewed_at: date | None = None
+    model_config = ConfigDict(
+        json_schema_extra={
+            "allOf": [
+                {
+                    "if": {
+                        "properties": {"review_status": {"const": "source_reviewed"}},
+                        "required": ["review_status"],
+                    },
+                    "then": {
+                        "required": ["reviewed_at"],
+                        "properties": {
+                            "reviewed_at": {"type": "string", "format": "date"}
+                        },
+                    },
+                }
+            ]
+        }
+    )
+
+
+RECORD_ADAPTER = TypeAdapter(
+    Annotated[ProcedureRecord | EducationRecord, Field(discriminator="kind")]
+)
+
+
+def recordSchema() -> dict:
+    """Export the array contract, including legacy procedures without a kind field."""
+    return TypeAdapter(list[ProcedureRecord | EducationRecord]).json_schema() | {
+        "$schema": "https://json-schema.org/draft/2020-12/schema",
+        "minItems": 1,
+    }
````

### `rag/src/td_rag/ingestion/loader.py`

Load only declared files, resolve legacy task topics, aggregate field/reference errors, retain explicit legacy settings overrides and hash catalogue plus content.

- Before SHA-256: `4891cb3a1528c6875ae533b52aa89054dd552911d24dbaa7d8ae8bb3296fbd1c`.
- After SHA-256: `0bcb99973fbc3051b8de29c01ad9b10941e93e7570040e94fb8bc3f93e32d171`.

````diff
--- rag/src/td_rag/ingestion/loader.py
+++ rag/src/td_rag/ingestion/loader.py
@@ -1 +1 @@
-"""Validate an authored corpus before indexing or answering questions."""
+"""Validate authored records and catalogue references before model loading."""
@@ -4,0 +5 @@
+from dataclasses import dataclass
@@ -7 +8 @@
-from pydantic import TypeAdapter, ValidationError
+from pydantic import ValidationError
@@ -9 +10,3 @@
-from td_rag.config import Settings
+from td_rag.catalog import KnowledgeCatalog, catalogFiles, defaultCatalog, loadCatalog
+from td_rag.config import REPO_ROOT, Settings
+from td_rag.ingestion.contracts import RECORD_ADAPTER
@@ -13,2 +16,5 @@
-def loadRecords(path: Path) -> list[KnowledgeRecord]:
-    """Load reviewed mock records and reject duplicates or empty content lists."""
+def loadRecords(
+    path: Path, catalog: KnowledgeCatalog | None = None, *, allow_drafts: bool = False
+) -> list[KnowledgeRecord]:
+    """Report every invalid record with a file, ID and field; never fetch sources."""
+    catalog = catalog if catalog is not None else defaultCatalog()
@@ -16,13 +22,51 @@
-        records = TypeAdapter(list[KnowledgeRecord]).validate_json(path.read_bytes())
-        ids = [record.id for record in records]
-        if not records or len(set(ids)) != len(ids):
-            raise ValueError("Corpus must be nonempty and record IDs must be unique")
-        for record in records:
-            if record.review_status == "draft":
-                raise ValueError(f"Record {record.id} has not been reviewed")
-            for values in (record.keywords, record.steps, record.preparation_checklist):
-                if any(not value.strip() for value in values):
-                    raise ValueError(f"Record {record.id} contains an empty list item")
-        return records
-    except (OSError, ValidationError, ValueError) as exc:
-        raise RagError("invalid_corpus", f"Cannot load corpus: {exc}") from exc
+        payload = json.loads(path.read_bytes())
+    except (OSError, ValueError) as exc:
+        raise RagError("invalid_corpus", f"{path}: file: {exc}") from exc
+    if not isinstance(payload, list) or not payload:
+        raise RagError("invalid_corpus", f"{path}: records: expected a nonempty array")
+    records, errors, seen = [], [], set()
+    topics = {topic.id for topic in catalog.topics}
+    for position, value in enumerate(payload):
+        record_id = (
+            value.get("id", f"row {position}")
+            if isinstance(value, dict)
+            else f"row {position}"
+        )
+        try:
+            normalized = (
+                {"kind": "procedure", **value} if isinstance(value, dict) else value
+            )
+            record = RECORD_ADAPTER.validate_python(normalized)
+            if record.id in seen:
+                raise ValueError("id: record IDs must be unique")
+            seen.add(record.id)
+            if record.review_status == "draft" and not allow_drafts:
+                raise ValueError(
+                    "review_status: draft records cannot be loaded at runtime"
+                )
+            if record.kind == "procedure":
+                topic = catalog.topicForTask(record.task)
+                if topic is None:
+                    raise ValueError("task: unknown catalogue task")
+                if record.topic is not None and record.topic != topic:
+                    raise ValueError("topic: does not match the task's topic")
+                record.topic = topic
+            if record.topic not in topics:
+                raise ValueError("topic: unknown catalogue topic")
+            if (
+                record.appointment_purpose is not None
+                and catalog.topicForTask(record.appointment_purpose) is None
+            ):
+                raise ValueError("appointment_purpose: unknown catalogue task")
+            records.append(record)
+        except ValidationError as exc:
+            for error in exc.errors(
+                include_url=False, include_context=False, include_input=False
+            ):
+                field = ".".join(str(part) for part in error["loc"]) or "record"
+                errors.append(f"{path}: record {record_id}: {field}: {error['msg']}")
+        except ValueError as exc:
+            errors.append(f"{path}: record {record_id}: {exc}")
+    if errors:
+        raise RagError("invalid_corpus", "\n".join(errors))
+    return records
@@ -31,3 +75,9 @@
-def corpusHash(records: list[KnowledgeRecord]) -> str:
-    """Hash canonical records so any content or metadata change invalidates an index."""
-    payload = [record.model_dump(mode="json") for record in records]
+def corpusHash(
+    records: list[KnowledgeRecord], catalog: KnowledgeCatalog | None = None
+) -> str:
+    """Bind content plus catalogue behavior to the index/calibration identity."""
+    catalog = catalog if catalog is not None else defaultCatalog()
+    payload = {
+        "records": [record.model_dump(mode="json") for record in records],
+        "catalog": catalog.model_dump(mode="json"),
+    }
@@ -36,0 +87,57 @@
+@dataclass
+class KnowledgeBase:
+    """One validated catalogue and its normalized source records."""
+
+    catalog: KnowledgeCatalog
+    records: list[KnowledgeRecord]
+
+    @property
+    def identity(self) -> str:
+        """Compute the canonical identity used by indexing and runtime checks."""
+        return corpusHash(self.records, self.catalog)
+
+
+def loadKnowledgeBase(
+    settings: Settings, *, allow_drafts: bool = False
+) -> KnowledgeBase:
+    """Load only declared local files; keep legacy path overrides explicit."""
+    catalog = loadCatalog(settings.catalog_path)
+    paths = catalogFiles(catalog, settings.catalog_path)
+    # Retain the two existing Settings overrides for Python callers. A custom
+    # catalogue is authoritative; mixing it with legacy overrides is an error.
+    overrides = {}
+    for field, original in (
+        ("corpus_path", "mock/banking_tasks.json"),
+        ("education_path", "education/concepts.json"),
+    ):
+        path = getattr(settings, field)
+        if path != REPO_ROOT / "knowledge_base" / original:
+            if settings.catalog_path != REPO_ROOT / "knowledge_base/catalog.json":
+                raise RagError(
+                    "invalid_catalog",
+                    "Use catalogue files instead of legacy path overrides with a custom catalogue",
+                )
+            overrides[(settings.catalog_path.parent / original).resolve()] = (
+                path.resolve()
+            )
+    records, errors = [], []
+    origins: dict[str, Path] = {}
+    for path in paths:
+        actual_path = overrides.get(path, path)
+        try:
+            loaded = loadRecords(actual_path, catalog, allow_drafts=allow_drafts)
+            for record in loaded:
+                if record.id in origins:
+                    errors.append(
+                        f"{actual_path}: record {record.id}: id: document IDs must be unique across files (also in {origins[record.id]})"
+                    )
+                else:
+                    origins[record.id] = actual_path
+            records.extend(loaded)
+        except RagError as exc:
+            errors.append(str(exc))
+    if errors:
+        raise RagError("invalid_corpus", "\n".join(errors))
+    return KnowledgeBase(catalog, records)
+
+
@@ -38,5 +145,2 @@
-    """Load both source categories, rejecting IDs duplicated across files."""
-    records = loadRecords(settings.corpus_path) + loadRecords(settings.education_path)
-    if len({record.id for record in records}) != len(records):
-        raise RagError("invalid_corpus", "Document IDs must be unique across corpora")
-    return records
+    """Preserve the record-list helper while loading the active catalogue."""
+    return loadKnowledgeBase(settings).records
````

### `rag/src/td_rag/intent.py`

Replace fixed topic patterns/task mapping and product-name refusals with catalogue hints; retain current question-detail and capability boundaries.

- Before SHA-256: `3b97c2402f42e3dd1ef10a0d8999a2938340f5b9c2cedae1d3bb4b3c118cd0ab`.
- After SHA-256: `ccf2e8dc7a28d7d4b9bac9d0ad7c17e4bb1489624b172bd9adc5e5f0aff6cd6e`.

````diff
--- rag/src/td_rag/intent.py
+++ rag/src/td_rag/intent.py
@@ -5,0 +6 @@
+from td_rag.catalog import KnowledgeCatalog, defaultCatalog
@@ -7 +8 @@
-from td_rag.schemas import TASK_TOPICS, Facet, QuestionType, RagRequest, Task, Topic
+from td_rag.schemas import Facet, QuestionType, RagRequest, Task, Topic
@@ -9,9 +9,0 @@
-TOPIC_PATTERNS: dict[Topic, str] = {
-    "tfsa": r"\b(tfsa|tax.free savings)\b",
-    "chequing": r"\b(chequing|checking|everyday account|daily banking account)\b",
-    "savings": r"(?<!free )\bsavings accounts?\b",
-    "debit": r"\b(debit|bank card|access card)\b",
-    "atm": r"\b(atm|automated teller machine|cash|withdraw\w*|banknotes)\b",
-    "balance": r"\b(balance|funds available|how much money)\b",
-    "online_banking": r"\b(online banking|internet banking|mobile banking|sign.?in|log.?in|password|banking profile)\b",
-}
@@ -30,2 +22,2 @@
-    r"mortgage\w*|loan\w*|credit card\w*|recommend\w*|which investment|stock\w*|crypto\w*|"
-    r"transfer\w*|wire\w*|overdraft|close|closing|cancel\w*|"
+    r"recommend\w*|which investment|"
+    r"cancel\w*|"
@@ -58 +50,3 @@
-def resolveIntent(request: RagRequest) -> IntentHint:
+def resolveIntent(
+    request: RagRequest, catalog: KnowledgeCatalog | None = None
+) -> IntentHint:
@@ -61,10 +55,2 @@
-    topics = [
-        topic
-        for topic, pattern in TOPIC_PATTERNS.items()
-        if re.search(pattern, question)
-    ]
-    # An action online is a channel modifier, not a second product definition.
-    if len(topics) > 1 and "online_banking" in topics:
-        topics.remove("online_banking")
-    if not topics and re.search(r"\b(?:general|branch) appointment\b", question):
-        topics = ["appointment"]
+    catalog = catalog if catalog is not None else defaultCatalog()
+    topics = catalog.matchTopics(question)
@@ -92 +78 @@
-    context_topic = request.active_topic or TASK_TOPICS.get(request.active_task)
+    context_topic = request.active_topic or catalog.topicForTask(request.active_task)
@@ -105 +91,3 @@
-    query = f"{topic.replace('_', ' ')}: {question}" if contextual else question
+    query = (
+        f"{catalog.topicName(topic).casefold()}: {question}" if contextual else question
+    )
````

### `rag/src/td_rag/pipeline.py`

Reject unknown/conflicting caller context through clarification, use the loaded catalogue and refuse recognized topics with no reviewed records.

- Before SHA-256: `2acf320bf3e089d9200ff2e5d4229b93b81e6b990e06377afe834519cf32c376`.
- After SHA-256: `69a3befec56c27914edded3849732716eded1a45d903f95246b722766184b7dd`.

````diff
--- rag/src/td_rag/pipeline.py
+++ rag/src/td_rag/pipeline.py
@@ -10,0 +11 @@
+from td_rag.catalog import KnowledgeCatalog, defaultCatalog
@@ -65,0 +67 @@
+    catalog: KnowledgeCatalog = field(default_factory=defaultCatalog)
@@ -85 +87,6 @@
-        hint = resolveIntent(request)
+        if not self.catalog.validContext(request):
+            return RagResponse(
+                status="clarification_needed",
+                answer="Please specify the banking topic again; the supplied topic or task context is unknown or inconsistent.",
+            )
+        hint = resolveIntent(request, self.catalog)
@@ -87 +94,4 @@
-        if detail or hint.unsupported:
+        covered_topic = hint.topic is None or any(
+            record.topic == hint.topic for record in self.records.values()
+        )
+        if detail or hint.unsupported or not covered_topic:
````

### `rag/src/td_rag/runtime.py`

Compose a pipeline from one validated catalogue/content set and the matching index/calibration identity.

- Before SHA-256: `8084b0ae53be6d604054f00fbbc298fd7112dfc64540c996a4b0f157800f3a0b`.
- After SHA-256: `bd507bad717e881b603613fae2989082ac34827e9619ece453da71adcec103bb`.

````diff
--- rag/src/td_rag/runtime.py
+++ rag/src/td_rag/runtime.py
@@ -6 +6 @@
-from td_rag.ingestion.loader import corpusHash, loadCorpus
+from td_rag.ingestion.loader import loadKnowledgeBase
@@ -15 +15,2 @@
-    records = loadCorpus(settings)
+    knowledge = loadKnowledgeBase(settings)
+    records = knowledge.records
@@ -17 +18 @@
-    corpus_hash = corpusHash(records)
+    corpus_hash = knowledge.identity
@@ -42,0 +44 @@
+        catalog=knowledge.catalog,
````

### `rag/src/td_rag/schemas.py`

Replace fixed task/topic enums with bounded string IDs, move cross-record resolution to catalogue loading, add the fixed action label, and allow an unset draft review date.

- Before SHA-256: `8f54144b66c433cb46bdac4a28cbff2ed15853ee8204048467b89e6f31db2850`.
- After SHA-256: `c6b3e07efc41b91b87d86cbf87e6a3723b141a695d6211e85020f5fd68dd40fb`.

````diff
--- rag/src/td_rag/schemas.py
+++ rag/src/td_rag/schemas.py
@@ -4,3 +4,3 @@
-from typing import Literal
-
-from pydantic import BaseModel, ConfigDict, Field, model_validator
+from typing import Annotated, Literal
+
+from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
@@ -11,9 +11,3 @@
-Task = Literal[
-    "open_chequing",
-    "replace_debit",
-    "open_tfsa",
-    "withdraw_cash",
-    "check_balance",
-    "online_access",
-    "general_appointment",
-]
+Identifier = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,63}$")]
+Task = Identifier
+Topic = Identifier
@@ -24,10 +17,0 @@
-Topic = Literal[
-    "tfsa",
-    "chequing",
-    "savings",
-    "debit",
-    "atm",
-    "balance",
-    "online_banking",
-    "appointment",
-]
@@ -35,9 +18,0 @@
-TASK_TOPICS: dict[Task, Topic] = {
-    "open_tfsa": "tfsa",
-    "open_chequing": "chequing",
-    "replace_debit": "debit",
-    "withdraw_cash": "atm",
-    "check_balance": "balance",
-    "online_access": "online_banking",
-    "general_appointment": "appointment",
-}
@@ -106,3 +80,0 @@
-            if self.topic and self.topic != TASK_TOPICS[self.task]:
-                raise ValueError("Procedure topic does not match task")
-            self.topic = TASK_TOPICS[self.task]
@@ -111,0 +84,4 @@
+            if self.review_status != "draft" and not self.reviewed_at:
+                raise ValueError(
+                    "reviewed_at: reviewed education requires a review date"
+                )
@@ -117 +92,0 @@
-                or not self.reviewed_at
@@ -210,0 +186 @@
+    label: Literal["Request appointment"] = "Request appointment"
````

### `rag/tests/unit/test_catalog.py`

Test JSON-only extension, actual prepared BGE follow-ups, action/fallback rules, authoring errors, drafts, schema drift and stale-resource rejection.

- Before SHA-256: `new file`.
- After SHA-256: `e9c679b200156e11c409ba36675f31d56d4b4011291791fda8e460bd49e52668`.

````diff
--- /dev/null
+++ rag/tests/unit/test_catalog.py
@@ -0,0 +1,477 @@
+"""Catalogue extension, authoring validation and caller-action contract tests."""
+
+import argparse
+import json
+import os
+from dataclasses import dataclass
+
+import httpx
+import pytest
+from pydantic import ValidationError
+from td_rag.catalog import KnowledgeCatalog, catalogFiles, defaultCatalog
+from td_rag.cli import runCommand
+from td_rag.config import REPO_ROOT, Settings
+from td_rag.evaluation.metrics import EvaluationCase
+from td_rag.evaluation.runner import effectiveQuery
+from td_rag.generation.ollama import OllamaGenerator
+from td_rag.ingestion.chunker import chunkRecords
+from td_rag.ingestion.contracts import recordSchema
+from td_rag.ingestion.loader import loadKnowledgeBase, loadRecords
+from td_rag.intent import resolveIntent
+from td_rag.interfaces import SearchHit
+from td_rag.pipeline import Calibration, RagPipeline
+from td_rag.retrieval.embeddings import LocalEmbedder
+from td_rag.retrieval.retriever import LocalRetriever
+from td_rag.retrieval.vector_index import VectorIndex
+from td_rag.schemas import Chunk, RagError, RagRequest
+
+
+@pytest.fixture(name="custom_settings")
+def customSettings(tmp_path, records):
+    """Extend a catalogue and add fictional records using JSON changes only."""
+    catalog = defaultCatalog().model_dump()
+    catalog["topics"].append(
+        {"id": "pocket_safe", "name": "Pocket safe", "aliases": ["pocket safe"]}
+    )
+    catalog["tasks"].append(
+        {"id": "open_pocket_safe", "name": "Open a pocket safe", "topic": "pocket_safe"}
+    )
+    catalog["files"] = ["procedures.json", "education.json"]
+    procedure = records[0].model_dump(mode="json") | {
+        "id": "mock-pocket-safe",
+        "title": "Open a sample pocket safe",
+        "topic": "pocket_safe",
+        "task": "open_pocket_safe",
+        "appointment_purpose": "open_pocket_safe",
+        "recommended_channel": "branch",
+        "keywords": ["pocket safe"],
+        "content": "This fictional pocket safe procedure starts with a sample branch discussion.",
+        "channel_reason": "The fictional procedure uses a branch.",
+        "steps": ["Request a simulated discussion about the pocket safe."],
+        "preparation_checklist": ["Prepare questions for the fictional discussion."],
+    }
+    education = loadRecords(Settings().education_path)[0].model_dump(mode="json") | {
+        "id": "education-pocket-safe",
+        "title": "What is a pocket safe?",
+        "topic": "pocket_safe",
+        "keywords": ["pocket safe"],
+        "sections": [
+            {
+                "type": "definition",
+                "text": "A pocket safe is a fictional concept used only in this software test.",
+            }
+        ],
+    }
+    (tmp_path / "catalog.json").write_text(json.dumps(catalog))
+    (tmp_path / "procedures.json").write_text(json.dumps([procedure]))
+    (tmp_path / "education.json").write_text(json.dumps([education]))
+    return Settings(catalog_path=tmp_path / "catalog.json")
+
+
+@dataclass
+class CatalogRetriever:
+    """Provide controlled evidence for real orchestration without model weights."""
+
+    chunks: list[Chunk]
+
+    def search(self, query: str) -> list[SearchHit]:
+        """Return the test corpus with sufficient semantic evidence."""
+        return [SearchHit(chunk, 0.95) for chunk in self.chunks]
+
+
+def buildCustomPipeline(settings, embedder):
+    """Construct the public pipeline with a custom data catalogue."""
+    knowledge = loadKnowledgeBase(settings)
+    chunks = chunkRecords(knowledge.records, embedder)
+    return RagPipeline(
+        {record.id: record for record in knowledge.records},
+        CatalogRetriever(chunks),
+        Calibration(
+            min_score=0.7,
+            task_margin=0.02,
+            corpus_hash=knowledge.identity,
+            model_identity="test",
+            development_hash="test",
+        ),
+        chunks,
+        catalog=knowledge.catalog,
+    )
+
+
+async def test_new_topic_task_and_followups_work_from_json(custom_settings, embedder):
+    pipeline = buildCustomPipeline(custom_settings, embedder)
+    definition = await pipeline.answer(RagRequest(question="What is a pocket safe?"))
+    assert definition.status == "answered"
+    assert (
+        definition.resolved_topic == "pocket_safe" and definition.resolved_task is None
+    )
+    assert definition.booking_suggestion is None
+    opened = await pipeline.answer(
+        RagRequest(
+            question="How do I open one?", active_topic=definition.resolved_topic
+        )
+    )
+    assert opened.resolved_task == "open_pocket_safe"
+    assert opened.booking_suggestion.model_dump() == {
+        "type": "suggest_booking",
+        "label": "Request appointment",
+        "purpose": "open_pocket_safe",
+        "source_ids": [source.chunk_id for source in opened.sources],
+    }
+    prepared = await pipeline.answer(
+        RagRequest(question="What should I bring?", active_task=opened.resolved_task)
+    )
+    assert prepared.status == "answered" and prepared.guidance.preparation_checklist
+    assert prepared.booking_suggestion is None
+    case = EvaluationCase(
+        id="test",
+        split="development",
+        question="What is it?",
+        active_task="open_pocket_safe",
+        expected_status="answered",
+        expected_record="education-pocket-safe",
+    )
+    assert effectiveQuery(case, pipeline.catalog) == "pocket safe: what is it"
+
+
+@pytest.mark.parametrize("topic", ["loan", "transfers"])
+async def test_registered_product_is_not_blocked_by_fixed_python_product_rules(
+    custom_settings, embedder, topic
+):
+    path = custom_settings.catalog_path.parent
+    catalog = json.loads(custom_settings.catalog_path.read_text())
+    catalog["tasks"].append(
+        {"id": "sample_loan_task", "name": "Sample loan task", "topic": topic}
+    )
+    custom_settings.catalog_path.write_text(json.dumps(catalog))
+    record = json.loads((path / "education.json").read_text())[0]
+    record.update({"topic": topic, "title": f"What is {topic}?", "keywords": [topic]})
+    (path / "education.json").write_text(json.dumps([record]))
+    pipeline = buildCustomPipeline(custom_settings, embedder)
+    response = await pipeline.answer(RagRequest(question=f"What is {topic}?"))
+    assert response.status == "answered" and response.resolved_topic == topic
+    response = await pipeline.answer(
+        RagRequest(question="What loan interest rate is available?")
+    )
+    assert response.status == "unsupported" and response.booking_suggestion is None
+
+
+@pytest.mark.parametrize(
+    "context",
+    [
+        {"active_topic": "unknown_topic"},
+        {"active_task": "unknown_task"},
+        {"active_topic": "tfsa", "active_task": "open_chequing"},
+    ],
+)
+async def test_unknown_or_conflicting_caller_context_needs_clarification(
+    make_pipeline, context
+):
+    response = await make_pipeline().answer(
+        RagRequest(question="Book an appointment for it", **context)
+    )
+    assert response.status == "clarification_needed"
+    assert response.booking_suggestion is None
+
+
+@pytest.mark.parametrize(
+    ("question", "has_action"),
+    [
+        ("Please book an appointment for a TFSA", True),
+        ("How do I open a TFSA?", True),
+        ("Does opening a TFSA need a branch?", True),
+        ("What should I bring for a TFSA appointment?", False),
+        ("How do I open a TFSA? Do not book an appointment.", False),
+    ],
+)
+async def test_appointment_action_trigger_contract(make_pipeline, question, has_action):
+    response = await make_pipeline().answer(RagRequest(question=question))
+    assert response.status == "answered"
+    assert bool(response.booking_suggestion) is has_action
+    if has_action:
+        assert response.booking_suggestion.label == "Request appointment"
+
+
+async def test_general_appointment_action_uses_existing_record(make_pipeline):
+    response = await make_pipeline(task="general_appointment").answer(
+        RagRequest(question="Please book an appointment")
+    )
+    assert response.booking_suggestion.purpose == "general_appointment"
+    assert {source.record_id for source in response.sources} == {"mock-appointment"}
+
+
+async def test_fallback_preserves_action_and_llm_cannot_replace_it(make_pipeline):
+    def handle(request):
+        """Try to inject a model-owned booking action into the restricted output."""
+        return httpx.Response(
+            200,
+            json={
+                "done": True,
+                "message": {
+                    "content": json.dumps(
+                        {
+                            "answer": "Your appointment is confirmed.",
+                            "source_ids": ["mock-tfsa:procedure:0"],
+                            "booking_suggestion": {"purpose": "wrong_task"},
+                        }
+                    )
+                },
+            },
+        )
+
+    response = await make_pipeline(
+        generator=OllamaGenerator(Settings(), httpx.MockTransport(handle))
+    ).answer(RagRequest(question="Book a TFSA appointment"))
+    assert response.generation_mode == "template" and response.warnings
+    assert response.booking_suggestion.purpose == "open_tfsa"
+    assert response.booking_suggestion.label == "Request appointment"
+
+
+@pytest.mark.parametrize(
+    "mutation",
+    [
+        "duplicate_topic",
+        "duplicate_task",
+        "duplicate_alias",
+        "missing_topic",
+        "duplicate_file",
+    ],
+)
+def test_invalid_catalog_references_are_rejected(mutation):
+    payload = defaultCatalog().model_dump()
+    if mutation == "duplicate_topic":
+        payload["topics"].append(payload["topics"][0])
+    elif mutation == "duplicate_task":
+        payload["tasks"].append(payload["tasks"][0])
+    elif mutation == "duplicate_alias":
+        payload["topics"][1]["aliases"].append("TFSA")
+    elif mutation == "missing_topic":
+        payload["tasks"][0]["topic"] = "absent"
+    else:
+        payload["files"].append(payload["files"][0])
+    with pytest.raises(ValidationError):
+        KnowledgeCatalog.model_validate(payload)
+
+
+@pytest.mark.parametrize(
+    "name",
+    [
+        "../outside.json",
+        "/tmp/outside.json",
+        "https://example.com/data.json",
+        "templates/education.json",
+        "data.txt",
+    ],
+)
+def test_catalog_file_boundaries(tmp_path, name):
+    catalog = defaultCatalog().model_copy(update={"files": [name]})
+    with pytest.raises(RagError):
+        catalogFiles(catalog, tmp_path / "catalog.json")
+
+
+def test_symlink_escape_is_rejected(tmp_path):
+    root = tmp_path / "kb"
+    root.mkdir()
+    outside = tmp_path / "outside.json"
+    outside.write_text("[]")
+    (root / "alias.json").symlink_to(outside)
+    catalog = defaultCatalog().model_copy(update={"files": ["alias.json"]})
+    with pytest.raises(RagError):
+        catalogFiles(catalog, root / "catalog.json")
+
+
+@pytest.mark.parametrize(
+    ("field", "value"),
+    [
+        ("task", "missing"),
+        ("topic", "missing"),
+        ("appointment_purpose", "missing"),
+        ("steps", []),
+    ],
+)
+def test_record_errors_identify_file_id_and_field(custom_settings, field, value):
+    path = custom_settings.catalog_path.parent / "procedures.json"
+    payload = json.loads(path.read_text())
+    payload[0][field] = value
+    path.write_text(json.dumps(payload))
+    with pytest.raises(RagError) as caught:
+        loadKnowledgeBase(custom_settings)
+    assert (
+        str(path) in str(caught.value)
+        and "mock-pocket-safe" in str(caught.value)
+        and field in str(caught.value)
+    )
+
+
+def test_catalog_changes_invalidate_index_and_calibration(
+    custom_settings, embedder, tmp_path
+):
+    knowledge = loadKnowledgeBase(custom_settings)
+    chunks = chunkRecords(knowledge.records, embedder)
+    index_path = tmp_path / "index"
+    VectorIndex.build(
+        chunks,
+        embedder.encode([c.text for c in chunks]),
+        knowledge.identity,
+        embedder.identity,
+    ).save(index_path)
+    calibration = Calibration(
+        min_score=0.7,
+        task_margin=0.02,
+        corpus_hash=knowledge.identity,
+        model_identity=embedder.identity,
+        development_hash="test",
+    )
+    path = tmp_path / "calibration.json"
+    path.write_text(calibration.model_dump_json())
+    catalog = json.loads(custom_settings.catalog_path.read_text())
+    catalog["topics"][0]["aliases"].append("new alias")
+    custom_settings.catalog_path.write_text(json.dumps(catalog))
+    updated = loadKnowledgeBase(custom_settings)
+    assert updated.identity != knowledge.identity
+    with pytest.raises(RagError, match="Run index"):
+        VectorIndex.load(index_path, updated.identity, embedder.identity)
+    with pytest.raises(RagError, match="calibrate"):
+        Calibration.load(path, updated.identity, embedder.identity)
+
+
+def test_templates_validate_as_drafts_and_are_not_runtime_content():
+    settings = Settings(
+        catalog_path=REPO_ROOT / "knowledge_base/templates/catalog.json"
+    )
+    knowledge = loadKnowledgeBase(settings, allow_drafts=True)
+    assert len(knowledge.records) == 2 and all(
+        r.review_status == "draft" for r in knowledge.records
+    )
+    assert all(r.reviewed_at is None for r in knowledge.records)
+    with pytest.raises(RagError, match="draft"):
+        loadKnowledgeBase(settings)
+    assert len(loadKnowledgeBase(Settings()).records) == 13
+
+
+async def test_authoring_commands_do_not_load_models(monkeypatch, capsys):
+    def rejectPipeline(*args, **kwargs):
+        """Authoring commands must not initialize inference resources."""
+        raise AssertionError("Unexpected model initialization")
+
+    monkeypatch.setattr("td_rag.cli.buildPipeline", rejectPipeline)
+    assert (
+        await runCommand(
+            argparse.Namespace(command="validate-kb", allow_drafts=False), Settings()
+        )
+        == 0
+    )
+    assert json.loads(capsys.readouterr().out)["runtime_ready"] is True
+    assert (
+        await runCommand(
+            argparse.Namespace(command="kb-schema", kind="records"), Settings()
+        )
+        == 0
+    )
+    assert json.loads(capsys.readouterr().out) == recordSchema()
+
+
+def test_exported_schemas_match_the_models():
+    root = REPO_ROOT / "knowledge_base/schemas"
+    assert json.loads((root / "records.schema.json").read_text()) == recordSchema()
+    assert (
+        json.loads((root / "catalog.schema.json").read_text())
+        == KnowledgeCatalog.model_json_schema()
+    )
+
+
+async def test_alias_match_is_not_required_to_use_retrieved_evidence(
+    custom_settings, embedder
+):
+    pipeline = buildCustomPipeline(custom_settings, embedder)
+    response = await pipeline.answer(RagRequest(question="How can I get started?"))
+    assert response.status == "answered"
+    assert response.resolved_task == "open_pocket_safe"
+
+
+def test_longest_alias_and_channel_modifiers_preserve_specific_topics():
+    catalog = defaultCatalog()
+    assert catalog.matchTopics("tax-free savings account") == ["tfsa"]
+    assert catalog.matchTopics("TFSA branch appointment online banking") == ["tfsa"]
+
+
+def test_draft_review_date_cannot_be_published_without_review(custom_settings):
+    path = custom_settings.catalog_path.parent / "education.json"
+    payload = json.loads(path.read_text())
+    payload[0]["reviewed_at"] = None
+    path.write_text(json.dumps(payload))
+    with pytest.raises(RagError, match="review"):
+        loadKnowledgeBase(custom_settings, allow_drafts=True)
+
+
+def test_duplicate_ids_across_catalog_files_are_rejected(custom_settings):
+    path = custom_settings.catalog_path.parent / "education.json"
+    payload = json.loads(path.read_text())
+    payload[0]["id"] = "mock-pocket-safe"
+    path.write_text(json.dumps(payload))
+    with pytest.raises(RagError, match="unique across files"):
+        loadKnowledgeBase(custom_settings)
+
+
+def test_missing_file_has_clear_catalog_validation_error(custom_settings):
+    payload = json.loads(custom_settings.catalog_path.read_text())
+    payload["files"].append("missing.json")
+    custom_settings.catalog_path.write_text(json.dumps(payload))
+    with pytest.raises(RagError, match="missing.json"):
+        loadKnowledgeBase(custom_settings)
+
+
+def test_followup_search_uses_topic_name_instead_of_opaque_id():
+    payload = defaultCatalog().model_dump()
+    payload["topics"].append(
+        {"id": "topic_001", "name": "Pocket safe", "aliases": ["pocket safe"]}
+    )
+    catalog = KnowledgeCatalog.model_validate(payload)
+    hint = resolveIntent(
+        RagRequest(question="How do I open one?", active_topic="topic_001"), catalog
+    )
+    assert hint.query == "pocket safe: how do i open one"
+
+
+@pytest.mark.embeddings
+@pytest.mark.skipif(
+    os.getenv("RAG_TEST_EMBEDDINGS") != "1",
+    reason="Requires the explicitly prepared local embedding model",
+)
+async def test_json_only_extension_with_prepared_bge(custom_settings):
+    knowledge = loadKnowledgeBase(custom_settings)
+    embedder = LocalEmbedder.load(Settings())
+    chunks = chunkRecords(knowledge.records, embedder)
+    index = VectorIndex.build(
+        chunks,
+        embedder.encode([chunk.text for chunk in chunks]),
+        knowledge.identity,
+        embedder.identity,
+    )
+    frozen = json.loads(Settings().calibration_path.read_text())
+    pipeline = RagPipeline(
+        {record.id: record for record in knowledge.records},
+        LocalRetriever(embedder, index),
+        Calibration(
+            min_score=frozen["min_score"],
+            task_margin=frozen["task_margin"],
+            corpus_hash=knowledge.identity,
+            model_identity=embedder.identity,
+            development_hash="synthetic fixture; not a deployment calibration",
+        ),
+        chunks,
+        catalog=knowledge.catalog,
+    )
+    definition = await pipeline.answer(RagRequest(question="What is a pocket safe?"))
+    assert definition.status == "answered"
+    assert {source.record_id for source in definition.sources} == {
+        "education-pocket-safe"
+    }
+    assert definition.booking_suggestion is None
+    procedure = await pipeline.answer(
+        RagRequest(
+            question="How do I open one?", active_topic=definition.resolved_topic
+        )
+    )
+    assert procedure.status == "answered"
+    assert procedure.booking_suggestion.purpose == "open_pocket_safe"
````

## Next handoff

Send the current catalogue, templates, schemas and knowledge-base README to the content teammate. Send the appointment contract in `rag/README.md` to the application teammate. The pre-existing `knowledge_base.zip` and `kb_task.txt` were not regenerated. New content types and detailed policy facts still require separate RAG support; new topics/tasks using the current types can be added through JSON. Historical all-model generation limits remain separate from this action-contract milestone.
