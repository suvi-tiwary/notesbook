from __future__ import annotations

import base64
import logging
import os
import time
from typing import Any

import httpx

logger = logging.getLogger("notebook.ollama")


def get_ollama_config() -> tuple[str, str]:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "gemma3:4b").strip() or "gemma3:4b"
    return base_url, model


async def check_ollama(model_override: str | None = None) -> dict[str, Any]:
    base_url, default_model = get_ollama_config()
    model = (model_override or default_model).strip()
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(2.5)) as client:
            resp = await client.get(f"{base_url}/api/tags")
            resp.raise_for_status()
            models = [m.get("name", "") for m in resp.json().get("models", []) if m.get("name")]
            return {
                "reachable": True,
                "base_url": base_url,
                "model": model,
                "models": models,
            }
    except Exception as exc:  # noqa: BLE001
        return {
            "reachable": False,
            "base_url": base_url,
            "model": model,
            "models": [],
            "error": str(exc),
        }


async def extract_syllabus_from_image(
    image_bytes: bytes,
    *,
    default_subject: str = "My Subject",
    model_override: str | None = None,
) -> dict[str, Any]:
    """Fallback vision extraction using Ollama when local OCR returns nothing."""
    base_url, default_model = get_ollama_config()
    model = (model_override or default_model).strip()
    b64 = base64.b64encode(image_bytes).decode("ascii")

    prompt = (
        "Extract subject, unit titles, and topics from this syllabus image.\n"
        'Return ONLY JSON: {"subject": "...", "units": [{"title": "Unit 1: ...", "topics": ["..."]}]}\n'
        f"Fallback subject: '{default_subject}'."
    )

    try:
        logger.info("[OLLAMA VISION] Sending image to %s...", model)
        timeout = httpx.Timeout(connect=3.0, read=180.0, write=15.0, pool=3.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                f"{base_url}/api/generate",
                json={
                    "model": model,
                    "prompt": prompt,
                    "images": [b64],
                    "stream": False,
                    "keep_alive": "30m",
                    "options": {"temperature": 0.1, "num_predict": 400, "num_ctx": 2048},
                },
            )
            resp.raise_for_status()
            raw = (resp.json().get("response") or "").strip()
            return {"raw_text": raw, "model": model, "used_vision": True}
    except Exception as exc:  # noqa: BLE001
        logger.warning("[OLLAMA VISION] Failed: %s", exc)
        return {"raw_text": "", "model": model, "used_vision": False, "error": str(exc)}


def _build_mkdocs_prompt(
    subject: str,
    unit_title: str,
    topic_title: str,
    semester: str,
) -> str:
    return (
        f"Write concise, well-aligned MkDocs Material documentation for a {semester or 'college'} student.\n"
        f"Subject: {subject} | Unit: {unit_title} | Topic: {topic_title}\n\n"
        f"Rules:\n"
        f"- Use very simple, easy English. Explain every essential word and concept clearly.\n"
        f"- No PYQs, no exam marks tips, no filler.\n"
        f"- Use exact numbered headings with `---` dividers:\n"
        f"  ## 1. What is {topic_title}?\n"
        f"  ## 2. Essential Words & Definitions\n"
        f"  ## 3. Core Concepts & How It Works\n"
        f"  ## 4. Key Types & Comparisons\n"
        f"  ## 5. Quick Summary\n"
        f"- Use bold terms, short bullet points, a compact Markdown table in section 4, and one MkDocs callout:\n"
        f"  !!! note \"Key Idea\"\n"
        f"      One clear sentence.\n"
        f"- Start directly at `## 1. What is {topic_title}?`."
    )


async def generate_topic_notes(
    *,
    subject: str,
    unit_title: str,
    topic_title: str,
    semester: str = "",
    model_override: str | None = None,
) -> dict[str, str]:
    """Generate optimized, concise MkDocs Markdown notes for one topic using Ollama."""
    base_url, default_model = get_ollama_config()
    model = (model_override or default_model).strip()
    prompt = _build_mkdocs_prompt(subject, unit_title, topic_title, semester)

    started = time.perf_counter()
    logger.info("[OLLAMA] Generating '%s' using %s...", topic_title, model)

    timeout = httpx.Timeout(connect=3.0, read=180.0, write=10.0, pool=3.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            f"{base_url}/api/generate",
            json={
                "model": model,
                "prompt": prompt,
                "stream": False,
                "keep_alive": "30m",
                "options": {
                    "temperature": 0.2,
                    "num_predict": 750,
                    "num_ctx": 2048,
                },
            },
        )
        resp.raise_for_status()
        text = (resp.json().get("response") or "").strip()

    elapsed = round(time.perf_counter() - started, 2)
    logger.info("[OLLAMA] Completed '%s' (%d chars in %.2fs)", topic_title, len(text), elapsed)
    return {"markdown": text, "model": model}
