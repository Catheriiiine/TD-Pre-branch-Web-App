# RAG validation report — 2026-11-17

> Baseline report: these are the results before the fixes. The original findings are preserved below. See [RAG_FIX_CHANGELOG.md](RAG_FIX_CHANGELOG.md) for corrections, exact code changes, and the follow-up tests. The import failure was later traced to a hidden editable-install path file, not simply a missing package installation.

## Verdict

**The standalone RAG implementation is not yet complete as a reliable Gemma-based assistant.** Its local retrieval, source handling, templates, and component boundaries provide a useful foundation. However, live generation fails with the installed model runtime, and new questions expose routing and evidence-coverage gaps.

This was a test and review task. Application code, knowledge records, calibration thresholds, frontend code, and backend drafts were not changed. No models were downloaded and the user's running server was not stopped. Test instrumentation and raw reports are in the ignored `.cache/rag/validation/` directory.

## Environment and method

- Python source: the current working tree, including its existing uncommitted RAG implementation.
- Ollama server: `0.40.16`, reachable at the configured loopback address.
- Model: `gemma4:e4b`, installed; Ollama reports the `mlx` runner and a model size of 9,461,576,343 bytes.
- Model digest: `eb2177adf7646d15faead94fdad6d3e170dc8015653418a3b7d5d52a6380be5b`.
- Embeddings: the existing pinned BGE model and local index; no downloads or recalibration.
- Frozen thresholds: similarity cutoff `0.64`, task margin `0.10`.
- Corpus: seven mock procedures, not real banking policies.
- The normal package import failed in `rag/.venv`: `td_rag` was not installed there in editable mode. Tests used `PYTHONPATH=rag/src` to inspect the existing source without modifying the environment. The documented package-install step still needs to be run in that environment.

Tests covered the existing automated suite, the 30 acceptance questions, 21 additional labelled questions, three instrumented live adapter calls, and the existing live Gemma integration test. The additional questions were labelled before running them. Neither their outcomes nor the acceptance outcomes were used to change thresholds.

The 21 additional questions are a small diagnostic set, not a representative sample from customers. Their scores must not be presented as overall banking accuracy.

## Test results

| Check | Result |
| --- | --- |
| Existing tests excluding the live Ollama test | **45 passed**, including real BGE retrieval |
| Existing live Gemma integration test | **Failed**: response used template fallback |
| Ruff lint | Passed |
| Ruff formatting | Passed |
| Pylint with repository configuration | Passed |
| Existing acceptance questions, template mode | **29/30** expected status/source results |
| Existing answerable acceptance questions | **19/20** answered; one safe refusal |
| Existing unsupported acceptance questions | **8/8** correctly rejected |
| Existing ambiguous acceptance questions | **2/2** correctly requested clarification |
| Additional questions, template mode | **12/21** expected status/source results |
| Additional answerable questions | **6/10** answered correctly |
| Additional unsupported questions | **5/9** rejected correctly; four generic procedure responses |
| Additional ambiguous questions | **1/2** requested clarification; one was rejected as unsupported |
| Instrumented live adapter probes | **0/3** accepted Gemma answers; all three fell back |

The existing real-retrieval acceptance test passed its configured gates. That does not mean all possible questions work. The additional questions expose cases absent from that acceptance set.

## Confirmed live-generation blocker

The server accepted connections and found the installed model. Each instrumented request that included the adapter's required JSON schema returned:

```text
HTTP 501
{"error":"structured output is unavailable"}
```

This is different from an outdated Ollama installation, a missing model, or a question absent from the knowledge base. Updating Ollama solved the earlier download problem. The current blocker is compatibility between this installed model/runtime and the application's schema-enforced request.

The failure occurs at the `format` request in [OllamaGenerator.generate](rag/src/td_rag/generation/ollama.py). The application catches the HTTP error and returns the template with a generic `ollama_fallback` warning. It therefore looks as if the assistant answered, although the answer did not come from Gemma.

