# Standalone local RAG

This package searches seven mock banking procedures and six authored public-source definitions. It returns education or structured mock guidance with source labels. It is not an official TD service. It does not serve HTTP, store customer information, or reserve appointments. The frontend remains a separate scripted demo. The inactive backend drafts are preserved and not imported.

## Install and run

From the repository root, with Python 3.12:

```bash
python3.12 -m venv rag/.venv
rag/.venv/bin/python -m pip install -c rag/constraints.txt -e './rag[dev,embeddings]'
rag/.venv/bin/python -m td_rag prepare
rag/.venv/bin/python -m td_rag index
rag/.venv/bin/python -m td_rag ask 'How do I open a TFSA?'
rag/.venv/bin/python -m td_rag chat --generator template
```

`dev` adds checks; `embeddings` adds Sentence Transformers and PyTorch. CI omits embeddings and uses fake vectors. `constraints.txt` records the tested transitive dependency versions without installing the unused extras. Direct dependencies are pinned to the versions tested on Python 3.12/macOS arm64; Linux CI must confirm platform compatibility.

`prepare` explicitly downloads the pinned BGE snapshot into `.cache/rag/models/`. No other Python command downloads weights. Indexing and questions load a local snapshot with `local_files_only=True`. Missing resources fail with a setup hint. Set `HF_HUB_OFFLINE=1` for an additional offline check.

The committed calibration matches the current combined corpus, BGE model and retrieval version. Old index snapshots must be rebuilt; queries never rebuild them automatically. After changing either:

```bash
rag/.venv/bin/python -m td_rag index
rag/.venv/bin/python -m td_rag calibrate
rag/.venv/bin/python -m td_rag evaluate --split development
rag/.venv/bin/python -m td_rag evaluate --split acceptance
rag/.venv/bin/python -m td_rag evaluate --split regression
```

Review and commit changed calibration with the data change. Calibration always uses development cases; never lower thresholds to fit acceptance labels. Reports in `.cache/rag/reports/` record case IDs, model identity, corpus/evaluation hashes, modes, and fallback warnings. `search --explain` reports scores and evidence-gate decisions. Reports include both original and added cases in their dataset hash. Models, indexes, reports, and virtual environments are ignored by Git.

## Optional Gemma

Ollama is a separate local application, not a Python dependency. Start a compatible Ollama server with `ollama serve`. In another terminal:

```bash
ollama pull gemma4:e4b
rag/.venv/bin/python -m td_rag chat --generator ollama
```

The adapter uses the loopback `/api/chat` endpoint, no streaming, temperature zero, a 4,096-token context, and a 384-token output limit. Thinking is disabled by default (`RAG_OLLAMA_THINK=false`) for short procedural answers. Connection timeout is five seconds; generation timeout defaults to 120 seconds, including any format-negotiation retry. The local HTTP client ignores proxy environment variables.

The adapter first requests JSON-schema output. The tested Ollama 0.40.16 MLX runtime returns HTTP 501 with `structured output is unavailable` for this model. Only that exact response triggers one retry without the `format` field. The prompt still requires JSON, and the same local schema, citation, completion, and claim checks apply. The generator remembers this capability for its lifetime. Successful answers in this mode report `ollama_format: prompt_json; response validated locally`; this is not a template fallback.

Copy `.env.example` to `rag/.env` only for overrides. Settings use the `RAG_` prefix. Relative paths resolve from the repository root. The default generator is `template`; use the CLI flag or `RAG_GENERATOR=ollama` to change it.

Missing models, invalid JSON, unknown source IDs, oversized essential prompts, and provider failures return the canonical template answer with an `ollama_fallback: <reason>` warning. Reasons include `http_404`, `timeout`, `connection_error`, `invalid_json`, `unknown_source`, `unsupported_claim`, and `prompt_too_large`. Missing evidence never triggers an ungrounded model call.

The prompt removes oldest history first when its history limit or conservative UTF-8 byte budget is exceeded. It preserves the current question, resolved task, and complete selected evidence. This emits `context_trimmed`; only essential input that still does not fit causes fallback. The byte budget is conservative, not exact Gemma token counting. Appointment prose is restricted to preparation and requests because this package has no connected booking panel.

Live Gemma checks have now run on the user's installed Ollama 0.40.16 with `gemma4:e4b`. See the [fix log and measured results](../RAG_FIX_CHANGELOG.md) for exact model identity, timings, remaining limits, and before/after evidence. No model or application upgrade was performed during the fixes.

## Python integration

