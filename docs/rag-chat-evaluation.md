# Milestone 3 chat evaluation

The local prototype uses the same seven simulated procedures and six public definitions. No evidence, index, ranking algorithm, or calibration threshold changed in this milestone. The added conversation tests exercise the chat wrapper. They do not select evidence thresholds.

```mermaid
flowchart LR
    Message --> Safety{Safety issue?}
    Safety -->|Yes| Fixed[Reviewed safety message]
    Safety -->|No| Intent[Python checks the current message and context]
    Intent -->|Unclear or corrected| Match[Local Qwen suggests a match]
    Match --> Evidence[Python validates and retrieves each requested part]
    Intent -->|Clear| Evidence
    Evidence --> Prepared[Prepare complete Python reply]
    Prepared -->|Time available| Write[Qwen generates constrained wording]
    Write -->|Valid| Reply[One answer with numbered references]
    Write -->|Timeout or invalid| Fallback[Use prepared wording]
    Prepared -->|No time| Fallback
    Fallback --> Reply
```

The user-facing timer starts before request construction and stops after the terminal output flush. Warm-up is separate. The legacy latency mix exercises the original one-answer interface. The other suites use `answerTurn` and the same display function as chat. An elapsed time of ten seconds or more fails the sequential target, including when the answer is correct.

## Data and baseline

The new development and evaluation files contain 150 and 200 separate synthetic messages. They include informal wording, topic switches, corrections, card descriptions, follow-ups, multiple questions, partial coverage, safety and unsupported requests. The files share phrasing patterns across subjects, so they do not establish accuracy on real customer traffic. The 50-case intent run repeats selected evaluation cases and checks that a model interpretation was attempted. It is not an independent sample. The user's TFSA and damaged-card transcript is an explicit regression test.

The earlier Python implementation matched 123/150 development and 168/200 evaluation cases with the earlier evaluator. It did not check the new conditional-card interaction or combined visible text. The development failures and user transcript informed the changes. The initial aggregate evaluation breakdown and selected live replies were inspected during implementation. Treat reruns as regression evidence. All original labels were preserved.

The revised Python path passed all three runs of the new development, evaluation and intent sets, the existing quality and holdout sets, 180 conversation turns, 50 compound turns and the legacy mix. Default unit tests include twenty simulated writing failures covering connection loss, delayed responses, truncation, malformed output and invented claims. Another test holds the provider open after cancellation and checks that the caller receives the prepared answer before cleanup finishes.

## Development limits

The same first three development questions per group were replayed under each limit. Intent probes used vague messages and corrections. Writing probes used multiple, partial and informal questions. The small sample shows feasibility, not a statistically significant speed difference.

| Stage | Output limit | Cases correct | Median total seconds | Maximum seconds |
| --- | ---: | ---: | ---: | ---: |
| Intent | 32 | 6/6 | 5.15 | 5.66 |
| Intent | 48 | 6/6 | 4.85 | 5.36 |
| Intent | 64 | 6/6 | 4.73 | 5.51 |
| Writing | 64 | 9/9 | 3.42 | 5.01 |
| Writing | 96 | 9/9 | 3.09 | 4.31 |
| Writing | 128 | 9/9 | 3.11 | 4.46 |

The smallest tested complete outputs used 32 tokens for intent and 64 for writing. One 32-token intent probe had insufficient time for a writing call. Its prepared reply was complete.

## Final live reruns

Three sequential passes used the local BGE-small index and Qwen3 1.7B with thinking off. Each suite used the same loaded pipeline. The table pools measured times across runs, including fallback and safety turns. The six chat rows contain 880 turns per pass with repeated synthetic questions. The last two rows are separate diagnostics.

| Suite | Replies across three passes | Matched | Median seconds | 95th percentile | Maximum seconds | At least 10 seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Compound | 150 | 150 | 1.762 | 3.974 | 5.952 | 0 |
| Intent | 150 | 150 | 2.200 | 3.001 | 3.477 | 0 |
| Dialogue | 600 | 600 | 1.246 | 3.125 | 5.552 | 0 |
| Quality | 600 | 600 | 1.006 | 2.293 | 3.381 | 0 |
| Holdout | 600 | 600 | 0.942 | 2.142 | 3.649 | 0 |
| Conversation | 540 | 540 | 0.813 | 2.384 | 4.433 | 0 |
| **All sequential chat** | **2,640** | **2,640** | **1.059** | **2.869** | **5.952** | **0** |
| Legacy single-answer comparison | 360 | 360 | 0.010 | 1.989 | 2.525 | 0 |
| Two and four simultaneous requests | 18 | 18 | 2.381 | 4.724 | 4.954 | 0 |

