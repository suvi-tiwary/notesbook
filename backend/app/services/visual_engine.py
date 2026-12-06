from __future__ import annotations

import logging
import re

from backend.app.llm.base import LLMProvider, extract_json_object
from backend.app.prompts.diagram_prompts import build_visual_generation_prompt
from backend.app.prompts.system_prompts import build_course_system_prompt
from backend.app.services.schemas import TopicPlan, VisualArtifact

logger = logging.getLogger("notebook.visual_engine")

VALID_MERMAID_HEADERS = (
    "flowchart",
    "graph",
    "erdiagram",
    "sequencediagram",
    "classdiagram",
    "statediagram",
    "mindmap",
)


def sanitize_mermaid_code(code: str) -> str:
    """Fix common LLM Mermaid syntax pitfalls (unquoted parentheses in labels, bare `end` IDs)."""
    cleaned = (code or "").strip()
    cleaned = re.sub(r"^```(?:mermaid)?\s*\n", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\n```\s*$", "", cleaned)

    fixed_lines: list[str] = []
    for raw in cleaned.splitlines():
        line = raw.rstrip()
        # Quote unquoted square-bracket node labels containing special chars like () or :
        line = re.sub(
            r'([A-Za-z0-9_]+)\[([^\]"]*[():/][^\]"]*)\]',
            lambda m: f'{m.group(1)}["{m.group(2).replace(chr(34), chr(39))}"]',
            line,
        )
        # Replace bare node id `end` in flowchart arrows with `endNode`
        line = re.sub(r"\b([Ee]nd)\b(?=\s*(?:\[|-->|---))", "endNode", line)
        line = re.sub(r"(?<=-->)\s*\b([Ee]nd)\b", " endNode", line)
        fixed_lines.append(line)

    return "\n".join(fixed_lines).strip()


def validate_mermaid_syntax(code: str) -> tuple[bool, list[str]]:
    """Verify Mermaid header, balanced brackets/quotes, and meaningful relationships."""
    issues: list[str] = []
    text = (code or "").strip()
    if not text:
        return False, ["Mermaid code is empty."]

    lines = [
        ln.strip()
        for ln in text.splitlines()
        if ln.strip() and not ln.strip().startswith("%%")
    ]
    if len(lines) < 2:
        issues.append("Mermaid diagram must contain a header and at least one relationship.")
        return False, issues

    header = lines[0].lower()
    if not any(header.startswith(h) for h in VALID_MERMAID_HEADERS):
        issues.append(f"Unsupported Mermaid diagram header: '{lines[0]}'.")

    if text.count('"') % 2 != 0:
        issues.append("Unbalanced double quotes in Mermaid labels.")

    if text.count("{") != text.count("}"):
        issues.append("Unbalanced curly braces in Mermaid block.")

    if not any(op in text for op in ("-->", "---", "-.-", "==>", "||", "}o", "o{", "->", "->>")):
        issues.append("No relationship arrows or links found in Mermaid diagram.")

    return len(issues) == 0, issues


def validate_svg_syntax(code: str) -> tuple[bool, list[str]]:
    text = (code or "").strip()
    issues: list[str] = []
    if "<svg" not in text.lower() or "</svg>" not in text.lower():
        issues.append("SVG markup must contain opening <svg> and closing </svg> tags.")
    if "<script" in text.lower():
        issues.append("Disallowed <script> tag inside SVG.")
    return len(issues) == 0, issues


def _build_fallback_visual(plan: TopicPlan) -> VisualArtifact:
    if not plan.needs_visual or plan.visual_type == "none":
        return VisualArtifact(needed=False, format="none")

    safe_title = re.sub(r'["`\[\]]', "", plan.topic_title).strip()[:40]
    if plan.visual_type == "er":
        code = (
            "erDiagram\n"
            "    ENTITY_A ||--o{ RELATIONSHIP : participates\n"
            "    ENTITY_B ||--o{ RELATIONSHIP : links\n"
            "    ENTITY_A {\n"
            "        int id PK\n"
            "        string name\n"
            "    }\n"
            "    ENTITY_B {\n"
            "        int code PK\n"
            "        string title\n"
            "    }"
        )
        return VisualArtifact(
            needed=True,
            format="mermaid",
            diagram_type="er",
            title=f"Entity-Relationship Structure in {plan.topic_title}",
            code=code,
            explanation=f"This ER diagram illustrates how primary keys and participating entities connect via relationships in {plan.topic_title}.",
            valid=True,
        )

    sec_labels = [
        re.sub(r'["`\[\]]', "", s.heading).strip()[:34]
        for s in plan.sections[:4]
    ] or [safe_title, "Core Mechanism", "Output"]

    direction = "TD" if plan.visual_type == "architecture" else "LR"
    edges = [f'    N0["{safe_title}"] --> N1["{sec_labels[0]}"]']
    for idx in range(1, len(sec_labels)):
        edges.append(f'    N{idx}["{sec_labels[idx - 1]}"] --> N{idx + 1}["{sec_labels[idx]}"]')

    code = f"flowchart {direction}\n" + "\n".join(edges)
    return VisualArtifact(
        needed=True,
        format="mermaid",
        diagram_type=plan.visual_type,
        title=f"{plan.topic_title} — Structural Overview",
        code=code,
        explanation=plan.visual_purpose or f"Visual overview showing the key stages and components of {plan.topic_title}.",
        valid=True,
    )


