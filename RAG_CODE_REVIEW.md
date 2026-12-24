# How the current RAG works: a beginner's code walkthrough

> Historical snapshot: this walkthrough describes the code before the subsequent fixes. Keep it as the original beginner review. Query normalization, detail coverage, prompt/history handling, Ollama format negotiation, and validation have since changed. Use [RAG_FIX_CHANGELOG.md](RAG_FIX_CHANGELOG.md) for current behavior, exact changed lines, reasons, and new test results, and [rag/README.md](rag/README.md) for current commands.

This guide describes the code that is currently in this repository, not an ideal future system. It follows the application from a JSON knowledge record to the answer printed in your terminal. It also explains the current limitations.

The review included reading the source code, inspecting the cached model configuration and vector index, and running local BGE retrieval with network access disabled. It did not change application code, rebuild the index, tune thresholds, or call Gemma.

## 1. Start with these five facts

1. **Yes, the system chunks the knowledge base.** It splits each banking procedure into overview, procedure, and preparation sections. Long sections can produce additional chunks.
2. **Yes, the system creates embeddings.** BGE converts each chunk into a vector of 384 numbers. It also converts your question into a vector so the two can be compared.
3. **The stored vectors represent passages, not individual words.** Token representations exist inside the model, but the search index stores one vector for each chunk.
4. **Gemma does not perform retrieval.** BGE finds relevant material. Gemma is an optional second model that writes an answer from the selected material.
5. **The application also contains hard-coded rules.** Some questions are rejected before embedding search. Other rules select the task, response section, or appointment suggestion.

Therefore, the current implementation combines rule-based routing, semantic retrieval, and either template output or local LLM generation. It does not ask Gemma to freely answer every banking question.

## 2. A small glossary

| Term | Meaning in this project |
| --- | --- |
| RAG | Retrieval-Augmented Generation: find supporting information, then use it to produce an answer. |
| Knowledge base / corpus | The collection of banking records in the JSON file. |
| Record | One complete authored banking procedure, such as opening a sample TFSA. |
| Chunk | A smaller section of a record used for search. |
| Token | A model input unit: often a word part or punctuation mark. It is not always a whole word. |
| Embedding / vector | A list of numbers produced by a model to represent text for comparison. |
| Dimension | One position in a vector. BGE-small produces 384 positions. |
| Index | The saved vectors and the metadata that connects them back to source text. |
| Query | The text submitted to the search operation. It may include task context added by the application. |
| Similarity | A numerical measure of how closely a query vector aligns with a document vector. |
| Intent | The banking task the application thinks you are asking about. |
| Facet | The part of a procedure requested: overview, procedure, or preparation. |
| Inference | Running a trained model on new input. |
| Training | Changing model weights using examples. This project does not train either model. |
| Calibration | Selecting retrieval thresholds using labelled development questions. This does not train the embedding model. |
| Provenance | A label describing where information comes from. All current policies have mock provenance. |
| Fallback | An alternative response used when the optional model path fails. |

## 3. Where this code fits in the project

```mermaid
flowchart LR
    subgraph Web[Existing web demonstration]
        UI[Next.js frontend] --> Scripts[Frontend scripts and React state]
    end
    subgraph Local[Current standalone RAG]
        CLI[Python CLI or Python caller] --> Pipeline[RAG pipeline]
        KB[Mock knowledge base] --> Pipeline
        Pipeline --> BGE[Local BGE model]
        Pipeline --> Ollama[Optional local Ollama server]
        Ollama --> Gemma[Gemma 4 E4B]
    end
    Backend[Backend drafts: inactive]
```

There is currently no connection between the web demonstration and this Python pipeline. Starting the Next.js page does not start RAG. Starting `ollama serve` does not start FastAPI or Next.js.

The old files under `backend/app/services/rag/` are preserved drafts. They are not the active implementation described here. Read the top-level `rag/src/td_rag/` package instead.

The important directory structure is:

