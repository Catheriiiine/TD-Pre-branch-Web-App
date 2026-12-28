# Hybrid RAG evaluation — 2026-11-21

## Scope and reproducibility

These measurements use the local 13-document, 27-chunk corpus: seven preserved mock procedures and six public-source educational definitions. No frontend or backend integration, model training, new model download, GPU migration or new package dependency was introduced.

BGE runs on CPU, using `BAAI/bge-small-en-v1.5` at revision `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a`. BM25 uses k1=1.5 and b=0.75; hybrid uses equal RRF weights, k=60 and ten candidates per list. Search, schema and lexical snapshots were explicitly rebuilt. Source passage text is embedded; alias metadata is used only by BM25.

The five evaluation files were hashed before the first new-model evaluation. Their labels remain unchanged. Calibration reads only the combined 56 development cases. The acceptance and regression cases never select thresholds. Acceptance failures did inform code fixes, so the final score is **regression evidence, not an independent held-out performance estimate**. Fresh QA-authored cases are still needed.

Final semantic floor: **0.67**. Cross-topic ambiguity margin: **0.02**. These are raw cosine values, not fused-score thresholds. The first hybrid-development calibration used 0.66/0.04; source-only dense passage embeddings were evaluated on development data and recalibrated to 0.67/0.02. Subsequent query corrections did not lower these values.

- Corpus SHA-256: `569893d2dcc7b96935cc762b1711120322b4e8f7a7f63a5cca4d151164c1f2e6`.
- Combined development SHA-256: `714f6a0804459dd47988efa55b0000072596bc92e13f1a4a668f12cc978205a4`.
- Combined acceptance SHA-256: `10403412d07384a5f803b1416c052b5a0332b1ed21fb76c3f32f36ccfff610fa`.
- Retrieval contract: `hybrid-sections-v2`.

## Final hybrid results

| Split | Cases with correct status and source | Answerable coverage | Document recall@5 | Wrong or unsupported answers | Invalid source/guidance results |
| --- | --- | --- | --- | --- | --- |
| Development | 56/56 | 100% | 100% | 0 / 0 | 0 |
| Acceptance | 56/56 | 100% | 100% | 0 / 0 | 0 |
| Historical regression | 21/21 | 100% | 100% | 0 / 0 | 0 |

Question-type accuracy is 100% on the **24 labelled acceptance cases**; the older cases have no question-type labels and are excluded from that denominator. Section recall@5 is 100%; for legacy cases without a section label, only document relevance is measured. Historical recall@3 means three **distinct records**, while recall@5 means five **chunks**; these are not interchangeable measures.

The aggregate gate requires at least 90% document recall@3, document and requested-section recall@5, answerable coverage, at least 95% labelled question-type accuracy, zero wrong/unsupported answers, valid source fields, and correct refusal/clarification statuses. Strict opt-in integration tests additionally require every acceptance and regression case to match. No checks were weakened to obtain a pass.

## Search mode comparison

All modes use the same loaded BGE model and frozen hybrid-development evidence cutoffs. This compares candidate ranking, not independently optimized systems. BM25 mode still calculates dense scores for the common semantic gate.

| Mode | Correct responses | Recall@5 | First-result relevance | MRR@5 | Warm search median / p95 | Warm template response median / p95 |
| --- | --- | --- | --- | --- | --- | --- |
| dense | 56/56 | 100% | 90.0% | 0.9500 | 11.6 / 16.3 ms | 11.2 / 14.0 ms |
| bm25 | 54/56 | 100% | 67.5% | 0.8125 | 12.0 / 12.9 ms | 11.8 / 13.0 ms |
| hybrid | 56/56 | 100% | 82.5% | 0.9083 | 11.1 / 12.9 ms | 11.0 / 12.1 ms |

Dense search ranks the first relevant passage better on this small corpus. Hybrid answers all saved cases after evidence checks, but this experiment does **not** prove that hybrid ranking is better. `--retrieval dense` remains available. BM25 alone safely asks for clarification on two savings-account cases; its candidate recall is high but its first result is less reliable.

MRR and first-result relevance use expected document **and section when labelled**. Timing is a single warmed, sequential local run, not a load test. Model startup and indexing are excluded. The response measurement includes its own retrieval; do not add the separately measured search time. Cached development-calibration searches are not used for latency claims. Model startup, memory pressure and concurrent workloads remain unmeasured.

## Failures found and corrected

