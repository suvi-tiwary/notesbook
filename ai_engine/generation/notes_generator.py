from __future__ import annotations

import json
import re
from typing import Any

from ai_engine.llm.base import LLMProvider
from ai_engine.rag.rag_titan_adapter import RetrievedChunk
from notes_engine.rendering.compiler import compile_topic_markdown
from notes_engine.validation.markdown_validator import validate_markdown

TOPIC_SECTION_SPECS: list[tuple[str, str]] = [
    ("introduction", "Topic Introduction"),
    ("learning_objectives", "Learning Objectives"),
    ("basic_concepts", "Basic Concepts"),
    ("detailed_explanation", "Detailed Explanation"),
    ("important_definitions", "Important Definitions"),
    ("step_by_step_examples", "Step-by-Step Examples"),
    ("real_world_applications", "Real-World Applications"),
    ("diagrams", "Diagrams and Illustrations"),
    ("advantages_disadvantages", "Advantages and Disadvantages"),
    ("exam_points", "Important Examination Points"),
    ("faqs", "Frequently Asked Questions"),
    ("quick_revision", "Quick Revision Summary"),
]


def _sanitize_mermaid_label(text: str) -> str:
    return re.sub(r'["`\[\]()]', "", text).strip()[:36] or "Concept"


def _build_default_mermaid(topic_title: str, subject_title: str) -> str:
    safe_topic = _sanitize_mermaid_label(topic_title)
    safe_subject = _sanitize_mermaid_label(subject_title)
    lower = topic_title.lower()

    if "er model" in lower or "entity" in lower:
        return (
            "```mermaid\n"
            "erDiagram\n"
            "    STUDENT ||--o{ ENROLLMENT : registers\n"
            "    COURSE ||--o{ ENROLLMENT : includes\n"
            "    STUDENT {\n"
            "        int roll_no PK\n"
            "        string name\n"
            "        string branch\n"
            "    }\n"
            "    COURSE {\n"
            "        string code PK\n"
            "        string title\n"
            "    }\n"
            "```"
        )

    if "architecture" in lower:
        return (
            "```mermaid\n"
            "flowchart TD\n"
            '    A["External Level (User Views)"] --> B["Conceptual Level (Logical Schema)"]\n'
            '    B --> C["Internal Level (Physical Storage)"]\n'
            '    C --> D["Database Disk Files"]\n'
            "```"
        )

    return (
        "```mermaid\n"
        "flowchart LR\n"
        f'    A["{safe_subject} Syllabus"] --> B["Core Principles of {safe_topic}"]\n'
        '    B --> C["Step-by-Step Working"]\n'
        '    C --> D["Exam Problem Solving"]\n'
        '    C --> E["Real-World System"]\n'
        "```"
    )


