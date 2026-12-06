from __future__ import annotations

import logging
import re

from backend.app.llm.base import LLMProvider, extract_json_object
from backend.app.prompts.planner_prompts import build_topic_planner_prompt
from backend.app.prompts.system_prompts import build_course_system_prompt
from backend.app.services.schemas import PlannedSection, TopicCategory, TopicPlan

logger = logging.getLogger("notebook.topic_planner")


def _infer_category_from_text(topic_title: str, subtopics: list[str]) -> TopicCategory:
    blob = f"{topic_title} {' '.join(subtopics)}".lower()
    if re.search(r"\b(architecture|schema|tier|layer|pipeline|system\s+structure|component|topology)\b", blob):
        return "architectural"
    if re.search(r"\b(sql|join|query|queries|syntax|programming|implementation|api|command|code)\b", blob):
        return "practical"
    if re.search(r"\b(algorithm|dijkstra|bfs|dfs|sort|search|traversal|pseudocode|complexity|tree|graph)\b", blob):
        return "algorithmic"
    if re.search(r"\b(normaliz|normal\s+form|decomposition|procedure|protocol|scheduling|transaction|acid|concurrency|recovery|lock)\b", blob):
        return "procedural"
    if re.search(r"\b(derivation|theorem|proof|calculus|probability|algebra|equation|formula|matrix|eigen)\b", blob):
        return "mathematical"
    return "conceptual"