```text
knowledge_base/
  mock/banking_tasks.json       Authored sample banking procedures
  evaluation/
    development.jsonl          Questions used to select thresholds
    acceptance.jsonl           Questions used to evaluate frozen settings

rag/
  pyproject.toml               Python package and dependency declarations
  constraints.txt              Tested dependency versions
  .env.example                Example configuration
  calibration.json            Saved retrieval thresholds
  src/td_rag/
    __main__.py               Entry point for python -m td_rag
    cli.py                    Command parsing and terminal conversation
    runtime.py                Loads resources and builds the pipeline
    config.py                 Paths, model settings, and size limits
    schemas.py                Data structures and input validation
    interfaces.py             Contracts for replaceable components
    intent.py                 Task, topic, and follow-up rules
    pipeline.py               Main answer orchestration
    ingestion/
      loader.py               Reads and validates JSON records
      chunker.py              Splits records into source sections
    retrieval/
      embeddings.py           Downloads/loads BGE and encodes text
      vector_index.py         Saves and loads the local vector index
      retriever.py            Computes and ranks similarity scores
    generation/
      template.py             Builds deterministic answers from records
      prompts.py              Prepares Gemma's bounded input
      ollama.py               Calls Ollama and checks its response
    evaluation/
      metrics.py              Evaluation input/output structures
      runner.py               Retrieval evaluation and calibration
  tests/                      Unit tests and optional real-model tests

.cache/rag/                   Local generated artifacts, ignored by Git
  embedding.json              Location and revision of the prepared BGE model
  models/                     Downloaded BGE model files
  index/                      Vector snapshots and source metadata
  reports/                    Evaluation reports
```

`rag/.venv/` contains Python packages. `.cache/rag/models/` contains model files. Ollama normally stores Gemma separately under `~/.ollama/models/`. These are three different things.

## 4. There are two main processes

Preparation happens before questions can be answered. Question processing happens each time you ask something.

```mermaid
flowchart TD
    subgraph Prep[Preparation: when sources or model change]
        JSON[JSON records] --> Validate[Validate records]
        Validate --> Chunk[Split into chunks]
        Chunk --> Encode[BGE encodes each chunk]
        Encode --> Save[Save vectors and source metadata]
    end
    subgraph Query[Question processing]
        Question[User question and context] --> Rules[Check topic and task rules]
        Rules --> Search[Embed query and compare with saved vectors]
        Save --> Search
        Search --> Select[Select one supported procedure]
        Select --> Expand[Read its complete indexed sections]
        Expand --> Generate[Build template or call Gemma]
        Generate --> Reply[Answer with mock sources]
    end
```

The second diagram shows the successful route. Several checks can stop it and return `unsupported` or `clarification_needed` before generation.

The application does **not** recompute all document embeddings for every question. Those vectors are built by the `index` command and reused. A query embedding is computed for each search.

## 5. Review the knowledge records first

Read [banking_tasks.json](knowledge_base/mock/banking_tasks.json), then [schemas.py](rag/src/td_rag/schemas.py), particularly `KnowledgeRecord`.

The current JSON file contains seven records:

| Record ID | Task | Mock recommended channel |
| --- | --- | --- |
| `mock-chequing` | Open a chequing account | Online |
| `mock-debit` | Replace a damaged debit card | Branch |
| `mock-tfsa` | Open a TFSA | Branch |
| `mock-cash` | Withdraw cash | ATM |
| `mock-balance` | Check a balance | Online |
| `mock-access` | Get help with online access | Phone |
| `mock-appointment` | Prepare a general appointment | Branch |

These are fictional demonstration procedures. They are not verified bank requirements.

Here is a shortened view of one record. The omitted fields are still required by the actual schema:

```json
{
  "id": "mock-chequing",
  "title": "Open a sample chequing account",
  "task": "open_chequing",
  "keywords": ["chequing", "checking", "everyday account"],
  "recommended_channel": "online",
  "provenance": "mock"
}
```

The fields have different jobs:

| Fields | How the current code uses them |
| --- | --- |
| `id`, `task` | Connect chunks to their record and group search results. |
| `title` | Included in chunk headings and source references. |
| `content`, `channel_reason` | Become overview text. |
| `steps` | Become numbered procedure text and structured response steps. |
| `preparation_checklist` | Becomes preparation text and the response checklist. |
| `recommended_channel` | Copied into the structured guidance. The field itself is not separately embedded. |
| `appointment_purpose` | Helps construct a booking suggestion. |
| `provenance`, `review_status` | Validate that the record is an approved sample, not an official policy. |
| `source_reference` | Returned as source metadata; it is not fetched as a URL. |
| `version` | Part of the record data and therefore part of its corpus hash. |
| `keywords` | Validated and included in the corpus hash, but **not used for embedding, ranking, or task matching**. |

That last row matters. The hard-coded patterns in `intent.py` do not come from the record's `keywords` list. Adding more words to that list alone does not improve search in this implementation. It does change the corpus hash, so it can still require an index rebuild.

### What validates these records?

In [loader.py](rag/src/td_rag/ingestion/loader.py), `loadRecords()` uses Pydantic to convert JSON into `KnowledgeRecord` objects. Pydantic is a library that checks whether data follows the expected structure.

The loader checks required fields, supported tasks/channels, extra fields, empty records, duplicate IDs, blank list entries, mock provenance, and sample review status. A draft record is not accepted into the active corpus.