```mermaid
flowchart LR
    Q[Question] --> R[Local BGE retrieval]
    R --> T[Canonical guidance and template]
    T --> O[Ollama request with JSON schema]
    O --> E[HTTP 501: structured output unavailable]
    E --> F[Template fallback]
```

Three differently worded questions reproduced this error. The existing `test_real_gemma_response` also failed because it received `generation_mode: template` instead of `ollama`.

This result applies to the tested `gemma4:e4b` artifact and its reported MLX runner. It is not a claim that every Ollama model or runtime lacks structured-output support. No alternative artifact or application change was tested here.

## New questions exposed two separate retrieval problems

### Valid questions can be refused

Examples rejected despite having a relevant mock procedure:

- “I need an account for day-to-day spending. Where should I start?”
- “Can I set up a tax free savings account from home?”
- “Can a machine give me banknotes?”
- “I do not want to know about fees. How do I open a chequing account?”

The first three failed the current evidence threshold. The last was rejected by the hard-coded `fees` topic rule, even though the user explicitly excluded that topic. This is a negation-handling problem in [resolveIntent](rag/src/td_rag/intent.py).

Lowering the score cutoff alone is not an adequate fix: the pipeline already accepts some questions whose requested details are missing.

### Related information is mistaken for sufficient information

The corpus does not specify these details:

| Question | Actual behavior |
| --- | --- |
| Can I open a chequing account jointly with my spouse? | Returns the general chequing procedure with `answered` status. |
| How long does a replacement debit card take to arrive? | Returns the damaged-card replacement procedure with `answered` status. |
| Can I open a TFSA if I live outside Canada? | Returns the TFSA-opening procedure with `answered` status. |
| What is the minimum deposit to open a chequing account? | Returns the general chequing procedure with `answered` status. |

These are four failures to address the requested detail and to report missing evidence. They are **not four observed cases of invented numerical facts**: the templates mostly repeat existing generic content. The status and relevance are still wrong for the question.

The [answer pipeline](rag/src/td_rag/pipeline.py) checks task similarity and selects one record, but it does not sufficiently verify whether that record answers the particular question. Expanding all sections of a related record does not fill a missing policy fact.

## Performance measurements

Measurements came from one sequential local run. No concurrent-user load test was performed. Rejection-only cases were excluded from the template response timing below, so immediate keyword rejections do not inflate the speed claim.

| Measurement | Observed value |
| --- | --- |
| Pipeline construction, including BGE model loading | 5.45 seconds |
| Template answer median, 19 answered acceptance cases | 11.94 milliseconds |
| Template answer p95, nearest-rank method, same 19 cases | 35.86 milliseconds |
| First schema-enforced Gemma probe | 21.13 seconds, then fallback after HTTP 501 |
| Subsequent schema-enforced probes | 0.66 seconds and 0.03 seconds, both fallbacks |

Template performance is suitable for this small local corpus. The Gemma probe times are **failure-path latency**, not evidence of successful LLM response speed. Model loading and other machine activity can affect these figures.

## Diagnostic comparison: model works, current adapter contract does not

One additional request used the same TFSA question, evidence prompt, temperature, context setting, and output limit, but omitted the `format` parameter. This was a test-only comparison; no application setting or adapter code was changed.

- HTTP status: **200**.
- Completion: **finished normally** (`done_reason: stop`).
- Elapsed time: **72.55 seconds**.
- Load time reported by Ollama: approximately **0.008 seconds**; this was not primarily a cold model-load delay.
- The returned text parsed successfully as the expected answer/source-ID schema.
- Its cited procedure and preparation chunk IDs were valid. The short answer agreed with the supplied TFSA sample steps on manual review.
- Ollama reported 537 generated tokens over 66.25 seconds of decoding, approximately **8.1 tokens/second**. This count is server-reported generation throughput, not a measurement of how quickly a user can read the answer.

This isolates a viable area for further work: the model can produce JSON from instructions, but the installed runtime rejects the schema-enforcement parameter. One valid response without enforcement does not establish reliable structured generation. Validation, errors, latency, and repeated factual checks would still be required before changing the production adapter.

