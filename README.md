# Ollama Agent

A local AI agent with a clean web chat UI, powered entirely by [Ollama](https://ollama.com).
No cloud APIs, no keys — the model runs on your machine.

## Features

- **Local LLM** via Ollama (default `llama3.2:3b`, switchable from the UI).
- **Streaming** token-by-token responses (Server-Sent Events).
- **Tool calling** — the agent can autonomously use built-in tools:
  - `calculator` — safe arithmetic evaluation
  - `current_datetime` — current UTC date/time
  - `read_file` / `list_files` — sandboxed to a local `workspace/` directory
- **Clean web UI** — model selector, live tool-call trace, suggestions.
- **FastAPI backend** that also serves the static frontend.

## Architecture

```
frontend/            static chat UI (HTML/CSS/JS, no build step)
backend/
  app/
    main.py          FastAPI app: /api/chat (SSE), /api/models, serves frontend
    agent.py         agent loop: stream -> detect tool calls -> run -> repeat
    ollama_client.py async wrapper over the Ollama HTTP API
    tools.py         tool schemas + safe implementations
    config.py        settings (env / .env)
    schemas.py       request/response models
  workspace/         sandbox the file tools are allowed to read
```

Request flow: the browser POSTs the conversation to `/api/chat`. The backend
streams `/api/chat` from Ollama with the tool schemas attached. If the model
emits tool calls, the agent runs them locally, appends the results, and loops
until the model returns a plain answer — all streamed back to the UI as events.

## Prerequisites

1. **Ollama** installed and running:
   ```bash
   curl -fsSL https://ollama.com/install.sh | sh
   ollama pull llama3.2:3b   # a tool-calling capable model
   ```
   (`ollama serve` runs automatically as a service after install.)
2. **Python 3.10+** with the `venv` module (on Debian/Ubuntu: `sudo apt install -y python3-venv`)

## Quick start

```bash
./run.sh
```

Then open <http://localhost:8000>.

`run.sh` creates a virtualenv, installs the backend, warns if Ollama isn't
reachable, and starts the server (which also serves the UI).

## Manual start

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
uvicorn app.main:app --reload --port 8000
```

## Configuration

Copy `backend/.env.example` to `backend/.env` and edit:

| Variable          | Default                  | Description                          |
| ----------------- | ------------------------ | ------------------------------------ |
| `OLLAMA_HOST`     | `http://localhost:11434` | Ollama server URL                    |
| `OLLAMA_MODEL`    | `llama3.2:3b`            | Default model (must be pulled)       |
| `TEMPERATURE`     | `0.7`                    | Sampling temperature                 |
| `MAX_TOOL_ROUNDS` | `5`                      | Max tool-call rounds per message     |
| `FILES_ROOT`      | `./workspace`            | Sandbox dir for the file tools       |

## Adding your own tools

1. Implement a function in `backend/app/tools.py` that returns a string.
2. Register it in `TOOL_IMPLEMENTATIONS` and add a matching JSON schema to `TOOL_SCHEMAS`.

That's it — the agent will pick it up automatically.

## Development

```bash
cd backend
pip install -e ".[dev]"
ruff check app
mypy app
```
