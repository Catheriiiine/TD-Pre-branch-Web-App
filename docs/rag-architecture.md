# Standalone RAG architecture

The current package is independent of Next.js and the inactive backend drafts. It handles evidence selection and response assembly. HTTP, persistent sessions and booking confirmation remain future backend work.

## Catalogue and caller-action update — 2026-11-27

A validated JSON catalogue now owns topic names/aliases, task-to-topic links, and the explicit list of content files. Record validation resolves legacy task topics through this catalogue. Runtime, CLI search, calibration and evaluation share the same loaded catalogue. IDs are validated strings, not a fixed product enum. Caller context is checked for unknown or conflicting IDs before retrieval.

The index and calibration identity now includes the catalogue as well as normalized records. Metadata changes therefore require an explicit rebuild and development calibration. Follow-up query expansion uses the authored topic name rather than assuming the ID is readable text. Catalogue aliases are hints; the embedding search still supports queries without an exact alias match. Product/action names absent from reviewed content are distinguished from unsupported detail categories such as fees and eligibility.

The existing `booking_suggestion` contract now includes the fixed label `Request appointment`. It is application-owned and remains present on generation fallback. Its presence tells a caller to display a button; the caller owns the click handler and booking feature. Definitions, preparation-only questions, declined bookings and unresolved requests do not emit the action. No HTTP interface or UI connection was added.

