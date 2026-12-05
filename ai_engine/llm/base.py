from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class LLMResponse:
    """Normalized response returned by any LLM provider."""

    text: str
    provider: str
    model: str
    used_fallback: bool = False
    error: str | None = None


class LLMProvider(ABC):
    """Abstract interface for Ollama, Groq, and future LLM backends."""

    name: str = "base"

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> LLMResponse:
        """Generate completion text for a prompt."""

    @abstractmethod
    async def health_check(self) -> dict[str, Any]:
        """Check whether the provider is reachable and configured."""
