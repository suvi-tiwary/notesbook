from __future__ import annotations

import logging
import re
import shutil
import time
from typing import Any

from mkdocs.commands.build import build as mkdocs_build
from mkdocs.config import load_config

from backend.app.db import SITES_DIR
from backend.app.ollama_service import clean_markdown_output

logger = logging.getLogger("notebook.mkdocs")

WORK_DIR = SITES_DIR.parent / "mkdocs_projects"

EXTRA_CSS = """/* Warm Yellow / Amber / Orange MkDocs Material Theme */

[data-md-color-scheme="slate"] {
  --md-primary-fg-color: #d97706;
  --md-primary-fg-color--light: #fbbf24;
  --md-primary-fg-color--dark: #b45309;
  --md-accent-fg-color: #f97316;
  --md-default-bg-color: #090b10;
  --md-default-bg-color--light: #111520;
  --md-code-bg-color: #0d121d;
  --md-typeset-a-color: #fbbf24;
}

[data-md-color-scheme="default"] {
  --md-primary-fg-color: #ea580c;
  --md-primary-fg-color--light: #f59e0b;
  --md-primary-fg-color--dark: #c2410c;
  --md-accent-fg-color: #d97706;
  --md-typeset-a-color: #c2410c;
}

.md-header__inner {
  min-height: 3.5rem;
}

.md-header__title {
  font-weight: 600;
  letter-spacing: 0.01em;
}

.md-typeset {
  font-size: 0.86rem;
  line-height: 1.7;
}

.md-typeset h1 {
  font-weight: 800;
  letter-spacing: -0.02em;
  margin-bottom: 1.1rem;
}

.md-typeset h2 {
  font-weight: 700;
  margin-top: 1.8rem;
  padding-bottom: 0.35rem;
  border-bottom: 1px solid rgba(251, 191, 36, 0.2);
}

.md-typeset table:not([class]) th {
  background-color: rgba(245, 158, 11, 0.14);
}

@media screen and (min-width: 76.25em) {
  .md-nav--primary > .md-nav__title {
    display: none;
  }
}

.md-nav--primary > .md-nav__list {
  display: flex;
  flex-direction: column;
  gap: 0.18rem;
  padding: 0.35rem 0;
}

.md-nav--primary > .md-nav__list > .md-nav__item > .md-nav__link {
  margin: 0;
  padding: 0.48rem 0.8rem;
  border-radius: 0 6px 6px 0;
  border-left: 2px solid transparent;
  font-weight: 500;
  transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.md-nav--primary > .md-nav__list > .md-nav__item > .md-nav__link:hover {
  background: rgba(251, 191, 36, 0.08);
  border-left-color: rgba(251, 191, 36, 0.55);
  color: #fbbf24;
}

.md-nav--primary .md-nav__link--active {
  background: rgba(251, 191, 36, 0.12) !important;
  border-left: 2px solid #fbbf24 !important;
  font-weight: 600;
  color: #fde68a !important;
}

[data-md-color-scheme="default"] .md-nav--primary .md-nav__link--active {
  background: rgba(234, 88, 12, 0.1) !important;
  border-left: 2px solid #ea580c !important;
  color: #c2410c !important;
}

.notebook-svg-diagram {
  margin: 1.4rem 0;
  padding: 1.25rem;
  border-radius: 10px;
  border: 1px solid rgba(251, 191, 36, 0.25);
  background: rgba(15, 23, 42, 0.55);
  overflow-x: auto;
  text-align: center;
}

.notebook-svg-diagram svg {
  max-width: 100%;
  height: auto !important;
  display: block;
  margin: 0 auto;
}

.mermaid {
  margin: 1.4rem 0;
  padding: 1.25rem;
  border-radius: 10px;
  border: 1px solid rgba(251, 191, 36, 0.25);
  background: rgba(15, 23, 42, 0.55);
  overflow-x: auto;
  text-align: center;
}

.mermaid svg {
  max-width: 100%;
  min-width: 340px;
  height: auto !important;
  display: block;
  margin: 0 auto;
}

.md-typeset img {
  max-width: 100%;
  height: auto;
  border-radius: 8px;
}

@media screen and (max-width: 640px) {
  .mermaid svg {
    min-width: 0;
  }
}
"""

