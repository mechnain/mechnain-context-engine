# Mechnain Context Engine

A local-first context layer for people supervising AI agents.

Mechnain Context Engine is a memory/context compiler for work with Codex, ChatGPT, Claude Code, Cursor, Base44, and other coding or product-building assistants. It captures raw work, extracts durable memories, lets you approve what matters, retrieves only relevant context, and produces a pasteable context pack for the next AI-agent task.

This is not a normal notes app and not just a chatbot. It is built around one question:

> What does the AI agent need to know right now to do this task well, without repeating old mistakes?

## What Problem It Solves

AI-agent work often repeats the same context: project goals, hardware inventory, filename rules, previous failures, decisions, style preferences, tool-specific instructions, and things that must not be repeated. Repeating that context manually wastes time and causes inconsistent results.

Mechnain Context Engine stores those durable learnings locally and compiles focused context packs before the next AI-agent run.

## V1 Includes

- Dashboard with project and memory metrics
- Project management
- Raw log inbox with Markdown copies
- Manual memory creation
- Rule-based memory extraction
- Candidate memory review
- Memory library with search and filters
- SQLite FTS5 memory search
- Context pack builder
- Markdown/text export
- Seed data
- Prompt library
- Core tests

## V2 Includes

- Better extraction pipeline with optional LLM-assisted extraction
- Duplicate detection
- Memory pruning
- Salience scoring
- Usage tracking
- Project summaries
- Weekly maintenance page
- Conflict/stale memory detection
- Tool-specific context pack templates
- Backup and restore
- Import/export system
- Advanced retrieval scoring
- Prompt library
- In-app instructions for Codex, ChatGPT, Cursor, and Base44
- Markdown memory sync into `memory/*.md`
- Weekly maintenance report export

## Installation

Requires Python 3.11+.

```bash
pip install -r requirements.txt
```

## How To Run

```bash
streamlit run app.py
```

The app initializes the SQLite database automatically at `data/mechnain_context_engine.sqlite`.

## Docker / Self-Host Deployment

The Docker setup keeps Mechnain Context Engine local-first. SQLite, exports, raw logs, backups, context packs, and Markdown memory mirrors stay on the host through bind mounts.

Build the image:

```bash
docker build -t mechnain-context-engine .
```

Run the container on Windows PowerShell:

```powershell
docker run --rm -p 8501:8501 -v "${PWD}/data:/app/data" -v "${PWD}/memory:/app/memory" mechnain-context-engine
```

Run with Docker Compose:

```bash
docker compose up --build
```

Then open:

```text
http://localhost:8501
```

Persistent host paths:

- `data/` stores SQLite, raw logs, exports, backups, and context packs.
- `memory/` stores Markdown memory mirrors and project memory files.

Optional LLM extraction can be enabled by passing environment variables:

```powershell
$env:OPENAI_API_KEY="your_key"
$env:OPENAI_MODEL="gpt-4o-mini"
docker compose up --build
```

Before upgrading or rebuilding the container, use **Backup / Restore** in the app or copy the `data/` and `memory/` folders. The container filesystem is disposable; the mounted folders are the durable state.

If you expose the app outside a trusted private network, put it behind a reverse proxy with authentication and HTTPS. The app intentionally does not include built-in auth.

## Tests

```bash
pytest
```

or:

```bash
python -m pytest
```

## First-Time Setup

1. Run the app.
2. Open the Dashboard.
3. Click **Load seed data**.
4. Review the seeded projects and approved global memories.
5. Create your own project or start pasting raw logs.

## Create A Project

Go to **Projects**, open **Create project**, and enter:

- project name
- description
- active goal
- current status
- tools used
- constraints

Projects can be edited or archived later.

## Paste A Raw Log

Go to **Inbox / Raw Logs** and paste a raw conversation, Codex output, build log, error, README, prompt draft, or project note. On save, the app:

- stores the log in SQLite
- writes a Markdown copy under `data/raw_logs/`
- marks it unprocessed

## Extract Memories

Go to **Extract Learnings**, choose an unprocessed raw log, and run extraction.

Rule-based extraction detects durable lines containing phrases such as:

- remember
- do not
- failed
- decision
- next time
- preference
- constraint
- avoid
- must
- never
- always
- file name
- error
- fix
- lesson

The extractor generates candidate memories with type, content, reason, tags, salience, scope, status, and source.

## Approve Memories

Candidate memories are not used in context packs by default. Review them in **Extract Learnings** or **Memory Library** and choose:

- approve
- reject
- edit
- archive
- mark stale
- promote hot

