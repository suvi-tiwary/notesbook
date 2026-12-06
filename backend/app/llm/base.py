from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class LLMResult:
    """Normalized response returned by any LLM provider."""

    text: str
    provider: str
    model: str
    ok: bool = True
    error: str | None = None
    latency_s: float = 0.0


def extract_json_object(raw_text: str) -> dict[str, Any] | None:
    """Robustly parse a JSON object from LLM output, stripping markdown fences if present."""
    text = (raw_text or "").strip()
    if not text:
        return None

    text = re.sub(r"^```(?:json)?\s*\n", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\n```\s*$", "", text)

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return None
    return None


class LLMProvider(ABC):
    """Abstract base class for local (Ollama) and cloud (Groq) LLM providers."""

    name: str = "base"
    model: str = ""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str = "",
        temperature: float = 0.25,
        max_tokens: int = 2200,
        num_ctx: int = 4096,
    ) -> LLMResult:
        """Generate completion text for a prompt."""

    @abstractmethod
    async def health_check(self) -> dict[str, Any]:
        """Check whether the provider is reachable and configured."""
