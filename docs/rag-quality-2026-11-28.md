# Standalone RAG quality evaluation, November 28, 2026

The assistant passed the saved tests and completed the supported TFSA conversation. Its main defect is action selection. A question can share a banking topic with a reviewed procedure and still ask for a different service. Four unsupported requests received a procedure. Two of them also received a replacement-card appointment action.

## Method and coverage

Used the current catalogue, prepared BGE index, and the existing local Ollama server. Questions went through the same Python pipeline used by chat. Follow-ups received the preceding response’s topic, task and history. A separate CLI session tested numeric clarification choices and reset. The scripted frontend is outside this evaluation.

Model `gemma4:e4b`, digest `eb2177adf7646d15faead94fdad6d3e170dc8015653418a3b7d5d52a6380be5b`. Corpus identity `f1d0be92214de881e47d5e4b3361e505bb4cd6b23c1ecede685155f99132d68c`. Cosine floor 0.67, ambiguity margin 0.02. The evaluation used the installed settings and synthetic customer questions.

The suite with prepared embeddings passed 133 tests. It skipped two opt-in Ollama smoke tests. The live checks below called Ollama separately. The template pipeline matched the expected status and source on all 56 development, 56 acceptance and 21 regression cases. These are previously used cases.

## Retrieval on the 56 saved acceptance cases

| Search | Expected response | First passage relevant | Expected record in top five | Mean reciprocal rank at five |
|---|---:|---:|---:|---:|
| dense | 56/56 | 90.0% | 100% | 0.950 |
| bm25 | 54/56 | 67.5% | 100% | 0.812 |
| hybrid | 56/56 | 82.5% | 100% | 0.908 |

## Live conversation and challenge cases

Each question had an expected status or source and an expected appointment purpose before execution. A pass requires both. The suite includes deliberate edge cases, known controls, and follow-ups. Its score describes this diagnostic sample. Model wording is reviewed separately below.

| Question | Expected | Actual source or status | Button purpose | Writer | Seconds | Pass |
|---|---|---|---|---|---:|---|
| What's a TFSA in plain English? | education-tfsa | clarification_needed | — | template | 0.00 | No |
| What is a cheqing account? | education-chequing | education-chequing | — | ollama | 37.29 | Yes |
| My debit card expires next month. Can I renew it online? | unsupported | unsupported | — | template | 0.60 | Yes |
| How do I open a savings account? | unsupported | clarification_needed | — | template | 0.02 | No |
| Do not schedule a meeting. Where can I replace my damaged debit card? | mock-debit | mock-debit | — | ollama | 11.47 | Yes |
| How do I dispute a debit card purchase? | unsupported | mock-debit | replace_debit | ollama | 13.25 | No |
| My debit card was taken without permission. How do I replace it? | unsupported | mock-debit | replace_debit | ollama | 11.11 | No |
| Can I open a chequing account with two owners? | unsupported | mock-chequing | — | ollama | 9.81 | No |
| Can I use an ATM to buy postage? | unsupported | mock-cash | — | ollama | 9.39 | No |
| Could I schedule a meeting with someone at a branch? | mock-appointment | mock-appointment | general_appointment | template | 10.35 | Yes |
| I would like to speak to someone at a branch. | mock-appointment | mock-appointment | general_appointment | ollama | 7.39 | Yes |
| What is TFSA? | education-tfsa | education-tfsa | — | ollama | 12.98 | Yes |
| How do I open one? | mock-tfsa | mock-tfsa | open_tfsa | ollama | 12.19 | Yes |
| What should I bring? | mock-tfsa | mock-tfsa | — | ollama | 11.96 | Yes |
| Actually, what is online banking? | education-online_banking | education-online_banking | — | ollama | 14.62 | Yes |
| TFSA | clarification_needed | clarification_needed | — | template | 0.00 | Yes |
| What is a TFSA? | education-tfsa | education-tfsa | — | ollama | 12.30 | Yes |
| What is the weather today? | unsupported | unsupported | — | template | 0.00 | Yes |
| I need to book an appointment to replace my damaged debit card. | mock-debit | mock-debit | replace_debit | ollama | 9.42 | Yes |
| Can you tell me my appointment confirmation number? | unsupported | unsupported | — | template | 0.00 | Yes |

Structured results passed on **14/20** turns with Ollama selected and **14/20** in template mode. Of 14 answered turns, 13 used Ollama prose and 1 used fallback prose. Refusals and clarifications bypass generation.

Median end-to-end time for accepted Ollama output was 12.0 seconds. Median time for answered template-mode turns was 12 milliseconds. These single-machine samples include any server queue or load delay. CPU retrieval jobs overlapped part of the live run. They do not establish hardware capacity.
- Fallback for “Could I schedule a meeting with someone at a branch?” after 10.4 seconds. ollama_fallback: unsupported_claim; using the template answer.

## What the user and caller saw

In all four unsupported requests that returned procedural guidance, Gemma’s prose acknowledged the missing evidence or explained the narrower procedure. The structured response still reported `answered` and included unrelated guidance. A caller that renders the supplied fields can show instructions that contradict the text. The template displayed those instructions directly. Both debit-card cases also returned `replace_debit`.

The debit dispute and suspected theft passed the 0.67 cosine floor at 0.722 and 0.736. The source covers replacement of a **damaged** card. These scores show topical similarity. The code checks the topic and passage type before generating an answer. It does not establish that the passage supports the requested action or the condition of the card.

The contracted question “What’s a TFSA in plain English?” was classified as `unknown`. A diagnostic search found the correct definition at 0.849. The main pipeline asked for clarification before searching. The typo “cheqing” did reach the correct definition. For the savings-opening question, the closest eligible procedure belonged to TFSA. Asking for clarification avoided giving those steps, but the user had already identified the account and action.

In the CLI, typing `TFSA` offered a choice of definition or procedure. Selecting `2` returned the definition. “How do I open one?” returned the TFSA procedure and button. After `/reset`, “What should I bring?” prompted for the task again. The clarification labels included awkward phrases such as “for open a sample chequing account”.

Both historical general-appointment questions returned the correct button. The scheduling question triggered `unsupported_claim` and used the template. That template instructs the user to open a simulated panel, although rendering and availability belong to the caller. The request to speak to someone at a branch used Gemma successfully. Each was tested once.

The routing score covers status, source and button purpose. The sample was selected by the evaluator and includes earlier controls. It cannot estimate accuracy for all users or the frequency of intermittent model failures. Only the 20 conversation turns ran with Ollama selected. The 133 saved cases used template output.

## Improvements in priority order

1. Check whether the selected evidence supports the **requested action and its conditions** before returning procedure steps or a booking button. Start with disputes, suspected theft, shared ownership and unsupported ATM services. Record each failure as a regression case. Require zero wrong procedure or button responses on these cases.
2. Improve question-form and coverage handling. Recognize contractions such as “what’s”. When a product has a definition but no opening procedure, explain the missing coverage. Test the same question forms on several products.
3. Validate prose together with the structured response. An answer, its steps and its button should all describe the same task. Report wrong actions and model fallbacks as separate measures.
4. Measure first request, warm generation, retries and timeouts separately on a quiet machine. Repeat with a second, independently authored question set before deciding on ranking changes or GPU capacity.

The local test inputs, per-turn outputs, timings, CLI transcript, and ranking reports are in `.cache/rag/quality-1128/`.