It checks structure, not banking truth. Writing `sample_reviewed` does not prove that a procedure is correct or official.

`corpusHash()` creates a SHA-256 digest of the canonical record data. Think of this as a change detector. If the records change, the hash changes and the old index is rejected on the next load.

## 6. Yes, it chunks: exactly how

Read [chunker.py](rag/src/td_rag/ingestion/chunker.py), function `chunkRecords()`.

For each record, it constructs three sections:

```python
sections = {
    "overview": [record.content, record.channel_reason],
    "procedure": [f"{i}. {step}" for i, step in enumerate(record.steps, 1)],
    "preparation": record.preparation_checklist,
}
```

It adds a heading to every chunk:

```text
title | task | facet
```

For example, the stored first chunk currently contains:

```text
Open a sample chequing account | open_chequing | overview
In this fictional procedure, start a chequing account application in the online banking demo.
The sample account-opening flow can start online.
A simulated branch appointment is an alternative if you want help.
```

Its ID is `mock-chequing:overview:0`:

- `mock-chequing` identifies the parent record.
- `overview` identifies the section.
- `0` identifies the first chunk within that section.

The chunker counts tokens with the actual BGE tokenizer. It keeps a chunk within **384 tokens, including its heading and tokenizer special tokens**. It accumulates sentences until another sentence would exceed that limit, then starts another chunk.

If a single sentence is too large, the chunker raises `oversized_sentence`. It asks the author to shorten that sentence rather than silently cutting it off.

```mermaid
flowchart LR
    Record[One banking record] --> Overview[Overview section]
    Record --> Procedure[Procedure section]
    Record --> Preparation[Preparation section]
    Overview --> C1[overview:0]
    Procedure --> C2[procedure:0]
    Procedure -. If too long .-> C3[procedure:1]
    Preparation --> C4[preparation:0]
```

With the current short records, each section fits in one chunk. The inspected index therefore contains **7 records × 3 sections = 21 chunks**.

This is section-based chunking, with a simple regular expression for sentence boundaries. It is not a PDF parser or a sophisticated document-layout parser. It does not use overlapping windows. Chunk IDs are repeatable for the same input, but adding text can shift the numeric suffixes when splitting changes.

## 7. Yes, it embeds text: what that means

Read [embeddings.py](rag/src/td_rag/retrieval/embeddings.py), especially `LocalEmbedder.load()`, `encode()`, and `countTokens()`.

The embedding model is `BAAI/bge-small-en-v1.5`. Sentence Transformers is the Python library that runs it. The current code loads the cached model on the CPU with network downloads disabled for inference.

### Step 1: Tokenize the text

The tokenizer converts text into smaller pieces and then into token IDs. The cached tokenizer uses WordPiece.

During this review, this input:

```text
How do I open a chequing account?
```

produced these visible tokens before the special start/end tokens were added:

```text
how | do | i | open | a | che | ##quin | ##g | account | ?
```

`##` marks a piece that continues a word. This is why token count and word count are not the same.

### Step 2: Run the trained transformer

The model converts token IDs into internal numerical representations, then updates those representations using the surrounding text. Attention is the mechanism that allows a token's representation to depend on other tokens.

You do not implement those transformer layers yourself. `SentenceTransformer` runs the downloaded model weights. The inspected BGE configuration has a BERT encoder with 12 layers and a hidden size of 384.

This is inference, not training. The banking records do not modify the weights.

### Step 3: Produce one vector for the whole passage

The cached pooling configuration has `pooling_mode_cls_token: true`. It selects the final representation associated with the special `[CLS]` token as the passage representation. Other embedding models may average token representations; this particular cached model uses CLS pooling.

The result is one list of **384 floating-point numbers** for the input passage.

### Step 4: Normalize the vector

The code calls:

```python
self.model.encode(
    inputs,
    normalize_embeddings=True,
    show_progress_bar=False,
)
```

Normalization scales the vector so its mathematical length is 1. It does not turn it into a probability. The application converts the result into NumPy `float32` values and validates/normalizes vectors again at the index boundary.

The first six numbers of the first stored chunk vector, rounded for display, were:

```text
[0.00731, -0.02769, 0.01720, 0.01462, -0.03595, 0.01317, ...]
```

There are 378 more numbers. A dimension is not a named banking feature such as “credit card” or “branch.” The model learned a distributed representation; meaning is encoded across many dimensions.

```mermaid
flowchart LR
    Text[Chunk text] --> Tokens[WordPiece tokens and IDs]
    Tokens --> Model[Trained BGE transformer]
    Model --> CLS[CLS passage representation]
    CLS --> Normalize[Normalize vector length]
    Normalize --> Vector[384 numbers for this chunk]
```

