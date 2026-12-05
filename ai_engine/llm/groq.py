from __future__ import annotations

from typing import Any

import httpx

from .base import LLMProvider, LLMResponse

DEFAULT_GROQ_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "mixtral-8x7b-32768",
]


class GroqProvider(LLMProvider):
    """Hosted Groq OpenAI-compatible inference provider."""

    name = "groq"

    def __init__(
        self,
        api_key: str = "",
        model: str = "llama-3.3-70b-versatile",
        timeout: float = 35.0,
    ) -> None:
        self.api_key = api_key.strip()
        self.model = model
        self.timeout = timeout
        self.endpoint = "https://api.groq.com/openai/v1/chat/completions"

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> LLMResponse:
        if not self.api_key:
            return LLMResponse(
                text="",
                provider=self.name,
                model=self.model,
                used_fallback=True,
                error="GROQ_API_KEY is not configured.",
            )

        messages = []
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

        last_error: str | None = None
        client_timeout = httpx.Timeout(connect=3.0, read=self.timeout, write=10.0, pool=3.0)
        async with httpx.AsyncClient(timeout=client_timeout) as client:
            for _ in range(2):
                try:
                    resp = await client.post(
                        self.endpoint,
                        json=payload,
                        headers=headers,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    choices = data.get("choices") or []
                    content = (
                        choices[0].get("message", {}).get("content", "")
                        if choices
                        else ""
                    ).strip()
                    if content:
                        return LLMResponse(
                            text=content,
                            provider=self.name,
                            model=self.model,
                        )
                    last_error = "Groq returned an empty response."
                except httpx.ConnectError as exc:
                    last_error = str(exc)
                    break
                except Exception as exc:  # noqa: BLE001
                    last_error = str(exc)

        return LLMResponse(
            text="",
            provider=self.name,
            model=self.model,
            used_fallback=True,
            error=last_error,
        )

    async def health_check(self) -> dict[str, Any]:
        return {
            "provider": self.name,
            "reachable": bool(self.api_key),
            "configured": bool(self.api_key),
            "selected_model": self.model,
            "available_models": DEFAULT_GROQ_MODELS,
        }