Python handled all 135 safety turns. Qwen wrote constrained prose in 2,504 of 2,505 non-safety turns. One reply used the already prepared wording because the remaining budget was too short. All 2,504 attempted writing calls produced accepted output. Intent detection ran on 522 turns, 521 of which also used a writing call. Python accepted 507 model classifications (97.1%) and rejected 15 subject conflicts. These are validation rates. Final task correctness comes from the separate labelled checks. All 2,520 expected sections occurred within the first five results after section routing, including 2,511 at rank one. These results do not guarantee performance on unknown questions or on a suspended or heavily loaded computer.

The three runs are in the ignored local directory `.cache/rag/m3/` as `ollama-<suite>-<0..2>.json`. The earlier slow run is under `initial/`. The [release commands](../rag/README.md#verify-a-chat-release) write new reports under `.cache/rag/reports/`.

## Initial live findings

The first 200-case live dialogue run matched 200 labels with a 2.56-second median, 5.35-second 95th percentile and 6.81-second maximum. Of 185 non-safety turns, 182 used constrained Qwen writing, two timed out and one skipped writing. The 50-case intent run accepted 47 model interpretations and rejected three conflicts. Python retained the correct result for all 50.

A subsequent initial compound run had one 29.87-second reply. It failed the release target. The trace attributed 29.56 seconds to the model request even though the configured allowance was 6.5 seconds. It does not identify the underlying cause. The revised client waits for the HTTP task only until its deadline, then cancels the task and lets cleanup finish separately. An operating system pause or an unresponsive terminal can still delay a complete reply. Initial measurements remain separate from the reruns.

## Wording review

The implementing assistant reviewed 50 synthetic replies from the initial live dialogue run. This was a self-review, not a blinded human study. The sample used Python random seed 530 and successive samples in this order.

| Group | Replies | Scores in sample order |
| --- | ---: | --- |
| Informal | 7 | 4, 5, 5, 5, 5, 4, 4 |
| Vague | 6 | 5, 5, 4, 4, 5, 5 |
| Correction | 6 | 4, 4, 4, 4, 4, 4 |
| Switch | 6 | 4, 5, 4, 4, 4, 4 |
| Multiple | 7 | 4, 5, 4, 4, 4, 4, 4 |
| Partial | 6 | 3, 3, 3, 4, 3, 4 |
| Follow-up | 5 | 3, 4, 3, 3, 5 |
| Safety | 4 | 4, 4, 4, 4 |
| Unsupported | 3 | 3, 3, 4 |

The mean was 4.04/5. A score of 5 denotes a direct, natural and complete reply. A 4 indicates minor awkwardness, 3 indicates mechanical or repetitive wording, 2 indicates a fragmented or confusing reply, and 1 indicates a misleading or unusable one. Generic limitations and repeated channel details were the main weaknesses. The revised wording identifies missing details such as fees or limits and reduces repeated channel information. Qwen's phrasing remains constrained by approved sentences. I checked the same sample against the first final rerun. Fourteen answers had changed. Seven previously generic or repetitive replies improved from 3 to 4 (sample positions 33, 34, 35, 37, 39, 41 and 42). The other ratings stayed the same. The revised self-review mean was 4.18/5. A fresh independent assessment is still needed for a claim about real users.


# Previous milestone — historical results

## Local chat evaluation, 19 December 2026

The prototype has seven simulated procedures and six public educational definitions. Tests used synthetic questions, the local BGE-small English model, NumPy exact search, BM25, equal-weight RRF and Qwen3 1.7B on an Apple M2 with 16 GB of memory. These measurements apply to the tested Mac and question mix. They do not establish the quality of real banking advice or a service guarantee.

## User-visible behaviour

```mermaid
flowchart LR
    Input[Message] --> Safety{Security issue}
    Safety -->|Yes| Clear[Safety message and empty context]
    Safety -->|No| Plan[Resolve context and up to two requests]
    Plan --> Search[Search and check each request separately]
    Search --> Python[Prepare cited answers or ask a question]
    Python -->|One definition in Ollama chat| Qwen[Select one or two reviewed sentences]
    Qwen -->|Validated text or full fallback| Reply[Display every part with its own sources]
    Python -->|Other turns| Reply
    Reply --> Context[Return bounded context to caller]
```

Python displays every required step, checklist item, channel, condition and appointment action. It owns clarification, security and scope decisions. The chat model can select a shorter definition using complete source sentences. It cannot invent additional claims or remove required procedure items. A rejected response returns the original definition and a visible warning. The compatibility method `answer` can also produce an introductory sentence above a complete procedure.

A message asking whether an appointment is required receives information. A supported appointment request can return the simulated action. No appointment is made. An ambiguous condition applies only to the task that asked about it. A safety event stops both parts and clears caller context.

## Quality

The original 151 contracts and labels stay in place. Mixed questions still receive clarification through the one-answer interface. Chat uses separately labelled multi-part expectations. See the [previous compatibility report](rag-compatibility.md) for the two historical draft safety labels that differ from the active contract.

| Check | Observed outcome |
| --- | --- |
| Existing development, acceptance, regression and compatibility | 56/56, 56/56, 25/25 and 14/14 under the active contract |
| Before the changes on 200 chat questions | 127/200 matched status, record, question type, safety reason and action in both template and Ollama modes |
| Chat regression suite | 200/200 with complete item, source and action checks |
| Fresh synthetic set on its first template run | 196/200, 30/30 follow-ups and 20/20 compound turns |
| Fresh set after corrections | 200/200 on rerun. Treat this as regression evidence |
| Thirty six-turn conversations | 180/180 per pass, including history rollover and changes of topic |
| Two-request workload | 50/50 per pass, cycling the twenty labelled requests |

The earlier pipeline returned a single answer, so it could not satisfy the new two-part cases. The before-change comparison measured answer behaviour only. Its timing excluded display. With the original Ollama pipeline just 1 of 13 returned preparation answers reproduced every checklist item verbatim. Paraphrases can convey the same meaning, so that number is not a count of factual omissions. The new check requires ordered visible items, exactly once, as well as the structured list.

The first 200 cases were frozen before code changes. Their failures informed work on query expansion, question wording, exclusions and follow-ups. The separately authored 200-case file has no exact question overlap with the first file. It uses synthetic templates, with repeated phrasing across topics. Its first pass found two misclassified “Explain how” questions and two valid requests rejected because they included “in the demo”. These informed the subsequent corrections. Neither set was used to select retrieval cutoffs. A blinded human evaluation still needs fresh questions.

| Fixture | SHA-256 |
| --- | --- |
| turns.jsonl | `7e0567d258f3494f60f001283f66487a5568f58d5d6704b4bb273a5ce4285dcc` |
| holdout.jsonl | `225941bbc130f6b95fa9e042926324975baf21311522ed98dfee3098482c8733` |

## Retrieval and calibration

The active snapshot contains 27 sections. It uses retrieval contract `catalogue-sections-v4`, corpus hash `4526dc020001336dc2c4c1efb714cebbb41e069c1d924bbc82eb82ca0a80b912` and the pinned BGE revision in `rag/calibration.json`. Topic, task and requested section can expand the search query. Coverage checks use the actual request. Source IDs and excerpts always come from indexed sections.

The original development set did not represent many short contextual requests. A preliminary calibration using only those 56 examples selected a cosine floor of 0.76 and rejected valid results. The final grid used those 56 cases and 20 additional development cases covering short references, alternate wording and out-of-scope requests. The resulting cosine floor is 0.72 with a 0.10 ambiguity margin. No acceptance labels were changed. Raw BM25 and fused ranks never serve as confidence.

| Development ranking | First relevant result | Recall in first five |
| --- | ---: | ---: |
| Dense cosine | 95.0% | 100% |
| BM25 | 87.5% | 100% |
| Hybrid RRF | 97.5% | 100% |

On the original acceptance set, hybrid first-result relevance was 95% and recall in five was 100%. The new chat evaluator always checks both document and section. On the first fresh run, the unfiltered first result matched 85.7% of expected sections. After filtering by the detected section type, it matched 98.8%. Raw section recall in five was 99.4%. The 95% target was met only after section routing on these new questions. The report exposes both results. An additional reranker would need to improve this without increasing unsupported answers or missing the response deadline.

## Local experiments

The nearest-example experiment matched 8 of 13 supported development probes to the right record using 32 labelled examples. A nearest neighbour exists even for all seven unsupported questions. This comparison is a diagnostic with no rejection threshold. It does not authorize a procedure or change the active router.

The longest active passage uses 94 tokens including search metadata, so a smaller 128-token cap would leave the current corpus intact. An isolated exercise packed forty synthetic two-sentence instructions into fixed token windows. No synthetic instructions entered the index.

| Token limit | Overlap | Windows | Instructions intact | Repeated tokens |
| ---: | ---: | ---: | ---: | ---: |
| 128 | 0% | 10 | 32/40 | 0 |
| 128 | 15% | 12 | 36/40 | 209 |
| 256 | 0% | 5 | 36/40 | 0 |
| 256 | 15% | 6 | 40/40 | 190 |
| 384 | 0% | 4 | 37/40 | 0 |
| 384 | 15% | 4 | 40/40 | 171 |

Keep the section-based index and return complete selected sections. The window experiment measures boundary loss only. It cannot predict retrieval quality on future documents.

| Qwen output cap | Short definitions accepted | Median | Maximum |
| ---: | ---: | ---: | ---: |
| 64 | 6/6 | 3.74 s | 4.23 s |
| 96 | 6/6 | 3.52 s | 3.82 s |
| 128 | 6/6 | 3.82 s | 4.04 s |

The default of 64 tokens is the smallest successful cap. The trial does not establish which cap is fastest. The response speed improvement comes mainly from reducing generation calls. The nine distinct explanations observed during the three live quality passes used reviewed source sentences. A short definition may omit a useful example. The full educational record and source reference remain available.

## Complete response timing

The timer covers request construction, context handling in the turn API, retrieval, optional generation, validation and the final output flush. Model startup was 6.06 s followed by 0.33 s of warm-up with Ollama already resident. Both occurred before the prompt. Python peak memory during the first quality pass was approximately 504 MiB, excluding Ollama. The test used the installed Qwen digest `8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7`. Other local checks overlapped parts of the benchmark.

| Workload across three passes | Turns | Median | P95 | Maximum | Accepted Qwen calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chat quality | 600 | 0.015 s | 3.881 s | 5.495 s | 84/84 |
| Conversation | 540 | 0.022 s | 0.048 s | 0.067 s | No calls |
| Two requests | 150 | 0.047 s | 0.088 s | 0.102 s | No calls |
| Original single-answer benchmark | 360 | 0.030 s | 4.235 s | 4.738 s | 78/78 |

All 1,650 sequential turns finished under 10 seconds. This total counts repetitions. The model produced 14% of chat quality answers and 21.7% of the original benchmark answers. The respective medians for model-generated replies were 3.72 s and 3.85 s. Python-only responses account for the lower overall median. The three original benchmark passes had individual medians of 0.025, 0.030 and 0.035 seconds. The previously saved 120-turn run had a 4.18 s median, 6.19 s P95 and 7.12 s maximum. The workloads share the same questions, but the generation policy changed.

The repeated live workload started before the final language corrections and single-answer introduction fix. The final template checks repeated every suite. An opt-in integration check caught the old single-answer method attempting to generate an entire procedure at the 64-token limit. The schema now restricts that introduction to the reviewed channel reason. Interactive chat always uses Python for that procedure.

### Final code check

After the corrections, the separate 200-question file also passed in live Ollama chat. Median latency was 0.017 s, P95 was 4.09 s and the maximum was 4.58 s. All 24 requested explanations were accepted, with a median of 3.94 s. Python handled the other 176 turns. Loading and warm-up before the prompt took 7.07 s and 2.71 s. The first-result match was 86.9% before section filtering and 100% after filtering. Use the 196/200 initial score above to assess unfamiliar questions.

The final checks passed 203 offline tests, five opt-in embedding checks and four live Ollama integration tests. Ruff, formatting, Pylint and offline knowledge validation passed. The final template checks also matched all 20 additional development labels. The chat caller was checked interactively with a combined definition and procedure, a checklist, an appointment question and request, a topic correction, reset, a damage confirmation and a loss report.

### Concurrent diagnostic

Two simultaneous requests completed in 4.59 and 8.77 s. With four simultaneous requests, Qwen completed two in 3.48 and 7.18 s. The other two returned the full prepared definition and a timeout warning at approximately 9.00 s. All six answers were correct. This diagnostic failed the median, P95 and generation-rate targets. A single local Ollama worker cannot reliably serve four simultaneous generations within the budget. Investigate queueing and serving capacity before a multi-user deployment.

## Reproduction

Follow the [local commands](../rag/README.md#verify-a-chat-release) after explicit index rebuilding and development-only calibration. Repeat the original latency command three times to compare with the individual medians. Each invocation of that command replaces the preceding report. The turn suites write numbered reports under `.cache/rag/reports/`. Use `benchmark --split development` to compare retrieval modes.

The frontend and backend remain independent. No hosted service was connected. The next evaluation should include independent human review, unfamiliar language, and a queueing test on the intended deployment hardware. Use a new evaluation set for any decision to replace the embedding model.
