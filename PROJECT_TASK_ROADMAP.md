# My task roadmap — RAG and infrastructure

## Catalogue and appointment-action milestone — 2026-11-27

The current milestone focuses on RAG-08 and the authoring-support portion of RAG-10. RAG now provides a stable appointment-button payload, a JSON topic/task/file catalogue, authoring templates, generated schemas, and offline validation. The knowledge-base teammate owns content; the appointment teammate owns the UI, click handler, availability and booking implementation.

The interface emits an action for an explicit supported appointment request or branch procedure/channel guidance. It preserves the action on LLM fallback. RAG-01's older requirement for every general-appointment answer to use Ollama is not the completion gate for this interface work; prose validation and model limitations remain separate evidence.

See [caller contract](rag/README.md#catalogue-and-appointment-action-contract), [knowledge authoring tools](knowledge_base/README.md#catalogue-and-authoring-tools), and [validation report](docs/rag-catalogue-validation.md). RAG-08's catalogue/action contract and examples are complete for this milestone. RAG-10's templates, schema and registry extension are complete; validation of the teammate's next real content release remains pending. The broader tasks below retain their separate scope and acceptance requirements.

## Hybrid RAG milestone update — 2026-11-21

The approved ranking/knowledge milestone adds dense + BM25 retrieval, equal-weight RRF, source-specific definition/procedure sections, reviewed public definitions, caller-owned topic context and question-form checks. The work remains in standalone RAG; frontend and backend integration remain deferred.

Use [current architecture](docs/rag-architecture.md), [new evaluation results](docs/rag-evaluation.md), and the [exact change audit](RAG_HYBRID_CHANGELOG.md) for this milestone. The completion counts and live-model findings in the original roadmap below are historical; they are preserved as the previous baseline.

Remaining work includes independent QA cases, broader language/scope understanding, better evidence/claim validation, controlled latency and memory measurements, possible reranker experiments, and later backend handoff. This milestone does not close all tasks below. The six initial educational summaries were authored under the new approved scope; this does not make RAG responsible for all future bank-content review.

## 1. Purpose and ownership

This is **your personal backlog** for the TD-inspired university prototype. You own the standalone RAG package and its supporting infrastructure. Every task in this document is assigned to you. Other contributors appear only as sources of requirements, reviewers, or recipients of your handoffs.

This document replaces the earlier team-wide roadmap. It does not assign you frontend implementation, FastAPI routes, appointment business logic, knowledge-content authorship, or project-wide QA management.

Current implementation scope remains the standalone frontend demo and standalone RAG package. Future integration support and optional infrastructure changes below are planned work, not authorization to implement them now. No real banking integrations, customer information, authentication, persistent conversations, or real bookings are part of your current scope.

Use these references:

- [AGENTS.md](AGENTS.md): current scope and conventions.
- [RAG setup and Python integration](rag/README.md).
- [RAG architecture](docs/rag-architecture.md).
- [Latest fixes and validation evidence](RAG_FIX_CHANGELOG.md).
- [Knowledge-base schema and review process](knowledge_base/README.md).
- [Scope inventory](docs/scope-map.md): existing frontend and inactive backend drafts.

Keep `plan.md`, `LICENSE`, existing user changes, and inactive backend drafts intact. This planning update does not change application code. Validation results quoted here come from the preceding fix audit; they are not new test runs.

## 2. Your responsibility boundary

| Area | Your responsibility | Boundary / required input |
| --- | --- | --- |
| RAG orchestration | Task hints, scope checks, retrieval, answer assembly, mock provenance, and fallback behavior | Do not create reservations or store conversation sessions. |
| Knowledge ingestion | Schema validation, chunking, embeddings, index integrity, and rebuild tooling | Consume reviewed records; do not invent banking facts to fill gaps. |
| Generation | Template and local Ollama adapters, prompt budgeting, validation, capability limits | The model cannot establish policy authority or booking success. |
| RAG evaluation | Evaluation tools, regression tests, model runs, quality measurements, and evidence reports | Request independently labelled cases and content review when needed. |
| Backend handoff | Stable Python contracts, package installation, examples, operational requirements, and integration troubleshooting | HTTP routes, sessions, and application business rules remain outside your implementation ownership. |
| Infrastructure | Isolated dependencies, model/index setup, RAG CI, shared quality tooling, diagnostics, and reproducibility | Configure checks for approved runnable components; do not implement their feature logic. |
| Future deployment support | Resource estimates, packaging/provisioning design, and approved runtime configuration | Hosting and external access need an agreed target and explicit scope approval. |

```mermaid
flowchart LR
    Records[Reviewed mock records supplied to you] --> Ingest
    subgraph Yours[Your implementation ownership]
        Ingest[Validate and chunk] --> Index[Local embeddings and index]
        Contract[Python request contract] --> Pipeline[RAG pipeline]
        Index --> Pipeline
        Pipeline --> Generation[Template or local model]
        Generation --> Result[Validated response and warnings]
        Tests[Tests and evaluation] -.-> Pipeline
        Infra[Setup, CI and diagnostics] -.-> Pipeline
    end
    Caller[CLI or future backend caller] --> Contract
    Result --> Caller
```

## 3. What you have already completed

| Existing work | Recorded state | Remaining qualification |
| --- | --- | --- |
| Standalone Python RAG | Implemented in `rag/src/td_rag/`. | Continue reliability work below; do not rebuild the package from scratch. |
| Python integration boundary | `buildPipeline`, `RagRequest`, async `pipeline.answer`, `RagResponse`, and `RagError.code` exist. | Document and test the handoff; actual HTTP integration is outside your ownership. |
| Ingestion and retrieval | Validated mock records, section chunks, local BGE embeddings, NumPy index, and calibrated retrieval are implemented. | Broader evaluation and operational lifecycle checks remain useful. |
| Generation | Templates and optional Ollama with format negotiation and local validation work. | Two general-appointment live cases still fall back. |
| Recent corrections | Query normalization, absent-detail checks, history eviction, negative-disclaimer handling, and typed fallback reasons are implemented. | Do not treat limited rules as complete language understanding or grounding proof. |
| Tests and evaluation | 67 ordinary tests passed; 70 passed with opt-in local models. Template evaluation matched all 81 saved cases. | These are historical results for small authored datasets. |
| Wider live run | 51/51 expected status/source results; 28/30 answerable cases accepted Gemma output; six follow-up turns used Gemma. | The all-model generation gate did not fully pass. |
| Tooling | Pre-commit configuration and an offline RAG CI definition exist. Applicable local hooks passed. | Verify remote CI execution and clean-environment setup separately. |

### Your known open issues

- `acceptance-13` and `regression-07` can trigger `unsupported_claim` and return the safe template. Investigate model capability claims and conservative validator false positives separately.
- macOS repeatedly marks the editable-install `.pth` file hidden. Same-session flag removal works; the permanent cause remains unknown. The documented `PYTHONPATH=rag/src` workaround still uses `rag/.venv` dependencies.
- Existing acceptance failures informed changes. Improved scores on those cases are regression evidence, not an independent accuracy measurement.
- Source-ID validation does not prove that generated sentences preserve source conditions or answer the requested detail.
- The final live run had a median of about 9.89 seconds across 30 answerable requests, including two fallbacks, and a first request of about 49.39 seconds. There is no controlled memory/concurrency benchmark.

## 4. Task status and priority

All tasks below are yours. Status identifies the scope gate, not permission to start work during this documentation request.

- **OPEN:** unfinished work within your existing standalone RAG/infrastructure responsibility.
- **PROPOSED:** your contribution to a later milestone; begin implementation after that milestone is approved.
- **CONDITIONAL:** only pursue if the stated need is demonstrated and the scope is approved.
- **P0:** immediate reliability/setup blocker. **P1:** needed for a dependable RAG handoff. **P2:** later improvement. **P3:** optional research or extension.
- **S / M / L:** one focused change / several related changes / an epic to split across PRs. These are relative sizes, not delivery dates.

For an active task, add its branch/PR, evidence, and remaining limits. Use `IN PROGRESS`, `BLOCKED` with a specific dependency, or `DONE` only when its acceptance criteria are met.

## 5. Phase A — close the current RAG gaps

### RAG-01 — Resolve general-appointment generation failures

- **Status / priority / size:** OPEN / P0 / M.
- **Dependencies:** None.
- **Work:** Reproduce `acceptance-13` and `regression-07`. Compare rejected prose with its source conditions. Separate an actual claim that a disconnected booking panel is available from a false rejection of a conditional instruction. Improve prompt or validator behavior only with counterexamples and tests. Keep the assistant limited to preparation and suggestions.
- **Main files:** `rag/src/td_rag/generation/`, `rag/tests/unit/test_ollama.py`, opt-in integration tests.
- **Deliverable:** Focused fix, regression cases, and a new dated live-results report.
- **Done when:** Repeated targeted live runs return supported prose, valid sources, and correct modes without invented confirmation. Positive authority/booking claims remain rejected. If the installed model still fails, preserve the strict failed result and report the limitation instead of weakening the gate.
- **Why:** These are the two remaining observed failures in all-model generation.

### INF-01 — Diagnose and repair your macOS package import setup

- **Status / priority / size:** OPEN / P0 / M.
- **Dependencies:** None.
- **Work:** Compare imports in a normal terminal and tool session. Record `.pth` flags before and after each operation; test a fresh isolated venv if needed. Identify what reapplies the hidden flag. Avoid global Python changes or broad filesystem flag edits. Retain the documented source-path workaround until a durable fix is established.
- **Main files / environment:** `rag/.venv`, `rag/pyproject.toml` only if packaging changes are justified, troubleshooting in `rag/README.md`.
- **Deliverable:** Reproduction steps, diagnosed cause or explicit external blocker, and the smallest supported repair.
- **Done when:** Imports work across new processes and terminal restarts, or the unresolved environment issue and tested workaround are clearly accepted. One successful `chflags` command is not sufficient evidence of a permanent fix.
- **Why:** Reliable imports are required for your CLI, tests, and future backend package installation.

### RAG-02 — Strengthen requested-detail and negation handling

- **Status / priority / size:** OPEN / P1 / M.
- **Dependencies:** None; request reviewed expectations for ambiguous examples.
- **Work:** Test mixed supported/unsupported clauses, active negative questions, explicit topic exclusions, typos, paraphrases, and ambiguous task references. Check that exclusion removal cannot erase a real unsupported request. Keep normalization shared between runtime and evaluation. Add general rules with counterexamples instead of an expanding list of exact test-question matches.
- **Main files:** `questions.py`, `intent.py`, `pipeline.py`, `rag/tests/unit/test_questions.py`.
- **Deliverable:** Behavior tests and narrowly justified fixes.
- **Done when:** Known cases remain correct, missing policy detail is not marked answered, and retrieval thresholds are not lowered to fit acceptance labels.
- **Why:** A related task record does not necessarily answer the detail requested by the user.

### RAG-03 — Test context limits, resets, and task changes

- **Status / priority / size:** OPEN / P1 / M.
- **Dependencies:** None.
- **Work:** Test maximum-length inputs, Unicode, six-message history limits, oldest-history removal, explicit task switches, missing active task, unsupported turns, and CLI reset. Verify that essential questions and source passages are preserved. Treat history as untrusted context, never proof of policy or booking state.
- **Main files:** `schemas.py`, `intent.py`, `generation/prompts.py`, `cli.py`, unit and opt-in integration tests.
- **Deliverable:** Boundary tests and a repeatable multi-turn check.
- **Done when:** Every context transition has a documented expected result; trimming reports a warning; essential oversized input fails safely; stale context cannot restore a cleared task.
- **Why:** The successful six-turn journey does not cover all context boundaries.

### RAG-04 — Review prose grounding and harden output validation

- **Status / priority / size:** OPEN / P1 / M.
- **Dependencies:** Current source records; independently reviewed examples when available.
- **Work:** Compare accepted answers with their evidence for invented facts, dropped conditions, wrong channels, irrelevant responses, and capability claims. Implement tests for unknown citations, malformed or incomplete JSON, negative disclaimers, and actual booking/authority claims. Request review where the expected policy interpretation is unclear. Keep syntax, citation validity, and factual support as separate checks.
- **Main files:** `generation/validation.py`, prompts, output schemas, generation tests.
- **Deliverable:** A RAG answer/evidence review matrix and targeted validator improvements where justified.
- **Done when:** Each confirmed defect has a test or documented model limit; legitimate disclaimers are not rejected by simple keyword matching; no claim is made that heuristic validation proves all prose is grounded.
- **Why:** A valid source ID can still accompany an unsupported sentence.

### RAG-05 — Make your evaluation and live benchmark reproducible

- **Status / priority / size:** OPEN / P1 / M.
- **Dependencies:** Existing evaluation contracts; use RAG-04 findings for quality categories.
- **Work:** Turn reusable behavior from ignored diagnostic scripts into a reviewed, explicitly opt-in evaluation command or test harness. Preserve historical artifacts. Record source/data hashes, model revision/digest, settings, status, generation mode, warnings, stage timings, and repeated-run outcomes. Include the wider live set and task-switch journey.
- **Main files:** `rag/src/td_rag/evaluation/`, `cli.py`, integration tests, `rag/README.md`.
- **Deliverable:** Versioned evaluation tooling and a documented report format.
- **Done when:** A second person can reproduce your measurements; strict live evaluation fails when an answerable case falls back; routine CI remains free of model downloads and live-server dependencies.
- **Why:** Important results should not depend on scripts available only in your ignored local cache.

### RAG-06 — Run independent evaluation without label leakage

- **Status / priority / size:** OPEN / P1 / M.
- **Dependencies:** RAG-05 and an independently labelled, frozen question set supplied for evaluation.
- **Work:** Specify the dataset contract and requested categories: supported tasks, paraphrases, missing details, mixed intents, follow-ups, and adversarial instructions. Validate the supplied labels against the schema, record a hash, and run the frozen implementation. Keep labels out of prompts and calibration. Move cases into regression status once their failures inform your changes.
- **Main files:** Evaluation loaders/reports and regression tests as appropriate; reviewed input data supplied through `knowledge_base/evaluation/`.
- **Deliverable:** Independent evaluation results with dataset provenance and separate routing, retrieval, prose-quality, and model-use measures.
- **Done when:** Results clearly identify which cases were held out, which informed fixes, and which remain failures. Calibration uses development cases only.
- **Why:** The current 81 saved cases do not provide a new independent accuracy estimate after the recent fixes.

### RAG-07 — Measure latency, memory, and RAG concurrency behavior

- **Status / priority / size:** OPEN / P1 / M.
- **Dependencies:** RAG-05.
- **Work:** Measure pipeline/model loading, query embedding, retrieval, and generation separately. Record cold/warm timings, p50/p95, memory where measurable, and a small controlled concurrent workload. Test shared-pipeline behavior, index access, model locking, timeouts, and schema-capability negotiation under concurrent calls. Document cancellation limits; cancelling a caller does not automatically prove underlying CPU/model work stopped.
- **Main files:** Opt-in benchmark tooling; pipeline or adapter changes only where measurements justify them.
- **Deliverable:** Hardware-specific performance report and recommendations for backend concurrency, timeout, and worker configuration.
- **Done when:** Another run can reproduce the measurement method; fallback/refusal timings are reported separately; you provide a measured resource budget without promising a universal response time.
- **Why:** Variable local inference speed and resource use affect the future caller's design.

## 6. Phase B — make your RAG package easy to integrate

### RAG-08 — Publish your Python handoff contract and examples

- **Status / priority / size:** OPEN / P1 / S.
- **Dependencies:** Existing public types; no HTTP implementation is required.
- **Work:** Document startup loading, async answering, settings, input limits, task context, output fields, errors, and fallback semantics. Supply examples for answered, unsupported, clarification, and template-fallback results. State which fields come from records and which prose comes from the model. Explain that internal `Embedder`, `Retriever`, and `Generator` protocols are not backend endpoints.
- **Main files:** `rag/README.md`, `docs/rag-architecture.md`, contract tests and example fixtures.
- **Deliverable:** A self-contained integration handoff that uses the active `td_rag` package.
- **Done when:** A Python caller can load one pipeline and await a response without CLI imports, backend draft imports, or knowledge of internal index classes. All response examples preserve mock labels and warnings.
- **Why:** The interface exists, but its lifecycle and field ownership must be clear to its consumer.

### INF-02 — Verify package installation and dependency compatibility

- **Status / priority / size:** OPEN / P1 / M.
- **Dependencies:** INF-01 for the affected macOS environment; the supplied backend Python/dependency requirements when checking integration compatibility.
- **Work:** Test installation of the RAG package in a fresh project-local venv. Check required Python version, pinned direct dependencies, constraints, optional embedding extras, and Linux/macOS behavior. Confirm that the importing process has all required dependencies in its own environment; it cannot borrow packages merely because `rag/.venv` exists. Avoid installing globally or modifying another component's dependency files without agreement.
- **Main files:** `rag/pyproject.toml`, `rag/constraints.txt`, RAG setup docs and CI.
- **Deliverable:** Tested installation matrix and package-consumer instructions.
- **Done when:** Both minimal offline tests and an explicitly prepared embedding-enabled installation work on the agreed platforms, or platform limits are documented with evidence.
- **Why:** A working developer venv does not guarantee that another process can import and run the package.

### RAG-09 — Verify model, corpus, calibration, and index lifecycle

- **Status / priority / size:** OPEN / P1 / M.
- **Dependencies:** None.
- **Work:** Exercise missing models, corrupt/stale indexes, changed corpus/model identities, interrupted index writes, and atomic index selection. Confirm queries/startup do not download models. Document rebuild triggers and explicit preparation commands. Preserve old snapshots until their safe retention/cleanup policy is approved.
- **Main files:** `ingestion/`, `retrieval/`, `runtime.py`, calibration loading, index tests and setup docs.
- **Deliverable:** Lifecycle behavior tests and a recovery guide.
- **Done when:** Invalid resources fail with actionable stable errors; no partial index becomes active; valid rebuilds restore operation; model and index artifacts remain ignored.
- **Why:** Reliable evidence depends on using a consistent corpus/model/index/calibration combination.

### RAG-10 — Support approved knowledge-base changes at the RAG boundary

- **Status / priority / size:** PROPOSED / P1 / M.
- **Dependencies:** Reviewed records or schema-change requirements supplied to you; approval for any expanded task/detail scope.
- **Work:** Validate incoming records, adjust ingestion/chunking/schema handling where required, and update absent-detail checks when the evidence actually gains those details. Rebuild the index and calibrate only on development cases. Run regression and independent evaluation. Report the task enum or response contract changes to callers.
- **Main files:** `schemas.py`, `questions.py`, ingestion/chunking modules, calibration and evaluation tests.
- **Deliverable:** Compatible RAG support for one reviewed content release with reproducible index/evaluation evidence.
- **Done when:** New content is retrievable with correct provenance, unsupported details remain refused, old cases do not silently regress, and stale calibration is not reused.
- **Why:** Your work is the technical support for content changes; adding keywords alone cannot create missing facts.

### RAG-11 — Provide backend integration support and compatibility tests

- **Status / priority / size:** PROPOSED / P1 / M.
- **Dependencies:** RAG-08, INF-02, and an approved integration milestone with caller contracts supplied to you.
- **Work:** Review how the caller initializes the pipeline, constructs bounded `RagRequest` values, handles `RagError`, and preserves `RagResponse` fields. Supply package-side tests/fixtures and help reproduce failures. Agree how a connected booking capability, if ever supplied, can be represented without giving RAG authority to reserve or confirm. Keep the standalone default accurate.
- **Main files:** Public RAG contracts, package tests, and handoff docs; changes must remain within your agreed package ownership.
- **Deliverable:** Compatibility checklist, response fixtures, and resolutions for RAG-side integration defects.
- **Done when:** The consumer can invoke your package correctly, and guidance, sources, generation mode, warnings, and mock notice are not lost at the agreed boundary. You have not created a second RAG implementation inside backend drafts.
- **Why:** Integration requires coordination, but it does not transfer HTTP routes, session storage, or reservation logic to you.

## 7. Phase C — your infrastructure and maintenance tasks

### INF-03 — Maintain local quality tooling and setup guidance

- **Status / priority / size:** OPEN / P1 / S.
- **Dependencies:** Existing hook configuration; coordinate setup reports with contributors.
- **Work:** Verify installation instructions for `pre-commit` and `commit-msg`, effective Git hook paths, project-local executables, and expected behavior after auto-formatting. Test valid/invalid samples in a disposable repository or worktree. Provide troubleshooting instructions; do not create dummy commits on the shared branch or change another person's machine without authorization.
- **Main files:** `PRECOMMIT.md`, `.pre-commit-config.yaml` only for justified fixes, related setup docs.
- **Deliverable:** Tested setup/check procedure and fixes for reproducible tooling defects.
- **Done when:** A contributor can install and verify hooks from the guide; tests demonstrate enforcement. Existing lint/naming/docstring rules are not weakened.
- **Why:** Committing hook configuration does not install hooks in every clone, and activating a venv alone does not activate Git hooks.

### INF-04 — Verify and maintain offline RAG CI

- **Status / priority / size:** OPEN / P1 / M.
- **Dependencies:** INF-02, reviewed changes ready for a PR.
- **Work:** Verify actual remote runs of `.github/workflows/rag.yml`, dependency installation on Linux, relevant path filters, minimal permissions, and failure detection. Keep embeddings/live Ollama opt-in. Check the shared quality workflow's dependency isolation and propose corrections where needed. Record branch-protection/check findings for the repository owner rather than silently changing remote policy.
- **Main files:** `.github/workflows/rag.yml`, relevant shared workflow/configuration files by agreement.
- **Deliverable:** Actual workflow evidence and focused CI fixes if needed.
- **Done when:** A clean PR environment passes ordinary RAG checks without model downloads or keys; a controlled failure is detected; workflow definitions are not presented as proof of successful execution.
- **Why:** Remote CI must reproduce your local checks before the package is a dependable shared component.

### INF-05 — Add integration CI wiring when runnable components exist

- **Status / priority / size:** PROPOSED / P1 / M.
- **Dependencies:** Approved integration scope and documented test/build commands supplied by component owners.
- **Work:** Wire supplied backend tests, frontend checks, API-type drift checks, and deterministic integration tests into the agreed CI pipeline. Configure service startup, ports, caching, and isolated environments. Do not write another component's business tests as an infrastructure side task. Keep live-model evaluation outside routine required jobs unless an explicit controlled environment is provided.
- **Main files:** Workflow definitions and shared CI setup documentation.
- **Deliverable:** Reproducible CI orchestration for approved components.
- **Done when:** Provided commands run reliably in fresh jobs; relevant defects fail their checks; model weights/secrets are not implicitly required or committed.
- **Why:** Your infrastructure should support integration without taking ownership of the application features being tested.

### INF-06 — Document and simplify local model/runtime startup

- **Status / priority / size:** OPEN for standalone setup; future combined startup is PROPOSED / P1 / M.
- **Dependencies:** INF-01, RAG-09; supplied service commands for any later combined setup.
- **Work:** Separate first-time dependency installation, explicit model download, index preparation, and routine CLI startup. Document template versus Ollama mode, configured loopback address, checks for an existing server, and shutdown ownership. Add a lightweight helper only if it improves the verified workflow. Do not launch duplicate servers or stop a user's existing server.
- **Main files:** `rag/README.md`, environment examples, an optional small development helper.
- **Deliverable:** Repeatable setup/startup and troubleshooting instructions.
- **Done when:** Someone other than you can run standalone template mode and optional local-model mode and diagnose missing resources. Future combined instructions accurately use supplied backend/frontend commands.
- **Why:** Reproducibility is more useful here than introducing a complex orchestration stack.

### INF-07 — Add minimal RAG diagnostics without chat retention

- **Status / priority / size:** OPEN for package diagnostics; backend log integration is PROPOSED / P1 / M.
- **Dependencies:** RAG-05 and an agreed diagnostic contract for any future caller.
- **Work:** Expose stage durations, model identity, status/mode, and typed failure/fallback reasons in an appropriate diagnostic channel. Keep raw questions, full prompts, model reasoning, and personal/account-like data out of default logs. Bound output volume. Avoid changing public response fields without compatibility review.
- **Main files:** Pipeline/generation/evaluation instrumentation, settings, tests and diagnostics docs.
- **Deliverable:** A minimal diagnostic format and tests for safe defaults.
- **Done when:** You can distinguish retrieval refusal, prompt-budget failure, invalid generation, and provider timeout without storing conversations. Diagnostics do not become a persistent session store.
- **Why:** The earlier generic fallback warning made real failures difficult to diagnose.

### INF-08 — Maintain reproducible dependencies and artifacts

- **Status / priority / size:** OPEN / P2 / S per maintenance change.
- **Dependencies:** INF-02, RAG-09.
- **Work:** Review dependency/model updates deliberately, record versions/digests, check compatibility before upgrading, and keep model/index/venv/build artifacts ignored. Document cache size and retention considerations. Any cleanup must respect existing artifacts and the user's approval boundaries; no broad automatic deletion.
- **Main files:** RAG package constraints, model settings, ignore rules, maintenance documentation.
- **Deliverable:** Small upgrade PRs with relevant test/evaluation results and rollback instructions.
- **Done when:** Changes are reproducible, existing contracts still work, and caches or weights are not accidentally committed. Model updates never occur implicitly during requests/tests.
- **Why:** Uncontrolled dependency or model changes can invalidate earlier quality and performance evidence.

### RAG-12 — Publish your release evidence and handoff notes

- **Status / priority / size:** OPEN / P1 / M.
- **Dependencies:** RAG-01 through RAG-09 as relevant to the release; independently supplied evaluation data when available.
- **Work:** Run the required package checks and the declared live qualification. Record exact source/data/model versions, independent versus regression scores, actual generation modes, fallback rates, limitations, and resource measurements. Update your setup/architecture docs; preserve prior audit reports as historical evidence. Provide a short RAG demonstration using supported questions, a missing-detail refusal, and a follow-up/task switch.
- **Main files:** RAG documentation, a new dated validation report, package examples/fixtures.
- **Deliverable:** Reviewable RAG handoff with commands, results, limitations, and current interface examples.
- **Done when:** The recipient can reproduce the selected mode and understands whether strict all-model acceptance passed. Template-mode success and model fallback are never counted as accepted model output.
- **Why:** Your deliverable is a usable, testable module with honest evidence, not only a passing unit-test count.

## 8. Phase D — optional future tasks within your ownership

These possibilities are not required for the current milestone. Select them only when measurements or approved requirements justify the work. They are a bounded future backlog, not a promise to implement every possible RAG technique.

### FUT-01 — Improve retrieval or replace the vector index

- **Status / priority / size:** CONDITIONAL / P2 / L.
- **Trigger / dependencies:** Measured retrieval errors or corpus growth; RAG-05, RAG-06, RAG-07.
- **Your work:** Compare current NumPy search with a targeted alternative such as hybrid retrieval, reranking, or a vector-store adapter behind existing interfaces. Benchmark one change at a time and preserve source metadata. Recalibrate only on development data.
- **Deliverable / done when:** Independent quality/resource evidence shows a useful improvement, metadata/rollback tests pass, and the extra dependency is justified. Do not add a database merely because the project uses RAG.

### FUT-02 — Evaluate another model or inference provider

- **Status / priority / size:** CONDITIONAL / P2 / M.
- **Trigger / dependencies:** The installed model cannot meet agreed quality or resource targets; RAG-04 through RAG-07.
- **Your work:** Compare alternatives using the same cases, source review, and output contract. Keep downloads explicit and base operation key-free. Any external provider requires approval of data flow, credentials, cost, and network use before implementation.
- **Deliverable / done when:** A measured comparison and compatible adapter preserve mock provenance, validation, and visible fallback behavior. The base prototype can still run without a paid API.

### FUT-03 — Replace conservative prompt budgeting with measured token limits

- **Status / priority / size:** CONDITIONAL / P2 / M.
- **Trigger / dependencies:** Byte budgeting rejects useful inputs or trims too much context; RAG-03, RAG-07.
- **Your work:** Evaluate a tokenizer that matches the deployed model, reserve output/formatting space, and test multilingual/Unicode and boundary cases. If context summaries are explored, keep them separate from source evidence and authoritative state.
- **Deliverable / done when:** Useful context increases within measured limits without source truncation, fabricated memory, or resource-budget violations.

### FUT-04 — Design a safe streaming generation interface

- **Status / priority / size:** CONDITIONAL / P2 / M.
- **Trigger / dependencies:** Measured latency and approved streaming requirements; RAG-04, RAG-07, supplied consumer protocol.
- **Your work:** Define package-side events, cancellation and completion semantics, and when validation occurs. Do not expose unvalidated model tokens as accepted guidance. Provide fixtures and an adapter contract; transport routes and UI rendering are handoffs, not your implementation tasks.
- **Deliverable / done when:** Streaming has tested validation, fallback, ordering, and cancellation semantics. Complete validated responses remain the default until those tradeoffs are resolved.

### FUT-05 — Support reviewed document ingestion at larger scale

- **Status / priority / size:** CONDITIONAL / P3 / L.
- **Trigger / dependencies:** Approved supplied documents exceed the current JSON record approach; RAG-09, RAG-10 and a provenance/review specification.
- **Your work:** Add appropriate loaders, chunking for headings/tables/qualifiers, lineage, version/freshness metadata, and ingestion tests. Consume supplied source permissions and review decisions; do not automatically mark imported material verified or scrape real policies without approval.
- **Deliverable / done when:** Retrieved passages retain traceable versions and qualifiers; mixed mock/real-source handling follows an explicitly approved design; stale content can be detected and rebuilt safely.

### FUT-06 — Package RAG for an approved hosted runtime

- **Status / priority / size:** CONDITIONAL / P2 / L.
- **Trigger / dependencies:** A hosted or reproducible container-based demonstration is approved; RAG-07, INF-02, INF-06.
- **Your work:** Specify model placement, compute/memory requirements, image/dependency builds, explicit artifact provisioning, readiness, runtime configuration, and rollback. Integrate with supplied application startup commands. Do not assume a hosted backend can reach your laptop's localhost Ollama server.
- **Deliverable / done when:** The approved environment reproduces RAG tests and benchmarks, model resources are provisioned deliberately, and operational limits are documented. Public deployment remains a separate approved action.

### FUT-07 — Support shared inference and multi-process operation

- **Status / priority / size:** CONDITIONAL / P3 / L.
- **Trigger / dependencies:** Measured concurrency requires more than one application process; RAG-07, INF-07, an approved application deployment design.
- **Your work:** Measure per-process model duplication, define read-only index sharing or a separate inference arrangement if justified, and test capability negotiation, timeouts, queue limits, and index version consistency. Supply resource guidance to the caller.
- **Deliverable / done when:** Concurrent RAG calls preserve isolation and evidence integrity within a measured budget. Do not change appointment storage or simply enable extra application workers while other modules depend on process-local state.

### FUT-08 — Evaluate multilingual RAG behavior

- **Status / priority / size:** CONDITIONAL / P3 / L.
- **Trigger / dependencies:** Another language is approved and reviewed content/evaluation examples are supplied; RAG-04, RAG-06.
- **Your work:** Assess embedding and generation support, language-specific retrieval/normalization, translation loss, source fidelity, and refusal behavior. Keep user-interface translation and speech capture outside this task.
- **Deliverable / done when:** Each supported language has reviewed retrieval/generation evidence and reliable source/mock labels. English scores are not reused as proof of multilingual quality.

### FUT-09 — Research automated answer grading or fine-tuning

- **Status / priority / size:** CONDITIONAL / P3 / L.
- **Trigger / dependencies:** A sufficiently large reviewed dataset and measured unresolved limitation; RAG-04, RAG-05, RAG-06.
- **Your work:** First compare automated evaluation with human-labelled cases and record disagreement. Consider training only after content, retrieval, and prompt defects are measured separately. Assess leakage, reproducibility, cost, and model-artifact handling.
- **Deliverable / done when:** Independent evidence demonstrates a benefit and reviewers can audit failures. No training pipeline is required for the present prototype.

## 9. Your execution order

```mermaid
flowchart TD
    A[INF-01: dependable imports] --> B[INF-02: package compatibility]
    C[RAG-01: appointment generation] --> D[RAG-04: evidence review]
    E[RAG-02 and RAG-03: scope and context tests] --> F[RAG-05: repeatable evaluation]
    D --> F
    F --> G[RAG-06 and RAG-07: quality and performance]
    H[RAG-08: Python handoff] --> I[RAG-11: approved integration support]
    B --> I
    J[RAG-09: artifact lifecycle] --> I
    G --> K[RAG-12: qualified handoff]
    H --> K
    K --> L[Optional measured extensions]
```

Start with these concrete steps:

1. **INF-01:** make your local import failure reproducible and establish a dependable setup path.
2. **RAG-01:** investigate the two known live-generation failures without weakening safeguards.
3. **RAG-08:** prepare the existing Python interface handoff; this can proceed before every model issue is solved.
4. **RAG-02, RAG-03, RAG-04:** strengthen and review behavior boundaries.
5. **RAG-05, RAG-06, RAG-07:** make quality and resource claims reproducible and independent where possible.
6. **INF-02, INF-03, INF-04, RAG-09:** establish repeatable package, tooling, CI, and artifact behavior.
7. **RAG-12:** deliver your documented module and evidence. Start future integration support only within the approved scope.

No calendar dates are assumed. Split large tasks into child tasks and small PRs. Do not delay contract documentation merely because optional model improvements remain open.

## 10. Inputs you need and outputs you provide

This is a handoff checklist, not a task list for other people.

| Boundary | Input you need | Output you provide |
| --- | --- | --- |
| Knowledge content | Reviewed mock records, supported detail requirements, provenance/version decisions | Schema compatibility, validated chunks/index, rebuild requirements, retrieval results. |
| Independent evaluation | Frozen labelled questions and review of ambiguous expectations | Reproducible results, failure examples, no label leakage into generation/calibration. |
| Backend consumer | Python/dependency target, context/reset design, timeout/concurrency needs, approved capability flags | Installation instructions, typed Python fixtures, operational guidance, compatibility evidence. |
| Frontend consumer through backend | Agreed meaning of status, warnings, sources, and suggestions | Stable RAG field semantics and representative payloads; no direct UI implementation. |
| Runtime/CI | Approved target environment and supplied runnable component commands | Isolated setup, CI wiring, model/index provisioning guidance, diagnostics and resource limits. |

Your backend handoff should cover this existing sequence:

```text
Caller startup: buildPipeline(Settings(...)) once per process
Caller request: RagRequest(question, active_task, history)
Your package:   await pipeline.answer(request)
Caller result:  RagResponse and model_dump(mode="json")
Caller errors:  RagError.code for operational failures
```

The caller owns conversation state. RAG can recommend a branch and suggest a booking; it cannot reserve a slot or confirm an appointment. Keep this boundary explicit in every integration review.

## 11. Your validation and definition of done

For each task, record the changed files, why the change was needed, behavior tests, results, limits, and relevant documentation updates. Preserve historical reports; create a new dated report when behavior or measured results change.

Run the current required package checks from repository root:

```bash
rag/.venv/bin/python -m pytest rag/tests
rag/.venv/bin/ruff check rag
rag/.venv/bin/ruff format --check rag
PYLINTHOME=.cache/pylint rag/.venv/bin/pylint --rcfile=.pylintrc --reports=n --score=n rag/src/td_rag rag/tests
```

If the documented import issue recurs, prefix Python test/evaluation commands with `PYTHONPATH=rag/src` while diagnosing INF-01. This is not a replacement for installing dependencies in the venv.

After explicit resource preparation, run applicable opt-in checks:

```bash
RAG_TEST_EMBEDDINGS=1 HF_HUB_OFFLINE=1 rag/.venv/bin/python -m pytest rag/tests -m embeddings
RAG_TEST_OLLAMA=1 rag/.venv/bin/python -m pytest rag/tests -m ollama
rag/.venv/bin/python -m td_rag evaluate --split development
rag/.venv/bin/python -m td_rag evaluate --split acceptance
rag/.venv/bin/python -m td_rag evaluate --split regression
rag/.venv/bin/python -m td_rag evaluate --split acceptance --generator ollama
rag/.venv/bin/python -m td_rag evaluate --split regression --generator ollama
```

Do not download models through ordinary tests or requests. Calibrate only with development cases when an approved change requires it. Do not lower thresholds to make acceptance/regression labels pass. Run applicable existing pre-commit hooks on your changed files. Keep dependencies, model weights, indexes, raw reports, and build artifacts out of Git.

Your RAG milestone is ready for handoff when:

- The selected runtime installs and imports reproducibly, with any external limitation stated.
- Public request/response behavior is documented and covered by tests.
- Scope, context, evidence, and source-provenance checks behave as specified.
- Offline tests and relevant style checks pass; actual remote CI evidence is recorded separately.
- Live evaluation reports true model use, fallbacks, prose-review limits, and measured latency honestly.
- The recipient can reproduce setup, call your package, inspect its warnings, and identify missing evidence.
- Any unpassed strict all-model gate remains visible rather than being replaced by a template-only success claim.

Use this template when you add another task that belongs to you:

```text
ID — Concrete RAG or infrastructure outcome
Status / priority / relative size:
Dependencies or external inputs:
Problem / trigger:
My implementation work and files:
My deliverable and handoff:
Acceptance criteria and tests:
PR / evidence / remaining limits:
```
