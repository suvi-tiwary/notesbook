from __future__ import annotations

import logging
import time
from typing import Any

import httpx

from .base import LLMProvider, LLMResult

logger = logging.getLogger("notebook.llm.groq")

DEFAULT_GROQ_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "mixtral-8x7b-32768",
]


class GroqProvider(LLMProvider):
    """Cloud Groq OpenAI-compatible inference provider."""

    name = "groq"

    def __init__(
        self,
        api_key: str = "",
        model: str = "llama-3.3-70b-versatile",
        read_timeout: float = 60.0,
    ) -> None:
        self.api_key = api_key.strip()
        self.model = model.strip() or "llama-3.3-70b-versatile"
        self.read_timeout = read_timeout
        self.endpoint = "https://api.groq.com/openai/v1/chat/completions"

    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str = "",
        temperature: float = 0.25,
        max_tokens: int = 2400,
        num_ctx: int = 4096,  # noqa: ARG002 - kept for uniform signature
    ) -> LLMResult:
        started = time.perf_counter()
        if not self.api_key:
            return LLMResult(
                text="",
                provider=self.name,
                model=self.model,
                ok=False,
                error="GROQ_API_KEY is not configured.",
            )

        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        timeout = httpx.Timeout(connect=4.0, read=self.read_timeout, write=15.0, pool=4.0)
        last_error: str | None = None

        async with httpx.AsyncClient(timeout=timeout) as client:
            for attempt in range(2):
                try:
                    resp = await client.post(self.endpoint, json=payload, headers=headers)
                    resp.raise_for_status()
                    choices = resp.json().get("choices") or []
                    content = (
                        choices[0].get("message", {}).get("content", "")
                        if choices
                        else ""
                    ).strip()
                    if content:
                        return LLMResult(
                            text=content,
                            provider=self.name,
                            model=self.model,
                            ok=True,
                            latency_s=round(time.perf_counter() - started, 2),
                        )
                    last_error = "Groq returned an empty response."
                except httpx.ConnectError as exc:
                    last_error = str(exc)
                    break
                except Exception as exc:  # noqa: BLE001
                    last_error = str(exc)
                    logger.warning("[GROQ] Attempt %d failed: %s", attempt + 1, exc)

        return LLMResult(
            text="",
            provider=self.name,
            model=self.model,
            ok=False,
            error=last_error,
            latency_s=round(time.perf_counter() - started, 2),
        )

    async def health_check(self) -> dict[str, Any]:
        return {
            "provider": self.name,
            "reachable": bool(self.api_key),
            "configured": bool(self.api_key),
            "model": self.model,
            "models": DEFAULT_GROQ_MODELS,
        }