### Three limits that are easy to confuse

| Number | Meaning |
| --- | --- |
| 384 chunk tokens | Application limit for the input text of one chunk. |
| 384 dimensions | Number of values in each output embedding. |
| 512 model tokens | The loaded BGE model's maximum input sequence length. |

The first two happen to be equal. They measure different things. A ten-token passage still produces a 384-dimensional vector.

### Are questions embedded differently?

Questions use the same model and the same vector space, but the application prepends a BGE search instruction:

```text
"Represent this sentence for searching relevant passages: "
```

This happens only when `encode(..., query=True)` is called. Document chunks do not receive this prefix.

The code checks that the complete model input fits before encoding. A very long question can pass the 2,000-character API limit but still exceed the model's token limit and fail with `query_too_long`.

## 8. What is saved in the index?

Read [vector_index.py](rag/src/td_rag/retrieval/vector_index.py).

The inspected vector matrix has this shape:

```text
(21, 384)
  |    |
  |    +-- 384 numerical values per chunk
  +------- 21 chunks
```

Row zero is the vector for chunk zero. The corresponding chunk metadata stores its source record, task, facet, ID, and text. This relationship allows the application to turn a numerical search result back into a readable citation.

Each saved snapshot has:

| File | Contents |
| --- | --- |
| `vectors.npy` | The numerical matrix. |
| `chunks.json` | Chunk text and source metadata in matching order. |
| `manifest.json` | Corpus/model/chunker identifiers, dimensions, count, and file checksums. |
| `CURRENT` in the parent folder | The name of the selected snapshot directory. |

The model weights themselves are not stored in `vectors.npy`. They are separate files under the model cache.

`VectorIndex.save()` writes a new snapshot before replacing the `CURRENT` pointer. This prevents readers from selecting a partially written snapshot. Old snapshots are retained.

`VectorIndex.load()` checks identity, checksums, shape, and usable numeric values. It loads NumPy data with `allow_pickle=False`. A missing or stale index produces a rebuild error rather than quietly answering from old data.

There is no vector database service such as Chroma or Pinecone. For 21 chunks, a local matrix is enough.

## 9. Follow a command into the code

Suppose you run:

```bash
rag/.venv/bin/python -m td_rag chat --generator ollama
```

The call path is:

```text
__main__.py
  -> cli.main()
     -> parse command-line arguments
     -> create Settings
     -> cli.runCommand()
        -> runtime.buildPipeline()
        -> cli.interactiveChat()
           -> create RagRequest for each question
           -> await pipeline.answer(request)
           -> display response and update temporary context
```

In [runtime.py](rag/src/td_rag/runtime.py), `buildPipeline()`:

1. Loads validated knowledge records.
2. Loads the prepared BGE model.
3. Computes the current corpus hash.
4. Loads the matching index.
5. Loads the matching calibration settings.
6. Selects the template or Ollama generator.
7. Constructs a `RagPipeline` with these shared resources.

This happens once when the CLI chat starts. It does not reload BGE for each turn. Starting a separate `ask` process loads resources again.

Settings come from defaults, optional `rag/.env` values, environment variables, and explicit overrides. The CLI generator flag is an explicit override. Merely running Ollama does not switch the RAG app out of template mode.

## 10. Follow one question through `answer()`

The main method is `RagPipeline.answer()` in [pipeline.py](rag/src/td_rag/pipeline.py).

### 10.1 Validate the request

`RagRequest` in `schemas.py` allows a question, optional `active_task`, and a bounded history list. It rejects extra fields and invalid values. Questions must contain text and cannot exceed 2,000 characters.

Validation checks the input's structure. It does not decide whether a banking question is answerable.

### 10.2 Resolve topic, task, and question type

`resolveIntent()` in [intent.py](rag/src/td_rag/intent.py) uses regular expressions. It is not an LLM classifier.

For example:

- `chequing`, `checking`, and `everyday account` suggest `open_chequing`.
- `TFSA` suggests `open_tfsa`.
- `bring` and `documents` select the preparation facet.
- `online`, `branch`, and `phone` can select the overview facet.
- Other supported questions default to the procedure facet.

It also detects multiple tasks, booking requests, known unsupported topics, and short follow-ups.

The pipeline returns early if a topic is blocked, multiple tasks are detected, or a preparation question has no identifiable task. These routes do not call BGE search or Gemma during normal answering.

### 10.3 Add explicit follow-up context

If the active task is `open_tfsa` and you ask “What should I bring?”, the search query becomes:

```text
open tfsa: What should I bring?
```

This is simple string construction. Gemma is not rewriting the question. The application does not infer the active task by reading the entire chat history; the caller supplies that separate field.

### 10.4 Embed the query and rank chunks

