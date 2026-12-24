# TD-Pre-branch-Web-App

A TD-inspired **university prototype** with a standalone frontend and a separate local RAG package. Explore scripted banking questions, sample service-channel recommendations, and a simulated branch appointment.

**Not affiliated with TD. Procedures, branches, and appointments are simulated. Standalone RAG also includes source-backed financial definitions. Do not enter personal or account information.**

## Pre commits
Before you start, run the pre commit setup to make sure our code style matches, check out the PRECOMMIT.md file.

Before committing, make sure your code follows these rules:

**Commit messages**: Use Conventional Commits, e.g., feat: add login page, fix: resolve error, refactor: simplify code, chore: update dependencies, docs: update README, or test: add unit tests.

**Function naming**: Use camelCase (e.g., getUserData()), not snake_case (e.g., get_user_data()). Classes and React components should use PascalCase.

**Function documentation**: Every function must have at least one descriptive docstring (Python) or JSDoc comment (JavaScript/TypeScript) explaining what it does.

**No magic numbers**: Avoid unexplained hardcoded numbers in your code. Define meaningful named constants instead (e.g., MAX_RETRIES = 3).

**Code formatting**: Follow consistent formatting and indentation. Ruff and Prettier will automatically fix most formatting issues.

**Unused code**: Remove unused imports and variables.

**Imports**: Keep imports properly organized (automatically handled by Ruff and ESLint).

**File quality**: Do not commit merge conflict markers, invalid JSON/YAML, private keys, or unnecessarily large files.

**If a commit fails**: Read the error message, fix the reported issues, and try again. If files were automatically formatted, stage them again using git add before recommitting.

To manually check all files:
```bash
pre-commit run --all-files
```

## Current milestone

The web application is `frontend/`. It works without Python, an API key, environment variables, or a backend server.

- Responsive Next.js interface with reusable components and a green-and-white theme.
- Seven scripted banking examples, covering online banking, ATM, phone, and branch channels.
- Follow-up buttons for next steps, sample documents, and a confirmed demo appointment.
- Fictional branch, purpose, date, and time selection.
- Simulated confirmation that adds a structured event and checklist to the conversation.
- Loading, unsupported-question, validation, and empty-availability states.
- Temporary React state only. Refresh or New conversation clears the demo.

The **web interface is not connected to AI yet**. Typed questions match the displayed scripts exactly, ignoring case and terminal punctuation. Other input gets an explicit unsupported response. The frontend has no intent detection, retrieval, LLM inference, account access, real reservation, or persistence. The separate `rag/` package now provides local hybrid semantic/BM25 retrieval, source-backed definitions, mock procedure responses, and an optional Ollama generator through Python and CLI interfaces.

## Run the standalone RAG

Python 3.12 is required. Run from the repository root:

```bash
python3.12 -m venv rag/.venv
rag/.venv/bin/python -m pip install -c rag/constraints.txt -e './rag[dev,embeddings]'
rag/.venv/bin/python -m td_rag prepare
rag/.venv/bin/python -m td_rag index
rag/.venv/bin/python -m td_rag chat --generator template
```

`prepare` explicitly downloads the pinned BGE model. Later queries work offline. The committed calibration applies to the current 13-document corpus; after changing data, run `calibrate` with development cases before evaluation.

For conversational answers, start local Ollama, run `ollama pull qwen3:1.7b` once, and select `chat --generator ollama`. Wait for the prompt before submitting a question. See the [timing and compatibility report](docs/rag-compatibility.md) and [RAG setup](rag/README.md#macos-editable-install-troubleshooting).

For the JSON catalogue, authoring templates, and appointment-button contract, see the [catalogue milestone report](docs/rag-catalogue-validation.md).

See [RAG setup, tests, and integration](rag/README.md) and [RAG architecture](docs/rag-architecture.md). RAG dependencies stay in `rag/.venv`. No FastAPI service is included.

## Run the frontend locally

Prerequisites: Node.js 22 or newer compatible with the installed Next.js release, and npm. The project was validated with Node.js 22.

```bash
cd frontend
npm ci
npm run dev
```

Open **http://127.0.0.1:3000**. No `.env` file is required. The API URL in `frontend/.env.example` is an unused future placeholder.

All JavaScript dependencies are installed locally in `frontend/node_modules`; no global npm packages are required. Python dependencies downloaded before the scope change are isolated in `backend/.venv`, which is ignored by Git and is not needed to run this milestone.

## Validate

From `frontend/`:

```bash
npm run lint
npm run typecheck
npm run build
npm run test:e2e
```

On a machine without a Playwright browser, install Chromium into a project-local directory first:

```bash
PLAYWRIGHT_BROWSERS_PATH=.playwright-browsers npx playwright install chromium
```

The test configuration uses this local directory. If you already have a compatible browser installed, set `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` to its absolute path to avoid downloading another browser. Run `npm run build` before the browser tests. Tests start their own production frontend on port 3100; no backend is used. Do not rebuild while a browser test is running.

Production preview:

```bash
npm run build
npm run start
```

`npm run types:generate` and `npm run types:check` were reserved during initial full-stack setup. They intentionally report that API integration is deferred; they are not current validation commands.

## Repository map

```text
frontend/          Active Next.js app, mock fixtures, and frontend tests
backend/           Future backend documentation and preserved inactive Python drafts
rag/               Active standalone Python RAG package, CLI, tests, and calibration
knowledge_base/    Mock procedures, public educational definitions, evaluation datasets
docs/              Architecture, milestone inventory, and demo guide
AGENTS.md          Current scope and conventions for future coding sessions
plan.md            User-owned original full-stack plan; preserved unchanged
```

The user narrowed the scope after initial backend scaffolding. Existing Python files have been preserved without deletion or further implementation. They do not form a runnable backend and are not connected to the frontend. See the [exact file inventory](docs/scope-map.md).

## Try the demo

1. Choose **Explore a TFSA**.
2. Read the clearly labelled sample branch recommendation.
3. Select **What should I bring?** to display the sample checklist. On mobile, close the booking sheet first.
4. Choose a fictional branch, a weekday, and a time in the appointment panel.
5. Select **Confirm simulated booking**.
6. Return to the conversation. The acknowledgement and checklist are now in chat.
7. Select **Where is my appointment?** to inspect the temporary booking context.
8. Select **New conversation** or refresh to start again.

For online, ATM, and phone examples, try chequing accounts, cash withdrawal, and sign-in help. Every channel choice is a fictional scenario, not a verified banking requirement.

## Documentation

- [Architecture and data flow](docs/architecture.md)
- [Current MVP and future milestones](docs/scope-map.md)
- [Demo guide and limitations](docs/demo-guide.md)
- [Backend status](backend/README.md)
- [RAG setup and integration](rag/README.md)
- [Knowledge-base format and review rules](knowledge_base/README.md)

The existing [MIT license](LICENSE) is preserved.
