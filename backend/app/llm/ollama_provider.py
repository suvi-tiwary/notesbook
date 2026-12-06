from __future__ import annotations

import base64
import logging
import time
from typing import Any

import httpx

from .base import LLMProvider, LLMResult

logger = logging.getLogger("notebook.llm.ollama")


class OllamaProvider(LLMProvider):
    """Local Ollama provider with retry handling and vision support."""

    name = "ollama"

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "gemma3:4b",
        read_timeout: float = 240.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model.strip() or "gemma3:4b"
        self.read_timeout = read_timeout

    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str = "",
        temperature: float = 0.25,
        max_tokens: int = 1200,
        num_ctx: int = 2048,
    ) -> LLMResult:
        started = time.perf_counter()
        # Cap local Ollama context to 2048 and max_tokens to 1200 to prevent CPU KV-cache spill timeouts
        effective_ctx = min(num_ctx, 2048)
        effective_tokens = min(max_tokens, 1200)
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "keep_alive": "30m",
            "options": {
                "temperature": temperature,
                "num_predict": effective_tokens,
                "num_ctx": effective_ctx,
            },
        }
        if system_prompt:
            payload["system"] = system_prompt

        timeout = httpx.Timeout(connect=3.0, read=self.read_timeout, write=15.0, pool=3.0)
        last_error: str | None = None

        async with httpx.AsyncClient(timeout=timeout) as client:
            for attempt in range(2):
                try:
                    resp = await client.post(f"{self.base_url}/api/generate", json=payload)
                    resp.raise_for_status()
                    text = (resp.json().get("response") or "").strip()
                    if text:
                        return LLMResult(
                            text=text,
                            provider=self.name,
                            model=self.model,
                            ok=True,
                            latency_s=round(time.perf_counter() - started, 2),
                        )
                    last_error = "Ollama returned an empty response."
                except (httpx.ConnectError, httpx.ReadTimeout) as exc:
                    last_error = str(exc) or exc.__class__.__name__
                    break
                except Exception as exc:  # noqa: BLE001
                    last_error = str(exc) or exc.__class__.__name__
                    logger.warning("[OLLAMA] Attempt %d failed: %s", attempt + 1, last_error)

        return LLMResult(
            text="",
            provider=self.name,
            model=self.model,
            ok=False,
            error=last_error,
            latency_s=round(time.perf_counter() - started, 2),
        )

    async def generate_with_image(
        self,
        prompt: str,
        image_bytes: bytes,
        *,
        max_tokens: int = 512,
    ) -> LLMResult:
        started = time.perf_counter()
        b64 = base64.b64encode(image_bytes).decode("ascii")
        timeout = httpx.Timeout(connect=3.0, read=self.read_timeout, write=15.0, pool=3.0)
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "images": [b64],
                        "stream": False,
                        "keep_alive": "30m",
                        "options": {"temperature": 0.1, "num_predict": max_tokens, "num_ctx": 2048},
                    },
                )
                resp.raise_for_status()
                text = (resp.json().get("response") or "").strip()
                return LLMResult(
                    text=text,
                    provider=self.name,
                    model=self.model,
                    ok=bool(text),
                    latency_s=round(time.perf_counter() - started, 2),
                )
        except Exception as exc:  # noqa: BLE001
            return LLMResult(
                text="",
                provider=self.name,
                model=self.model,
                ok=False,
                error=str(exc),
                latency_s=round(time.perf_counter() - started, 2),
            )

    async def list_models(self) -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(2.5)) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                return [
                    m.get("name", "")
                    for m in resp.json().get("models", [])
                    if m.get("name")
                ]
        except Exception:  # noqa: BLE001
            return []

    async def health_check(self) -> dict[str, Any]:
        models = await self.list_models()
        reachable = bool(models)
        if not reachable:
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(2.0)) as client:
                    resp = await client.get(f"{self.base_url}/api/tags")
                    reachable = resp.status_code == 200
            except Exception:  # noqa: BLE001
                reachable = False

        return {
            "provider": self.name,
            "reachable": reachable,
            "base_url": self.base_url,
            "model": self.model,
            "models": models,
        }
