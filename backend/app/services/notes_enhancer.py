from __future__ import annotations

import logging

from backend.app.llm.base import LLMProvider, extract_json_object
from backend.app.ollama_service import clean_markdown_output
from backend.app.prompts.content_prompts import build_student_notes_enhancement_prompt
from backend.app.prompts.system_prompts import build_course_system_prompt
from backend.app.rag.rag_titan_engine import RetrievedPassage
from backend.app.services.schemas import StudentNotesAnalysis

logger = logging.getLogger("notebook.notes_enhancer")


def _indent_for_admonition(text: str) -> str:
    return "\n".join(f"    {line}" if line.strip() else "" for line in text.splitlines())


async def enhance_student_notes(
    *,
    subject: str,
    semester: str = "",
    course_info: str = "",
    topic_title: str,
    subtopics: list[str],
    student_passages: list[RetrievedPassage],
    reference_passages: list[RetrievedPassage],
    llm: LLMProvider | None,
) -> StudentNotesAnalysis:
    """
    Preserve original student notes verbatim, identify missing syllabus details &
    discrepancies against reference material, and generate clearly separated enhancements.
    """
    if not student_passages:
        return StudentNotesAnalysis(has_student_notes=False)

    original_text = "\n\n".join(p.text.strip() for p in student_passages if p.text.strip()).strip()
    if not original_text:
        return StudentNotesAnalysis(has_student_notes=False)

    ref_text = "\n\n".join(f"[{p.source}] {p.text}" for p in reference_passages)

    missing_concepts: list[str] = []
    discrepancies: list[str] = []
    enhancement_md = ""

    if llm is not None:
        prompt = build_student_notes_enhancement_prompt(
            subject=subject,
            topic_title=topic_title,
            subtopics=subtopics,
            student_notes_context=original_text[:2800],
            reference_context=ref_text[:2400],
        )
        sys_prompt = build_course_system_prompt(
            course_info=course_info,
            semester=semester,
            subject=subject,
            role="professor",
        )
        res = await llm.generate(
            prompt,
            system_prompt=sys_prompt,
            temperature=0.2,
            max_tokens=1500,
            num_ctx=4096,
        )
        if res.ok:
            data = extract_json_object(res.text)
            if data:
                missing_concepts = [
                    str(x).strip() for x in (data.get("missing_concepts") or []) if str(x).strip()
                ]
                discrepancies = [
                    str(x).strip() for x in (data.get("discrepancies") or []) if str(x).strip()
                ]
                enhancement_md = clean_markdown_output(
                    str(data.get("enhancement_markdown") or ""),
                    topic_title=topic_title,
                )

    # Deterministic gap check if LLM unavailable or missed subtopics
    lower_orig = original_text.lower()
    for sub in subtopics:
        tokens = [w for w in sub.lower().split() if len(w) >= 4]
        if tokens and not any(tok in lower_orig for tok in tokens):
            if sub not in missing_concepts:
                missing_concepts.append(sub)

    if not enhancement_md and missing_concepts:
        enhancement_md = (
            "### Expanded Coverage for Missing Syllabus Concepts\n\n"
            + "\n".join(
                f"- **{concept}:** Covered in full in the structured sections below because it was not fully detailed in the uploaded student notes."
                for concept in missing_concepts
            )
        )

    logger.info(
        "[NOTES-ENHANCER] '%s': preserved %d chars, missing=%d, discrepancies=%d",
        topic_title,
        len(original_text),
        len(missing_concepts),
        len(discrepancies),
    )
    return StudentNotesAnalysis(
        has_student_notes=True,
        preserved_original=original_text,
        missing_concepts=missing_concepts,
        discrepancies=discrepancies,
        enhancement_markdown=enhancement_md,
    )


def format_student_notes_block(analysis: StudentNotesAnalysis) -> str:
    """Render preserved student notes and clearly separated AI review/enhancements."""
    if not analysis.has_student_notes or not analysis.preserved_original:
        return ""

    parts = [
        "## Original Student Notes & Review",
        "",
        '!!! quote "Original Student Notes (Preserved Verbatim)"',
        _indent_for_admonition(analysis.preserved_original[:2200]),
        "",
    ]

    if analysis.discrepancies:
        parts.append('!!! warning "Discrepancies Flagged Against Reference Knowledge"')
        for item in analysis.discrepancies:
            parts.append(f"    - {item}")
        parts.append("")

    if analysis.missing_concepts:
        parts.append('!!! info "AI-Identified Missing Details Added Below"')
        for item in analysis.missing_concepts:
            parts.append(f"    - {item}")
        parts.append("")

    if analysis.enhancement_markdown:
        parts.extend([analysis.enhancement_markdown, ""])

    parts.append("---")
    parts.append("")
    return "\n".join(parts)
