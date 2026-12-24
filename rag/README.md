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
rag/.venv/bin/python -m td_rag evaluate --split compatibility
```

Review and commit changed calibration with the data change. Calibration always uses development cases; never lower thresholds to fit acceptance labels. Reports in `.cache/rag/reports/` record case IDs, model identity, corpus/evaluation hashes, modes, and fallback warnings. `search --explain` reports scores and evidence-gate decisions. Reports include both original and added cases in their dataset hash. Models, indexes, reports, and virtual environments are ignored by Git.

## Optional Ollama chat

After the one-time setup above, install Ollama and download the model once with `ollama pull qwen3:1.7b`. The normal workflow uses two terminals.

**Terminal 1** — Start the local server if it is offline.

```bash
ollama serve
```

**Terminal 2** — From the repository root, start chat and type at the prompt.

```bash
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag chat --generator ollama
```

Use `/sources` for the last reply's source URLs, chunk IDs, excerpts, versions and review dates. References are numbered by record. `/debug` toggles intent, generation mode, evidence IDs, fallback reasons and elapsed time. Use `--debug` at startup for the same diagnostics. `/reset` clears the conversation and sources. `/help` lists commands and `/quit` exits.

Python checks safety first. It handles clear requests and asks local Qwen for a possible interpretation of ambiguous messages, corrections and uncertain retrieval failures. Python verifies each match against the user's wording and the reviewed scope. If the user mentions a broken card without giving the type, the assistant can give conditional information and ask for the card type. This cannot start a replacement task or suggest a booking.

The default generator remains `template`. With `--generator ollama`, every non-safety turn is eligible for one writing call. Qwen generates short sentences from a constrained set of approved phrasings for each part. These constraints limit variation. Python supplies all mandatory details, ordered lists, citations and actions. The terminal displays one combined reply. Source labels distinguish public education from simulated procedures.

Warm-up loads the local models and checks structured-output support before the prompt. Chat uses a shared 6.5-second allowance for at most one interpretation and one writing call, with no in-turn retries. Writing requires at least three seconds left. A nine-second processing deadline leaves a second for output. Slow or invalid generation uses the prepared answer. A search timeout produces temporary unavailability. Cancellation stops waiting and may leave work running on the provider. Output flush, operating system scheduling and concurrent callers can affect the observed time.

Local settings are in `rag/.env.example`. Relative paths start at the repository root. The client uses loopback, ignores proxy settings, and keeps the model loaded for 15 minutes. Chat uses temperature zero, thinking off, a 4,096-token context and separate intent and writing limits. `RAG_GENERATION_TIMEOUT` can shorten the per-call deadline. A new `ask` process pays startup costs again.

## Verify a chat release

Run from the repository root with the local model prepared and Ollama running. Omit `--generator ollama` to use templates with the prepared embedding model.

```bash
export PYTHONPATH=rag/src HF_HUB_OFFLINE=1
rag/.venv/bin/python -m td_rag benchmark-latency --generator ollama --turns 120
rag/.venv/bin/python -m td_rag evaluate --split turn_development
rag/.venv/bin/python -m td_rag evaluate-turns --suite dialog-dev
rag/.venv/bin/python -m td_rag evaluate-turns --suite dialog --generator ollama --runs 3
rag/.venv/bin/python -m td_rag evaluate-turns --suite intent --generator ollama --runs 3
rag/.venv/bin/python -m td_rag evaluate-turns --suite quality --generator ollama --runs 3
rag/.venv/bin/python -m td_rag evaluate-turns --suite holdout --generator ollama --runs 3
rag/.venv/bin/python -m td_rag evaluate-turns --suite conversation --generator ollama --runs 3
rag/.venv/bin/python -m td_rag evaluate-turns --suite compound --generator ollama --runs 3
rag/.venv/bin/python -m td_rag evaluate-turns --suite concurrent --generator ollama
rag/.venv/bin/python -m td_rag.evaluation.experiments
```

`evaluate-turns` uses the same turn handler and output function as interactive chat. Each run writes a numbered JSON file in `.cache/rag/reports/`. The new dialogue sets contain 150 development and 200 frozen synthetic questions. The intent suite reuses 50 vague and correction cases and checks that live interpretation ran. The earlier quality and holdout sets each have 200 synthetic questions. The conversation suite carries context through 30 conversations of six turns each. The compound suite cycles twenty labelled messages over fifty turns. The concurrency diagnostic sends two and then four simultaneous questions to the same pipeline. Its result does not establish a service capacity guarantee.

`benchmark-latency` keeps the original 120-turn question mix, single-answer labels and display function for comparison. It retains the older single-answer generation policy for comparison. Use `evaluate-turns` for the current chat path. All timing suites start before request construction and end after output flush. They report startup, warm-up and Python memory separately. Timings overlap within a turn. A passing run requires a median below 6 seconds, 95th percentile below 9 seconds, every turn below 10 seconds, correct answers, and at least 90% valid generations when attempted. Python-only answers do not count as generations. See [results and limitations](../docs/rag-chat-evaluation.md).

## Python integration

```python
from td_rag import RagRequest, buildPipeline
from td_rag.config import Settings

