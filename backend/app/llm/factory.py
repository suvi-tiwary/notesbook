from __future__ import annotations

import os
from typing import Any

from .base import LLMProvider
from .groq_provider import GroqProvider
from .ollama_provider import OllamaProvider


def get_runtime_llm_config() -> dict[str, str]:
    """Read default LLM configuration from environment variables."""
    return {
        "provider": os.getenv("NOTEBOOK_LLM_PROVIDER", "ollama").strip().lower() or "ollama",
        "ollama_base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/"),
        "ollama_model": os.getenv("OLLAMA_MODEL", "gemma3:4b").strip() or "gemma3:4b",
        "groq_api_key": os.getenv("GROQ_API_KEY", "").strip(),
        "groq_model": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
        or "llama-3.3-70b-versatile",
    }


def create_llm_provider(
    provider: str | None = None,
    *,
    model_override: str | None = None,
    ollama_base_url: str | None = None,
    ollama_model: str | None = None,
    groq_api_key: str | None = None,
    groq_model: str | None = None,
) -> LLMProvider:
    """Instantiate either OllamaProvider or GroqProvider cleanly."""
    cfg = get_runtime_llm_config()
    selected = (provider or cfg["provider"]).strip().lower()

    if selected == "groq":
        return GroqProvider(
            api_key=groq_api_key if groq_api_key is not None else cfg["groq_api_key"],
            model=(model_override or groq_model or cfg["groq_model"]),
        )

    return OllamaProvider(
        base_url=ollama_base_url or cfg["ollama_base_url"],
        model=(model_override or ollama_model or cfg["ollama_model"]),
    )


def summarize_provider(provider: LLMProvider) -> dict[str, Any]:
    return {"provider": provider.name, "model": provider.model}
