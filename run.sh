#!/usr/bin/env bash
# Start the Ollama Agent backend (which also serves the web UI).
set -euo pipefail

cd "$(dirname "$0")/backend"

# Create a virtualenv on first run. Check for the activate script (not just the
# directory) so a broken/partial .venv from a previous failed run is recreated.
if [ ! -f ".venv/bin/activate" ]; then
  if ! python3 -c "import ensurepip" >/dev/null 2>&1; then
    echo "ERROR: Python's venv module is unavailable (ensurepip missing)." >&2
    echo "Install it, then re-run:" >&2
    echo "  sudo apt install -y python3-venv   # or python3.X-venv matching your Python" >&2
    exit 1
  fi
  echo "Creating virtualenv..."
  rm -rf .venv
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