In [retriever.py](rag/src/td_rag/retrieval/retriever.py), the important operations are:

```python
vector = normalizeVectors(self.embedder.encode([query], query=True))[0]
scores = self.index.vectors @ vector
indices = np.argsort(-scores, kind="stable")[:TOP_CHUNKS]
```

Read them as:

1. Encode the query into one normalized vector.
2. Compare that vector with every stored chunk vector.
3. Sort scores from highest to lowest.
4. Return the best five chunks.

`@` is NumPy matrix multiplication. Because the vectors have length 1, the dot product gives cosine similarity:

```text
score = document[0] * query[0]
      + document[1] * query[1]
      + ...
      + document[383] * query[383]
```

Similar meanings can produce similar vectors even when the wording differs. This is semantic retrieval, not exact word matching. It is still an approximation and can return unrelated text.

“Exact search” here means that every stored vector is compared rather than using an approximate nearest-neighbor algorithm. It does not mean exact keyword matching.

### 10.5 Apply thresholds and choose one record

The current [calibration.json](rag/calibration.json) contains:

```json
{
  "min_score": 0.64,
  "task_margin": 0.1
}
```

This is only an excerpt; the file also binds these settings to the model, corpus, and development-data hash.

The pipeline:

1. Removes hits below `0.64`.
2. Returns unsupported if no hits remain.
3. Groups the remaining hits by task, using each task's best score.
4. Requires the best task to agree with an explicit task hint, if one exists.
5. When no task hint exists and more than one task remains, requires a gap of at least `0.1` between the best two tasks. Otherwise it asks for clarification.
6. Requires the surviving hits for the selected task to belong to one record. Multiple records cause clarification.

The margin is not applied to every question. It applies to the unknown-task case described above, after low-score filtering.

A score of `0.64` does not mean “64% certain.” It is a similarity cutoff selected on this small development set.

### 10.6 Expand the selected record

This is an important implementation detail: the pipeline does not pass only the top five retrieved chunks to generation.

After selecting a record, it gathers **all indexed chunks belonging to that record**, even sections whose scores were below the threshold. This supplies the overview, steps, and preparation list together.

Consequently, your answer can display three sources although only one source chunk passed the retrieval cutoff. This is intentional record expansion, not evidence that all three sections independently scored highly.

The pipeline copies structured guidance directly from the record. Gemma does not choose the recommended channel or rewrite the structured checklist.

The configuration name `MAX_SOURCES = 3` can be misleading: it currently limits distinct records used by the evaluation recall metric. It does not cap the final response to three chunks. A longer selected record could have more source chunks, subject to the evidence size check.

### 10.7 Construct a response and optional booking suggestion

The pipeline creates a template answer first. It also adds source references and structured guidance.

A booking suggestion can be created when you explicitly request one or when a record has an appointment purpose and recommends a branch. It contains a purpose and supporting source IDs. It cannot reserve a time or confirm an appointment.

Finally, the pipeline passes the prepared response to the configured generator.

## 11. Template mode and Gemma mode

```mermaid
flowchart TD
    Base[Selected record and canonical template response] --> Mode{Configured generator}
    Mode -->|template| Return[Return template unchanged]
    Mode -->|ollama| Prompt[Build and size-check prompt]
    Prompt --> HTTP[Send request to local Ollama]
    HTTP --> Check{Output accepted?}
    Check -->|Yes| Prose[Use model prose and preserve structured guidance]
    Check -->|No| Fallback[Return template with fallback warning]
    Prompt -->|Too large| Fallback
    HTTP -->|Connection or timeout error| Fallback
```

### Template mode

Read [template.py](rag/src/td_rag/generation/template.py).

`templateAnswer()` selects a fixed format:

| Facet | Template text |
| --- | --- |
| `preparation` | Sample preparation checklist. |
| `overview` | Sample channel and channel reason. |
| `procedure` | Record content and numbered steps. |

It adds the mock notice and, when appropriate, a statement that no booking has been made. `TemplateGenerator.generate()` simply returns that assembled response.

Template mode still uses BGE semantic retrieval. It is not a lookup of an exact scripted question. However, the final language is assembled by Python; it is not generated by an LLM.

### Ollama/Gemma mode

Read [prompts.py](rag/src/td_rag/generation/prompts.py) and [ollama.py](rag/src/td_rag/generation/ollama.py).

`buildMessages()` constructs:

- A system instruction to explain mock procedures using supplied evidence only.
- A JSON payload containing the question, bounded history, selected source passages, and expected response schema.

Gemma receives readable source text. It does **not** receive the BGE vectors or inspect the NumPy index. It also does not receive the entire knowledge base by default.