See [authoring and validation](../knowledge_base/README.md#catalogue-and-authoring-tools), [caller examples](../rag/README.md#catalogue-and-appointment-action-contract), and [catalogue validation](rag-catalogue-validation.md) and [chat results](rag-chat-evaluation.md).

## Two separate paths

```mermaid
flowchart TD
    subgraph Explicit indexing
        Mock[Seven mock procedures] --> Validate[Validate sources and versions]
        Edu[Six public-source definitions] --> Validate
        Validate --> Chunk[Section chunks: at most 384 tokens]
        Chunk --> Dense[BGE embeddings of source text]
        Chunk --> Lex[BM25 terms: source plus aliases]
        Dense --> Snapshot[Versioned local snapshot]
        Lex --> Snapshot
    end
    subgraph Each question
        Request[Question and caller-owned topic/task] --> Safety{Safety concern?}
        Safety -->|Yes| Decline[Decline operation and show a mock safety message]
        Safety -->|No| Form[Resolve pending clarification and split up to two requests]
        Form --> Intent[Detect topic, action, question type and booking intent per part]
        Intent -->|Clear| Scope{Supported request?}
        Intent -->|Ambiguous or corrected| Resolve[Local Qwen suggests a match]
        Resolve --> Verify[Python verifies the subject and qualifications]
        Verify --> Scope
        Scope -->|No| Stop[Unsupported or clarification choices]
        Scope -->|Yes| Search[Dense and BM25 candidate lists]
        Snapshot --> Search
        Search --> Fuse[RRF ranking]
        Fuse --> Gate[Section, semantic floor and topic-conflict checks]
        Gate -->|Insufficient evidence| Stop
        Gate -->|Candidate| Coverage{Does the source cover the action and conditions?}
        Coverage -->|Outside source scope| Stop
        Coverage -->|Missing prerequisite| Limited[Ask about the condition or show the limited channel overview]
        Coverage -->|Covered| Evidence[One document and complete requested sections]
        Evidence --> Canonical[Prepare complete Python response]
        Stop --> Canonical
        Limited --> Canonical
        Canonical -->|At least three seconds available| Ollama[Qwen writes constrained prose]
        Ollama --> Check{Valid output in time?}
        Check -->|Yes| Answer[Combine explanations, lists and citations]
        Check -->|No| Template[Use prepared prose]
        Canonical -->|No time or template mode| Template
        Template --> Answer
```

## Stages and terms

| Stage | Purpose | Current implementation |
| --- | --- | --- |
| Authoring | Decide which facts and procedures exist | Local JSON; public education and mock procedures have separate provenance |
| Validation | Reject invalid or unreviewed documents | Pydantic schema, unique IDs across both files, draft rejection |
| Chunking | Create bounded passages that can be retrieved and cited | Definition, overview, procedure and preparation sections; stable IDs |
| Tokenization | Split text into model tokens or lexical terms | BGE tokenizer for length; Unicode/case-normalized word terms for BM25 |
| Embedding | Represent meaning as numbers | BGE-small produces a 384-dimensional vector for each source passage and query |
| Indexing | Save searchable representations | Normalized NumPy vectors, JSON chunks, lexical statistics, manifest |
| Query interpretation | Identify what kind of evidence is needed | Python rules and caller context, optional Qwen classification with local checks |
| Retrieval | Find candidate passages | Exact cosine search and BM25, up to ten candidates each |
| Ranking | Order candidates from both searches | Equal-weight Reciprocal Rank Fusion, deterministic ties |
| Evidence selection | Decide whether the candidate supports the requested answer | Raw semantic floor, section type, ambiguity margin and topic checks |
| Generation | Present supported facts | Deterministic template or optional Ollama prose |
| Validation/evaluation | Check contracts and measured behavior | Citation checks, output checks, frozen labelled cases, latency reports |

An embedding represents the entire passage, not a separate stored vector for each word. The query and passage embeddings use the same BGE model. Queries receive BGE's retrieval instruction; passages do not. CPU inference is explicit. No ML training is performed.

BM25 rewards matching terms, especially rarer terms, while correcting for passage length. It does not understand synonyms by itself. Dense retrieval can find a passage without exact word overlap. The two searches complement each other, but fusion is not guaranteed to beat dense search on every corpus.

## Ranking and evidence

BM25 uses `k1=1.5`, `b=0.75`, positive inverse-document frequency and the same Unicode NFKC/case-folded tokenizer for documents and queries. Negation terms remain. There is no stop-word removal, general stemming or fuzzy spelling algorithm.

For each candidate, RRF adds `1 / (60 + rank)` for each list containing that candidate. A missing candidate contributes zero. Raw cosine and BM25 scores are never added to each other. A candidate ranked first in both lists has `2/61`, approximately `0.03279`; this is not a probability. Score ties use chunk ID for repeatable output.

`LocalRetriever.search()` exposes five results. `candidates()` exposes the union of the two ten-item lists. The pipeline uses that pool so a relevant preparation section is not lost just because an overview ranked higher. Search diagnostics retain dense score/rank, BM25 score/rank, fused score and section-gate reason.

The semantic floor uses raw cosine, not RRF. A high lexical rank cannot bypass it. Section filtering depends on the requested question form. A named topic filters the candidate pool to compatible sources after the score and section checks. An empty pool causes a refusal. A competing topic with stronger semantic evidence, or one within the ambiguity margin, also causes clarification. This is a conservative heuristic, not semantic entailment.

Source text, including its heading, is embedded. Alias keywords are added only to the BM25 search text; they do not become cited facts. This avoids allowing repeated alias terms to dominate the passage embedding. Query normalization covers a small set of equivalent phrases and noun inflections, including checking/chequing, taking out cash/withdrawal, and login/online banking sign-in. It does not guarantee typo tolerance. Excluded-topic clauses are removed only when explicitly stated; actual negative questions remain intact.

## Question form and context

```mermaid
sequenceDiagram
    actor User
    participant Caller as CLI or future backend
    participant RAG
    User->>Caller: What is TFSA?
    Caller->>RAG: question, no active task
    RAG-->>Caller: definition, public source, resolved_topic=tfsa
    Note over Caller: No task or booking suggestion
    User->>Caller: How do I open one?
    Caller->>RAG: question, active_topic=tfsa
    RAG-->>Caller: online mock procedure, resolved_task=open_tfsa
    User->>Caller: What should I bring?
    Caller->>RAG: question, active_topic=tfsa, active_task=open_tfsa
    RAG-->>Caller: mock preparation section
```

Definitions select public educational sections and never produce a booking suggestion. Procedures select the steps plus overview needed for the channel recommendation. Channel questions select the overview. Preparation selects the checklist only. Direct appointment requests can suggest a booking, but cannot reserve or confirm one. A preparation question mentioning an appointment does not create another booking suggestion. Explicitly declined bookings remain declined.

The chat caller sends `RagRequest` to `answerTurn` and reads one or two ordered parts from `RagTurnResponse`. A safety event stops the entire turn before retrieval. A supported part keeps its sources if the other needs clarification or a refusal. More than two requests prompt a choice. A single clock covers every part and the final display.

```mermaid
flowchart LR
    Input[Question and caller context] --> Resolve[Resolve current requests]
    Resolve --> A[First request]
    Resolve --> B[Second request if present]
    A --> SA[Evidence and answer A]
    B --> SB[Evidence and answer B]
    SA --> Reply[One answer with numbered references and separate evidence per part]
    SB --> Reply
    Reply --> Context[Return bounded context to caller]
    Context --> Input
```

The caller retains up to six recent messages. The current topic takes precedence over history. A pending clarification binds a numbered choice or a condition to the task that requested it. A confirmed damage condition survives history rollover for that task. Loss or theft clears context and returns only the separate safety guidance. A definition cannot create a booking action. A question about whether an appointment is required receives channel information. A spelling correction cannot create an appointment action.

Queries use catalogue aliases and unique single-edit repairs for longer words. For a recognized request, the search query can include the topic name, a single applicable task name and the requested section. Those words aid retrieval only. Procedure conditions and exclusions are checked against the user's normalized language, independently of the expanded search query.

## Index and calibration lifecycle

Each snapshot contains `vectors.npy`, `chunks.json`, `lexical.json`, and `manifest.json`. The manifest binds schema, chunker, dense-text and lexical versions, BM25 settings, corpus hash, model revision, dimensions, count and file checksums. Loading rebuilds lexical counts from chunks and compares them with the stored counts. NumPy pickle is disabled. Publication writes all snapshot files before atomically replacing `CURRENT`. Older snapshots are retained.

Source headings and aliases count toward the 384-token chunk budget. There is no overlap. Sentence boundaries split oversized sections; numbered steps and qualifiers remain recoverable because response assembly collects every part of the selected section. An oversized individual sentence or combined essential evidence fails explicitly rather than being truncated. Source IDs are `record:section:part`; legacy mock IDs remain unchanged for the current corpus.

Use explicit `index` after a corpus or chunker change, then `calibrate`. Requests and tests never download models or rebuild an index. Calibration is bound to the corpus, embedding identity and retrieval version. Its development hash covers the original, hybrid and conversation development files. Recalibrate after any change in query normalization or ranking behavior, even if source content is unchanged.

The calibration grid rejects wrong or unsupported answers on development labels, then maximizes correct status/source selection. Ties prefer the higher semantic floor and wider ambiguity margin. Acceptance labels never select cutoffs. `--retrieval dense` and `--retrieval bm25` allow comparison with the same frozen gates. BM25 mode still computes a dense score for evidence validation; it is not a model-free deployment.

## Generation boundary

`await pipeline.answer(RagRequest(...))` returns `RagResponse`. `buildPipeline(Settings())` loads resources once. Query embedding runs in a worker thread under a lock; Ollama uses async HTTP. `Embedder`, `Retriever` and `Generator` are independent replacement interfaces. An alternative retriever need only implement `search`; the optional larger candidate-pool method improves section selection for the local retriever.

Chat uses `answerTurn`. The caller displays the combined `answer` and the ordered `citations`, grouped by record. The independent `parts` preserve provenance, notices, required steps, checklists and booking actions. The response also carries `intent_method`, `response_mode` and `next_context`. A reported condition and a confirmed condition have different effects. A vague card report cannot establish physical debit-card damage. Only the relevant user confirmation can activate the task.

The planner checks for corrections and incompatible subjects before pronoun resolution. One local classification may suggest a subject and requested details. Python retains explicit subjects, exclusions and missing prerequisites. A revised query may be searched once when it differs from the first one. A model proposal cannot be cited as evidence. Missing evidence for one request does not suppress another supported request.

The composer first constructs a complete fallback. In Ollama mode Qwen writes one short JSON draft using allowed wording for each part. Python validates the exact fields and permitted sentences, then supplies mandatory content, citations and actions. Constrained wording limits stylistic variation. Safety messages bypass both model calls. The compatibility method `answer` keeps its separate single-answer generator.

The clock starts at message submission and ends after output flush. The two chat calls share 6.5 seconds and a nine-second processing deadline. Writing requires three seconds remaining. Ollama uses Qwen3 1.7B, temperature zero, thinking disabled, a 4,096-token context and separate output limits. The specific schema-unavailable HTTP 501 is handled at warm-up. Prompt-only JSON still requires local validation. Chat has no generation retry. Debug mode shows timings and fallback reasons.

## Tradeoffs and next experiments

- NumPy exact search and a small BM25 implementation avoid a vector service and new dependencies. Their linear cost is unsuitable for a much larger corpus.
- Section chunks make evidence easier to inspect. They can reduce the score of short follow-up questions; refusals must remain visible.
- Equal-weight RRF is explainable and inexpensive. More relevant first results are not guaranteed; compare dense mode before deploying a larger corpus.
- Small explicit query rules keep latency low. Test broader multilingual and semantic understanding separately before enabling it.
- A cross-encoder reranker can be evaluated later against a new frozen set, with separate latency and resource measurements. It is not installed now.
- Larger datasets should compare chunk boundaries, candidate counts, field weighting, reranking and approximate/vector-database search one change at a time. Do not tune on held-out acceptance labels.
- CPU search timings alone do not justify a GPU purchase. Measure generation latency, model load, memory and concurrent load separately.

See [current evaluation evidence](rag-chat-evaluation.md), [knowledge authoring rules](../knowledge_base/README.md), [setup and integration](../rag/README.md). Historical validation logs retain earlier measurements and are not the current result.