```python
from td_rag import RagRequest, buildPipeline
from td_rag.config import Settings

# Load once at application startup, outside the request event loop.
pipeline = buildPipeline(Settings())

# Inside an async service:
response = await pipeline.answer(
    RagRequest(question="What should I bring?", active_task="open_tfsa")
)
payload = response.model_dump(mode="json")
```

`RagRequest` accepts a question, optional active topic, optional active task, and at most six recent turns. Each text field is limited to 2,000 characters. The caller owns context; RAG stores no sessions. CLI context exists only until `/reset`, `/quit`, or process exit. An unsupported/ambiguous CLI turn clears both context fields. A definition sets `resolved_topic` without setting a task. Numbered clarification choices send an explicit complete question; the caller stores pending choices.

`RagResponse` contains status (`answered`, `clarification_needed`, `unsupported`), answer, resolved topic/task, question type, clarification choices, optional guidance, sources, optional booking suggestion, generation mode, warnings, and a provenance-specific notice. `RagError.code` identifies operational failures such as stale calibration or an unavailable index. The backend teammate must map these to HTTP contracts later.

Sources reference actual indexed chunks. The pipeline selects one document and the requested section. Procedure answers also include the overview to support their channel recommendation. Preparation selects only the checklist; definitions select only educational text and never suggest booking. Channel, checklist, source labels, and booking purpose come from the record. Gemma cannot replace them. Booking suggestions are advisory; only a separate booking service may confirm a booking.

`questions.py` maps a small set of common synonyms before semantic retrieval and removes explicit declarations of topics the user does not want. Actual negative questions remain intact. It also rejects requested details absent from the mock schema (for example, joint-account rules, delivery times, residency, deposits, branch hours, and accepted identity-document types). A relevant task record alone is not proof that it answers these details. These rules are deliberately limited; they are not general natural-language understanding. Extend the schema, reviewed content, scope checks, and evaluation together when adding such details.

## Checks

```bash
rag/.venv/bin/python -m pytest rag/tests -q
rag/.venv/bin/ruff check rag
rag/.venv/bin/ruff format --check rag
PYLINTHOME=.cache/pylint rag/.venv/bin/pylint --rcfile=.pylintrc --reports=n --score=n rag/src/td_rag rag/tests
```

Opt-in tests never download models:

```bash
RAG_TEST_EMBEDDINGS=1 HF_HUB_OFFLINE=1 rag/.venv/bin/python -m pytest rag/tests -m embeddings -q
RAG_TEST_OLLAMA=1 rag/.venv/bin/python -m pytest rag/tests -m ollama -q
rag/.venv/bin/python -m td_rag evaluate --generator ollama
```

Live evaluation fails if an answered case falls back to templates. Review generated prose against passages separately: source-ID validation does not prove factual agreement.

`regression.jsonl` contains 25 diagnostic questions, including four same-topic requests that previously returned unrelated procedures. These cases informed fixes and are not a new held-out benchmark. Calibration accepts development cases only. The opt-in retrieval tests check every acceptance and regression result, not only aggregate coverage. The combined development and acceptance splits each contain 56 cases. See [current results and limitations](../docs/rag-evaluation.md); prior validation logs are historical.

## macOS editable-install troubleshooting

If dependencies are installed but `import td_rag` fails, inspect the editable-install path file. In the test environment, macOS repeatedly marked this file `hidden`; Python then skipped it. Reinstalling alone did not fix that flag. With the tested Python 3.12 environment:

```bash
ls -lO rag/.venv/lib/python3.12/site-packages/__editable__.td_prebranch_rag-0.1.0.pth
chflags nohidden rag/.venv/lib/python3.12/site-packages/__editable__.td_prebranch_rag-0.1.0.pth
rag/.venv/bin/python -c 'import td_rag; print(td_rag.__file__)'
```

Removing the flag allowed imports in the same command session, but the flag reappeared in later tool sessions. Its cause remains unresolved. If it recurs, this command from the repository root explicitly selects the local source package while still using dependencies in `rag/.venv`:

```bash
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag chat --generator ollama
```

The same `PYTHONPATH=rag/src` prefix works for pytest and evaluation. It does not download models or install packages globally.

See [architecture and validation evidence](../docs/rag-architecture.md) and [knowledge-base rules](../knowledge_base/README.md).

## Hybrid search and source-backed definitions

```bash
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag ask 'What is TFSA?'
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag ask 'How do I open one?' --active-topic tfsa
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag search 'What is TFSA?' --explain
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag benchmark --split acceptance
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag ask 'What is TFSA?' --retrieval dense
```

