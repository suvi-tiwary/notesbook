from __future__ import annotations

import base64
import logging
import os
import re
import time
from typing import Any

import httpx

logger = logging.getLogger("notebook.ollama")


def get_ollama_config() -> tuple[str, str]:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "gemma3:4b").strip() or "gemma3:4b"
    return base_url, model


def clean_markdown_output(text: str, topic_title: str = "") -> str:
    """
    Remove outer ```markdown``` wrappers and normalize spacing so MkDocs renders
    headings, bold text, bullets, and tables properly instead of code blocks.
    """
    cleaned = (text or "").replace("\r\n?", "\n").replace("\r\n", "\n").strip()

    # Strip accidental outer fenced code wrapper around the whole response
    fence_match = re.match(
        r"^```(?:markdown|md|text)?\s*\n(.*?)\n```\s*$",
        cleaned,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if fence_match:
        cleaned = fence_match.group(1).strip()
    else:
        cleaned = re.sub(r"^```(?:markdown|md)\s*\n", "", cleaned, flags=re.IGNORECASE)
        if cleaned.endswith("\n```") and cleaned.count("```") % 2 == 1:
            cleaned = cleaned[:-4].rstrip()

    # Drop accidental echoed prompt instruction lines (e.g., "Goal: ... | Must cover: ...")
    cleaned = re.sub(
        r"^(?:Goal|Focus):[^\n]*(?:\|\s*Must cover:[^\n]*)?\n+",
        "",
        cleaned,
        flags=re.IGNORECASE | re.MULTILINE,
    )

    # Drop duplicated top-level `# Topic Title` if model added it
    if topic_title:
        cleaned = re.sub(
            rf"^#\s+{re.escape(topic_title)}\s*\n+",
            "",
            cleaned,
            flags=re.IGNORECASE,
        ).strip()

    # Ensure a blank line before lists & headings so Python-Markdown parses them cleanly
    lines = cleaned.splitlines()
    normalized: list[str] = []
    in_fence = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            normalized.append(line)
            continue

        if not in_fence and normalized:
            prev = normalized[-1].strip()
            is_list_item = bool(re.match(r"^(?:[\*\-\+]\s+|\d+\.\s+)", stripped))
            prev_is_list = bool(re.match(r"^(?:[\*\-\+]\s+|\d+\.\s+)", prev))
            if is_list_item and prev and not prev_is_list and not prev.startswith("!!!"):
                normalized.append("")
            elif stripped.startswith("##") and prev:
                normalized.append("")

        normalized.append(line)

    return "\n".join(normalized).strip()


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
        "Extract subject, unit titles, and grouped topics with subtopics from this syllabus image.\n"
        'Return ONLY JSON: {"subject": "...", "units": [{"title": "Unit 1: ...", "topics": [{"title": "...", "subtopics": ["..."]}]}]}\n'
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
                    "options": {"temperature": 0.1, "num_predict": 450, "num_ctx": 2048},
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
    subtopics: list[str],
    semester: str,
) -> str:
    if subtopics:
        subtopic_headings = "\n".join(
            f"  ## {idx}. {sub}" for idx, sub in enumerate(subtopics, start=1)
        )
        structure_block = (
            "Cover EVERY subtopic below as its own numbered `##` section in this exact order "
            "(so each subtopic appears in the right-hand Table of Contents), followed by a final "
            "`## Summary` section:\n"
            f"{subtopic_headings}\n"
            f"  ## {len(subtopics) + 1}. Key Terms & Quick Summary"
        )
    else:
        structure_block = (
            f"Use these numbered `##` sections:\n"
            f"  ## 1. What is {topic_title}?\n"
            f"  ## 2. Essential Terms & Definitions\n"
            f"  ## 3. Core Concepts & How It Works\n"
            f"  ## 4. Types & Comparison\n"
            f"  ## 5. Quick Summary"
        )

    return (
        f"Write clean, easy-to-read MkDocs documentation for a {semester or 'college'} student.\n"
        f"Subject: {subject} | Unit: {unit_title} | Topic: {topic_title}\n\n"
        f"CRITICAL FORMATTING RULES:\n"
        f"1. Output RAW Markdown directly. NEVER wrap your answer in ```markdown or ``` code fences.\n"
        f"2. NEVER put normal theory paragraphs or bullet lists inside code blocks. Only use code fences if showing actual SQL/code.\n"
        f"3. Always put a blank line before and after headings, bullet lists (`- `), and tables.\n"
        f"4. Use simple, crystal-clear English. Explain every essential word and concept clearly.\n"
        f"5. Do NOT include PYQs, exam marks tips, or filler.\n\n"
        f"{structure_block}\n\n"
        f"Use `**bold**` for essential words, `- ` bullets for lists, `---` dividers between sections, "
        f"and a clean Markdown table where comparisons help. Start directly with `## 1.`."
    )


async def generate_topic_notes(
    *,
    subject: str,
    unit_title: str,
    topic_title: str,
    subtopics: list[str] | None = None,
    semester: str = "",
    model_override: str | None = None,
) -> dict[str, str]:
    """Generate clean, non-fenced MkDocs Markdown notes covering all subtopics."""
    base_url, default_model = get_ollama_config()
    model = (model_override or default_model).strip()
    subs = subtopics or []
    prompt = _build_mkdocs_prompt(subject, unit_title, topic_title, subs, semester)

    started = time.perf_counter()
    logger.info(
        "[OLLAMA] Generating '%s' (%d subtopics) using %s...",
        topic_title,
        len(subs),
        model,
    )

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
                    "num_predict": 950 if subs else 700,
                    "num_ctx": 2048,
                },
            },
        )
        resp.raise_for_status()
        raw_text = (resp.json().get("response") or "").strip()

    cleaned = clean_markdown_output(raw_text, topic_title=topic_title)
    elapsed = round(time.perf_counter() - started, 2)
    logger.info("[OLLAMA] Completed '%s' (%d chars in %.2fs)", topic_title, len(cleaned), elapsed)
    return {"markdown": cleaned, "model": model}