# Load once. Run the awaits inside an async function.
pipeline = buildPipeline(Settings())
turn = await pipeline.answerTurn(
    RagRequest(question="What is a TFSA and how do I open one?")
)
print(turn.answer, turn.citations)
followup = await pipeline.answerTurn(
    RagRequest(question="What should I bring?", **turn.next_context.model_dump())
)
# On shutdown with Ollama, await pipeline.generator.client.aclose().
```

`ask` prints the JSON version of `RagTurnResponse`. Display `answer` with the ordered `citations`. Group chunks by record ID in first-appearance order. Read the validated evidence, notice, status and optional booking action from each element of `parts`. Use `intent_method` and `response_mode` for turn diagnostics. The Python method `answer(request)` still returns one `RagResponse` for existing callers. It can request an optional introductory explanation for a procedure while retaining the complete Python instructions. Use `answerTurn` for the chat generation policy and compound questions.

The caller owns `next_context`, including up to six messages of at most 2,000 characters each, the previous interpretation, the active topic and task, a pending question or numbered choices, a confirmed prerequisite and a booking decline. Reuse it only for that conversation. Safety events and `/reset` clear context. Two unrelated answers leave no implicit topic. A bare yes or no applies only to a pending condition. The CLI discards context at exit. Do not log or persist user messages.

`RagResponse` contains status (`answered`, `clarification_needed`, `unsupported`), answer, resolved topic/task, question type, clarification choices, optional guidance, sources, optional booking suggestion, generation mode, warnings, and a provenance-specific notice. `RagError.code` identifies operational failures such as stale calibration or an unavailable index. The backend teammate must map these to HTTP contracts later.

Guidance carries `alternative_channels` alongside the primary recommendation. Safety refusals use `unsupported` with `refusal_reason` and a separate `security_guidance` message. The CLI discards those turns. Callers must also discard them. Detection covers common patterns only. Never enter real banking information.

Sources reference actual indexed chunks. The pipeline selects one document and the requested section. Procedure answers also include the overview to support their channel recommendation. Preparation selects only the checklist; definitions select only educational text and never suggest booking. Channel, checklist, source labels, and booking purpose come from the record. The generator cannot replace them. Booking suggestions are advisory; only a separate booking service may confirm a booking.

`questions.py` maps a small set of common synonyms before semantic retrieval and removes explicit declarations of topics the user does not want. Actual negative questions remain intact. It also rejects requested details absent from the mock schema (for example, joint-account rules, delivery times, residency, deposits, branch hours, and accepted identity-document types). A relevant task record alone is not proof that it answers these details. These rules are deliberately limited; they are not general natural-language understanding. Extend the schema, reviewed content, scope checks, and evaluation together when adding such details.

## Implementation rules

Keep the request path simple. Add defensive checks only for a concrete safety risk or a reproduced bug. Use the existing Pydantic and evidence checks before adding validation. Cover each fix with a regression test and measure performance before adding a cache.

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

`regression.jsonl` contains 25 diagnostic questions, including four same-topic requests that previously returned unrelated procedures. These cases informed fixes and are not a new held-out benchmark. Calibration accepts development cases only. The opt-in retrieval tests check every acceptance and regression result, not only aggregate coverage. The original development and acceptance splits each contain 56 cases. Calibration also uses 20 conversation development questions. The two 200-case sets never enter calibration. The 14 compatibility cases retain the supplied mock labels. See [current results and limitations](../docs/rag-chat-evaluation.md).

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

The action is emitted for supported explicit appointment requests or supported procedure/channel guidance that recommends a branch. General requests use the existing general-appointment record. Definitions, preparation-only questions, declined bookings, and unresolved requests do not emit it. RAG constructs the action from validated records before generation. Ollama cannot write its fields; a template fallback preserves it and records a warning for diagnostics. A correct button action does not depend on every model response passing prose validation.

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

The index schema is version 3 and retrieval contract is `catalogue-sections-v4`. Existing content files, record IDs and current chunk IDs are preserved. Old indexes/calibration require explicit rebuilding; requests never migrate them automatically:

```bash
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag validate-kb
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag index
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag calibrate
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag evaluate --split acceptance
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag evaluate --split regression
rag/.venv/bin/python -m td_rag evaluate --split compatibility
```

Set `RAG_CATALOG_PATH` or use `--catalog PATH` for another catalogue. Record paths are relative to that catalogue's directory. Existing `Settings(corpus_path=..., education_path=...)` overrides remain supported with the default catalogue; combining them with a custom catalogue is rejected. New callers should use the catalogue instead. A running pipeline uses the validated catalogue loaded at startup; reload it after rebuilding to activate changes.
