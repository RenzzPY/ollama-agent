"""FastAPI application: chat API + static frontend."""

from __future__ import annotations

import json
import os
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .agent import run_agent
from .config import settings
from .ollama_client import OllamaError, list_models
from .schemas import ChatRequest, ModelInfo, ModelsResponse

app = FastAPI(title="Ollama Agent", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

FRONTEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "frontend")
)


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/models", response_model=ModelsResponse)
async def models() -> ModelsResponse:
    try:
        raw = await list_models()
    except OllamaError:
        raw = []
    infos = [ModelInfo(name=m.get("name", ""), size=m.get("size")) for m in raw if m.get("name")]
    return ModelsResponse(models=infos, default=settings.ollama_model)


def _sse(event: dict) -> str:
    """Serialize an event dict as a Server-Sent Events frame."""
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@app.post("/api/chat")
async def chat(req: ChatRequest) -> StreamingResponse:
    messages = [m.model_dump() for m in req.messages]

    async def event_source() -> AsyncIterator[str]:
        async for event in run_agent(
            messages, model=req.model, temperature=req.temperature
        ):
            yield _sse(event)

    return StreamingResponse(
        event_source(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------------------
# Static frontend (mounted last so it doesn't shadow /api routes)
# ---------------------------------------------------------------------------

if os.path.isdir(FRONTEND_DIR):

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))

    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
