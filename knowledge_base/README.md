# Knowledge base — future milestone

Documentation only. No policy corpus, loader, or retrieval index is active in this
milestone.

The current frontend presentation fixtures live in
`frontend/src/lib/demo/scenarios.ts`. They are not verified bank policies and are
not an operational knowledge base.

## Mock banking records

`banking_tasks.json` contains source-backed-looking example records for:

- Opening a chequing account
- Replacing a debit card
- Exploring or opening a TFSA
- Withdrawing cash
- Checking an account balance
- Getting online-banking sign-in help
- Booking a branch appointment

Every record remains a mock or draft unless independently approved.

## Supporting simulated files

- `source_registry.json` — mock source and review metadata
- `change_log.json` — record change history
- `decision_rules.json` — mock routing and escalation rules
- `security_guidance.json` — mock credential-handling safeguards
- `test_cases.jsonl` — mock acceptance and negative tests

These files are documentation fixtures. They must not be presented as TD policy,
official procedures, or approved product guidance.

## Required record fields

Each operational record should contain:

- Stable ID and title
- Task type and keywords
- Customer-facing content
- Recommended and applicable channels
- Next steps
- Preparation checklist
- Eligibility limitations and exceptions
- Provenance and review status
- Source title, URL, owner, and citation label
- Effective, reviewed, and expiry dates
- Approval and change history

## Content rules

- Keep mock and approved records explicitly separated.
- Do not infer an owner or publication date that a source does not disclose.
- Recheck official sources and obtain internal approval before customer use.
- Cite the approved source alongside an answer.
- Never collect passwords, PINs, security codes, or account credentials.
- Do not promise fees, limits, eligibility, availability, or booking confirmation.
- Do not present the simulated booking flow as a real appointment.

## Future organization

```text
knowledge_base/
  banking_tasks.json
  source_registry.json
  change_log.json
  decision_rules.json
  security_guidance.json
  test_cases.jsonl
  concepts.json
  *.jsonl
  README.md
```
