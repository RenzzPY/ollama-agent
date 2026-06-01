"""Application configuration loaded from environment variables / .env."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the Ollama agent."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="", extra="ignore")

    # Base URL of the running Ollama server.
    ollama_host: str = "http://localhost:11434"
    # Default model to use. Must be pulled locally (e.g. `ollama pull llama3.2:3b`).
    ollama_model: str = "llama3.2:3b"
    # System prompt that defines the agent persona.
    system_prompt: str = (
        "You are a helpful AI assistant running fully locally via Ollama. "
        "You can call tools when they help answer the user. "
        "Use tools for math, the current date/time, and reading allowed local files. "
        "Always answer the user's final question clearly and concisely."
    )
    # Sampling temperature.
    temperature: float = 0.7
    # Max number of tool-call rounds before forcing a final answer.
    max_tool_rounds: int = 5
    # Request timeout (seconds) for Ollama calls.
    request_timeout: float = 120.0
    # Directory that the read_file tool is allowed to read from.
    files_root: str = "./workspace"


settings = Settings()
