from __future__ import annotations

from backend.app.services.schemas import TopicPlan


def build_educational_content_prompt(
    *,
    subject: str,
    semester: str,
    course_info: str,
    unit_title: str,
    plan: TopicPlan,
    subtopics: list[str],
    prerequisites: list[str],
    relationships: list[str],
    rag_context: str,
) -> str:
    sections_spec = []
    for idx, sec in enumerate(plan.sections, start=1):
        extras = []
        if sec.include_table:
            extras.append("include a clean Markdown comparison table")
        if sec.include_code:
            extras.append("include valid, runnable syntax/code blocks with sample inputs and outputs")
        if sec.include_math:
            extras.append("include clear LaTeX math expressions (`$$...$$` or `$...$`) with symbol definitions")
        extra_str = f" ({', '.join(extras)})" if extras else ""
        pts = "; ".join(sec.key_points) if sec.key_points else sec.purpose
        sections_spec.append(
            f"  - `## {idx}. {sec.heading}` — Cover {pts}. Focus: {sec.purpose}{extra_str}"
        )

    sections_block = "\n".join(sections_spec)
    subs_line = ", ".join(subtopics) if subtopics else "Cover the topic completely"
    terms_line = ", ".join(plan.key_terms_to_cover) if plan.key_terms_to_cover else "All core technical terms"
    prereq_line = ", ".join(prerequisites) if prerequisites else "None"
    rel_line = "; ".join(relationships) if relationships else "Connects to surrounding topics in this unit"

    return (
        f"You are a senior university professor writing authoritative, crystal-clear MkDocs textbook notes.\n"
        f"Course: {course_info or 'University Course'} | Semester: {semester} | Subject: {subject}\n"
        f"Unit: {unit_title} | Topic: {plan.topic_title} (Category: {plan.category})\n"
        f"Learning Goal: {plan.learning_goal}\n"
        f"Syllabus Subtopics Required: {subs_line}\n"
        f"Essential Technical Terms: {terms_line}\n"
        f"Prerequisites: {prereq_line}\n"
        f"Topic Relationships: {rel_line}\n\n"
        f"Retrieved Course & Reference Material (RAG-Titan):\n"
        f"{rag_context or 'No external reference uploaded; rely on accurate university-level textbook principles.'}\n\n"
        f"ADAPTIVE SECTION BLUEPRINT (follow this exact numbered `##` structure):\n"
        f"{sections_block}\n\n"
        f"Course-Specific Depth: Tailor all explanations, terminology, and technical examples specifically for "
        f"{course_info or 'University Degree'} ({semester or 'Semester'}) students studying {subject}.\n"
        f"QUALITY & FORMATTING RULES:\n"
        f"1. Output RAW Markdown directly. NEVER wrap the whole response in ```markdown or ``` fences.\n"
        f"2. Explain WHY and HOW mechanisms work internally—not just short surface definitions.\n"
        f"3. Define every technical term clearly before relying on it.\n"
        f"4. After conceptual explanations, provide concrete, course-appropriate technical examples (not generic fluff).\n"
        f"5. Maintain smooth logical continuity from one section to the next.\n"
        f"6. Avoid repeating the same explanation across sections, and NEVER write generic openings like 'has evolved significantly over time'.\n"
        f"7. Always leave a blank line before and after headings, bullet lists (`- `), tables, and code blocks.\n"
        f"8. Do NOT invent a diagram block here (visuals are generated and validated separately).\n"
        f"9. Use MkDocs Material callouts (`!!! note \"...\"` or `!!! tip \"...\"` with 4-space indented body) only where genuinely insightful.\n"
        f"10. Start directly with `## 1.` (do not repeat `# {plan.topic_title}` and do not copy prompt metadata like `Goal:` or `Focus:`)."
    )


def build_student_notes_enhancement_prompt(
    *,
    subject: str,
    topic_title: str,
    subtopics: list[str],
    student_notes_context: str,
    reference_context: str,
) -> str:
    subs_line = ", ".join(subtopics) if subtopics else topic_title
    return (
        f"You are enhancing existing student notes for '{topic_title}' ({subject}) without losing or distorting the student's original work.\n"
        f"Required Syllabus Subtopics: {subs_line}\n\n"
        f"Original Uploaded Student Notes:\n{student_notes_context}\n\n"
        f"Reliable Reference Context (RAG-Titan):\n{reference_context or 'Standard university curriculum'}\n\n"
        f"Instructions:\n"
        f"1. Identify `missing_concepts`: important syllabus concepts or explanations missing or incomplete in the student's notes.\n"
        f"2. Identify `discrepancies`: any factual inaccuracies or imprecise statements in the student's notes compared to reliable reference knowledge (empty list if accurate).\n"
        f"3. Write `enhancement_markdown`: thorough, easy-to-understand explanations filling the missing gaps, expanding incomplete points, and adding relevant concrete examples.\n"
        f"   - Do NOT repeat the student's raw text verbatim inside `enhancement_markdown` (original notes are preserved separately).\n"
        f"   - Do NOT wrap `enhancement_markdown` in outer ```markdown fences.\n\n"
        f"Return ONLY valid JSON:\n"
        f'{{"missing_concepts": ["..."], "discrepancies": ["..."], "enhancement_markdown": "## Missing Concepts & Deeper Explanation\\n..."}}'
    )


def build_section_refinement_prompt(
    *,
    subject: str,
    topic_title: str,
    current_markdown: str,
    issues: list[str],
    shallow_sections: list[str],
    rag_context: str,
) -> str:
    return (
        f"You are improving a university textbook note on '{topic_title}' ({subject}) after quality evaluation found gaps.\n\n"
        f"Detected Issues:\n- " + "\n- ".join(issues) + "\n"
        f"Shallow or Incomplete Sections: {', '.join(shallow_sections) or 'General depth'}\n\n"
        f"Grounded Reference Context:\n{rag_context or 'Standard curriculum'}\n\n"
        f"Existing Draft Markdown:\n{current_markdown}\n\n"
        f"Task: Fix EVERY listed issue, correct any factual inaccuracies, cover all missing syllabus subtopics in depth (WHY and HOW), "
        f"remove any repetition, and return the complete improved RAW Markdown (no outer ```markdown fence, start directly at `## 1.`)."
    )