def build_fallback_topic_plan(
    *,
    topic_title: str,
    subtopics: list[str],
    terminology: list[str],
) -> TopicPlan:
    """Domain-agnostic adaptive fallback planner based on topic category."""
    category = _infer_category_from_text(topic_title, subtopics)
    terms = terminology or [topic_title]

    if category == "architectural":
        sections = [
            PlannedSection(
                heading=f"Introduction & Need for {topic_title}",
                purpose="Explain the motivation, what problem this architecture solves, and its core design goals.",
                key_points=["Motivation and challenges without structured layers", "Core abstraction principles"],
            ),
            PlannedSection(
                heading="Core Components & System Layers",
                purpose="Break down every structural component or layer, explaining what each layer does and why it exists.",
                key_points=subtopics or ["Layer responsibilities", "Component interactions"],
            ),
            PlannedSection(
                heading="How the Layers Work Together",
                purpose="Trace an end-to-end request or data flow across the architecture with a concrete real-world scenario.",
                key_points=["Step-by-step control and data flow", "Real-world walkthrough"],
            ),
            PlannedSection(
                heading="Key Properties, Independence & Trade-offs",
                purpose="Compare abstraction boundaries, independence properties, and practical advantages/limitations.",
                key_points=["Abstraction benefits", "Performance vs flexibility trade-offs"],
                include_table=True,
            ),
            PlannedSection(
                heading="Summary & Key Takeaways",
                purpose="Synthesize the architectural principles and essential terms.",
                key_points=terms[:4],
            ),
        ]
        return TopicPlan(
            topic_title=topic_title,
            category=category,
            learning_goal=f"Understand the layered structure, component responsibilities, and abstraction boundaries of {topic_title}.",
            sections=sections,
            needs_visual=True,
            visual_type="architecture",
            visual_purpose=f"Illustrate the layers/components and interactions inside {topic_title}.",
            key_terms_to_cover=terms,
            reasoning="Architectural topic requiring component breakdown, interaction trace, layered diagram, and comparison.",
        )

    if category == "practical":
        sections = [
            PlannedSection(
                heading=f"Introduction & Why {topic_title} Is Needed",
                purpose="Explain the practical problem solved and when practitioners use this technique.",
                key_points=["Real problem motivation", "Core idea in plain terms"],
            ),
            PlannedSection(
                heading="Types, Classifications & Syntax",
                purpose="Present every major variant/type and its exact syntax rules.",
                key_points=subtopics or ["Core variants", "Syntax structure and clauses"],
                include_code=True,
                include_table=True,
            ),
            PlannedSection(
                heading="Sample Data & Worked Practical Examples",
                purpose="Demonstrate concrete inputs, runnable code/queries, and expected outputs step by step.",
                key_points=["Sample input tables/datasets", "Executable examples and output explanation"],
                include_code=True,
            ),
            PlannedSection(
                heading="Practical Applications & Common Pitfalls",
                purpose="Show where this is used in real systems and mistakes to avoid.",
                key_points=["Real-world engineering use cases", "Edge cases and pitfalls"],
            ),
            PlannedSection(
                heading="Summary",
                purpose="Recap syntax, variants, and when to choose each.",
                key_points=terms[:4],
            ),
        ]
        return TopicPlan(
            topic_title=topic_title,
            category=category,
            learning_goal=f"Apply {topic_title} accurately with clean syntax, sample data, and verified outputs.",
            sections=sections,
            needs_visual=True,
            visual_type="flowchart",
            visual_purpose=f"Show how inputs are combined or transformed in {topic_title}.",
            key_terms_to_cover=terms,
            reasoning="Practical topic requiring syntax, sample inputs/outputs, worked queries/code, and comparison.",
        )

    if category in ("algorithmic", "procedural"):
        is_algo = category == "algorithmic"
        sections = [
            PlannedSection(
                heading=f"Introduction & Working Principle of {topic_title}",
                purpose="Explain the core intuition, problem context, and invariants.",
                key_points=["Problem statement", "Why naive approaches fail"],
            ),
            PlannedSection(
                heading="Step-by-Step Mechanism" if not is_algo else "Algorithm & Pseudocode",
                purpose="Detail each step, rule, or state transition in exact logical order.",
                key_points=subtopics or ["Ordered steps", "Preconditions and termination"],
                include_code=is_algo,
            ),
            PlannedSection(
                heading="Worked Step-by-Step Example",
                purpose="Walk through a concrete example showing intermediate states and final result.",
                key_points=["Initial state", "Step-by-step state transitions", "Final verified result"],
                include_table=True,
            ),
            PlannedSection(
                heading="Complexity, Properties & Edge Cases" if is_algo else "Properties, Trade-offs & Real-World Role",
                purpose="Analyze correctness guarantees, complexity/cost, and practical limitations.",
                key_points=["Correctness properties", "Limitations and trade-offs"],
                include_math=is_algo,
            ),
            PlannedSection(
                heading="Summary",
                purpose="Concise recap of rules and key terms.",
                key_points=terms[:4],
            ),
        ]
        return TopicPlan(
            topic_title=topic_title,
            category=category,
            learning_goal=f"Trace and apply {topic_title} step by step with full conceptual justification.",
            sections=sections,
            needs_visual=True,
            visual_type="flowchart",
            visual_purpose=f"Illustrate the step-by-step execution flow or state transitions of {topic_title}.",
            key_terms_to_cover=terms,
            reasoning="Procedural/algorithmic topic requiring ordered rules, worked trace, flowchart, and property analysis.",
        )

    if category == "mathematical":
        sections = [
            PlannedSection(
                heading=f"Intuition & Motivation for {topic_title}",
                purpose="Build intuitive understanding before formal symbols.",
                key_points=["Real motivation", "Physical/conceptual meaning"],
            ),
            PlannedSection(
                heading="Formal Definitions & Notation",
                purpose="Define every variable, symbol, and assumption clearly.",
                key_points=subtopics or terms,
                include_math=True,
            ),
            PlannedSection(
                heading="Key Formulas & Derivation",
                purpose="Derive or justify the main expressions step by step.",
                key_points=["Step-by-step algebraic/logical derivation"],
                include_math=True,
            ),
            PlannedSection(
                heading="Worked Calculation & Applications",
                purpose="Apply the formula on a clear numerical/symbolic example.",
                key_points=["Worked example", "Engineering/scientific applications"],
                include_math=True,
            ),
        ]
        return TopicPlan(
            topic_title=topic_title,
            category=category,
            learning_goal=f"Understand the intuition, formal expressions, and worked application of {topic_title}.",
            sections=sections,
            needs_visual=False,
            visual_type="none",
            visual_purpose="",
            key_terms_to_cover=terms,
            reasoning="Mathematical topic centered on intuition, formal notation, derivations, and worked calculation.",
        )

    # Default: conceptual
    sections = [
        PlannedSection(
            heading=f"Introduction & Background of {topic_title}",
            purpose="Explain what the concept is, why it was introduced, and what problem it solves.",
            key_points=["Core definition", "Motivation and background"],
        ),
        PlannedSection(
            heading="Core Concepts & Terminology",
            purpose="Explain every essential technical term and underlying mechanism in depth (WHY and HOW).",
            key_points=subtopics or terms,
        ),
        PlannedSection(
            heading="Classifications, Types & Comparisons",
            purpose="Compare major variants, models, or approaches clearly.",
            key_points=["Key distinctions", "When each variant applies"],
            include_table=True,
        ),
        PlannedSection(
            heading="Practical Examples & Real-World Applications",
            purpose="Ground the abstract theory in concrete, relatable examples and real systems.",
            key_points=["Concrete example", "Industry/real-world usage"],
        ),
        PlannedSection(
            heading="Advantages, Limitations & Summary",
            purpose="Balanced analysis of strengths, trade-offs, and key takeaways.",
            key_points=terms[:4],
        ),
    ]
    return TopicPlan(
        topic_title=topic_title,
        category="conceptual",
        learning_goal=f"Explain the motivation, core mechanisms, distinctions, and real-world applications of {topic_title}.",
        sections=sections,
        needs_visual=True,
        visual_type="er" if "er " in topic_title.lower() or "entity" in topic_title.lower() else "flowchart",
        visual_purpose=f"Show the key conceptual relationships in {topic_title}.",
        key_terms_to_cover=terms,
        reasoning="Conceptual topic requiring background, deep mechanism explanation, comparisons, and grounded examples.",
    )


