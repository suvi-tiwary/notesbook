from __future__ import annotations


def build_topic_planner_prompt(
    *,
    subject: str,
    semester: str,
    course_info: str,
    unit_title: str,
    topic_title: str,
    subtopics: list[str],
    terminology: list[str],
    prerequisites: list[str],
    rag_context: str,
) -> str:
    subs_text = ", ".join(subtopics) if subtopics else "None listed explicitly"
    terms_text = ", ".join(terminology) if terminology else "Derive essential terms from topic"
    prereq_text = ", ".join(prerequisites) if prerequisites else "Basic subject foundations"

    return (
        f"You are an educational technology architect designing the teaching blueprint for ONE university topic.\n"
        f"Course: {course_info or 'University Course'} | Semester: {semester} | Subject: {subject}\n"
        f"Unit: {unit_title}\n"
        f"Topic: {topic_title}\n"
        f"Subtopics that MUST be covered: {subs_text}\n"
        f"Key Terminology: {terms_text}\n"
        f"Prerequisites: {prereq_text}\n"
        f"Course Context:\n{rag_context or 'Standard university curriculum context.'}\n\n"
        f"Task:\n"
        f"1. Classify the topic into one `category`: "
        f"`conceptual`, `architectural`, `procedural`, `practical`, `algorithmic`, or `mathematical`.\n"
        f"2. Choose ONLY the educational sections genuinely suited to THIS topic (5 to 8 sections). "
        f"Do NOT use a generic rigid template. For example:\n"
        f"   - Architectural topics need components, layered architecture, interactions, tradeoffs, and comparison.\n"
        f"   - Practical coding/query topics need problem motivation, syntax, sample data/inputs, working code/queries, outputs, and real use cases.\n"
        f"   - Algorithmic/procedural topics need working principle, step-by-step trace, algorithm/pseudocode, worked example, and complexity/properties.\n"
        f"   - Mathematical topics need intuition, formal definitions, derivations/formulas, and worked calculation.\n"
        f"   - Conceptual topics need motivation (WHY), clear definitions, deep mechanism (HOW), real-world applications, and comparisons.\n"
        f"3. Ensure every listed subtopic appears cleanly inside the planned sections.\n"
        f"4. Decide `needs_visual` (`true` only if a diagram genuinely clarifies architecture, flow, entity relationships, or sequence) "
        f"and pick `visual_type`: `flowchart`, `architecture`, `er`, `sequence`, `svg`, or `none`.\n\n"
        f"Return ONLY valid JSON:\n"
        f"{{\n"
        f'  "topic_title": "{topic_title}",\n'
        f'  "category": "conceptual|architectural|procedural|practical|algorithmic|mathematical",\n'
        f'  "learning_goal": "One sentence explaining what the student will master.",\n'
        f'  "reasoning": "Why this section structure fits this specific topic.",\n'
        f'  "key_terms_to_cover": ["term1", "term2"],\n'
        f'  "needs_visual": true,\n'
        f'  "visual_type": "flowchart|architecture|er|sequence|svg|none",\n'
        f'  "visual_purpose": "Exactly what the diagram should illustrate.",\n'
        f'  "sections": [\n'
        f'    {{\n'
        f'      "heading": "Section Heading",\n'
        f'      "purpose": "What conceptual depth this section must explain (WHY and HOW).",\n'
        f'      "key_points": ["point 1", "point 2"],\n'
        f'      "include_table": false,\n'
        f'      "include_code": false,\n'
        f'      "include_math": false\n'
        f"    }}\n"
        f"  ]\n"
        f"}}"
    )
