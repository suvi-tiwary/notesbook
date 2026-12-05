from __future__ import annotations

from .base import LLMProvider
from .groq import GroqProvider
from .ollama import OllamaProvider


def create_llm_provider(
    provider: str = "ollama",
    *,
    ollama_base_url: str = "http://localhost:11434",
    ollama_model: str = "llama3.1:8b",
    groq_api_key: str = "",
    groq_model: str = "llama-3.3-70b-versatile",
) -> LLMProvider:
    """Instantiate the requested LLM provider."""
    normalized = (provider or "ollama").strip().lower()
    if normalized == "groq":
        return GroqProvider(api_key=groq_api_key, model=groq_model)
    return OllamaProvider(base_url=ollama_base_url, model=ollama_model)
