# Knowledge base compatibility and local chat performance

> This is the earlier single-answer baseline. See the [chat evaluation](rag-chat-evaluation.md) for the current two-request interface, development calibration and full-turn timings.

The standalone Python package uses the catalogue, seven fictional procedures and six public educational definitions. The web demo and future backend remain separate. All performance results below refer to one Apple M2 Mac with 16 GB of memory and a local Ollama server using Metal. The measurements do not establish throughput for concurrent users.

## How a turn works

```mermaid
flowchart TD
    Start[Question submitted] --> Safety{Safety concern?}
    Safety -->|Yes| Message[Refusal and separate safety message]
    Safety -->|No| Retrieve[Resolve context and retrieve evidence]
    Retrieve -->|Incomplete or ambiguous| Stop[Clarification or refusal]
    Retrieve -->|Supported| Prepared[Prepare complete answer and sources]
    Prepared --> Model[Generate with Ollama]
    Model -->|Valid output| Reply[Display answer and sources]
    Model -->|Deadline or invalid output| Fallback[Use prepared answer and warning]
    Fallback --> Reply
```

The chat prompt appears after loading the embedding model, running a search and requesting an Ollama warm-up. A nine-second deadline starts when input is received. It includes retrieval, prompt construction, provider negotiation and generation. This reserves one second for final output. The deadline cancels the local wait. It cannot guarantee that a worker thread or the model server stops immediately. A slow search returns a temporary-unavailable message with no asserted banking facts. A slow generator preserves the complete prepared result and any appointment request action.

## Validation results

The revised catalogue produced 27 sections. The corpus hash is `048b2d3dd7e41bab389e59cb592d45af539b1660a8d525e6fc5efc73fb3c377e`. The development-only grid search selected a cosine floor of 0.68 and an ambiguity margin of 0.10. These apply to the dense evidence score. RRF orders candidates.

| Dataset | Cases | Original status and record matched | Active contract passed | Invalid sources |
| --- | ---: | ---: | ---: | ---: |
| Development | 56 | 56 | 56 | 0 |
| Acceptance | 56 | 56 | 56 | 0 |
| Regression | 25 | 25 | 25 | 0 |
| Compatibility | 14 | 12 | 14 | 0 |

The template evaluation used local BGE embeddings. All original labels remain unchanged. The new draft tests informed the sign-in, credential and mixed-task fixes. Cases acceptance-10, acceptance-13, acceptance-19 and regression-07 exposed insufficient evidence after the migration. The revised mock steps describe available funds, ATM withdrawals and meetings with branch representatives more clearly. These results are regression evidence. Independent evaluation still needs new cases.

Two draft labels differ from the active safety contract. For theft, mock-test-11 expects a routine debit record and security guidance. The active response declines replacement, gives the separate loss message and cites no routine procedure. For disclosure, mock-test-12 expects a dedicated status. Both cases use `unsupported` and a specific reason. A generic refusal fails the compatibility check. See the per-case `original_match` and `correct` fields. The detector only recognizes certain wording. Never use actual credentials or personal data in this prototype.

## Model selection

Before changes, the first Gemma turn took 74.41 seconds with a cold provider and an already constructed pipeline. The next five generated turns had a median of 8.36 seconds. This small diagnostic and the longer final run have different question mixes.

The selection trial compared the same six questions about a TFSA definition and opening, a damaged card, a meeting, preparation and a cash withdrawal. Each model used 4,096 context tokens and a 128-token output cap. The trial excluded model warm-up. Times include any fallback. The comparison preceded the final citation constraints and the final evidence wording changes. Other local work overlapped some trials.

| Ollama model | Median seconds | Valid generated replies | Observation |
| --- | ---: | ---: | --- |
| qwen3:0.6b | 1.71 | 6/6 | One cash withdrawal answer was just “atm”. |
| qwen3:1.7b | 4.79 | 6/6 | Best balance of completeness and speed in the sample. |
| gemma4:e4b | 9.05 | 2/6 | Four requests needed the prepared answer. |

Each model also ran two TFSA questions at output caps of 96, 192 and 384 tokens, and at a 2,048-token context with a 128-token cap. Across all 14 trials per model, the two Qwen variants each produced 14 valid responses. Gemma produced five. Larger output budgets gave no clear benefit on the short questions. Qwen 1.7B took a median of 7.10 seconds for the two shorter-context trials. The selected settings use a 4,096-token context and a 128-token output cap.

## End-to-end verification

The benchmark cycles through 56 development cases, 56 acceptance cases and eight repeats. It constructs each request with the case's explicit context, flushes the same output as chat and records the elapsed time. It starts each case independently. A separate live test carries history across seven turns. Provider and search times are included in the total and must not be added again.

The first 120-turn run had a median of 3.85 seconds and a maximum of 7.84 seconds. The model supplied 81 of 86 attempted answers. Review found five rejected source IDs and a wording error in online banking definitions. The generator now constrains source IDs to the retrieved set when schema enforcement is available. The local validator rejects the observed shift from a limitation on the explanation to a limitation on the product.

### Repeat run with constrained citations

| Replies | Count | Median | 95th percentile | Maximum |
| --- | ---: | ---: | ---: | ---: |
| All chat turns | 120 | 4.18 s | 6.19 s | 7.12 s |
| Valid generated output | 82 | 5.05 s | 6.33 s | 7.12 s |
| Prepared fallback | 4 | 4.74 s | 5.12 s | 5.18 s |

All turns finished under ten seconds. Ollama supplied 82 of 86 attempted answers (95.35%). The four fallbacks protected online banking definitions. There were no rejected source IDs. The remaining 34 turns were 22 refusals, 10 clarifications and two limited procedure overviews. These did not call the model.

The pipeline took 5.97 seconds to load, followed by 0.36 seconds of warm-up with the model already resident. These times precede the chat prompt. Peak Python memory was about 512 MiB, excluding the Ollama server. Median search time was 21 ms, including 20 ms of query embedding. The median Ollama call took 4.98 seconds. The 82 validated calls reported median prompt processing of 0.40 seconds and token generation of 4.51 seconds. The selected model digest was `8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7`.

Review found that acceptance-18 repeated an appointment request verbatim despite a valid citation and action. A subsequent check returns the prepared answer on an exact echo. The timing table predates that final check. The regression test exercises the exact failure and the live chat test retries the question separately.

A separate 120-turn template comparison measured a 49.8 ms median, a 113.7 ms 95th percentile and a 189.7 ms maximum. It overlapped part of the live workload. No extra query cache was needed.

## Reproduction

With the local models prepared, start Ollama and run these commands from the repository root.

```bash
export PYTHONPATH=rag/src HF_HUB_OFFLINE=1
rag/.venv/bin/python -m td_rag validate-kb
rag/.venv/bin/python -m td_rag index
for split in development acceptance regression compatibility
do
  rag/.venv/bin/python -m td_rag evaluate --split "$split"
done
rag/.venv/bin/python -m td_rag benchmark-latency --generator ollama --turns 120
RAG_TEST_EMBEDDINGS=1 rag/.venv/bin/python -m pytest rag/tests -m embeddings -q
RAG_TEST_OLLAMA=1 rag/.venv/bin/python -m pytest rag/tests -m ollama -q
```

Reports stay under `.cache/rag/reports/`. The benchmark uses a sequential workload and no answer cache. Automatic checks cover output shape, source selection, generated IDs and selected claims. They cannot prove the factual correctness of every sentence. Future work should prioritize fresh cases, longer conversations and independent review of generated text before changing the retrieval algorithm.