1. A bare `TFSA` query could choose a procedure or definition without knowing which was requested. Recognized bare topics now return explicit choices; unrelated unknown questions still require evidence before offering banking choices.
2. Repeated search aliases in dense passage embeddings distorted similarity. Dense embeddings now use source text; lexical search retains aliases separately. Index metadata records this distinction.
3. A savings-account plural was not recognized, and overlapping TFSA words could win fusion. Query inflection normalization and plural topic recognition preserve the requested subject. A stronger conflicting semantic candidate now causes clarification: the old absolute-gap check could accept the weaker semantic interpretation.
4. `general appointment` lacked explicit topic context for preparation. It is now recognized as the general appointment topic without overriding a specific TFSA/debit context.
5. Short equivalent phrases (`take out cash`, `login`, `get into my banking profile`) scored poorly after section selection. Narrow query normalization maps them to withdrawal or online-banking sign-in language while preserving negation. This is a documented alias layer, not a general language-understanding model.
6. A preparation question containing `appointment` could suggest a new appointment. Booking suggestions now follow question type and respect explicit refusal to book.
7. Evaluation hashes initially covered only the old development file. They now bind all combined cases, with separate mode filenames and explicit chunk/section/type metrics.

The first acceptance hybrid run matched 51/56 cases, including one wrong source selection. The final hybrid run matches 56/56 with no wrong source. Earlier strict integration runs also failed on safe refusals; those failures were kept visible while fixing the code. The labelled cases were not changed.

## Live Ollama check

Installed model: `gemma4:e4b`; digest `eb2177adf7646d15faead94fdad6d3e170dc8015653418a3b7d5d52a6380be5b`. No `ollama pull` or server restart was performed.

| Question | Status / generation mode | Time |
| --- | --- | --- |
| What is TFSA? | answered / ollama | 37.236 s |
| What is a chequing account? | answered / ollama | 9.823 s |
| What is a savings account? | answered / ollama | 9.343 s |
| What is a debit card? | answered / ollama | 11.185 s |
| What is an ATM? | answered / ollama | 11.367 s |
| What is online banking? | answered / ollama | 10.165 s |
| How do I open one? | answered / ollama | 11.961 s |
| What should I bring? | answered / ollama | 8.441 s |
| Please book a TFSA appointment | answered / ollama | 15.087 s |
| What is the TFSA contribution limit? | unsupported / template | 0.009 s |

All nine answerable samples used Ollama; none fell back. The first request took 37.24 seconds; the other eight had a median of 10.68 seconds. The unsupported limit request returned before generation. The runtime used its known prompt-JSON compatibility path and reported `ollama_format: prompt_json; response validated locally`.

The six definition answers were inspected against their selected authored passages. They explained the concept without opening steps or appointment suggestions. TFSA opening and booking answers retained mock labels and stated that no booking was made; preparation returned the sample checklist. This is a small sample, not proof of model-wide grounding. Historical appointment fallback issues were not exhaustively retested in this sample.

These results point to generation as the main response-time cost in the measured local configuration. They do not establish whether a GPU is necessary. Test smaller generators, streaming, model residency, token budgets, memory pressure and concurrent demand before deciding on hardware.

## Validation commands and evidence

Run from the repository root. `PYTHONPATH` works around the existing macOS editable-install issue; dependencies remain in `rag/.venv`.

```bash
PYTHONPATH=rag/src rag/.venv/bin/python -m pytest rag/tests -q
rag/.venv/bin/ruff check rag
rag/.venv/bin/ruff format --check rag
PYTHONPATH=rag/src PYLINTHOME=.cache/pylint rag/.venv/bin/pylint --rcfile=.pylintrc --reports=n --score=n rag/src/td_rag rag/tests
PYTHONPATH=rag/src RAG_TEST_EMBEDDINGS=1 HF_HUB_OFFLINE=1 rag/.venv/bin/python -m pytest rag/tests -q
PYTHONPATH=rag/src RAG_TEST_EMBEDDINGS=1 RAG_TEST_OLLAMA=1 HF_HUB_OFFLINE=1 rag/.venv/bin/python -m pytest rag/tests -q
PYTHONPATH=rag/src rag/.venv/bin/python -m td_rag benchmark --split acceptance
```

Final check counts are recorded in the [change audit](../RAG_HYBRID_CHANGELOG.md). The ordinary suite blocks network access and skips opt-in model checks. Embedding tests use prepared files only. Full-model checks need the running local server; they do not download anything. Frontend checks were not rerun because frontend files and runtime behavior were unchanged.

Local raw artifacts (ignored by Git): `.cache/rag/reports/acceptance-benchmark.json`, `development-hybrid-template.json`, `regression-hybrid-template.json`, and `.cache/rag/hybrid/live-check.json`. The latter retains all sampled generated prose and timings. The baseline snapshot and first failed benchmark are also retained there. Reproduce measurements with the commands above rather than relying on local caches on another machine.

Future validation should add independently authored spelling errors, unfamiliar descriptions, malicious/off-topic requests, negative clauses, conflicting context and missing policy details. Current regex scope rules and source checks are incomplete; no broad safety or financial-advice capability is claimed.
