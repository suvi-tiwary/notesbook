from __future__ import annotations

import re
from typing import Any


def slugify_heading(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "section"


def compile_topic_markdown(
    topic_title: str,
    subject_title: str,
    unit_title: str,
    sections: list[dict[str, Any]],
) -> str:
    """Compile ordered topic sections into canonical MkDocs/Zensical Markdown."""
    lines = [
        f"# {topic_title}",
        "",
        f"> **Subject:** {subject_title}  |  **Unit:** {unit_title}",
        "",
    ]

    for idx, section in enumerate(sections, start=1):
        title = section.get("title", f"Section {idx}").strip()
        content = (section.get("content") or "").strip()
        lines.append(f"## {idx}. {title}")
        lines.append("")
        lines.append(content)
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def extract_toc(sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build Table of Contents entries for the notes reading sidebar."""
    return [
        {
            "id": section.get("key") or slugify_heading(section.get("title", f"sec-{idx}")),
            "number": idx,
            "title": section.get("title", f"Section {idx}"),
            "user_edited": bool(section.get("user_edited", False)),
        }
        for idx, section in enumerate(sections, start=1)
    ]