The adapter sends this payload to the local Ollama `/api/chat` endpoint with `gemma4:e4b`, schema output, streaming disabled, temperature zero, and bounded context/output settings.

The expected model output has only two fields:

```json
{
  "answer": "An explanation based on the supplied passages.",
  "source_ids": ["mock-chequing:overview:0"]
}
```

The code checks the HTTP result, completion status, JSON structure, Pydantic schema, and cited IDs. It also rejects certain words associated with authority or booking claims.

If the response passes, the application uses the model's prose while preserving its own guidance, source metadata, booking suggestion, and mock notice. Gemma's source ID list is checked, but the final response still includes all source chunks assembled for the selected record. There is no sentence-by-sentence citation verifier.

### What does `ollama_fallback` mean?

It means the optional generation path did not produce an accepted answer. Causes can include:

- Server unavailable or model missing.
- Connection/read timeout or total generation timeout.
- Prompt rejected before any HTTP call because it is too large.
- Incomplete response, invalid JSON, or invalid schema.
- An invented source ID.
- Text rejected by the output keyword filter.

All these cases currently produce the same warning. The warning therefore does not identify the cause of your specific failure.

An unsupported question can show `Mode: template` without a fallback warning. In that case, the response may have returned before the generator was called at all.

## 12. Your actual terminal examples, traced

### Example A: “do i need to go to bank to open a new credit card?”

1. `RagRequest` accepts the text.
2. `resolveIntent()` finds `credit card` in the hard-coded unsupported pattern.
3. It returns `unsupported=True`.
4. `RagPipeline.answer()` returns “The mock knowledge base does not cover this question.”
5. No query embedding, vector search, or Gemma call happens on this answer path.

The current corpus also has no credit-card record, but the immediate cause of the response is the rule. Adding a credit-card document alone would not remove that rule.

### Example B: “chequing”

A read-only local run during this review produced these scores, rounded to four decimals:

| Rank | Chunk | Similarity | Passes 0.64? |
| --- | --- | --- | --- |
| 1 | `mock-chequing:overview:0` | 0.6605 | Yes |
| 2 | `mock-chequing:preparation:0` | 0.6177 | No |
| 3 | `mock-chequing:procedure:0` | 0.6166 | No |
| 4 | `mock-appointment:overview:0` | 0.4756 | No |
| 5 | `mock-balance:overview:0` | 0.4571 | No |

The task rule suggests `open_chequing`. The top surviving hit agrees, so the pipeline selects `mock-chequing`. It then expands that record to all three sections. That is why you see three source lines.

The question has no preparation/channel marker, so its facet defaults to `procedure`. The template therefore displays the numbered opening steps.

In your transcript, the fallback warning means the configured Ollama generator did not supply an accepted answer. The displayed result is the already-prepared template. The transcript alone cannot tell us why Gemma's path failed.

The measured no-history prompt for “chequing” was 1,848 bytes, below the current 3,072-byte prompt budget. That checks one possible failure condition for a fresh request; it does not diagnose the earlier request with its history or model response.

### Example C: a follow-up

```mermaid
sequenceDiagram
    actor User
    participant CLI
    participant Pipeline
    participant Search as BGE search
    User->>CLI: How do I open a TFSA?
    CLI->>Pipeline: question, no active task
    Pipeline->>Search: Search TFSA opening question
    Pipeline-->>CLI: resolved_task = open_tfsa
    CLI->>CLI: Retain active task in memory
    User->>CLI: What should I bring?
    CLI->>Pipeline: question, active_task = open_tfsa
    Pipeline->>Search: open tfsa: What should I bring?
    Pipeline-->>CLI: Preparation checklist with mock sources
    CLI-->>User: Display answer
```

The CLI retains at most six **messages**, not six complete question/answer pairs. It passes bounded history to the optional generator, but retrieval uses the current question and explicit active task rather than all previous messages.

`/reset`, `/quit`, or process exit clears in-memory conversation state. An unsupported or ambiguous answer clears the active task in the CLI, though recent messages remain in its bounded history. The model does not learn permanently from the conversation.

## 13. What calibration and evaluation actually do

Read [runner.py](rag/src/td_rag/evaluation/runner.py) and [metrics.py](rag/src/td_rag/evaluation/metrics.py).

The repository has 30 development and 30 acceptance cases. Each case states a question, optional task context, expected status, and expected record for answerable questions. Labels are used by the evaluator, not passed as answers to the model.

`calibrate()` searches threshold values from `0.50` through `1.00`, in steps of `0.01`, and margins from `0.00` through `0.10`, in steps of `0.02`.

It caches actual search results, tries the combinations using template generation, excludes settings that give incorrect answers or invalid sources on development cases, then prefers the highest status accuracy. Ties prefer a higher threshold and wider margin. It does not update BGE or Gemma weights.

