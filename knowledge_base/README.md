# Knowledge base — future milestone

This directory contains documentation and future source-data records. It is **not loaded by the active Next.js frontend**.

## Active records

The future backend loader is designed to read:

```text
knowledge_base/knowledge_base.json
```

That file is the only currently designated active loader input.

## Record status

- **Mock content:** explicitly identified with `provenance: "mock"`
- **Public education:** separately stored in `concepts.json`
- **Official public references:** draft only and not yet approved
- **Source metadata:** not a substitute for internal policy approval

Mock records must never be presented as verified TD policies.

## File roles

- `knowledge_base.json` — active mock task records
- `banking_tasks.json` — draft official/public-source reference records; not a loader input
- `concepts.json` — educational definitions
- `decision_rules.json` — simulated channel-routing rules
- `security_guidance.json` — simulated safety rules
- `source_registry.json` — source metadata
- `test_cases.jsonl`, `acceptance.jsonl`, `development.jsonl`, `regression.jsonl`, and the `hybrid_*` JSONL files — test expectations
- `change_log.json` — knowledge-base change history

## Current terminology

Use the following field names consistently:

- `intent`: normalized task identifier
- `keywords`: matching keywords
- `recommended_channel`: primary sample channel
- `alternative_channels`: fallback sample channels
- `appointment_purpose`: normalized task identifier or `null`
- `provenance`: `"mock"` or `"official_public_source_reference"`
- `review_status`: review state

Do not use `task` and `intent` interchangeably.

## Data rules

1. Every active record must have a unique `id`.
2. Every test reference must point to an existing record.
3. Unsupported or ambiguous requests must not be answered using an unrelated record.
4. Never collect passwords, PINs, security codes, or full account numbers.
5. Never present mock, public-reference, or draft content as live TD policy.
6. Live account balances, availability, fees, rates, and eligibility must not be fabricated.

## Test statuses

The JSONL test suites use these statuses:

- `answered` — answer and optionally return the expected record
- `unsupported` — explain that the demo cannot perform or verify the request
- `clarification_needed` — ask the user to select or clarify an intent
- `answered_with_security_guidance` — return a result plus urgent or sensitive-information guidance
- `refuse_sensitive_information` — do not accept or process credentials or security information

Tests with `expected_record: null` must not retrieve an unrelated record.

## Source review

Before customer-facing use:

1. Recheck each live source.
2. Confirm publication and effective dates.
3. Record a page owner or content owner.
4. Obtain internal approval where required.
5. Keep the source reference visible alongside customer-facing guidance.

## Validation

Run:

```bash
python knowledge_base/validate.py
```
