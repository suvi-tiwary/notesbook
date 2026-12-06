from __future__ import annotations

import logging
import re

from backend.app.llm.base import LLMProvider, extract_json_object
from backend.app.prompts.evaluator_prompts import build_quality_evaluator_prompt
from backend.app.prompts.system_prompts import build_course_system_prompt
from backend.app.services.schemas import QualityEvaluation, TopicPlan, VisualArtifact
from backend.app.services.visual_engine import validate_mermaid_syntax, validate_svg_syntax

logger = logging.getLogger("notebook.quality_evaluator")


def _check_repetition(markdown: str) -> bool:
    paragraphs = [
        re.sub(r"\s+", " ", p.strip().lower())
        for p in re.split(r"\n{2,}", markdown)
        if len(p.strip()) >= 80 and not p.strip().startswith("#")
    ]
    return len(paragraphs) != len(set(paragraphs))


def _check_truncation(markdown: str) -> bool:
    stripped = (markdown or "").strip()
    if not stripped:
        return True
    last_line = stripped.splitlines()[-1].strip()
    if last_line in ("*", "-", "•", "##", "###"):
        return True
    if stripped.count("```") % 2 != 0:
        return True
    return False


def _extract_mermaid_blocks(markdown: str) -> list[str]:
    return re.findall(r"```mermaid\s*\n(.*?)```", markdown, flags=re.DOTALL | re.IGNORECASE)


def _deterministic_checks(
    *,
    plan: TopicPlan,
    subtopics: list[str],
    markdown_notes: str,
    visual: VisualArtifact | None,
) -> dict[str, object]:
    lower_md = (markdown_notes or "").lower()
    headings = re.findall(r"^##\s+(.+)$", markdown_notes or "", flags=re.MULTILINE)

    # 1. Check missing subtopics
    missing_topics: list[str] = []
    for sub in subtopics:
        key_words = [w for w in re.findall(r"[a-z0-9]{3,}", sub.lower()) if w not in ("and", "the", "for", "with")]
        if key_words and not any(w in lower_md for w in key_words):
            missing_topics.append(sub)

    # 2. Check shallow sections (headings with < 80 chars body)
    shallow_sections: list[str] = []
    matches = list(re.finditer(r"^##\s+(.+)$", markdown_notes or "", flags=re.MULTILINE))
    for idx, m in enumerate(matches):
        h_title = m.group(1).strip()
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(markdown_notes)
        body = markdown_notes[start:end].strip()
        if len(body) < 80:
            shallow_sections.append(h_title)

    # 3. Check diagram validity
    diagram_valid = True
    diagram_errors: list[str] = []
    for block in _extract_mermaid_blocks(markdown_notes):
        ok, errs = validate_mermaid_syntax(block)
        if not ok:
            diagram_valid = False
            diagram_errors.extend(errs)
    if visual and visual.needed and visual.format == "svg":
        ok, errs = validate_svg_syntax(visual.code)
        if not ok:
            diagram_valid = False
            diagram_errors.extend(errs)

    # 4. Truncation & repetition
    truncated = _check_truncation(markdown_notes)
    repeated = _check_repetition(markdown_notes)
    critical_errors: list[str] = []
    if truncated:
        critical_errors.append("Generated notes appear truncated or contain an unclosed code fence.")
    if not diagram_valid:
        critical_errors.extend(diagram_errors)
    if len(headings) < 2:
        critical_errors.append("Insufficient heading hierarchy (fewer than 2 sections).")

    word_count = len(re.findall(r"\S+", markdown_notes or ""))
    has_why_how = any(
        cue in lower_md
        for cue in ("because", "therefore", "works by", "allows", "prevents", "ensures", "step ", "for example", "example:")
    )

    coverage_score = max(0.0, 10.0 - 2.5 * len(missing_topics))
    depth_score = min(10.0, 4.0 + (word_count / 90.0) + (1.5 if has_why_how else 0.0) - 1.5 * len(shallow_sections))
    correctness_score = 9.0 if not critical_errors else 4.5
    continuity_score = 8.5 if len(headings) >= max(2, len(plan.sections) - 1) and not repeated else 6.0
    example_score = 8.5 if ("example" in lower_md or "```" in lower_md or "|" in lower_md) else 5.5

    return {
        "coverage": round(min(10.0, max(0.0, coverage_score)), 2),
        "depth": round(min(10.0, max(0.0, depth_score)), 2),
        "correctness": round(correctness_score, 2),
        "continuity": round(continuity_score, 2),
        "example": round(example_score, 2),
        "diagram_valid": diagram_valid,
        "missing_topics": missing_topics,
        "shallow_sections": shallow_sections,
        "critical_errors": critical_errors,
        "repetition_detected": repeated,
    }


