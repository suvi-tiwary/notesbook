from __future__ import annotations

import base64
import json
import os
from collections.abc import AsyncIterator
from typing import Any

import httpx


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
    """Use Ollama vision (e.g. gemma3:4b) to extract Units & Topics from a screenshot."""
    base_url, default_model = get_ollama_config()
    model = (model_override or default_model).strip()
    b64 = base64.b64encode(image_bytes).decode("ascii")

    prompt = (
        "Read this syllabus image/screenshot carefully. It may contain a full syllabus "
        "or a single unit (such as only Unit 1). Extract the subject name, each unit title, "
        "and the list of topics under each unit.\n"
        "Return ONLY valid JSON in this exact shape:\n"
        '{"subject": "Subject Name", "units": [{"title": "Unit 1: Title", "topics": ["Topic 1", "Topic 2"]}]}\n'
        f"If the subject name is not visible in the image, use '{default_subject}'."
    )

    try:
        timeout = httpx.Timeout(connect=3.0, read=240.0, write=15.0, pool=3.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                f"{base_url}/api/generate",
                json={
                    "model": model,
                    "prompt": prompt,
                    "images": [b64],
                    "stream": False,
                    "keep_alive": "15m",
                    "options": {"temperature": 0.1, "num_predict": 512},
                },
            )
            resp.raise_for_status()
            raw = (resp.json().get("response") or "").strip()
            return {"raw_text": raw, "model": model, "used_vision": True}
    except Exception as exc:  # noqa: BLE001
        return {"raw_text": "", "model": model, "used_vision": False, "error": str(exc)}


def _build_notes_prompt(
    subject: str,
    unit_title: str,
    topic_title: str,
    mode: str,
) -> str:
    mode_hint = {
        "easy": "Explain clearly in very simple, friendly English for a college student.",
        "simpler": "Rewrite in ultra-simple everyday English with an intuitive real-life analogy.",
        "examples": "Focus heavily on clear step-by-step worked examples and exam problems.",
        "diagram": "Include a clean, well-labeled ```mermaid``` flowchart or diagram and explain each step.",
    }.get(mode, "Explain clearly in very simple, friendly English for a college student.")

    return (
        f"Write clean MkDocs documentation notes for a student.\n"
        f"Subject: {subject}\n"
        f"Unit: {unit_title}\n"
        f"Topic: {topic_title}\n\n"
        f"Style goal: {mode_hint}\n"
        f"Rules:\n"
        f"- Use simple English and define technical terms before using them.\n"
        f"- Avoid filler text; be concise, accurate, and exam-ready.\n"
        f"- Structure with these exact Markdown headings:\n"
        f"  ## Overview\n"
        f"  ## Core Concepts\n"
        f"  ## Step-by-Step Example\n"
        f"  ## Visual Diagram\n"
        f"  ## Key Exam Points\n"
        f"- Inside `## Visual Diagram`, include one valid ```mermaid``` block using `flowchart TD` or `flowchart LR`.\n"
        f"- Do NOT repeat the top `# {topic_title}` heading (start directly at `## Overview`)."
    )


def _fallback_markdown(subject: str, unit_title: str, topic_title: str) -> str:
    safe_topic = topic_title.replace('"', "").replace("[", "").replace("]", "")[:40]
    return (
        f"## Overview\n\n"
        f"**{topic_title}** is a core concept in **{unit_title}** ({subject}). "
        f"It explains how data or system components are structured cleanly so behavior stays predictable.\n\n"
        f"## Core Concepts\n\n"
        f"- **Basic Idea:** Understand *what* {topic_title} guarantees before memorizing syntax.\n"
        f"- **Key Components:** Break the topic into inputs, rules/constraints, and outputs.\n"
        f"- **Why It Matters:** Later topics in {unit_title} build directly on these rules.\n\n"
        f"## Step-by-Step Example\n\n"
        f"1. Identify the main entities or parts involved in **{topic_title}**.\n"
        f"2. Apply the core rule cleanly step by step.\n"
        f"3. Double-check constraints and edge cases.\n\n"
        f"## Visual Diagram\n\n"
        f"```mermaid\n"
        f"flowchart LR\n"
        f'    A["{safe_topic}"] --> B["Core Rule"]\n'
        f'    B --> C["Worked Example"]\n'
        f'    C --> D["Exam Answer"]\n'
        f"```\n\n"
        f"## Key Exam Points\n\n"
        f"- Start exam answers with a clear 2-line definition of **{topic_title}**.\n"
        f"- Draw a neat labeled diagram and include one short example.\n"
    )


async def stream_topic_notes(
    *,
    subject: str,
    unit_title: str,
    topic_title: str,
    mode: str = "easy",
    model_override: str | None = None,
) -> AsyncIterator[dict[str, str]]:
    """Yield streaming Markdown chunks from Ollama (or clean fallback)."""
    base_url, default_model = get_ollama_config()
    model = (model_override or default_model).strip()
    prompt = _build_notes_prompt(subject, unit_title, topic_title, mode)

    emitted = False
    try:
        timeout = httpx.Timeout(connect=3.0, read=120.0, write=10.0, pool=3.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream(
                "POST",
                f"{base_url}/api/generate",
                json={
                    "model": model,
                    "prompt": prompt,
                    "stream": True,
                    "keep_alive": "15m",
                    "options": {"temperature": 0.3},
                },
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    token = chunk.get("response") or ""
                    if token:
                        emitted = True
                        yield {"type": "token", "text": token, "model": model}
                    if chunk.get("done"):
                        break
    except Exception as exc:  # noqa: BLE001
        if not emitted:
            fallback = _fallback_markdown(subject, unit_title, topic_title)
            yield {
                "type": "info",
                "text": f"Ollama fallback used ({exc})",
                "model": "template-fallback",
            }
            yield {"type": "token", "text": fallback, "model": "template-fallback"}
            return

    if not emitted:
        fallback = _fallback_markdown(subject, unit_title, topic_title)
        yield {"type": "token", "text": fallback, "model": "template-fallback"}