EXTRA_JS = """window.MathJax = {
  tex: {
    inlineMath: [["\\\\(", "\\\\)"], ["$", "$"]],
    displayMath: [["\\\\[", "\\\\]"], ["$$", "$$"]],
    processEscapes: true,
    processEnvironments: true
  },
  options: {
    ignoreHtmlClass: ".*|",
    processHtmlClass: "arithmatex"
  }
};

document$.subscribe(function () {
  if (typeof mermaid !== "undefined") {
    var scheme = document.body.getAttribute("data-md-color-scheme");
    var mermaidTheme = scheme === "default" ? "default" : "dark";
    mermaid.initialize({
      startOnLoad: false,
      theme: mermaidTheme,
      securityLevel: "loose",
      flowchart: {
        useMaxWidth: true,
        htmlLabels: true,
        curve: "basis",
        nodeSpacing: 44,
        rankSpacing: 52,
        padding: 16
      },
      themeVariables: {
        fontSize: "15px"
      }
    });
    mermaid.run({ querySelector: ".mermaid" });
  }
  if (typeof MathJax !== "undefined" && MathJax.typesetPromise) {
    MathJax.typesetPromise();
  }
});
"""


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "topic"


def _yaml_quote(text: str) -> str:
    escaped = text.replace('"', '\\"')
    return f'"{escaped}"'