async def evaluate_notes_quality(
    *,
    subject: str,
    semester: str = "",
    course_info: str = "",
    plan: TopicPlan,
    subtopics: list[str],
    markdown_notes: str,
    visual: VisualArtifact | None,
    llm: LLMProvider | None,
) -> QualityEvaluation:
    """
    Evaluate generated educational notes across syllabus coverage, depth,
    technical correctness, continuity, examples, repetition, and diagram validity.

    Critical factual errors, missing syllabus topics, or invalid diagrams ALWAYS fail
    the evaluation regardless of average score.
    """
    det = _deterministic_checks(
        plan=plan,
        subtopics=subtopics,
        markdown_notes=markdown_notes,
        visual=visual,
    )

    llm_data: dict | None = None
    if llm is not None and markdown_notes.strip():
        prompt = build_quality_evaluator_prompt(
            subject=subject,
            topic_title=plan.topic_title,
            subtopics=subtopics,
            planned_headings=[s.heading for s in plan.sections],
            markdown_notes=markdown_notes,
        )
        sys_prompt = build_course_system_prompt(
            course_info=course_info,
            semester=semester,
            subject=subject,
            role="evaluator",
        )
        res = await llm.generate(
            prompt,
            system_prompt=sys_prompt,
            temperature=0.1,
            max_tokens=400,
            num_ctx=2048,
        )
        if res.ok:
            llm_data = extract_json_object(res.text)

    if llm_data:
        cov = min(float(det["coverage"]), float(llm_data.get("syllabus_coverage_score", det["coverage"])))
        dep = round((float(det["depth"]) + float(llm_data.get("depth_score", det["depth"]))) / 2.0, 2)
        corr = min(float(det["correctness"]), float(llm_data.get("technical_correctness_score", det["correctness"])))
        cont = round((float(det["continuity"]) + float(llm_data.get("continuity_score", det["continuity"]))) / 2.0, 2)
        ex = round((float(det["example"]) + float(llm_data.get("example_relevance_score", det["example"]))) / 2.0, 2)

        critical = list(dict.fromkeys([*det["critical_errors"], *(llm_data.get("critical_errors") or [])]))
        missing = list(dict.fromkeys([*det["missing_topics"], *(llm_data.get("missing_topics") or [])]))
        shallow = list(dict.fromkeys([*det["shallow_sections"], *(llm_data.get("shallow_sections") or [])]))
        repeated = bool(det["repetition_detected"] or llm_data.get("repetition_detected", False))
        actions = [str(x) for x in (llm_data.get("improvement_actions") or []) if str(x).strip()]
        summary = str(llm_data.get("summary") or "").strip()
    else:
        cov = float(det["coverage"])
        dep = float(det["depth"])
        corr = float(det["correctness"])
        cont = float(det["continuity"])
        ex = float(det["example"])
        critical = list(det["critical_errors"])
        missing = list(det["missing_topics"])
        shallow = list(det["shallow_sections"])
        repeated = bool(det["repetition_detected"])
        actions = []
        summary = "Evaluated via deterministic structural, coverage, and syntax rubric."

    if missing:
        actions.append(f"Add thorough explanations for missing syllabus subtopics: {', '.join(missing)}.")
    if shallow:
        actions.append(f"Expand shallow sections with WHY/HOW mechanisms and examples: {', '.join(shallow)}.")
    if critical:
        actions.extend(critical)

    overall = round((cov + dep + corr + cont + ex) / 5.0, 2)
    diagram_ok = bool(det["diagram_valid"])

    # Gate rule: do NOT allow a high average score to mask critical errors, missing topics, or invalid diagrams
    passed = (
        overall >= 7.0
        and corr >= 7.0
        and cov >= 7.0
        and diagram_ok
        and len(critical) == 0
        and len(missing) == 0
    )

    logger.info(
        "[EVALUATOR] '%s' -> score=%.2f passed=%s (critical=%d missing=%d shallow=%d)",
        plan.topic_title,
        overall,
        passed,
        len(critical),
        len(missing),
        len(shallow),
    )

    return QualityEvaluation(
        overall_score=overall,
        passed=passed,
        syllabus_coverage_score=round(cov, 2),
        depth_score=round(dep, 2),
        technical_correctness_score=round(corr, 2),
        continuity_score=round(cont, 2),
        example_relevance_score=round(ex, 2),
        diagram_valid=diagram_ok,
        critical_errors=critical,
        missing_topics=missing,
        shallow_sections=shallow,
        repetition_detected=repeated,
        improvement_actions=actions,
        summary=summary,
    )