The ordinary answer path validates the calibration's model and corpus identity. The development hash is stored for traceability; loading does not re-read the development file to check that hash. Changes to routing behavior can still require recalibration even when the corpus hash has not changed.

Evaluation separates several questions:

| Metric | Question it answers |
| --- | --- |
| Recall at 3 | Was the expected record among up to three distinct records represented in the five returned chunks? |
| Answer coverage | How many answerable cases received the expected answer status and source record? |
| Status accuracy | How often did response status and, when required, source selection match the label? |
| Wrong/unsupported answers | Did the pipeline answer a case it should not, or select the wrong record? |
| Source validity | Do source IDs/text and structured guidance match the indexed records? |

The evaluation recall is computed on raw search results. That is separate from whether `answer()` accepts the evidence. The evaluator can run a raw search for a case that normal answering would reject before search.

The current pass condition requires at least 90% retrieval recall and 90% answerable coverage, no wrong or unsupported answers, valid sources/guidance, and correct handling of non-answerable cases. It permits some conservative refusals on answerable cases; passing does not mean every question was answered.

A passing evaluation does not prove that generated prose is factual. The automated checks mostly verify routing, retrieval, source metadata, and structured guidance. Live Gemma prose needs comparison with the source text as a separate review.

The implementation run previously reported 45 tests passed and one live Gemma test skipped. Those were earlier results, not a new full-suite run for this document. The stored acceptance results had 20/20 retrieval recall and 19/20 correct answerable responses, with one conservative refusal. They concern a small authored mock dataset, not real banking accuracy.

## 14. Beginner-oriented code review findings

These observations distinguish working mechanisms from limitations. No fixes were made as part of this documentation task.

| Finding | Why it matters | Improvement to consider |
| --- | --- | --- |
| BGE search is real semantic retrieval. | Similar wording does not need an exact keyword match. | Keep a paraphrase dataset when expanding content. |
| Unsupported topics are hard-coded. | A new supported record can still be blocked before retrieval. | Make supported scope explicit in content/configuration and test it. |
| JSON `keywords` are unused by retrieval. | Adding keywords creates no direct ranking benefit. | Remove the misleading field or deliberately integrate it with evaluation. |
| The chosen record is expanded in full. | A low-scoring section can still appear in the final evidence. | Make question-to-section support more precise as records grow. |
| Similarity and rules do not prove question coverage. | A question can be related to a task yet ask for a detail absent from its record. | Add same-topic unsupported cases and stronger evidence checks. |
| The output filter ignores negation. | “This is not verified TD policy” contains `verified` and can be rejected. | Replace broad keyword rejection with checks that distinguish claims from disclaimers. |
| Fallback reasons are collapsed into one warning. | A server failure looks like a validation failure. | Return safe, distinct error codes without logging personal conversation text. |
| Prompt budgeting uses UTF-8 bytes as a conservative estimate. | It is not Gemma token counting and can reject requests earlier than necessary. | Measure the model's token budget or reduce history before fallback. |
| History and evidence have separate size limits. | A long conversation can change whether the same question reaches Gemma. | Test repeated follow-ups and expose context-limit fallbacks. |
| The task schema is a fixed list. | New task types require code changes, not only JSON edits. | Decide whether task identifiers should remain closed or become data-driven. |
| Multiple records for one task can cause clarification. | Adding alternative procedures can increase refusals. | Add explicit applicability conditions before expanding the corpus this way. |
| Citations are validated identifiers, not proof of every sentence. | A model can cite a real source and still write an unsupported claim. | Review factual agreement and add targeted generation evaluations. |
| Source/index resources are loaded at startup. | Editing JSON does not update an already-running chat process. | Rebuild, recalibrate if needed, and restart the process. |
| Resources and algorithms are modular. | Retrieval or generation can change without rewriting the frontend contract. | Preserve these boundaries during backend integration. |

### Why the broad output filter is a real bug

The adapter currently rejects model prose containing:

```text
confirm... | booked | reserved | scheduled | verified | official
```

It does not understand whether those words are negated. Thus, a harmless disclaimer can cause fallback. The application-added mock notice is appended after this check, so the notice itself does not trigger rejection; the problem is when Gemma puts similar wording inside its own answer.

### Why “make the knowledge base better” is necessary but insufficient

A good record supplies complete, clear information. The surrounding code still determines whether the question is allowed, which record is selected, and whether the generated response is accepted.

For a new credit-card task, the present design requires at least a reviewed mock record, a supported task identifier, corresponding routing changes, removal or refinement of the credit-card block, new development/acceptance cases, a rebuilt index, and matching calibration. Expanding an existing supported procedure is simpler, but still requires index maintenance.

