# Knowledge base — source-backed preparation records

This folder contains documentation and data drafts for a future knowledge-base milestone. The current frontend does not load these files: there is no active policy loader, retrieval index, or connection to TD. The scripted frontend examples remain in `frontend/src/lib/demo/scenarios.ts` and are separate from these records.

## Banking task records

`banking_tasks.json` contains seven enriched task records: chequing account opening, TD Access Card replacement, TFSA, cash withdrawal, balance lookup, online-banking sign-in help, and branch appointment booking. Each record keeps its stable ID and adds:

- A recommended channel and applicable channels, with actionable next steps.
- A customer preparation checklist and eligibility, limitation, or exception notes.
- A customer-facing source title, preferred URL, and citation label.
- Publisher/source owner, page-level owner, last-reviewed date, and source effective/update dates where known.
- Provenance and review status.

## Source and approval rules

- The links point to public TD customer-facing pages identified for these scenarios. A public page is not, by itself, evidence of internal approval for this product or chatbot.
- All seven entries are marked `source_review_required`. Verify the live page, its exact instructions, and organizational approval before using these records to answer customers.
- Where the page does not disclose a content owner or last-updated/effective date, the corresponding structured field is `null`; do not infer one. `last_reviewed_at` records when this repository's source reference was checked, not the bank's publication date.
- Keep advice on fees, limits, eligibility, security, and required documents conditional unless a current, approved source explicitly supports it. Link customers to the source for details that may change.
- Show `customer_facing_source.citation_label` alongside a clear link to `customer_facing_source.url` when an approved record is displayed.
- Never present the simulated frontend appointment or sample response as a real bank transaction, appointment, or policy.

## Future organization

```text
knowledge_base/
  banking_tasks.json  Source-backed task drafts (not loaded by the current app)
  concepts.json       Public education records
  *.jsonl             Scenario/test examples
  README.md           Content rules and provenance notes
```