async def generate_visual_for_topic(
    *,
    subject: str,
    semester: str = "",
    course_info: str = "",
    plan: TopicPlan,
    notes_excerpt: str,
    llm: LLMProvider | None,
) -> VisualArtifact:
    """Decide, generate, sanitize, and validate an educational diagram for a topic."""
    if not plan.needs_visual or plan.visual_type == "none":
        return VisualArtifact(needed=False, format="none")

    if llm is not None:
        prompt = build_visual_generation_prompt(
            subject=subject,
            topic_title=plan.topic_title,
            category=plan.category,
            visual_type=plan.visual_type,
            visual_purpose=plan.visual_purpose,
            notes_excerpt=notes_excerpt,
        )
        sys_prompt = build_course_system_prompt(
            course_info=course_info,
            semester=semester,
            subject=subject,
            role="visual",
        )
        res = await llm.generate(
            prompt,
            system_prompt=sys_prompt,
            temperature=0.15,
            max_tokens=450,
            num_ctx=2048,
        )
        if res.ok:
            data = extract_json_object(res.text)
            if data is not None:
                if data.get("needed") is False:
                    return VisualArtifact(needed=False, format="none")
                fmt = str(data.get("format") or "mermaid").lower()
                raw_code = str(data.get("code") or "").strip()
                title = str(data.get("title") or f"{plan.topic_title} Diagram").strip()
                explanation = str(data.get("explanation") or plan.visual_purpose).strip()

                if fmt == "svg":
                    valid, notes = validate_svg_syntax(raw_code)
                    if valid:
                        return VisualArtifact(
                            needed=True,
                            format="svg",
                            diagram_type="svg",
                            title=title,
                            code=raw_code,
                            explanation=explanation,
                            valid=True,
                        )
                    logger.warning("[VISUAL] SVG validation failed: %s", notes)
                else:
                    sanitized = sanitize_mermaid_code(raw_code)
                    valid, notes = validate_mermaid_syntax(sanitized)
                    if valid:
                        return VisualArtifact(
                            needed=True,
                            format="mermaid",
                            diagram_type=str(data.get("diagram_type") or plan.visual_type),
                            title=title,
                            code=sanitized,
                            explanation=explanation,
                            valid=True,
                        )
                    logger.warning("[VISUAL] Mermaid validation failed: %s", notes)

    return _build_fallback_visual(plan)


def render_visual_markdown(visual: VisualArtifact) -> str:
    """Format a validated VisualArtifact into clean MkDocs Markdown."""
    if not visual.needed or visual.format == "none" or not visual.code.strip():
        return ""

    heading = f"## Visual Representation: {visual.title}"
    explanation = visual.explanation.strip()

    if visual.format == "svg":
        body = f'<div class="notebook-svg-diagram" markdown="0">\n{visual.code}\n</div>'
    else:
        body = f"```mermaid\n{visual.code}\n```"

    parts = [heading, ""]
    if explanation:
        parts.extend([explanation, ""])
    parts.append(body)
    return "\n".join(parts)
