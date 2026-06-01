#!/usr/bin/env bash
# Start the Ollama Agent backend (which also serves the web UI).
set -euo pipefail

cd "$(dirname "$0")/backend"

# Create a virtualenv on first run.
if [ ! -d ".venv" ]; then
  echo "Creating virtualenv..."
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -e .

# Make sure the Ollama server is reachable.
if ! curl -fsS "${OLLAMA_HOST:-http://localhost:11434}/api/tags" >/dev/null 2>&1; then
  echo "WARNING: Ollama does not appear to be running at ${OLLAMA_HOST:-http://localhost:11434}"
  echo "Start it with:  ollama serve   (and pull a model: ollama pull llama3.2:3b)"
fi

echo "Starting Ollama Agent on http://localhost:8000"
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 "$@"
