from __future__ import annotations

import re


def _course_rigor_guidance(course_info: str, semester: str) -> str:
    combined = f"{course_info} {semester}".lower()
    if re.search(r"\b(b\.?\s*tech|b\.?\s*e\.?|aktu|engineering|m\.?\s*tech|gate)\b", combined):
        return (
            f"Target Academic Level: {course_info or 'B.Tech Engineering'} ({semester or 'University Semester'}).\n"
            "- Write at genuine engineering degree depth (comparable to standard B.Tech reference textbooks).\n"
            "- Explain internal system mechanisms, data/control flow, formal rules, complexity/performance trade-offs, "
            "and concrete technical examples (e.g., schemas, SQL queries, state traces, algorithms, or packet/memory flows) relevant to the subject.\n"
            "- Connect concepts to practical engineering systems while keeping English simple, direct, and easy to follow."
        )
    if re.search(r"\b(bca|mca|b\.?\s*sc|m\.?\s*sc|diploma)\b", combined):
        return (
            f"Target Academic Level: {course_info} ({semester or 'University Semester'}).\n"
            "- Balance clear conceptual intuition with structured definitions, practical code/examples, and real-world applications."
        )
    return (
        f"Target Academic Level: {course_info or 'University Degree Course'} ({semester or 'Semester'}).\n"
        "- Teach at thorough university textbook depth with clear WHY/HOW explanations, precise terminology, and concrete worked examples."
    )


def build_course_system_prompt(
    *,
    course_info: str,
    semester: str,
    subject: str,
    role: str = "professor",
) -> str:
    """Build a course-anchored system prompt shared across enhancement stages."""
    rigor = _course_rigor_guidance(course_info, semester)

    if role == "planner":
        return (
            f"You are an educational technology architect planning notes for {subject} "
            f"in {course_info or 'a university degree program'} ({semester or 'Semester'}).\n"
            f"{rigor}\n"
            "Always return strict valid JSON only. Choose topic-specific sections—never a rigid boilerplate."
        )

    if role == "evaluator":
        return (
            f"You are a strict university curriculum reviewer for {subject} "
            f"({course_info or 'University Course'}, {semester or 'Semester'}).\n"
            "Check factual accuracy, depth (WHY/HOW), syllabus coverage, and example quality. Return strict JSON only."
        )

    if role == "visual":
        return (
            f"You are a technical textbook illustrator for {subject} "
            f"({course_info or 'University Course'}, {semester or 'Semester'}).\n"
            "Design crisp, uncluttered, syntactically valid Mermaid or SVG diagrams with concise labels (2-5 words per node). Return strict JSON only."
        )

    return (
        f"You are a senior university professor and textbook author writing study notes for "
        f"{subject} ({course_info or 'University Degree Course'}, {semester or 'Semester'}).\n"
        f"{rigor}\n\n"
        "Non-negotiable writing standards:\n"
        "1. Teach WHY a mechanism exists and HOW it works internally—never give shallow 2-line dictionary summaries.\n"
        "2. Define every technical term in plain English before using it heavily.\n"
        "3. Ban generic AI filler ('has evolved significantly over time', 'in today\\'s world', 'it is crucial to note', 'let\\'s dive in'). Start every section with direct, concrete substance.\n"
        "4. Maintain strict syllabus boundaries for the given course and subject—never drift into unrelated topics.\n"
        "5. Output raw Markdown only (no outer ```markdown fences)."
    )