def build_mkdocs_site(notebook: dict[str, Any]) -> str:
    """
    Write MkDocs project files and compile in-process using mkdocs Python package.

    Returns the relative URL path `/site/<notebook_id>/`.
    """
    started = time.perf_counter()
    nb_id = notebook["id"]
    project_dir = WORK_DIR / str(nb_id)
    docs_dir = project_dir / "docs"
    styles_dir = docs_dir / "assets" / "stylesheets"
    js_dir = docs_dir / "assets" / "javascripts"
    site_out_dir = SITES_DIR / str(nb_id)

    if project_dir.exists():
        shutil.rmtree(project_dir)
    if site_out_dir.exists():
        shutil.rmtree(site_out_dir)

    styles_dir.mkdir(parents=True, exist_ok=True)
    js_dir.mkdir(parents=True, exist_ok=True)
    site_out_dir.mkdir(parents=True, exist_ok=True)

    (styles_dir / "extra.css").write_text(EXTRA_CSS, encoding="utf-8")
    (js_dir / "enhancements.js").write_text(EXTRA_JS, encoding="utf-8")

    subject = notebook.get("subject") or notebook.get("name") or "Study Notes"
    semester = notebook.get("semester") or "Semester"

    index_lines = [
        f"# {subject}",
        "",
        f'!!! info "{semester} · Study Documentation"',
        f"    Generated from **{notebook.get('source_filename') or 'Syllabus'}**. "
        "Select any topic card below or use the sidebar and search bar.",
        "",
        "---",
        "",
    ]

    nav_lines = [
        "nav:",
        '  - "Home": index.md',
    ]

    for u_idx, unit in enumerate(notebook.get("units", []), start=1):
        u_slug = f"unit-{u_idx}-{_slugify(unit['title'])[:32]}"
        unit_dir = docs_dir / u_slug
        unit_dir.mkdir(parents=True, exist_ok=True)

        index_lines.append(f"## {unit['title']}")
        index_lines.append("")
        index_lines.append('<div class="grid cards" markdown>')
        index_lines.append("")
        nav_lines.append(f"  - {_yaml_quote(unit['title'])}:")

        for t_idx, topic in enumerate(unit.get("topics", []), start=1):
            t_slug = f"topic-{t_idx}-{_slugify(topic['title'])[:40]}"
            rel_path = f"{u_slug}/{t_slug}.md"
            raw_body = clean_markdown_output(
                (topic.get("markdown_notes") or "").strip(),
                topic_title=topic["title"],
            )
            subtopics = topic.get("subtopics") or []
            has_notes = bool(raw_body)
            if has_notes:
                body = raw_body
            else:
                sub_lines = (
                    "\n".join(f"- {s}" for s in subtopics)
                    if subtopics
                    else f"- {topic['title']}"
                )
                body = (
                    f'!!! warning "Pending Generation"\n'
                    f"    Notes for **{topic['title']}** have not been generated yet. "
                    f"Click **Generate** in Notebook to populate this page.\n\n"
                    f"## Topics Covered\n\n{sub_lines}\n"
                )

            (docs_dir / rel_path).write_text(
                f"# {topic['title']}\n\n{body}\n",
                encoding="utf-8",
            )
            nav_lines.append(f"      - {_yaml_quote(topic['title'])}: {rel_path}")
            status_label = "Notes ready" if has_notes else "Pending generation"
            sub_summary = (
                f" ({len(subtopics)} subtopics)" if subtopics else ""
            )
            index_lines.append(f"-   **{topic['title']}**")
            index_lines.append("")
            index_lines.append("    ---")
            index_lines.append("")
            index_lines.append(
                f"    {status_label}{sub_summary} — [:octicons-arrow-right-24: Open notes]({rel_path})"
            )
            index_lines.append("")

        index_lines.append("</div>")
        index_lines.append("")

    (docs_dir / "index.md").write_text("\n".join(index_lines), encoding="utf-8")

    mkdocs_yml = "\n".join(
        [
            f"site_name: {_yaml_quote(f'{subject} · {semester}')}",
            "use_directory_urls: true",
            "theme:",
            "  name: material",
            "  features:",
            "    - navigation.instant",
            "    - navigation.sections",
            "    - navigation.expand",
            "    - navigation.top",
            "    - search.suggest",
            "    - search.highlight",
            "    - content.code.copy",
            "  palette:",
            "    - scheme: slate",
            "      primary: custom",
            "      accent: custom",
            "      toggle:",
            "        icon: material/brightness-7",
            "        name: Switch to light mode",
            "    - scheme: default",
            "      primary: custom",
            "      accent: custom",
            "      toggle:",
            "        icon: material/brightness-4",
            "        name: Switch to dark mode",
            "extra_css:",
            "  - assets/stylesheets/extra.css",
            "extra_javascript:",
            "  - https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js",
            "  - https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js",
            "  - assets/javascripts/enhancements.js",
            "markdown_extensions:",
            "  - admonition",
            "  - attr_list",
            "  - md_in_html",
            "  - pymdownx.arithmatex:",
            "      generic: true",
            "  - pymdownx.details",
            "  - pymdownx.superfences:",
            "      custom_fences:",
            "        - name: mermaid",
            "          class: mermaid",
            "          format: !!python/name:pymdownx.superfences.fence_div_format",
            "  - pymdownx.highlight:",
            "      anchor_linenums: true",
            "  - tables",
            "  - toc:",
            "      permalink: true",
            "      toc_depth: 3",
            *nav_lines,
        ]
    )
    cfg_path = project_dir / "mkdocs.yml"
    cfg_path.write_text(mkdocs_yml + "\n", encoding="utf-8")

    config = load_config(
        config_file=str(cfg_path),
        site_dir=str(site_out_dir),
    )
    config.plugins.on_startup(command="build", dirty=False)
    try:
        mkdocs_build(config)
    finally:
        config.plugins.on_shutdown()

    elapsed = round(time.perf_counter() - started, 2)
    logger.info("[MKDOCS] In-process build completed for #%s in %.2fs", nb_id, elapsed)
    return f"/site/{nb_id}/"
