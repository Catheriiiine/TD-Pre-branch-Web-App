# Knowledge base — future milestone

This directory contains documentation and future source-data records.
It is **not loaded by the active Next.js frontend**.

## Active records

The future backend loader is designed to read:

```text
knowledge_base/knowledge_base.json
```

That file contains complete mock records with `loader_active: true`.

Records in `banking_tasks.json` remain public-source drafts.
They must not be loaded as mock records and must not be presented as approved TD policy.

## Record status

- **Mock content:** explicitly identified with `provenance: "mock"`
- **Public education:** stored separately in `concepts.json`
- **Official public references:** draft only and not yet approved
- **Source metadata:** not a substitute for internal policy approval

Mock records must never be presented as verified TD policies.

## File roles

- `knowledge_base.json` — active mock task records
- `banking_tasks.json` — draft public-source reference records
- `concepts.json` — public educational definitions
- `decision_rules.json` — simulated channel-routing rules
- `security_guidance.json` — simulated safety rules
- `source_registry.json` — source metadata
- `test_cases.jsonl`, `acceptance.jsonl`, `development.jsonl`, `regression.jsonl`, and the `hybrid_*` JSONL files — test expectations
- `change_log.json` — knowledge-base change history
- `test_statuses.json` — response-status definitions
- `validate.py` — structural and cross-reference validation

## Terminology

Use these field names consistently:

- `intent`: normalized task identifier
- `active_task`: active task identifier or `null`
- `active_topic`: active educational topic or `null`
- `keywords`: matching keywords
- `recommended_channel`: primary mock channel
- `alternative_channels`: fallback mock channels
- `appointment_purpose`: normalized task identifier or `null`
- `provenance`: `"mock"`, `"public_education"`, or `"official_public_source_reference"`
- `review_status`: review state
- `expected_record`: matching record ID or `null`

Do not use `task` and `intent` interchangeably.

Use `active_task` for task-oriented conversations and `active_topic` for educational conversations. Unknown or ambiguous context should use `null`; implementations must not infer unrelated records.

## Data rules

1. Every active record must have a unique `id`.
2. Every test reference must point to an existing mock or educational record.
3. Unsupported or ambiguous requests must not answer using an unrelated record.
4. Never collect passwords, PINs, security codes, or full account numbers.
5. Never present mock, public-reference, or draft content as live TD policy.
6. Live account balances, availability, fees, rates, and eligibility must not be fabricated.
7. `banking_tasks.json` is not loader input unless separately approved and copied into the active loader format.
8. Public-source records require owner, effective date, internal approval evidence, and a visible citation before promotion.

## Test statuses

The JSONL test suites use these statuses:

- `answered` — return an answer or mock record
- `unsupported` — explain that the demo cannot perform or verify the live request
- `clarification_needed` — ask the user to select or clarify an intent or topic
- `answered_with_security_guidance` — return task guidance and urgent security guidance
- `refuse_sensitive_information` — do not accept or process credentials or security information

Tests with `expected_record: null` must not retrieve an unrelated record.

## Source promotion

Before moving a public-source draft into active customer-facing use:

1. Recheck the live source.
2. Confirm publication and effective dates.
3. Record a page owner or content owner.
4. Record internal approval and approver.
5. Keep the approved source reference visible in the response.
6. Replace or revise conflicting channel-routing fields.
7. Run `python knowledge_base/validate.py`.
8. Re-run the full test suite.

Draft status is not promotion. Source metadata is not a substitute for internal approval.

## Validation

Run:

```bash
python knowledge_base/validate.py
```
```