Approve only memories that are durable and useful.

Bad memory:

```text
Worked on robot today.
```

Good memory:

```text
For the 4WD Rover, preserve the existing PS4_ESP32_Robot.ino filename because the controller setup depends on it.
```

## Build A Context Pack

Go to **Context Pack Builder** and enter:

- project
- task
- target tool
- desired output
- optional constraints
- max memories to include

The retrieval engine scores memories using project match, scope, salience, keywords, usage count, tool relevance, recency, and stale/archive/rejected penalties.

The generated context pack includes:

- target tool
- project
- task
- desired output
- user preferences
- project summary
- current goal
- relevant constraints
- decisions already made
- known failures / avoid
- tool rules
- useful patterns
- relevant resources
- final task prompt

You can save it to SQLite, export `.md`, export `.txt`, or download the Markdown.

## Use With Codex

Choose **Codex** as the target tool. Paste the **Final Task Prompt** into Codex before it starts work. The prompt emphasizes:

- repository inspection
- direct implementation
- preserving existing filenames
- acceptance criteria
- tests
- no fake features
- no unnecessary questions

After Codex finishes, paste its output, test results, build errors, or decisions back into Inbox.

## Use With ChatGPT

Choose **ChatGPT** for planning, writing, debugging explanations, or practical decision support. The generated prompt keeps the answer direct and prevents irrelevant memory dumping.

## Use With Cursor

Choose **Cursor** when editing an existing codebase. The prompt emphasizes inspecting relevant files, targeted edits, preserving file names, and explaining changed files.

## Use With Base44

Choose **Base44** for app-building or product flows. The prompt emphasizes real screens, useful data structures, professional UI style, and no fake metrics or payment/export dependency.

## Backup And Restore

Go to **Backup / Restore**.

Available actions:

- export all database content to JSON
- export approved memories to Markdown
- copy the SQLite database to `data/backups/`
- restore from a JSON export

Restore is safe by default and merges data. If you choose **Wipe existing data before restore**, you must type `RESTORE` before the destructive action runs.

## Weekly Maintenance Outputs

Go to **Prune / Maintenance** to sync approved memories into the Markdown memory folder and export a weekly maintenance report.

Markdown sync writes:

- `memory/hot.md`
- `memory/preferences.md`
- `memory/global_constraints.md`
- `memory/decisions.md`
- `memory/failures.md`
- project files under `memory/projects/`
- archived/stale memory notes under `memory/archive/`

Weekly maintenance reports are written to `data/exports/` and include duplicate candidates, conflict warnings, stale suggestions, low-salience archive suggestions, hot memory promotion suggestions, and recommended weekly actions.

## Optional LLM Extraction

LLM extraction is disabled by default and is never required.

Optional environment variables:

```bash
set OPENAI_API_KEY=your_key
set OPENAI_MODEL=gpt-4o-mini
```

If `OPENAI_API_KEY` is missing or the LLM response cannot be parsed, the app falls back to rule-based extraction without breaking.

## Folder Structure

```text
mechnain-context-engine/
├── app.py
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── README.md
├── .dockerignore
├── .gitignore
├── pytest.ini
├── .streamlit/
├── data/
│   ├── raw_logs/
│   ├── context_packs/
│   ├── exports/
│   ├── backups/
│   └── seed/
├── memory/
│   ├── hot.md
│   ├── preferences.md
│   ├── global_constraints.md
│   ├── decisions.md
│   ├── failures.md
│   ├── projects/
│   └── archive/
├── src/
│   ├── db.py
│   ├── models.py
│   ├── ingest.py
│   ├── extract.py
│   ├── llm_extract.py
│   ├── retrieve.py
│   ├── context_pack.py
│   ├── prune.py
│   ├── summarize.py
│   ├── backup.py
│   ├── templates.py
│   ├── seed.py
│   └── utils.py
├── prompts/
└── tests/
```

## Roadmap

- Add richer semantic retrieval with local embeddings
- Add memory graph views
- Add per-tool export bundles
- Add local-only model support through Ollama or llama.cpp

## Troubleshooting

If the app does not start, verify Python and dependencies:

```bash
python --version
pip install -r requirements.txt
streamlit run app.py
```

If no memories appear in a context pack, approve candidate memories first or check **Include candidate memories** in the builder.

If search behaves oddly, use simpler keywords. SQLite FTS5 is used when available; the app falls back to normal text matching if FTS is unavailable.

If restore does not add expected records, check whether matching project names already exist. Non-destructive restore avoids overwriting existing projects with the same name.
