"""Pydantic request/response models for the API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    """A single message in the conversation."""

    role: str = Field(..., description="One of: system, user, assistant, tool")
    content: str = ""


class ChatRequest(BaseModel):
    """Incoming chat request from the frontend."""

    messages: list[ChatMessage]
    model: str | None = None
    temperature: float | None = None


class ModelInfo(BaseModel):
    name: str
    size: int | None = None


class ModelsResponse(BaseModel):
    models: list[ModelInfo]
    default: str
