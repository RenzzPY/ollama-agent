"""The agent loop: chat with Ollama, execute tool calls, stream the answer.

Event protocol (yielded as dicts, serialized to SSE by the API layer):
  {"type": "token",       "content": str}   incremental assistant text
  {"type": "tool_call",   "name": str, "arguments": dict}
  {"type": "tool_result", "name": str, "result": str}
  {"type": "error",       "message": str}
  {"type": "done"}
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from .config import settings
from .ollama_client import OllamaError, chat_stream
from .tools import TOOL_SCHEMAS, run_tool


def _coerce_arguments(raw: Any) -> dict[str, Any]:
    """Ollama returns tool arguments as a dict, but be defensive about strings."""
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


async def run_agent(
    messages: list[dict[str, Any]],
    *,
    model: str | None = None,
    temperature: float | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """Run the agent loop, yielding events until a final answer is produced."""
    model = model or settings.ollama_model
    temperature = settings.temperature if temperature is None else temperature

    # Ensure a system prompt is present at the front of the conversation.
    convo: list[dict[str, Any]] = list(messages)
    if not convo or convo[0].get("role") != "system":
        convo.insert(0, {"role": "system", "content": settings.system_prompt})

    try:
        for _round in range(settings.max_tool_rounds):
            assistant_content = ""
            tool_calls: list[dict[str, Any]] = []

            async for chunk in chat_stream(
                convo, model=model, temperature=temperature, tools=TOOL_SCHEMAS
            ):
                message = chunk.get("message") or {}
                piece = message.get("content") or ""
                if piece:
                    assistant_content += piece
                    yield {"type": "token", "content": piece}

                if message.get("tool_calls"):
                    for call in message["tool_calls"]:
                        fn = call.get("function") or {}
                        tool_calls.append(
                            {
                                "name": fn.get("name", ""),
                                "arguments": _coerce_arguments(fn.get("arguments")),
                            }
                        )

                if chunk.get("done"):
                    break

            # No tool calls -> this round produced the final answer.
            if not tool_calls:
                yield {"type": "done"}
                return

            # Record the assistant turn that requested the tools.
            convo.append(
                {
                    "role": "assistant",
                    "content": assistant_content,
                    "tool_calls": [
                        {"function": {"name": c["name"], "arguments": c["arguments"]}}
                        for c in tool_calls
                    ],
                }
            )

            # Execute each requested tool and feed the results back.
            for call in tool_calls:
                name, args = call["name"], call["arguments"]
                yield {"type": "tool_call", "name": name, "arguments": args}
                result = run_tool(name, args)
                yield {"type": "tool_result", "name": name, "result": result}
                convo.append({"role": "tool", "content": result, "name": name})

        # Exhausted the tool-round budget; ask for a final answer without tools.
        async for chunk in chat_stream(convo, model=model, temperature=temperature, tools=None):
            message = chunk.get("message") or {}
            piece = message.get("content") or ""
            if piece:
                yield {"type": "token", "content": piece}
            if chunk.get("done"):
                break
        yield {"type": "done"}

    except OllamaError as exc:
        yield {"type": "error", "message": str(exc)}
    except Exception as exc:  # noqa: BLE001 - never crash the stream
        yield {"type": "error", "message": f"Unexpected error: {exc}"}
