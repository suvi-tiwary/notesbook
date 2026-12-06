from __future__ import annotations

import logging
from typing import Any

from backend.app.llm.base import LLMProvider
from backend.app.ollama_service import clean_markdown_output
from backend.app.prompts.content_prompts import (
    build_educational_content_prompt,
    build_section_refinement_prompt,
)
from backend.app.prompts.system_prompts import build_course_system_prompt
from backend.app.rag.rag_titan_engine import RagTitanEngine, RetrievedPassage
from backend.app.services.notes_enhancer import (
    enhance_student_notes,
    format_student_notes_block,
)
from backend.app.services.quality_evaluator import evaluate_notes_quality
from backend.app.services.schemas import QualityEvaluation, TopicPlan, VisualArtifact
from backend.app.services.topic_planner import plan_topic_structure
from backend.app.services.visual_engine import (
    generate_visual_for_topic,
    render_visual_markdown,
)

logger = logging.getLogger("notebook.enhancement_pipeline")
rag_engine = RagTitanEngine()


def _build_structured_fallback_markdown(
    *,
    subject: str,
    unit_title: str,
    plan: TopicPlan,
    subtopics: list[str],
    passages: list[RetrievedPassage],
) -> str:
    """Domain-agnostic fallback when no external LLM server is available."""
    parts: list[str] = []
    ref_snippet = (
        passages[0].text[:280].replace("\n", " ").strip()
        if passages
        else f"Course topic in {unit_title} of {subject}."
    )

    for idx, sec in enumerate(plan.sections, start=1):
        parts.append(f"## {idx}. {sec.heading}")
        parts.append("")
        parts.append(
            f"**{sec.heading}** focuses on {sec.purpose.lower().rstrip('.')} within "
            f"**{plan.topic_title}** ({subject}). {ref_snippet if idx == 1 else ''}"
        )
        parts.append("")
        if sec.key_points:
            for pt in sec.key_points:
                parts.append(f"- **{pt}:** Explains how and why this principle operates inside {plan.topic_title}.")
            parts.append("")
        if sec.include_table:
            parts.extend(
                [
                    "| Aspect | Primary Mechanism | Practical Impact |",
                    "| --- | --- | --- |",
                    f"| **Core Principle** | Governs structure in {plan.topic_title} | Improves consistency and clarity |",
                    f"| **Application** | Connects {unit_title} concepts | Enables reliable problem solving |",
                    "",
                ]
            )
        if sec.include_code:
            parts.extend(
                [
                    "```text",
                    f"# Illustrative pattern for {plan.topic_title}",
                    "Input -> Core Rule / Operation -> Verified Output",
                    "```",
                    "",
                ]
            )
        if sec.include_math:
            parts.extend(
                [
                    "$$",
                    r"\text{Cost / Complexity} = f(\text{input size } n)",
                    "$$",
                    "",
                ]
            )
        parts.append("---")
        parts.append("")

    if subtopics:
        covered = ", ".join(subtopics)
        parts.append(f"> **Syllabus Scope Covered:** {covered}")
        parts.append("")

    return "\n".join(parts).strip()


def _format_rag_context(passages: list[RetrievedPassage]) -> str:
    if not passages:
        return ""
    return "\n\n".join(
        f"[{p.doc_type.upper()} | {p.source} | score={p.score}]\n{p.text}"
        for p in passages
    )