## 15. How to inspect the system yourself

Run these commands from the project root. These are instructions for you; they were not all run while writing this guide.

### Initial setup, if needed

```bash
python3.12 -m venv rag/.venv
rag/.venv/bin/python -m pip install -c rag/constraints.txt -e './rag[dev,embeddings]'
rag/.venv/bin/python -m td_rag prepare
rag/.venv/bin/python -m td_rag index
```

`-e` installs the local package in editable mode: Python imports this repository's source files. You do not need to reinstall after every source-code edit.

During this review, the selected `rag/.venv` could import the model libraries but a direct import of `td_rag` failed. The inspection used a temporary `PYTHONPATH=rag/src` to read and run the source without changing the environment. If you see `No module named td_rag`, use the editable-install command above with the same Python executable that runs the CLI. No package reinstall was performed for this document.

### See raw retrieval results

```bash
rag/.venv/bin/python -m td_rag search 'chequing'
```

This prints five chunk matches and scores. **It bypasses the topic and answer checks in `RagPipeline.answer()`.** Even an unsupported query can have nearest matches. A search result is not permission to answer it.

### Compare with the complete answer path

```bash
rag/.venv/bin/python -m td_rag ask 'chequing' --generator template
rag/.venv/bin/python -m td_rag ask 'Can I open a credit card?' --generator template
```

### Supply a follow-up task explicitly

```bash
rag/.venv/bin/python -m td_rag ask 'What should I bring?' --active-task open_tfsa --generator template
```

### Run interactive mode

```bash
rag/.venv/bin/python -m td_rag chat --generator template
```

Use `/reset` to start a fresh conversation. To test optional generation, first ensure the local Ollama server is running and `gemma4:e4b` is installed, then use `--generator ollama`.

### After editing knowledge records

```bash
rag/.venv/bin/python -m td_rag index
rag/.venv/bin/python -m td_rag calibrate
rag/.venv/bin/python -m td_rag evaluate --split development
rag/.venv/bin/python -m td_rag evaluate --split acceptance
```

Restart the chat afterward. Do not tune thresholds repeatedly against acceptance failures and still describe that same dataset as independent. Ask the QA teammate for fresh cases when needed.

### Run behavioral checks

```bash
rag/.venv/bin/python -m pytest rag/tests -q
RAG_TEST_EMBEDDINGS=1 HF_HUB_OFFLINE=1 rag/.venv/bin/python -m pytest rag/tests -m embeddings -q
RAG_TEST_OLLAMA=1 rag/.venv/bin/python -m pytest rag/tests -m ollama -q
```

The ordinary tests use fake embeddings and mock HTTP responses. This checks application behavior without model downloads. The opt-in embedding test checks real BGE retrieval. The opt-in Ollama test requires a functioning model server and fails if the answer falls back to templates.

## 16. Suggested reading order for your own review

Read a small piece of data first, then trace how each function transforms it:

1. [banking_tasks.json](knowledge_base/mock/banking_tasks.json): choose the chequing record.
2. [schemas.py](rag/src/td_rag/schemas.py): understand `KnowledgeRecord`, `Chunk`, `RagRequest`, and `RagResponse`.
3. [loader.py](rag/src/td_rag/ingestion/loader.py): see how JSON becomes validated objects.
4. [chunker.py](rag/src/td_rag/ingestion/chunker.py): follow one record into three sections.
5. [embeddings.py](rag/src/td_rag/retrieval/embeddings.py): find where text becomes vectors.
6. [vector_index.py](rag/src/td_rag/retrieval/vector_index.py): connect a vector row to a source chunk.
7. [retriever.py](rag/src/td_rag/retrieval/retriever.py): study the short similarity calculation.
8. [intent.py](rag/src/td_rag/intent.py): identify which decisions are rules rather than model decisions.
9. [pipeline.py](rag/src/td_rag/pipeline.py): trace selection, refusal, source expansion, and response assembly.
10. [template.py](rag/src/td_rag/generation/template.py), [prompts.py](rag/src/td_rag/generation/prompts.py), and [ollama.py](rag/src/td_rag/generation/ollama.py): compare the two output paths.
11. [runtime.py](rag/src/td_rag/runtime.py) and [cli.py](rag/src/td_rag/cli.py): see how the components are loaded and used in a conversation.
12. [runner.py](rag/src/td_rag/evaluation/runner.py) and [tests](rag/tests): check which behaviors are measured and which still need review.

At each step, ask: **What data enters this function? What changes? What comes out? What can make it stop?** That method makes this pipeline easier to understand than reading every file from top to bottom without following one example.