async def plan_topic_structure(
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
    llm: LLMProvider | None,
) -> TopicPlan:
    """Ask the LLM to adaptively plan topic sections; fall back safely if LLM fails."""
    if llm is not None:
        prompt = build_topic_planner_prompt(
            subject=subject,
            semester=semester,
            course_info=course_info,
            unit_title=unit_title,
            topic_title=topic_title,
            subtopics=subtopics,
            terminology=terminology,
            prerequisites=prerequisites,
            rag_context=rag_context,
        )
        sys_prompt = build_course_system_prompt(
            course_info=course_info,
            semester=semester,
            subject=subject,
            role="planner",
        )
        res = await llm.generate(
            prompt,
            system_prompt=sys_prompt,
            temperature=0.15,
            max_tokens=600,
            num_ctx=2048,
        )
        if res.ok:
            data = extract_json_object(res.text)
            if data and isinstance(data.get("sections"), list) and len(data["sections"]) >= 3:
                try:
                    plan = TopicPlan.model_validate(data)
                    plan.topic_title = topic_title
                    if not plan.key_terms_to_cover:
                        plan.key_terms_to_cover = terminology or [topic_title]
                    logger.info(
                        "[PLANNER] '%s' -> category=%s, sections=%d, visual=%s",
                        topic_title,
                        plan.category,
                        len(plan.sections),
                        plan.visual_type if plan.needs_visual else "none",
                    )
                    return plan
                except Exception as exc:  # noqa: BLE001
                    logger.warning("[PLANNER] Schema validation fallback for '%s': %s", topic_title, exc)

    fallback = build_fallback_topic_plan(
        topic_title=topic_title,
        subtopics=subtopics,
        terminology=terminology,
    )
    logger.info(
        "[PLANNER-FALLBACK] '%s' -> category=%s, sections=%d, visual=%s",
        topic_title,
        fallback.category,
        len(fallback.sections),
        fallback.visual_type if fallback.needs_visual else "none",
    )
    return fallback