async def run_topic_enhancement_pipeline(
    *,
    subject: str,
    semester: str,
    course_info: str,
    unit_title: str,
    topic_title: str,
    subtopics: list[str],
    terminology: list[str],
    prerequisites: list[str],
    relationships: list[str],
    course_documents: list[dict[str, Any]],
    llm: LLMProvider | None,
) -> dict[str, Any]:
    """
    Execute the complete intelligent course-based enhancement pipeline:
    1. Retrieve grounded course context via RAG-Titan (syllabus + reference + student notes).
    2. Adaptively plan topic sections & visual needs.
    3. Generate deep, university-grade educational explanations (WHY & HOW + examples).
    4. Generate & validate purposeful visual diagram (Mermaid or SVG).
    5. Enhance & preserve uploaded student notes (if present).
    6. Evaluate educational quality & refine if shallow/incomplete/erroneous.
    """
    query = f"{subject} {unit_title} {topic_title} {' '.join(subtopics)} {' '.join(terminology)}"

    ref_passages = rag_engine.retrieve(
        query,
        course_documents,
        top_k=4,
        doc_types=("reference", "syllabus"),
    )
    student_passages = rag_engine.retrieve(
        query,
        course_documents,
        top_k=3,
        doc_types=("student_notes",),
    )
    rag_context = _format_rag_context(ref_passages)

    # 1. Adaptive Topic Planner
    plan = await plan_topic_structure(
        subject=subject,
        semester=semester,
        course_info=course_info,
        unit_title=unit_title,
        topic_title=topic_title,
        subtopics=subtopics,
        terminology=terminology,
        prerequisites=prerequisites,
        rag_context=rag_context,
        llm=llm,
    )

    # 2. Educational Content Generation
    professor_system_prompt = build_course_system_prompt(
        course_info=course_info,
        semester=semester,
        subject=subject,
        role="professor",
    )
    used_model = f"{llm.name}:{llm.model}" if llm else "fallback-template"
    draft_md = ""
    if llm is not None:
        prompt = build_educational_content_prompt(
            subject=subject,
            semester=semester,
            course_info=course_info,
            unit_title=unit_title,
            plan=plan,
            subtopics=subtopics,
            prerequisites=prerequisites,
            relationships=relationships,
            rag_context=rag_context,
        )
        res = await llm.generate(
            prompt,
            system_prompt=professor_system_prompt,
            temperature=0.25,
            max_tokens=2200,
            num_ctx=4096,
        )
        if res.ok and res.text.strip():
            draft_md = clean_markdown_output(res.text, topic_title=topic_title)
            used_model = f"{res.provider}:{res.model}"

    if not draft_md:
        draft_md = _build_structured_fallback_markdown(
            subject=subject,
            unit_title=unit_title,
            plan=plan,
            subtopics=subtopics,
            passages=ref_passages,
        )
        used_model = "grounded-fallback"

    # 3. Visual Learning Engine
    visual: VisualArtifact = await generate_visual_for_topic(
        subject=subject,
        semester=semester,
        course_info=course_info,
        plan=plan,
        notes_excerpt=draft_md,
        llm=llm,
    )
    visual_md = render_visual_markdown(visual)

    # 4. Student Notes Enhancement (if student notes uploaded)
    student_analysis = await enhance_student_notes(
        subject=subject,
        semester=semester,
        course_info=course_info,
        topic_title=topic_title,
        subtopics=subtopics,
        student_passages=student_passages,
        reference_passages=ref_passages,
        llm=llm,
    )
    student_block = format_student_notes_block(student_analysis)

    combined_md = "\n\n---\n\n".join(
        part for part in (student_block.strip(), draft_md.strip(), visual_md.strip()) if part
    )
    combined_md = clean_markdown_output(combined_md, topic_title=topic_title)

    # 5. Educational Quality Evaluation + Targeted Refinement Pass
    evaluation: QualityEvaluation = await evaluate_notes_quality(
        subject=subject,
        semester=semester,
        course_info=course_info,
        plan=plan,
        subtopics=subtopics,
        markdown_notes=combined_md,
        visual=visual,
        llm=llm,
    )

    if not evaluation.passed and llm is not None and used_model != "grounded-fallback":
        logger.info("[PIPELINE] Quality gate triggered refinement for '%s'...", topic_title)
        refine_prompt = build_section_refinement_prompt(
            subject=subject,
            topic_title=topic_title,
            current_markdown=draft_md,
            issues=evaluation.improvement_actions or evaluation.critical_errors,
            shallow_sections=evaluation.shallow_sections,
            rag_context=rag_context,
        )
        ref_res = await llm.generate(
            refine_prompt,
            system_prompt=professor_system_prompt,
            temperature=0.2,
            max_tokens=2400,
            num_ctx=4096,
        )
        if ref_res.ok and len(ref_res.text.strip()) > len(draft_md) * 0.6:
            refined_body = clean_markdown_output(ref_res.text, topic_title=topic_title)
            combined_md = "\n\n---\n\n".join(
                part
                for part in (student_block.strip(), refined_body.strip(), visual_md.strip())
                if part
            )
            combined_md = clean_markdown_output(combined_md, topic_title=topic_title)
            evaluation = await evaluate_notes_quality(
                subject=subject,
                semester=semester,
                course_info=course_info,
                plan=plan,
                subtopics=subtopics,
                markdown_notes=combined_md,
                visual=visual,
                llm=llm,
            )

    return {
        "markdown": combined_md,
        "model_used": used_model,
        "plan": plan.model_dump(),
        "visual": visual.model_dump(),
        "student_notes_analysis": student_analysis.model_dump(),
        "evaluation": evaluation.model_dump(),
        "rag_sources": [
            {"source": p.source, "doc_type": p.doc_type, "score": p.score}
            for p in [*ref_passages, *student_passages]
        ],
    }
