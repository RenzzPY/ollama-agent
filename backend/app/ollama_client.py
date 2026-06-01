"""Thin async wrapper around the Ollama HTTP API."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from .config import settings


class OllamaError(RuntimeError):
    """Raised when the Ollama server returns an error or is unreachable."""


async def list_models() -> list[dict[str, Any]]:
    """Return the models available on the local Ollama server."""
    url = f"{settings.ollama_host}/api/tags"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.json().get("models", [])
    except httpx.HTTPError as exc:
        raise OllamaError(f"Could not reach Ollama at {settings.ollama_host}: {exc}") from exc


async def chat_stream(
    messages: list[dict[str, Any]],
    *,
    model: str,
    temperature: float,
    tools: list[dict[str, Any]] | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """Stream chat responses from Ollama as parsed JSON chunks.

    Yields each NDJSON object emitted by `POST /api/chat`. The final chunk has
    `done == True`. Tool calls (when the model decides to use a tool) appear in
    `chunk["message"]["tool_calls"]`.
    """
    url = f"{settings.ollama_host}/api/chat"
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": True,
        "options": {"temperature": temperature},
    }
    if tools:
        payload["tools"] = tools

    try:
        async with httpx.AsyncClient(timeout=settings.request_timeout) as client:
            async with client.stream("POST", url, json=payload) as resp:
                if resp.status_code != 200:
                    body = (await resp.aread()).decode("utf-8", "replace")
                    raise OllamaError(f"Ollama returned {resp.status_code}: {body}")
                async for line in resp.aiter_lines():
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        yield json.loads(line)
                    except json.JSONDecodeError:
                        continue
    except httpx.HTTPError as exc:
        raise OllamaError(f"Could not reach Ollama at {settings.ollama_host}: {exc}") from exc