`hybrid` is the default; `dense` and `bm25` are comparison modes. BM25 mode still computes a dense score for the common evidence gate, so it is not an embedding-free deployment mode. The benchmark uses template generation, reuses one loaded CPU model, warms each mode, and keeps the same development-derived thresholds. It writes all cases plus latency summaries to `.cache/rag/reports/acceptance-benchmark.json`. A zero benchmark exit code means the hybrid aggregate gate passed; inspect the other modes and individual cases separately. Individual evaluations include mode in their filenames.

`search` works before calibration and shows raw diagnostics. `search --explain` requires current calibration and labels each candidate as eligible, below the semantic floor, or the wrong section type. These labels are preliminary gates, not a promise to answer: scope, ambiguity and cross-topic checks also apply. RRF scores are ranking values, not probabilities.

The educational files contain authored summaries of reviewed public sources; no page is fetched during a question. Unknown or out-of-scope facts still receive refusal. The model does not supplement missing evidence with its training knowledge. Broad intent understanding, personalized advice, fraud support, a neural reranker and HTTP integration remain future work.

## Catalogue and appointment-action contract

The knowledge-base owner can add topics, tasks and record files through `knowledge_base/catalog.json`. The catalogue replaces fixed Python product/task lists. Keep using the existing Python entrypoints, `RagRequest` and `RagResponse`. Task/topic/purpose values are now validated string IDs; callers must not assume they are a fixed enum of seven tasks. Unknown or conflicting caller context returns clarification with no action. See the [authoring tools and templates](../knowledge_base/README.md#catalogue-and-authoring-tools).

The caller renders an appointment button whenever `booking_suggestion` is present:

```json
{
  "booking_suggestion": {
    "type": "suggest_booking",
    "label": "Request appointment",
    "purpose": "general_appointment",
    "source_ids": ["mock-appointment:overview:0", "mock-appointment:procedure:0"]
  }
}
```

This is a response excerpt, not an HTTP endpoint. On click, the caller passes `purpose` to its appointment feature. The caller maps catalogue task IDs to its supported appointment purposes; RAG does not supply a URL or execute a handler. It reports no slot, booking ID or confirmation. `booking_suggestion: null` means no appointment button from this response. Existing fields/type are unchanged; `label` is an additive application-owned field.

The RAG pipeline checks the retrieved procedure's action and conditions before it builds guidance. Both generators use this check. When a user asks where to replace a card without giving the reason, the pipeline returns the limited mock overview and asks about damage. In this case `guidance`, `resolved_task`, and `booking_suggestion` are null. A caller can show the sourced answer and retain the resolved topic. A new condition on a later turn can invalidate prior guidance. See the [coverage evaluation](../docs/rag-coverage-2026-11-29.md).

The action is emitted for supported explicit appointment requests or supported procedure/channel guidance that recommends a branch. General requests use the existing general-appointment record. Definitions, preparation-only questions, declined bookings, and unresolved requests do not emit it. RAG constructs the action from validated records before generation. Ollama cannot write its fields; a template fallback preserves it with a visible warning. A correct button action does not depend on every model response passing prose validation.

```mermaid
sequenceDiagram
    participant User
    participant Caller
    participant RAG
    participant Booking as Teammate booking feature
    User->>Caller: Request a branch appointment
    Caller->>RAG: RagRequest
    RAG-->>Caller: Answer, sources, booking_suggestion
    Caller-->>User: Request appointment button
    User->>Caller: Click button
    Caller->>Booking: Open feature with purpose
```

No frontend or backend integration is included in this package. See the [catalogue milestone report](../docs/rag-catalogue-validation.md).

### Catalogue migration

The index schema is version 3 and retrieval contract is `catalogue-sections-v3`. Existing content files, record IDs and current chunk IDs are preserved. Old indexes/calibration require explicit rebuilding; requests never migrate them automatically:

```bash
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag validate-kb
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag index
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag calibrate
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag evaluate --split acceptance
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag evaluate --split regression
```

Set `RAG_CATALOG_PATH` or use `--catalog PATH` for another catalogue. Record paths are relative to that catalogue's directory. Existing `Settings(corpus_path=..., education_path=...)` overrides remain supported with the default catalogue; combining them with a custom catalogue is rejected. New callers should use the catalogue instead. A running pipeline uses the validated catalogue loaded at startup; reload it after rebuilding to activate changes.
