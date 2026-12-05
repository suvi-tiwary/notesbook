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


def build_mkdocs_manifest(notebook: dict[str, Any]) -> dict[str, Any]:
    """Build an MkDocs Material / Zensical navigation manifest and Markdown pages."""
    nav_subjects: list[dict[str, Any]] = []
    files: dict[str, str] = {}

    for subj in notebook.get("subjects", []):
        subj_slug = slugify_heading(subj["title"])
        nav_units: list[dict[str, Any]] = []

        for unit in subj.get("units", []):
            unit_slug = slugify_heading(unit["title"])
            nav_topics: list[dict[str, str]] = []

            for topic in unit.get("topics", []):
                topic_slug = slugify_heading(topic["title"])
                rel_path = f"{subj_slug}/{unit_slug}/{topic_slug}.md"
                content = (topic.get("markdown_content") or "").strip()
                if not content:
                    content = f"# {topic['title']}\n\n_Notes not yet generated._\n"
                files[rel_path] = content
                nav_topics.append({topic["title"]: rel_path})

            nav_units.append({unit["title"]: nav_topics})

        nav_subjects.append({subj["title"]: nav_units})

    mkdocs_lines = [
        f"site_name: {notebook.get('name', 'Notebook')}",
        "theme:",
        "  name: material",
        "markdown_extensions:",
        "  - pymdownx.superfences:",
        "      custom_fences:",
        "        - name: mermaid",
        "          class: mermaid",
        "nav:",
    ]
    for subj_entry in nav_subjects:
        for subj_title, units in subj_entry.items():
            mkdocs_lines.append(f"  - {subj_title}:")
            for unit_entry in units:
                for unit_title, topics in unit_entry.items():
                    mkdocs_lines.append(f"      - {unit_title}:")
                    for topic_entry in topics:
                        for topic_title, rel_path in topic_entry.items():
                            mkdocs_lines.append(f"          - {topic_title}: {rel_path}")

    return {
        "mkdocs_yml": "\n".join(mkdocs_lines) + "\n",
        "files": files,
    }
