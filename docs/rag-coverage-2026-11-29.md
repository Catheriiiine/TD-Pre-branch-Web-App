# Procedure coverage check, November 29, 2026

The four wrong-procedure questions from the November 28 review now return `unsupported`. In template mode and with local Ollama selected, all four returned a coverage message, empty sources, null guidance and null booking action. A request to replace a physically damaged debit card still returned the mock source and the `replace_debit` button. A customer who declined booking received the channel guidance alone.

## Results

| Input set | Template | Ollama selected |
| --- | ---: | ---: |
| Original conversation turns | 20/20 | 20/20 |
| Fresh conversation turns | 11/11 | 11/11 |
| Saved development cases | 56/56 | — |
| Saved acceptance cases | 56/56 | — |
| Saved regression cases, including the four failures | 25/25 | — |

The November 28 diagnostic scored 14/20 in each mode. On the 31 turns in each new diagnostic, there were zero wrong procedures, wrong booking actions or unnecessary clarifications. The bare word “TFSA” still prompted for a question. “What's a TFSA in plain English?” returned the public education source. “How do I open a savings account?” returned a coverage message.

The fresh set includes a disputed purchase, a card taken by someone else, shared ownership, buying stamps at an ATM, a cracked card, a follow-up that changes damage to suspected theft, two contracted definitions, opening a savings account, booking for a broken card, and online replacement with no reason given. Expected sources, statuses and actions were set before routing edits. The questions were visible to the implementer. These counts describe this sample. [Repeatable fresh conversations](../rag/tests/integration/test_local_models.py)

Repository checks passed. The suite with local embeddings passed 146 tests and skipped two opt-in Ollama tests. Both passed in a separate live run. Ruff lint, Ruff formatting, Pylint and the knowledge-base validator also passed.

## What the checks measured

Tests used the public Python pipeline, hybrid retrieval, prepared local BGE embeddings and the existing local Gemma model (`gemma4:e4b`). The CLI and future backend callers use that pipeline. The diagnostic checked status, cited record and button purpose. For unsupported turns, it also checked the absence of guidance and action text. Offline tests supplied the wrong candidate at a perfect retrieval score and verified that the generator was never called. [Response-boundary tests](../rag/tests/unit/test_coverage.py)

Ollama supplied prose for 14 of the 16 answered turns. Its general meeting answer failed the claim check once. The template supplied the supported response and button. The other template answer was intentional. It quoted the limited card-replacement overview and asked about damage. Refusals and clarifications ended before generation. Local per-turn results are in `.cache/rag/coverage-check/`.

The original failures informed the source coverage rules. A saved acceptance follow-up exposed a compatibility issue with topic-only context. The fix uses the sole procedure for that topic when the question clearly refers back to it. The development checks also exposed an evaluator assumption that every procedural answer carried structured guidance. The evaluator now checks the cited overview, scope question and absence of an active task and action for conditional channel answers. Existing acceptance labels were preserved. The index was rebuilt after the source metadata change. The evaluated cosine floor was 0.67 and the ambiguity margin was 0.02, the same values used on November 28. A separate development-only grid search selected 0.67 and 0.10. The comparison retained the original settings as planned.

Procedure scope is authored data. New actions, conditions and customer wording need examples and tests. The fresh set is now repeatable regression coverage. [Authoring instructions](../knowledge_base/README.md#procedure-scope)