def _fallback_section_content(
    key: str,
    topic_title: str,
    unit_title: str,
    subject_title: str,
    chunks: list[RetrievedChunk],
) -> str:
    context_hint = (
        chunks[0].text[:240].replace("\n", " ").strip()
        if chunks
        else f"{topic_title} as specified in {unit_title} of {subject_title}."
    )

    templates: dict[str, str] = {
        "introduction": (
            f"**{topic_title}** is a foundational topic in **{unit_title}** ({subject_title}). "
            f"It connects core theoretical rules with practical university examination problems.\n\n"
            f"- **Syllabus Anchor:** {context_hint}"
        ),
        "learning_objectives": (
            f"After completing **{topic_title}**, you should be able to:\n"
            f"1. Define the core terms and principles behind **{topic_title}** in simple language.\n"
            f"2. Trace how **{topic_title}** works step by step on a concrete example.\n"
            f"3. Explain its real-world engineering role, trade-offs, and exam-relevant properties."
        ),
        "basic_concepts": (
            f"Before diving into formal notation, understand three building blocks of **{topic_title}**:\n\n"
            f"- **Core Unit:** The smallest meaningful component or abstraction studied in {topic_title}.\n"
            f"- **Structure & Rules:** How components relate to one another while preserving consistency.\n"
            f"- **Boundary Condition:** Where {topic_title} applies cleanly and where an alternative model is preferred."
        ),
        "detailed_explanation": (
            f"In **{subject_title}**, **{topic_title}** solves a specific structural problem: organizing "
            f"information or system behavior so it remains predictable, scalable, and easy to reason about.\n\n"
            f"1. **Conceptual Layer:** Separates *what* the system must guarantee from *how* it is implemented.\n"
            f"2. **Operational Flow:** Inputs pass through well-defined validation and transformation rules.\n"
            f"3. **Exam Perspective:** Examiners expect both the conceptual motivation and a clean step-by-step trace."
        ),
        "important_definitions": (
            f"- **{topic_title}:** A formal mechanism in {subject_title} used to organize, model, or process domain elements reliably.\n"
            f"- **Abstraction:** Hiding low-level implementation details while exposing essential behavior.\n"
            f"- **Integrity / Invariant:** A rule that must always hold true during operations."
        ),
        "step_by_step_examples": (
            f"### Worked Example: Applying {topic_title}\n\n"
            f"1. **Identify the problem requirements** from the exam question statement.\n"
            f"2. **Map entities or components** relevant to **{topic_title}**.\n"
            f"3. **Apply the core rule or structure** cleanly, checking constraints at each step.\n"
            f"4. **Verify the final output** against syllabus requirements."
        ),
        "real_world_applications": (
            f"- **University & Enterprise Systems:** Production software relies on principles from **{topic_title}** for reliability.\n"
            f"- **Backend & Data Pipelines:** Helps maintain clean separation of concerns under real workloads.\n"
            f"- **Technical Interviews:** Frequently tested alongside system design fundamentals."
        ),
        "diagrams": (
            f"The diagram below summarizes the conceptual flow of **{topic_title}**:\n\n"
            f"{_build_default_mermaid(topic_title, subject_title)}"
        ),
        "advantages_disadvantages": (
            f"| Aspect | Advantages | Disadvantages / Limitations |\n"
            f"| --- | --- | --- |\n"
            f"| **Structure** | Clear, standardized model for {topic_title} | Initial design overhead |\n"
            f"| **Maintainability** | Easier updates and exam verification | Requires strict rule adherence |"
        ),
        "exam_points": (
            f"- Always start long-answer questions on **{topic_title}** with a 2-line definition and a labeled diagram.\n"
            f"- Highlight key terminology and state assumptions explicitly.\n"
            f"- Include at least one concrete example to secure full marks in AKTU / university exams."
        ),
        "faqs": (
            f"**Q1. Why is {topic_title} important in {unit_title}?**  \n"
            f"Because later topics in {subject_title} build directly on the concepts and rules introduced here.\n\n"
            f"**Q2. How much detail is needed for a 10-mark question?**  \n"
            f"Cover the definition, core components, a neat diagram, a worked example, and 2–3 advantages/limitations."
        ),
        "quick_revision": (
            f"- **One-Line Summary:** {topic_title} provides a structured foundation inside {unit_title}.\n"
            f"- **Must-Remember:** Definition + Diagram + Worked Example + Trade-offs.\n"
            f"- **Check Yourself:** Can you draw the diagram and explain it in 60 seconds without notes?"
        ),
    }
    return templates.get(key, f"Study notes for {title_from_key(key)} in {topic_title}.")


def title_from_key(key: str) -> str:
    for spec_key, spec_title in TOPIC_SECTION_SPECS:
        if spec_key == key:
            return spec_title
    return key.replace("_", " ").title()


def _parse_llm_sections(raw_text: str) -> dict[str, str]:
    """Parse numbered markdown `## N. Title` headings from LLM output."""
    parsed: dict[str, str] = {}
    matches = list(re.finditer(r"^##\s+(?:\d+\.\s*)?(.+)$", raw_text, flags=re.MULTILINE))
    if not matches:
        return parsed

    for idx, match in enumerate(matches):
        heading = match.group(1).strip().lower()
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(raw_text)
        body = raw_text[start:end].strip()

        for key, spec_title in TOPIC_SECTION_SPECS:
            if key.replace("_", " ") in heading or spec_title.lower() in heading:
                parsed[key] = body
                break

    return parsed


