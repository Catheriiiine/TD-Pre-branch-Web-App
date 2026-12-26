# Development conventions

This is a local university prototype. It is not a TD service.

## Approved current scope — frontend demo and standalone RAG

- The Next.js frontend remains a scripted, standalone demo. Do not connect it to RAG or add HTTP endpoints as part of the RAG milestone.
- `rag/` is the active Python RAG package. It owns local embeddings, retrieval, template generation, and the optional local Ollama adapter.
- `knowledge_base/mock/` contains sample procedures, not verified TD policies. Preserve mock provenance in procedure outputs.
- `knowledge_base/education/` contains authored definitions checked against CRA/FCAC sources. Preserve `public_education` provenance, source URLs, versions and review dates; these are not TD policies or personalized advice.
- `knowledge_base/catalog.json` owns topic/task IDs, topic aliases and listed content files. Add supported topics/tasks through JSON; new evidence types or detail categories still require RAG work.
- Use `validate-kb` for offline authoring checks and `kb-schema` for schema export. Draft templates are not active content. Keep generated schemas synchronized with their Pydantic models.
- `booking_suggestion` is the caller's appointment-button interface. Preserve its type, label, purpose and source IDs on generation fallback; the caller owns rendering and booking.
- Keep dense cosine, BM25 and RRF scores distinct. RRF ranks are not evidence confidence. Definitions cannot trigger appointments. Alias metadata is searchable but is not cited evidence.
- Rebuild indexes explicitly after corpus/chunker/index changes. Recalibrate only on development cases; do not change acceptance labels or weaken checks to hide refusals. Record whether test cases informed fixes.
- No authentication, external banking integrations, persistent sessions, or real appointments.
- Preserve inactive Python drafts under `backend/` unchanged. Do not move, delete, or revert them without approval.
- Install RAG dependencies in `rag/.venv`; model and index artifacts belong in ignored `.cache/rag/`. Never install Python or JavaScript packages globally.
- Model downloads are explicit (`prepare` and `ollama pull`), never implicit in requests or tests.
- Use the repository's camelCase function names, type hints, descriptive docstrings, Ruff rules, and Pylint configuration. Do not weaken existing hooks.
- Run `rag/.venv/bin/python -m pytest rag/tests`, `rag/.venv/bin/ruff check rag`, `rag/.venv/bin/ruff format --check rag`, and Pylint with the root `.pylintrc`.
- Default tests must not need embeddings, a running server, network access, or API keys. Live model checks are explicitly opt-in.
- Calibrate only with development cases. Never lower retrieval thresholds to fit acceptance labels. Record safe refusals and model limitations honestly.
- The caller owns conversation state. RAG can suggest booking but cannot confirm or reserve anything.
- Frontend checks remain `npm run lint`, `npm run typecheck`, `npm run build`, and `npm run test:e2e` from `frontend/`.
- `types:generate` and `types:check` remain deferred. See `docs/scope-map.md` and `rag/README.md`.

## General and future full-stack conventions

The full-stack conventions below were written before the scope change. Backend commands and generated API types apply only after that future milestone is explicitly approved.

- Use ASD-STE100 language when explaining work to the user. This rule does not apply to generated files or code.
- Use diagrams to explain architecture, modes, and relationships.
- Keep the Next.js UI in `frontend/`, RAG evidence handling in `rag/`, and future booking/application business rules in `backend/`.
- Keep routes small. Services own business rules; repositories own data access.
- Use strict TypeScript, Python type hints, and Pydantic API models.
- Regenerate API types with `cd frontend && npm run types:generate` after schema changes. Never hand-edit `api.generated.ts`.
- All policy data and bookings must be clearly labelled simulated. Do not add personal data collection, authentication, real banking links, payments, or external services without a scope change.
- Preserve the LICENSE and user-owned plan.md. Never commit secrets, virtual environments, or build output.
- Add behaviour tests for changed business rules and update relevant docs.
- Backend checks: `cd backend && .venv/bin/python -m pytest`.
- Frontend checks: `cd frontend && npm run lint && npm run typecheck && npm run build`.
- Start the backend before `npm run types:check` or `npm run test:e2e`; see README for commands.
- In-memory storage requires one backend worker. Booking confirmation and its chat event must remain atomic and idempotent.
- No service keys are needed. Future provider adapters must preserve source labels and validated output contracts.