A 72.55-second non-streamed response is slow for an interactive banking assistant. This is one diagnostic sample, not a p95 estimate or a general hardware benchmark.

## Conversation prompt-size check

A separate check fed template responses back as bounded history, matching the current fallback behavior. It tested prompt construction only; these six turns did not make six additional Gemma calls.

| Turn | Question | History messages | Prompt construction |
| --- | --- | --- | --- |
| 1 | How do I open a TFSA? | 0 | Passed: 1,857 bytes |
| 2 | What should I bring? | 2 | Passed: 2,346 bytes |
| 3 | Please book an appointment for this. | 4 | Passed: 2,657 bytes |
| 4 | What should I bring? | 6 | Failed: conservative context budget exceeded |
| 5 | How do I open a chequing account? | 6 | Passed: 3,036 bytes |
| 6 | Can I do that online? | 6 | Failed: conservative context budget exceeded |

The code budgets UTF-8 bytes against a limit derived from token settings: `4096 - 768 - 256 = 3072`. This is a deliberately conservative approximation, not actual Gemma token counting. On overflow it falls back immediately instead of reducing history further. Even after fixing the server-format compatibility issue, ordinary conversations can therefore lose model generation unless context handling is improved.

## What must change before calling this milestone complete

1. **Resolve the live generation contract.** Use a tested model/runtime that supports the required schema format, or design an explicitly validated text-to-JSON generation path. Do not simply remove validation or treat template fallback as successful Gemma inference.
2. **Expose fallback reasons.** Distinguish model/runtime errors, invalid JSON, unknown citations, output filtering, prompt-size limits, and timeouts. The current single warning hid the HTTP 501 cause.
3. **Check question-specific evidence.** A related task record is not enough for questions about deposits, timing, joint ownership, or eligibility. Unsupported details need a clear refusal or clarification.
4. **Improve topic and negation handling.** Preserve appropriate scope limits without rejecting a supported question merely because it mentions an excluded topic negatively.
5. **Fix and test context budgeting.** Reduce expendable history or use a suitable token-counting method before giving up on generation. Add paraphrase and multi-turn regression cases from these findings. Obtain a fresh independent evaluation set after fixes; do not claim these now-inspected cases remain held out.
6. **Restore the local package installation.** Run the documented editable-install command in the same virtual environment used for the CLI.

The knowledge base should also expand with the team's agreed scope. That work alone will not fix the schema-format failure or hard-coded topic checks.

## Reproduction and evidence

The source test commands used were:

```bash
PYTHONPATH=rag/src HF_HUB_OFFLINE=1 RAG_TEST_EMBEDDINGS=1 \
  rag/.venv/bin/python -m pytest rag/tests -m 'not ollama' -q

PYTHONPATH=rag/src HF_HUB_OFFLINE=1 RAG_TEST_OLLAMA=1 \
  rag/.venv/bin/python -m pytest rag/tests -m ollama -q
```

The second command requires access to the running local Ollama server and currently reproduces the live failure.

For the missing editable installation, the existing setup command is:

```bash
rag/.venv/bin/python -m pip install -c rag/constraints.txt -e './rag[dev,embeddings]'
```

It was not run during this validation task.

Local diagnostic artifacts:

- [Benchmark script](.cache/rag/validation/benchmark.py): test cases, timing, and HTTP observation.
- [Template results](.cache/rag/validation/template.json): the 30 acceptance and 21 additional questions.
- [Instrumented live results](.cache/rag/validation/live.json): three real schema-format failures and their server responses.
- [Live pytest output](.cache/rag/validation/live-pytest.txt): failure of the existing integration test.
- [Additional diagnostic script](.cache/rag/validation/diagnostics.py): the comparison request and conversation prompt-size checks.
- [Additional diagnostic results](.cache/rag/validation/diagnostics.json): comparison output and prompt checks.

These cache files contain only the synthetic test questions and their responses. They are ignored by Git and will not be shared by committing this report. The report contains the key evidence needed for review.