async def generate_topic_notes(
    *,
    topic_title: str,
    unit_title: str,
    subject_title: str,
    chunks: list[RetrievedChunk],
    llm: LLMProvider,
    existing_sections: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Generate 12-section topic notes grounded in RAG-Titan chunks.

    Preserves any section marked `user_edited=True` in `existing_sections`.
    """
    existing_by_key = {
        sec["key"]: sec for sec in (existing_sections or []) if "key" in sec
    }

    context_block = "\n\n".join(
        f"[{c.source} | score={c.score}] {c.text}" for c in chunks
    ) or f"Syllabus topic: {subject_title} -> {unit_title} -> {topic_title}"

    section_list = "\n".join(
        f"{idx}. {title}" for idx, (_, title) in enumerate(TOPIC_SECTION_SPECS, start=1)
    )

    prompt = (
        f"Write clear, exam-oriented study notes in simple English for college students.\n"
        f"Subject: {subject_title}\n"
        f"Unit: {unit_title}\n"
        f"Topic: {topic_title}\n\n"
        f"Grounded Syllabus & PYQ Context:\n{context_block}\n\n"
        f"Produce all 12 sections using exact `## <number>. <title>` headings:\n{section_list}\n\n"
        f"Rules: Explain technical terms before using them heavily, avoid filler, stay within the syllabus, "
        f"and include a valid ```mermaid``` diagram inside section 8."
    )

    llm_response = await llm.generate(
        prompt=prompt,
        system_prompt="You are Notebook, a concise university textbook author.",
        temperature=0.25,
        max_tokens=2600,
    )

    parsed_from_llm = (
        _parse_llm_sections(llm_response.text)
        if not llm_response.used_fallback and llm_response.text
        else {}
    )
    used_llm = len(parsed_from_llm) >= 4

    final_sections: list[dict[str, Any]] = []
    for key, title in TOPIC_SECTION_SPECS:
        prev = existing_by_key.get(key)
        if prev and prev.get("user_edited"):
            final_sections.append(prev)
            continue

        content = (
            parsed_from_llm.get(key)
            if used_llm and parsed_from_llm.get(key)
            else _fallback_section_content(
                key, topic_title, unit_title, subject_title, chunks
            )
        )
        final_sections.append(
            {
                "key": key,
                "title": title,
                "content": content.strip(),
                "user_edited": False,
            }
        )

    markdown = compile_topic_markdown(topic_title, subject_title, unit_title, final_sections)
    validation = validate_markdown(markdown)

    return {
        "sections": final_sections,
        "markdown": markdown,
        "validation": {
            "valid": validation.valid,
            "warnings": validation.warnings,
            "mermaid_blocks": validation.mermaid_blocks,
        },
        "generation_mode": f"{llm_response.provider}:{llm_response.model}"
        if used_llm
        else "rag-grounded-template",
        "provider_note": None if used_llm else llm_response.error,
        "retrieved_chunks": [
            {"source": c.source, "score": c.score, "snippet": c.text[:180]}
            for c in chunks
        ],
    }


async def regenerate_single_section(
    *,
    topic_title: str,
    unit_title: str,
    subject_title: str,
    section_key: str,
    action: str,
    current_content: str,
    chunks: list[RetrievedChunk],
    llm: LLMProvider,
) -> dict[str, Any]:
    """Regenerate one section (simpler, more_examples, expand, diagram, refresh)."""
    section_title = title_from_key(section_key)
    action_instructions = {
        "simpler": "Rewrite in simpler English with intuitive analogies for beginners.",
        "more_examples": "Add two clear step-by-step worked examples suitable for exams.",
        "expand": "Expand this explanation with deeper conceptual precision while staying concise.",
        "regenerate_diagram": "Create a clean, well-labeled ```mermaid``` diagram illustrating the topic.",
        "refresh": "Regenerate this section clearly and concisely.",
    }
    instruction = action_instructions.get(action, action_instructions["refresh"])
    context_block = "\n".join(c.text for c in chunks[:3])

    prompt = (
        f"Topic: {topic_title} ({unit_title}, {subject_title})\n"
        f"Section: {section_title}\n"
        f"Instruction: {instruction}\n"
        f"Context:\n{context_block}\n\n"
        f"Existing Content:\n{current_content}\n\n"
        f"Return only the updated Markdown body for this section (without the ## heading)."
    )

    llm_response = await llm.generate(prompt=prompt, temperature=0.3, max_tokens=900)
    if not llm_response.used_fallback and llm_response.text.strip():
        new_content = llm_response.text.strip()
        mode = f"{llm_response.provider}:{llm_response.model}"
    else:
        mode = "rag-grounded-template"
        if action == "simpler":
            new_content = (
                f"**Plain-English Walkthrough of {topic_title}:**\n\n"
                f"Think of **{topic_title}** like an organized index card system in {subject_title}: "
                f"every item has a clear place, simple rules prevent mistakes, and you can locate or update "
                f"information without guessing.\n\n"
                f"{_fallback_section_content(section_key, topic_title, unit_title, subject_title, chunks)}"
            )
        elif action == "more_examples":
            new_content = (
                f"{current_content.strip()}\n\n"
                f"#### Additional Worked Example\n"
                f"1. **Scenario:** Suppose a university exam asks you to model or trace **{topic_title}**.\n"
                f"2. **Input State:** Identify all constraints mentioned in the question.\n"
                f"3. **Result:** Show the step-by-step transition clearly and verify the final answer."
            )
        elif action == "regenerate_diagram" or section_key == "diagrams":
            new_content = (
                f"Updated architectural/process diagram for **{topic_title}**:\n\n"
                f"{_build_default_mermaid(topic_title, subject_title)}"
            )
        elif action == "expand":
            new_content = (
                f"{current_content.strip()}\n\n"
                f"#### Deeper Exam Insight\n"
                f"- Pay attention to how **{topic_title}** interacts with neighboring concepts in **{unit_title}**.\n"
                f"- State boundary cases and trade-offs explicitly when comparing approaches."
            )
        else:
            new_content = _fallback_section_content(
                section_key, topic_title, unit_title, subject_title, chunks
            )

    return {"content": new_content.strip(), "generation_mode": mode}


async def generate_practice_set(
    *,
    topic_title: str,
    unit_title: str,
    subject_title: str,
    chunks: list[RetrievedChunk],
    llm: LLMProvider,
) -> dict[str, Any]:
    """Generate MCQs, short-answer, long-answer, and conceptual practice questions."""
    context_block = "\n".join(c.text for c in chunks[:3])
    prompt = (
        f"Generate JSON practice questions for {topic_title} ({unit_title}, {subject_title}).\n"
        f"Context:\n{context_block}\n\n"
        f'Return valid JSON with keys: "mcqs" (list of {{question, options[4], answer_index, explanation}}), '
        f'"short_answers" (list of {{question, answer}}), '
        f'"long_answers" (list of {{question, outline}}), '
        f'"conceptual" (list of {{question, explanation}}).'
    )

    llm_response = await llm.generate(prompt=prompt, temperature=0.3, max_tokens=1500)
    if not llm_response.used_fallback and llm_response.text:
        json_match = re.search(r"\{.*\}", llm_response.text, flags=re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group(0))
                if isinstance(parsed, dict) and "mcqs" in parsed:
                    parsed["source_type"] = "ai_practice"
                    return parsed
            except json.JSONDecodeError:
                pass

    return {
        "source_type": "ai_practice",
        "mcqs": [
            {
                "question": f"Which statement best describes the primary goal of {topic_title} in {subject_title}?",
                "options": [
                    f"To provide structured, reliable handling of concepts within {unit_title}",
                    "To replace all hardware storage layers",
                    "To eliminate the need for system rules",
                    "To store unstructured data without constraints",
                ],
                "answer_index": 0,
                "explanation": f"{topic_title} establishes clear structure and rules inside {unit_title}.",
            },
            {
                "question": f"When answering a university exam question on {topic_title}, what strengthens the solution most?",
                "options": [
                    "Memorizing unrelated definitions",
                    "Combining a clear definition, diagram, and step-by-step example",
                    "Skipping constraints and assumptions",
                    "Writing only bullet fragments without explanation",
                ],
                "answer_index": 1,
                "explanation": "Exam rubrics reward conceptual clarity, labeled diagrams, and concrete examples.",
            },
        ],
        "short_answers": [
            {
                "question": f"Define {topic_title} and state two practical benefits (2–4 marks).",
                "answer": f"{topic_title} is a core concept in {unit_title} that improves structural clarity and consistency while making system behavior easier to reason about.",
            },
            {
                "question": f"Mention one key limitation or trade-off of {topic_title}.",
                "answer": f"Applying {topic_title} carefully requires upfront modeling discipline and adherence to constraints.",
            },
        ],
        "long_answers": [
            {
                "question": f"Explain {topic_title} in detail with a neat diagram and step-by-step example (10 marks).",
                "outline": (
                    f"1. Introduce {topic_title} within {subject_title}.\n"
                    f"2. Define core terms and invariants.\n"
                    f"3. Draw a labeled architecture/flow diagram.\n"
                    f"4. Walk through a worked example and summarize advantages & limitations."
                ),
            }
        ],
        "conceptual": [
            {
                "question": f"Why is {topic_title} taught before advanced topics in {subject_title}?",
                "explanation": f"Because subsequent units depend on the foundational rules and abstractions established by {topic_title}.",
            }
        ],
    }


async def generate_revision_pack(
    *,
    topic_title: str,
    unit_title: str,
    subject_title: str,
) -> dict[str, Any]:
    """Generate structured revision sheet per PRD Section 4.7."""
    return {
        "quick_summary": (
            f"{topic_title} ({unit_title}) establishes essential principles in {subject_title}. "
            "Focus on its core definition, structural components, diagram, and exam trade-offs."
        ),
        "important_definitions": [
            {
                "term": topic_title,
                "definition": f"Core syllabus concept in {unit_title} governing structured design and behavior.",
            },
            {
                "term": "System Invariant",
                "definition": "A constraint or rule that remains valid before and after operations.",
            },
        ],
        "key_formulas_and_rules": [
            f"Rule 1: Identify inputs, entities, or states before applying {topic_title}.",
            "Rule 2: Verify constraints and boundary conditions at every step.",
        ],
        "important_differences": [
            {
                "dimension": "Conceptual vs Physical View",
                "left": "Focuses on logical structure and user rules",
                "right": "Focuses on low-level execution and storage",
            }
        ],
        "important_points": [
            f"Include a labeled diagram whenever {topic_title} appears in 7–10 mark questions.",
            "Distinguish clearly between definitions and worked examples.",
        ],
        "short_revision_questions": [
            f"What problem does {topic_title} solve in {subject_title}?",
            f"List two advantages and one limitation of {topic_title}.",
            f"Sketch the core flow or architecture diagram of {topic_title}.",
        ],
    }


async def generate_pyq_solution(
    *,
    question_text: str,
    topic_title: str,
    subject_title: str,
    chunks: list[RetrievedChunk],
    llm: LLMProvider,
) -> str:
    """Generate a clear exam-oriented solution for an uploaded PYQ."""
    context_block = "\n".join(c.text for c in chunks[:3])
    prompt = (
        f"Provide a clear, structured university exam solution for this Previous Year Question.\n"
        f"Subject: {subject_title}\n"
        f"Topic: {topic_title}\n"
        f"Question: {question_text}\n"
        f"Context:\n{context_block}\n\n"
        f"Include key definition, step-by-step explanation, and exam presentation tips."
    )
    llm_response = await llm.generate(prompt=prompt, temperature=0.25, max_tokens=900)
    if not llm_response.used_fallback and llm_response.text.strip():
        return llm_response.text.strip()

    return (
        f"**Structured Exam Solution ({topic_title}):**\n\n"
        f"1. **Direct Answer / Definition:** Begin by defining the core concept from **{topic_title}** in {subject_title}.\n"
        f"2. **Step-by-Step Breakdown:** Explain the mechanism logically using clear sub-headings and a small example.\n"
        f"3. **Key Takeaway:** Conclude with 2 bullet points highlighting advantages or constraints for full marks."
    )
