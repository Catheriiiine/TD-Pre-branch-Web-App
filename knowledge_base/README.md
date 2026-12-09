# Knowledge base — future backend milestone

This directory is documentation and future source-data storage. The current
Next.js frontend is independent and does not load these records.

The backend knowledge loader reads `knowledge_base.json` and validates every
record against `KnowledgeRecord`.

## Active record file

Use this file as the source of truth:

```text
knowledge_base/knowledge_base.json
