from __future__ import annotations

from typing import Any

import httpx

from .base import LLMProvider, LLMResponse


class OllamaProvider(LLMProvider):
    """Local Ollama HTTP provider with retry handling."""

    name = "ollama"

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "llama3.1:8b",
        timeout: float = 45.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> LLMResponse:
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        if system_prompt:
            payload["system"] = system_prompt

        last_error: str | None = None
        client_timeout = httpx.Timeout(connect=2.0, read=self.timeout, write=10.0, pool=2.0)
        async with httpx.AsyncClient(timeout=client_timeout) as client:
            for _ in range(2):
                try:
                    resp = await client.post(
                        f"{self.base_url}/api/generate",
                        json=payload,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    text = (data.get("response") or "").strip()
                    if text:
                        return LLMResponse(
                            text=text,
                            provider=self.name,
                            model=self.model,
                        )
                    last_error = "Ollama returned an empty response."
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

    async def list_models(self) -> list[str]:
        """List locally pulled Ollama models."""
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                models = resp.json().get("models", [])
                return [m.get("name", "") for m in models if m.get("name")]
        except Exception:  # noqa: BLE001
            return []

    async def health_check(self) -> dict[str, Any]:
        models = await self.list_models()
        reachable = False
        try:
            async with httpx.AsyncClient(timeout=2.5) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                reachable = resp.status_code == 200
        except Exception:  # noqa: BLE001
            reachable = False

        return {
            "provider": self.name,
            "reachable": reachable,
            "base_url": self.base_url,
            "selected_model": self.model,
            "available_models": models,
        }
